#!/usr/bin/python3
# ==================================================================
# orders.cgi - place orders and see them  (item d)
#
# What the page does depends on the 'action' parameter:
#   (none)            list the orders, with search and pagination
#   new               form to place a new order (customer, date and
#                     the quantity of each product)
#   place             insert the order and its products (POST)
#   view              details of one order (products, total, status)
#
# An order and its lines (table contains) are inserted in ONE
# transaction. This also satisfies EXTRA-B (an order must contain at
# least one product): that trigger is deferred, so it is checked at
# COMMIT, when the lines are already there.
#
# Same rules as the other pages: values always as %s parameters (no SQL
# injection), output always through esc() (no XSS), commit / rollback.
# ==================================================================
import datetime
import sys
import urllib.parse

import psycopg2
import psycopg2.errors

import db
import layout
from layout import esc

PAGE_SIZE = 10          # orders per page of the list
MAX_QTY = 1000          # largest quantity accepted for one product


class InputError(Exception):
    """A problem with the data typed by the user (shown in the page)."""


# ------------------------------------------------------------------
# Place an order
# ------------------------------------------------------------------
def read_lines(form):
    """The products chosen in the form, as a list of (SKU, qty).

    Each product has a field named qty_<SKU>; empty or 0 means
    'not in this order'.
    """
    lines = []
    for key, value in form.items():
        if not key.startswith('qty_') or value in ('', '0'):
            continue
        sku = key[len('qty_'):]
        if not value.isdigit() or not 1 <= int(value) <= MAX_QTY:
            raise InputError('The quantity of {} must be a whole number from 1 to {}.'
                             .format(sku, MAX_QTY))
        lines.append((sku, int(value)))
    return lines


def place(connection, form):
    try:
        cust_no = int(form.get('cust_no', ''))
    except ValueError:
        raise InputError('Please choose the customer.')
    try:
        date = datetime.date.fromisoformat(form.get('date', ''))
    except ValueError:
        raise InputError('Please enter a valid date.')
    if date > datetime.date.today():
        raise InputError('The date of the order cannot be in the future.')
    lines = read_lines(form)
    if not lines:
        raise InputError('An order must contain at least one product.')

    cursor = connection.cursor()
    try:
        # The new number is the highest one plus 1; the lock stops two
        # orders placed at the same time from getting the same number.
        cursor.execute('LOCK TABLE "order" IN EXCLUSIVE MODE;')
        cursor.execute('SELECT COALESCE(MAX(order_no), 0) + 1 FROM "order";')
        order_no = cursor.fetchone()[0]

        cursor.execute('INSERT INTO "order" (order_no, cust_no, date) VALUES (%s, %s, %s);',
                       [order_no, cust_no, date])
        for sku, qty in lines:
            cursor.execute('INSERT INTO contains (order_no, SKU, qty) VALUES (%s, %s, %s);',
                           [order_no, sku, qty])
        connection.commit()          # EXTRA-B is checked here
    except psycopg2.errors.ForeignKeyViolation:
        # the customer or a product was removed meanwhile
        connection.rollback()
        raise InputError('The customer or one of the products no longer exists.')
    except psycopg2.Error:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return order_no


def show_new(connection, form):
    """Form to place a new order (kept filled in if placing it failed)."""
    cursor = connection.cursor()
    cursor.execute('SELECT cust_no, name, email FROM customer ORDER BY name;')
    customers = cursor.fetchall()
    cursor.execute('SELECT SKU, name, price FROM product ORDER BY SKU;')
    products = cursor.fetchall()
    cursor.close()

    chosen_customer = form.get('cust_no', '')
    date = form.get('date') or datetime.date.today().isoformat()

    print('<header class="page-header"><h1>New order</h1></header>')
    print('<form method="post" action="orders.cgi" class="register order-form">')
    print('<input type="hidden" name="action" value="place">')

    print('<section class="panel">')
    print('<label>Customer <select name="cust_no" required>')
    print('<option value="">&mdash; choose a customer &mdash;</option>')
    for cust_no, name, email in customers:
        selected = ' selected' if str(cust_no) == chosen_customer else ''
        print('<option value="{}"{}>{} &middot; {} ({})</option>'
              .format(cust_no, selected, cust_no, esc(name), esc(email)))
    print('</select></label>')
    print('<label>Date <input type="date" name="date" required max="{}" value="{}"></label>'
          .format(datetime.date.today().isoformat(), esc(date)))
    print('</section>')

    print('<p>Write the quantity of each product in the order (leave empty the ones not ordered).</p>')
    print('<div class="directory"><div class="table-wrap"><table>')
    print('<thead><tr><th>SKU</th><th>Product</th><th>Price</th><th>Quantity</th></tr></thead>')
    print('<tbody>')
    for sku, name, price in products:
        print('<tr>')
        print('<td class="nowrap">{}</td>'.format(esc(sku)))
        print('<td class="wrap">{}</td>'.format(esc(name)))
        print('<td class="nowrap">{} &euro;</td>'.format(esc(price)))
        print('<td><input class="qty" type="number" name="qty_{}" min="0" max="{}" step="1" '
              'value="{}"></td>'.format(esc(sku), MAX_QTY, esc(form.get('qty_' + sku, ''))))
        print('</tr>')
    print('</tbody></table></div></div>')

    print('<div class="actions">')
    print('<a class="button" href="orders.cgi">Cancel</a>')
    print('<button type="submit" class="primary">Place order</button>')
    print('</div>')
    print('</form>')


# ------------------------------------------------------------------
# Details of one order
# ------------------------------------------------------------------
def show_order(connection, order_no, message=None):
    cursor = connection.cursor()
    cursor.execute(
        'SELECT o.date, c.cust_no, c.name, c.email, '
        '       EXISTS (SELECT 1 FROM pay p WHERE p.order_no = o.order_no) '
        'FROM "order" o JOIN customer c ON c.cust_no = o.cust_no '
        'WHERE o.order_no = %s;',
        [order_no])
    row = cursor.fetchone()
    if row is None:
        cursor.close()
        raise InputError('Order {} does not exist.'.format(order_no))
    date, cust_no, name, email, paid = row

    cursor.execute(
        'SELECT p.SKU, p.name, p.price, c.qty, p.price * c.qty '
        'FROM contains c JOIN product p ON p.SKU = c.SKU '
        'WHERE c.order_no = %s ORDER BY p.SKU;',
        [order_no])
    lines = cursor.fetchall()
    cursor.close()
    total = sum(line[4] for line in lines)

    if message:
        print('<p class="message ok">{}</p>'.format(esc(message)))
    print('<header class="page-header">')
    print('<h1>Order {0} <span class="status {1}">{1}</span></h1>'.format(order_no, 'paid' if paid else 'unpaid'))
    print('</header>')
    print('<section class="panel">')
    print('<p>Customer <strong>{}</strong> <small>{} &middot; customer {}</small></p>'
          .format(esc(name), esc(email), cust_no))
    print('<p>Date: {}</p>'.format(esc(date)))
    print('</section>')

    print('<div class="directory"><div class="table-wrap"><table>')
    print('<thead><tr><th>SKU</th><th>Product</th><th>Price</th><th>Quantity</th><th>Subtotal</th></tr></thead>')
    print('<tbody>')
    for sku, product_name, price, qty, subtotal in lines:
        print('<tr><td class="nowrap">{}</td><td class="wrap">{}</td><td class="nowrap">{} &euro;</td>'
              '<td>{}</td><td class="nowrap">{} &euro;</td></tr>'
              .format(esc(sku), esc(product_name), esc(price), qty, esc(subtotal)))
    print('</tbody></table></div>')
    print('<footer><span>{} product(s)</span><strong>Total: {} &euro;</strong></footer>'
          .format(len(lines), esc(total)))
    print('</div>')

    print('<div class="actions">')
    print('<a class="button" href="orders.cgi">Back to orders</a>')
    if not paid:
        print('<a class="button primary" href="payments.cgi?order_no={}">Go to payment</a>'.format(order_no))
    print('</div>')


# ------------------------------------------------------------------
# List of orders (search + pagination)
# ------------------------------------------------------------------
def show_list(connection, form):
    search = form.get('search', '')
    try:
        page = max(int(form.get('page', '1')), 1)
    except ValueError:
        page = 1

    # Search by order number (exact) or customer name (part of it).
    where = ''
    params = []
    if search:
        where = ('WHERE CAST(o.order_no AS VARCHAR) = %s '
                 '   OR LOWER(c.name) LIKE LOWER(%s) ')
        params = [search, '%' + search + '%']

    cursor = connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM "order" o JOIN customer c ON c.cust_no = o.cust_no '
                   + where + ';', params)
    total = cursor.fetchone()[0]

    n_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, n_pages)

    # Total of each order = sum of price * qty of its lines.
    # The most recent orders come first.
    cursor.execute(
        'SELECT o.order_no, o.date, c.name, c.email, '
        '       (SELECT COUNT(*) FROM contains l WHERE l.order_no = o.order_no), '
        '       (SELECT SUM(p.price * l.qty) FROM contains l JOIN product p ON p.SKU = l.SKU '
        '         WHERE l.order_no = o.order_no), '
        '       EXISTS (SELECT 1 FROM pay y WHERE y.order_no = o.order_no) '
        'FROM "order" o JOIN customer c ON c.cust_no = o.cust_no ' + where +
        'ORDER BY o.order_no DESC '
        'OFFSET %s ROWS FETCH FIRST %s ROWS ONLY;',
        params + [(page - 1) * PAGE_SIZE, PAGE_SIZE])
    orders = cursor.fetchall()
    cursor.close()

    print('<header class="page-header">')
    print('<h1>Orders <span id="total">{}</span></h1>'.format(total))
    print('</header>')
    print('<p><a class="button primary" href="orders.cgi?action=new">&#xFF0B; New order</a></p>')

    print('<form method="get" action="orders.cgi" class="toolbar">')
    print('<label class="search">')
    print('<input type="search" name="search" value="{}" placeholder="Search by order number or customer">'
          .format(esc(search)))
    print('</label>')
    print('<button type="submit">Search</button>')
    print('</form>')

    print('<div class="directory">')
    if not orders:
        print('<p id="empty">No matching orders found.</p>')
    else:
        print('<div class="table-wrap"><table>')
        print('<thead><tr><th>No.</th><th>Customer</th><th>Date</th><th>Products</th>'
              '<th>Total</th><th>Status</th><th>Action</th></tr></thead>')
        print('<tbody>')
        for order_no, date, name, email, n_lines, order_total, paid in orders:
            print('<tr>')
            print('<td>{}</td>'.format(order_no))
            print('<td class="wrap"><div class="person"><div><strong>{}</strong><small>{}</small></div></div></td>'
                  .format(esc(name), esc(email)))
            print('<td class="nowrap">{}</td>'.format(esc(date)))
            print('<td>{}</td>'.format(n_lines))
            print('<td class="nowrap">{} &euro;</td>'.format(esc(order_total)))
            print('<td><span class="status {0}">{0}</span></td>'.format('paid' if paid else 'unpaid'))
            print('<td><a class="button small" href="orders.cgi?action=view&amp;order_no={}">View</a></td>'
                  .format(order_no))
            print('</tr>')
        print('</tbody></table></div>')

    print('<footer>')
    print('<span>{} order(s)</span>'.format(total))
    print('<div class="pager">')
    print(page_link(page - 1, search, '&lsaquo;', page > 1))
    print('<span>Page {} of {}</span>'.format(page, n_pages))
    print(page_link(page + 1, search, '&rsaquo;', page < n_pages))
    print('</div>')
    print('</footer>')
    print('</div>')


def page_link(page, search, label, enabled):
    """Link to another page of the list (keeps the search text)."""
    if not enabled:
        return '<span class="button disabled">{}</span>'.format(label)
    query = 'page={}'.format(page)
    if search:
        query += '&amp;search=' + esc(urllib.parse.quote(search))
    return '<a class="button" href="orders.cgi?{}">{}</a>'.format(query, label)


def read_order_no(form):
    try:
        return int(form.get('order_no', ''))
    except ValueError:
        raise InputError('Invalid order number.')


# ------------------------------------------------------------------
# Main program
# ------------------------------------------------------------------
form = layout.read_form()
action = form.get('action', '')

layout.page_start('Orders', 'orders.cgi')

connection = None
try:
    connection = db.connect()
    try:
        if action == 'place':
            order_no = place(connection, form)
            show_order(connection, order_no, 'Order {} placed.'.format(order_no))
        elif action == 'new':
            show_new(connection, form)
        elif action == 'view':
            show_order(connection, read_order_no(form))
        else:
            show_list(connection, form)

    except InputError as error:                    # wrong data typed by the user
        print('<p class="message error">{}</p>'.format(esc(error)))
        if action == 'place':
            show_new(connection, form)             # show the form again, filled in
        else:
            show_list(connection, {})

except psycopg2.Error as error:                    # problem in the database
    # The details go to the server log (stderr), not to the browser:
    # error messages could help an attacker (lecture W05/H4).
    print('orders.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, something went wrong with the database. '
          'Please try again later.</p>')
finally:
    if connection is not None:
        connection.close()

layout.page_end()
