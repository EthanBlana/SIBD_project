#!/usr/bin/python3
# ==================================================================
# payments.cgi - simulate the payment of orders  (item e)
#
# What the page does depends on the parameters:
#   (none)            orders waiting for payment (show=paid: paid ones)
#   order_no=N        payment page of order N: products, total, payer
#   action=pay        record the payment (POST)
#
# Paying an order = in ONE transaction
#     INSERT INTO sale (order_no)              the order becomes a sale
#     INSERT INTO pay  (order_no, cust_no)     and is paid by cust_no
#
# IC-1 (a customer can only pay for an order he placed) is NOT checked
# here in Python: the trigger pay_payer_is_buyer (ICs.sql) rejects the
# INSERT, and this page shows its message. The payment page lets the
# user choose the payer, so IC-1 can be seen working.
#
# Same rules as the other pages: values always as %s parameters (no SQL
# injection), output always through esc() (no XSS), commit / rollback.
# ==================================================================
import sys

import psycopg2
import psycopg2.errors

import db
import layout
from layout import esc

PAGE_SIZE = 10          # orders per page of the list


class InputError(Exception):
    """A problem with the data typed by the user (shown in the page)."""


def read_int(form, field, what):
    try:
        return int(form.get(field, ''))
    except ValueError:
        raise InputError('Invalid {}.'.format(what))


# ------------------------------------------------------------------
# Record a payment
# ------------------------------------------------------------------
def pay(connection, form):
    order_no = read_int(form, 'order_no', 'order number')
    cust_no = read_int(form, 'cust_no', 'customer')

    cursor = connection.cursor()
    try:
        # Lock the order: two payments of the same order at the same
        # time (e.g. a double click) wait for each other.
        cursor.execute('SELECT 1 FROM "order" WHERE order_no = %s FOR UPDATE;', [order_no])
        if cursor.fetchone() is None:
            raise InputError('Order {} does not exist.'.format(order_no))

        cursor.execute('SELECT 1 FROM pay WHERE order_no = %s;', [order_no])
        if cursor.fetchone() is not None:
            raise InputError('Order {} is already paid.'.format(order_no))

        # The order may already be a sale (sale without pay): insert only if not
        cursor.execute('SELECT 1 FROM sale WHERE order_no = %s;', [order_no])
        if cursor.fetchone() is None:
            cursor.execute('INSERT INTO sale (order_no) VALUES (%s);', [order_no])

        cursor.execute('INSERT INTO pay (order_no, cust_no) VALUES (%s, %s);',
                       [order_no, cust_no])      # IC-1 trigger runs here
        connection.commit()
    except psycopg2.errors.RaiseException as error:
        # raised by a trigger of ICs.sql (here: IC-1)
        connection.rollback()
        raise InputError('Payment refused by the database: {}'.format(error.diag.message_primary))
    except psycopg2.errors.ForeignKeyViolation:
        connection.rollback()
        raise InputError('The customer chosen does not exist.')
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Order {} paid by customer {}.'.format(order_no, cust_no)


# ------------------------------------------------------------------
# Payment page of one order
# ------------------------------------------------------------------
def show_payment(connection, form):
    order_no = read_int(form, 'order_no', 'order number')

    cursor = connection.cursor()
    cursor.execute(
        'SELECT o.date, o.cust_no, c.name, '
        '       (SELECT y.cust_no FROM pay y WHERE y.order_no = o.order_no) '
        'FROM "order" o JOIN customer c ON c.cust_no = o.cust_no '
        'WHERE o.order_no = %s;',
        [order_no])
    row = cursor.fetchone()
    if row is None:
        cursor.close()
        raise InputError('Order {} does not exist.'.format(order_no))
    date, buyer, buyer_name, paid_by = row

    cursor.execute(
        'SELECT p.SKU, p.name, c.qty, p.price * c.qty '
        'FROM contains c JOIN product p ON p.SKU = c.SKU '
        'WHERE c.order_no = %s ORDER BY p.SKU;',
        [order_no])
    lines = cursor.fetchall()
    cursor.execute('SELECT cust_no, name FROM customer ORDER BY name;')
    customers = cursor.fetchall()
    cursor.close()
    total = sum(line[3] for line in lines)

    status = 'paid' if paid_by is not None else 'unpaid'
    print('<header class="page-header">')
    print('<h1>Payment of order {0} <span class="status {1}">{1}</span></h1>'.format(order_no, status))
    print('</header>')

    print('<div class="directory"><div class="table-wrap"><table>')
    print('<thead><tr><th>SKU</th><th>Product</th><th>Quantity</th><th>Subtotal</th></tr></thead>')
    print('<tbody>')
    for sku, name, qty, subtotal in lines:
        print('<tr><td class="nowrap">{}</td><td class="wrap">{}</td><td>{}</td>'
              '<td class="nowrap">{} &euro;</td></tr>'.format(esc(sku), esc(name), qty, esc(subtotal)))
    print('</tbody></table></div>')
    print('<footer><span>Order placed by <strong>{}</strong> (customer {}) on {}</span>'
          '<strong>Total: {} &euro;</strong></footer>'
          .format(esc(buyer_name), buyer, esc(date), esc(total)))
    print('</div>')

    if paid_by is not None:
        print('<p class="message ok">This order was already paid by customer {}.</p>'.format(paid_by))
        print('<div class="actions"><a class="button" href="payments.cgi">Back to payments</a></div>')
        return

    # The payer is the buyer by default; another customer can be chosen
    # to see IC-1 (enforced by the database) refusing the payment.
    chosen = form.get('cust_no', str(buyer))
    print('<form method="post" action="payments.cgi" class="register">')
    print('<section class="panel">')
    print('<input type="hidden" name="action" value="pay">')
    print('<input type="hidden" name="order_no" value="{}">'.format(order_no))
    print('<label>Paid by <select name="cust_no">')
    for cust_no, name in customers:
        selected = ' selected' if str(cust_no) == chosen else ''
        print('<option value="{}"{}>{} &middot; {}</option>'.format(cust_no, selected, cust_no, esc(name)))
    print('</select></label>')
    print('<p><small>Only the customer who placed the order can pay it (IC-1); '
          'the database refuses any other payer.</small></p>')
    print('<div class="actions">')
    print('<a class="button" href="payments.cgi">Cancel</a>')
    print('<button type="submit" class="primary">Pay {} &euro;</button>'.format(esc(total)))
    print('</div>')
    print('</section>')
    print('</form>')


# ------------------------------------------------------------------
# List of orders to pay (or already paid)
# ------------------------------------------------------------------
def show_list(connection, form):
    show_paid = form.get('show') == 'paid'
    try:
        page = max(int(form.get('page', '1')), 1)
    except ValueError:
        page = 1

    condition = 'EXISTS' if show_paid else 'NOT EXISTS'
    where = 'WHERE ' + condition + ' (SELECT 1 FROM pay y WHERE y.order_no = o.order_no) '

    cursor = connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM "order" o ' + where + ';')
    total = cursor.fetchone()[0]

    n_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, n_pages)

    cursor.execute(
        'SELECT o.order_no, o.date, c.name, '
        '       (SELECT SUM(p.price * l.qty) FROM contains l JOIN product p ON p.SKU = l.SKU '
        '         WHERE l.order_no = o.order_no) '
        'FROM "order" o JOIN customer c ON c.cust_no = o.cust_no ' + where +
        'ORDER BY o.date, o.order_no '
        'OFFSET %s ROWS FETCH FIRST %s ROWS ONLY;',
        [(page - 1) * PAGE_SIZE, PAGE_SIZE])
    orders = cursor.fetchall()
    cursor.close()

    title = 'Paid orders' if show_paid else 'Orders to pay'
    print('<header class="page-header">')
    print('<h1>{} <span id="total">{}</span></h1>'.format(title, total))
    print('</header>')
    print('<p class="tabs">')
    print('<a class="button{}" href="payments.cgi">To pay</a>'.format('' if show_paid else ' primary'))
    print('<a class="button{}" href="payments.cgi?show=paid">Paid</a>'.format(' primary' if show_paid else ''))
    print('</p>')

    print('<div class="directory">')
    if not orders:
        print('<p id="empty">No orders here.</p>')
    else:
        print('<div class="table-wrap"><table>')
        print('<thead><tr><th>No.</th><th>Customer</th><th>Date</th><th>Total</th><th>Action</th></tr></thead>')
        print('<tbody>')
        for order_no, date, name, order_total in orders:
            print('<tr>')
            print('<td>{}</td>'.format(order_no))
            print('<td class="wrap">{}</td>'.format(esc(name)))
            print('<td class="nowrap">{}</td>'.format(esc(date)))
            print('<td class="nowrap">{} &euro;</td>'.format(esc(order_total)))
            label = 'Details' if show_paid else 'Pay'
            css = 'button small' if show_paid else 'button small primary'
            print('<td><a class="{}" href="payments.cgi?order_no={}">{}</a></td>'.format(css, order_no, label))
            print('</tr>')
        print('</tbody></table></div>')

    show = '&amp;show=paid' if show_paid else ''
    print('<footer>')
    print('<span>{} order(s)</span>'.format(total))
    print('<div class="pager">')
    print(page_link(page - 1, show, '&lsaquo;', page > 1))
    print('<span>Page {} of {}</span>'.format(page, n_pages))
    print(page_link(page + 1, show, '&rsaquo;', page < n_pages))
    print('</div>')
    print('</footer>')
    print('</div>')


def page_link(page, show, label, enabled):
    if not enabled:
        return '<span class="button disabled">{}</span>'.format(label)
    return '<a class="button" href="payments.cgi?page={}{}">{}</a>'.format(page, show, label)


# ------------------------------------------------------------------
# Main program
# ------------------------------------------------------------------
form = layout.read_form()
action = form.get('action', '')

layout.page_start('Payments', 'payments.cgi')

connection = None
try:
    connection = db.connect()
    try:
        if action == 'pay':
            message = pay(connection, form)
            print('<p class="message ok">{}</p>'.format(esc(message)))
            show_list(connection, {})
        elif form.get('order_no'):
            show_payment(connection, form)
        else:
            show_list(connection, form)

    except InputError as error:                    # wrong data, or refused by an IC
        print('<p class="message error">{}</p>'.format(esc(error)))
        if action == 'pay' and form.get('order_no', '').isdigit():
            try:
                show_payment(connection, form)     # show the payment page again
            except InputError:
                show_list(connection, {})
        else:
            show_list(connection, {})

except psycopg2.Error as error:                    # problem in the database
    # The details go to the server log (stderr), not to the browser:
    # error messages could help an attacker (lecture W05/H4).
    print('payments.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, something went wrong with the database. '
          'Please try again later.</p>')
finally:
    if connection is not None:
        connection.close()

layout.page_end()
