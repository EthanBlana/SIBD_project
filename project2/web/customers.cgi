#!/usr/bin/python3
# ==================================================================
# customers.cgi - register, list and remove customers  (item c)
#
# What the page does depends on the 'action' parameter:
#   (none)            list the customers, with search and pagination
#   register          insert a new customer (form sent by POST)
#   confirm_remove    ask for confirmation before removing a customer
#   remove            remove the customer and everything that depends
#                     on it, in one transaction (form sent by POST)
#
# Security:
#   * every value from the user goes to the database as a query
#     parameter (%s), never pasted into the SQL text -> no SQL injection;
#   * every value shown in the page goes through layout.esc() -> no XSS.
# Atomicity:
#   * each change runs in one transaction: commit() only if every
#     statement succeeded, rollback() otherwise (db.py: autocommit off).
# ==================================================================
import sys
import urllib.parse

import psycopg2
import psycopg2.errors

import db
import layout
from layout import esc

PAGE_SIZE = 10          # customers per page of the list


class InputError(Exception):
    """A problem with the data typed by the user (shown in the page)."""


# ------------------------------------------------------------------
# Register a customer
# ------------------------------------------------------------------
def register(connection, form):
    name    = form.get('name', '')
    email   = form.get('email', '')
    phone   = form.get('phone', '') or None      # optional: '' is stored as NULL
    address = form.get('address', '') or None    # optional

    # Same limits as the table customer in schema.sql
    if not name or len(name) > 80:
        raise InputError('The name is required (at most 80 characters).')
    if '@' not in email or len(email) > 254:
        raise InputError('Please enter a valid e-mail (at most 254 characters).')
    if phone is not None and len(phone) > 15:
        raise InputError('The phone number has at most 15 characters.')
    if address is not None and len(address) > 255:
        raise InputError('The address has at most 255 characters.')

    cursor = connection.cursor()
    try:
        # The new number is the highest one plus 1. The lock stops two
        # registrations at the same time from getting the same number;
        # it is released at commit/rollback.
        cursor.execute('LOCK TABLE customer IN EXCLUSIVE MODE;')
        cursor.execute('SELECT COALESCE(MAX(cust_no), 0) + 1 FROM customer;')
        cust_no = cursor.fetchone()[0]

        cursor.execute(
            'INSERT INTO customer (cust_no, name, email, phone, address) '
            'VALUES (%s, %s, %s, %s, %s);',
            [cust_no, name, email, phone, address])
        connection.commit()
    except psycopg2.errors.UniqueViolation:
        connection.rollback()
        raise InputError('There is already a customer with the e-mail {}.'.format(email))
    except psycopg2.Error:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Customer {} ({}) registered.'.format(cust_no, name)


# ------------------------------------------------------------------
# Remove a customer
#
# ON DELETE CASCADE is not allowed by the assignment, so the rows that
# depend on the customer are deleted by hand, children before parents:
#   pay -> sale -> process -> contains -> "order" -> customer
# All in one transaction: either everything is removed or nothing is.
# ------------------------------------------------------------------
def remove(connection, form):
    cust_no = read_cust_no(form)

    cursor = connection.cursor()
    try:
        cursor.execute('DELETE FROM pay WHERE cust_no = %s '
                       'OR order_no IN (SELECT order_no FROM "order" WHERE cust_no = %s);',
                       [cust_no, cust_no])
        cursor.execute('DELETE FROM sale '
                       'WHERE order_no IN (SELECT order_no FROM "order" WHERE cust_no = %s);',
                       [cust_no])
        cursor.execute('DELETE FROM process '
                       'WHERE order_no IN (SELECT order_no FROM "order" WHERE cust_no = %s);',
                       [cust_no])
        cursor.execute('DELETE FROM contains '
                       'WHERE order_no IN (SELECT order_no FROM "order" WHERE cust_no = %s);',
                       [cust_no])
        cursor.execute('DELETE FROM "order" WHERE cust_no = %s;', [cust_no])
        row = cursor.fetchone()
        if row is None:
            raise InputError('Customer {} does not exist.'.format(cust_no))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Customer {} ({}) and all their orders were removed.'.format(cust_no, row[0])


def read_cust_no(form):
    """The customer number sent by the form, as an integer."""
    try:
        return int(form.get('cust_no', ''))
    except ValueError:
        raise InputError('Invalid customer number.')


# ------------------------------------------------------------------
# Confirmation page before removing
# ------------------------------------------------------------------
def show_confirmation(connection, form):
    cust_no = read_cust_no(form)

    cursor = connection.cursor()
    cursor.execute(
        'SELECT c.name, c.email, '
        '       (SELECT COUNT(*) FROM "order" o WHERE o.cust_no = c.cust_no), '
        '       (SELECT COUNT(*) FROM pay p     WHERE p.cust_no = c.cust_no) '
        'FROM customer c '
        'WHERE c.cust_no = %s;',
        [cust_no])
    row = cursor.fetchone()
    cursor.close()
    if row is None:
        raise InputError('Customer {} does not exist.'.format(cust_no))
    name, email, n_orders, n_paid = row

    print('<header class="page-header"><h1>Remove customer?</h1></header>')
    print('<section class="panel">')
    print('<p>You are about to remove <strong>{}</strong> <small>{} &middot; customer {}</small></p>'
          .format(esc(name), esc(email), cust_no))
    if n_orders > 0:
        print('<p class="warning">This customer has {} order(s), {} of them paid. '
              'The orders, their products, payments and processing records '
              'will also be removed.</p>'.format(n_orders, n_paid))
    else:
        print('<p>This customer has no orders.</p>')
    print('<form method="post" action="customers.cgi" class="actions">')
    print('<input type="hidden" name="action" value="remove">')
    print('<input type="hidden" name="cust_no" value="{}">'.format(cust_no))
    print('<a class="button" href="customers.cgi">Cancel</a>')
    print('<button type="submit" class="danger">Remove customer</button>')
    print('</form>')
    print('</section>')


# ------------------------------------------------------------------
# List of customers (search + pagination)
# ------------------------------------------------------------------
def show_list(connection, form):
    search = form.get('search', '')
    try:
        page = max(int(form.get('page', '1')), 1)
    except ValueError:
        page = 1

    # Search by name or e-mail (part of it, any case) or by exact number.
    # The pattern is a parameter too: what the user types is never SQL.
    where = ''
    params = []
    if search:
        where = ('WHERE LOWER(name) LIKE LOWER(%s) '
                 '   OR LOWER(email) LIKE LOWER(%s) '
                 '   OR CAST(cust_no AS VARCHAR) = %s ')
        pattern = '%' + search + '%'
        params = [pattern, pattern, search]

    cursor = connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM customer ' + where + ';', params)
    total = cursor.fetchone()[0]

    n_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, n_pages)

    # OFFSET ... FETCH FIRST ... ROWS ONLY is the standard SQL form of LIMIT
    cursor.execute(
        'SELECT cust_no, name, email, phone, address FROM customer ' + where +
        'ORDER BY cust_no '
        'OFFSET %s ROWS FETCH FIRST %s ROWS ONLY;',
        params + [(page - 1) * PAGE_SIZE, PAGE_SIZE])
    customers = cursor.fetchall()
    cursor.close()

    # --- header and registration form ---
    print('<header class="page-header">')
    print('<h1>Customers <span id="total">{}</span></h1>'.format(total))
    print('</header>')

    print('<details class="panel"{}>'.format(' open' if form.get('action') == 'register' else ''))
    print('<summary class="button primary">&#xFF0B; Register customer</summary>')
    print('<form method="post" action="customers.cgi" class="register">')
    print('<input type="hidden" name="action" value="register">')
    print('<label>Full name <input type="text" name="name" maxlength="80" required value="{}"></label>'
          .format(esc(form.get('name')) if form.get('action') == 'register' else ''))
    print('<label>E-mail <input type="email" name="email" maxlength="254" required value="{}"></label>'
          .format(esc(form.get('email')) if form.get('action') == 'register' else ''))
    print('<label>Phone (optional) <input type="tel" name="phone" maxlength="15" value="{}"></label>'
          .format(esc(form.get('phone')) if form.get('action') == 'register' else ''))
    print('<label>Address (optional) <input type="text" name="address" maxlength="255" '
          'placeholder="Rua do Sol 10, 1000-001 Lisboa" value="{}"></label>'
          .format(esc(form.get('address')) if form.get('action') == 'register' else ''))
    print('<div class="actions"><button type="submit" class="primary">Register customer</button></div>')
    print('</form>')
    print('</details>')

    # --- search bar ---
    print('<form method="get" action="customers.cgi" class="toolbar">')
    print('<label class="search">')
    print('<input type="search" name="search" value="{}" placeholder="Search by name, e-mail or number">'
          .format(esc(search)))
    print('</label>')
    print('<button type="submit">Search</button>')
    print('</form>')

    # --- table ---
    print('<div class="directory">')
    if not customers:
        print('<p id="empty">No matching customers found.</p>')
    else:
        print('<div class="table-wrap"><table>')
        print('<thead><tr><th>No.</th><th>Customer</th><th>Phone</th><th>Address</th><th>Action</th></tr></thead>')
        print('<tbody>')
        for cust_no, name, email, phone, address in customers:
            initials = ''.join(word[0] for word in name.split()[:2]).upper()
            print('<tr>')
            print('<td>{}</td>'.format(cust_no))
            print('<td><div class="person"><span class="avatar">{}</span>'
                  '<div><strong>{}</strong><small>{}</small></div></div></td>'
                  .format(esc(initials), esc(name), esc(email)))
            print('<td class="nowrap">{}</td>'.format(esc(phone) or '&mdash;'))
            print('<td class="wrap">{}</td>'.format(esc(address) or '&mdash;'))
            print('<td><form method="get" action="customers.cgi">'
                  '<input type="hidden" name="action" value="confirm_remove">'
                  '<input type="hidden" name="cust_no" value="{}">'
                  '<button type="submit" class="remove">Remove</button>'
                  '</form></td>'.format(cust_no))
            print('</tr>')
        print('</tbody></table></div>')

    # --- pagination ---
    print('<footer>')
    print('<span>{} customer(s)</span>'.format(total))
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
    return '<a class="button" href="customers.cgi?{}">{}</a>'.format(query, label)


# ------------------------------------------------------------------
# Main program
# ------------------------------------------------------------------
form = layout.read_form()
action = form.get('action', '')

layout.page_start('Customers', 'customers.cgi')

connection = None
try:
    connection = db.connect()
    message = None
    try:
        if action == 'register':
            message = register(connection, form)
            form = {}                              # empty the form after success
        elif action == 'remove':
            message = remove(connection, form)

        if action == 'confirm_remove':
            show_confirmation(connection, form)
        else:
            if message:
                print('<p class="message ok">{}</p>'.format(esc(message)))
            show_list(connection, form)

    except InputError as error:                    # wrong data typed by the user
        print('<p class="message error">{}</p>'.format(esc(error)))
        show_list(connection, form)

except psycopg2.Error as error:                    # problem in the database
    # The details go to the server log (stderr), not to the browser:
    # error messages could help an attacker (lecture W05/H4).
    print('customers.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, something went wrong with the database. '
          'Please try again later.</p>')
finally:
    if connection is not None:
        connection.close()

layout.page_end()
