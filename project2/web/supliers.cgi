#!/usr/bin/python3
# ==================================================================
# suppliers.cgi - register, list and remove suppliers  (item a)
#
# What the page does depends on the 'action' parameter:
#   (none)            list the suppliers, with search and pagination
#   register          insert a new supplier and the warehouses it
#                     delivers to, in one transaction (POST)
#   confirm_remove    ask for confirmation before removing a supplier
#   remove            remove the supplier and its deliveries (POST)
#
# Same rules as the other pages: values always as %s parameters (no SQL
# injection), output always through esc() (no XSS), one transaction
# per change (commit / rollback).
# ==================================================================
import datetime
import sys
import urllib.parse

import psycopg2
import psycopg2.errors

import db
import layout
from layout import esc

PAGE_SIZE = 10          # suppliers per page of the list


class InputError(Exception):
    """A problem with the data typed by the user (shown in the page)."""


# ------------------------------------------------------------------
# Register a supplier
#
# A supplier row and its delivery rows (one per warehouse ticked in the
# form) are inserted in ONE transaction: either all or nothing, like
# the add_employee example of lecture W05/H4.
# ------------------------------------------------------------------
def register(connection, form):
    tin       = form.get('tin', '')
    name      = form.get('name', '')
    address   = form.get('address', '') or None      # optional
    sku       = form.get('sku', '')
    date_text = form.get('date', '')

    # The warehouses come from checkboxes named warehouse_0, warehouse_1, ...
    # (each one's value is the address of a warehouse)
    warehouses = [value for key, value in form.items() if key.startswith('warehouse_')]

    # --- validation (same limits as the table supplier in schema.sql) ---
    if not tin or len(tin) > 20 or not tin.isalnum():
        raise InputError('The TIN is required (letters and digits only, at most 20).')
    if not name or len(name) > 200:
        raise InputError('The name is required (at most 200 characters).')
    if address is not None and len(address) > 255:
        raise InputError('The address has at most 255 characters.')
    if not sku:
        raise InputError('Please choose the product supplied.')
    try:
        date = datetime.date.fromisoformat(date_text)
    except ValueError:
        raise InputError('Please enter a valid contract date.')

    cursor = connection.cursor()
    try:
        cursor.execute(
            'INSERT INTO supplier (TIN, name, address, SKU, date) '
            'VALUES (%s, %s, %s, %s, %s);',
            [tin, name, address, sku, date])
        for warehouse in warehouses:
            cursor.execute('INSERT INTO delivery (address, TIN) VALUES (%s, %s);',
                           [warehouse, tin])
        connection.commit()
    except psycopg2.errors.UniqueViolation:
        connection.rollback()
        raise InputError('There is already a supplier with the TIN {}.'.format(tin))
    except psycopg2.errors.ForeignKeyViolation:
        # the product or a warehouse was removed meanwhile
        connection.rollback()
        raise InputError('The product or warehouse chosen no longer exists.')
    except psycopg2.Error:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Supplier {} ({}) registered, delivering to {} warehouse(s).'.format(
        tin, name, len(warehouses))


# ------------------------------------------------------------------
# Remove a supplier
#
# No ON DELETE CASCADE: first its deliveries, then the supplier.
# No order depends on a supplier, so nothing else is removed.
# ------------------------------------------------------------------
def show_confirmation(connection, form):
    tin = form.get('tin', '')
    cursor = connection.cursor()
    cursor.execute(
        'SELECT s.name, (SELECT COUNT(*) FROM delivery d WHERE d.TIN = s.TIN) '
        'FROM supplier s WHERE s.TIN = %s;',
        [tin])
    row = cursor.fetchone()
    cursor.close()
    if row is None:
        raise InputError('Supplier {} does not exist.'.format(tin))
    name, n_deliveries = row

    print('<header class="page-header"><h1>Remove supplier?</h1></header>')
    print('<section class="panel">')
    print('<p>You are about to remove <strong>{}</strong> <small>TIN {}</small></p>'
          .format(esc(name), esc(tin)))
    if n_deliveries > 0:
        print('<p class="warning">This supplier delivers to {} warehouse(s); '
              'these deliveries will also be removed.</p>'.format(n_deliveries))
    print('<form method="post" action="suppliers.cgi" class="actions">')
    print('<input type="hidden" name="action" value="remove">')
    print('<input type="hidden" name="tin" value="{}">'.format(esc(tin)))
    print('<a class="button" href="suppliers.cgi">Cancel</a>')
    print('<button type="submit" class="danger">Remove supplier</button>')
    print('</form>')
    print('</section>')


def remove(connection, form):
    tin = form.get('tin', '')

    cursor = connection.cursor()
    try:
        cursor.execute('DELETE FROM delivery WHERE TIN = %s;', [tin])
        cursor.execute('DELETE FROM supplier WHERE TIN = %s RETURNING name;', [tin])
        row = cursor.fetchone()
        if row is None:
            raise InputError('Supplier {} does not exist.'.format(tin))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Supplier {} ({}) removed.'.format(tin, row[0])


# ------------------------------------------------------------------
# List of suppliers (search + pagination) and registration form
# ------------------------------------------------------------------
def show_list(connection, form):
    search = form.get('search', '')
    try:
        page = max(int(form.get('page', '1')), 1)
    except ValueError:
        page = 1

    # Search by TIN, supplier name or SKU (part of it, any case).
    where = ''
    params = []
    if search:
        where = ('WHERE LOWER(s.TIN) LIKE LOWER(%s) '
                 '   OR LOWER(s.name) LIKE LOWER(%s) '
                 '   OR LOWER(s.SKU) LIKE LOWER(%s) ')
        pattern = '%' + search + '%'
        params = [pattern, pattern, pattern]

    cursor = connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM supplier s ' + where + ';', params)
    total = cursor.fetchone()[0]

    n_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, n_pages)

    # LEFT JOIN: a supplier with no product (SKU NULL) is still listed
    cursor.execute(
        'SELECT s.TIN, s.name, s.address, s.SKU, p.name, s.date, '
        '       (SELECT COUNT(*) FROM delivery d WHERE d.TIN = s.TIN) '
        'FROM supplier s LEFT JOIN product p ON p.SKU = s.SKU ' + where +
        'ORDER BY s.name, s.TIN '
        'OFFSET %s ROWS FETCH FIRST %s ROWS ONLY;',
        params + [(page - 1) * PAGE_SIZE, PAGE_SIZE])
    suppliers = cursor.fetchall()

    # choices for the registration form
    cursor.execute('SELECT SKU, name FROM product ORDER BY SKU;')
    products = cursor.fetchall()
    cursor.execute('SELECT address FROM warehouse ORDER BY address;')
    warehouses = [row[0] for row in cursor.fetchall()]
    cursor.close()

    # --- header ---
    print('<header class="page-header">')
    print('<h1>Suppliers <span id="total">{}</span></h1>'.format(total))
    print('</header>')

    # --- registration form (kept filled in if the registration failed) ---
    failed = form.get('action') == 'register'
    def old(field):
        return esc(form.get(field)) if failed else ''
    ticked = set(value for key, value in form.items()
                 if failed and key.startswith('warehouse_'))

    print('<details class="panel"{}>'.format(' open' if failed else ''))
    print('<summary class="button primary">&#xFF0B; Register supplier</summary>')
    print('<form method="post" action="suppliers.cgi" class="register">')
    print('<input type="hidden" name="action" value="register">')
    print('<label>TIN <input type="text" name="tin" maxlength="20" required '
          'placeholder="501234567" value="{}"></label>'.format(old('tin')))
    print('<label>Name <input type="text" name="name" maxlength="200" required '
          'value="{}"></label>'.format(old('name')))
    print('<label>Address (optional) <input type="text" name="address" maxlength="255" '
          'value="{}"></label>'.format(old('address')))

    print('<label>Product supplied <select name="sku" required>')
    print('<option value="">&mdash; choose a product &mdash;</option>')
    for sku, product_name in products:
        selected = ' selected' if failed and form.get('sku') == sku else ''
        print('<option value="{0}"{1}>{0} &middot; {2}</option>'
              .format(esc(sku), selected, esc(product_name)))
    print('</select></label>')

    print('<label>Contract date <input type="date" name="date" required value="{}"></label>'
          .format(old('date') or datetime.date.today().isoformat()))

    print('<fieldset><legend>Delivers to (optional)</legend>')
    for i, warehouse in enumerate(warehouses):
        checked = ' checked' if warehouse in ticked else ''
        print('<label class="check"><input type="checkbox" name="warehouse_{}" value="{}"{}> {}</label>'
              .format(i, esc(warehouse), checked, esc(warehouse)))
    print('</fieldset>')

    print('<div class="actions"><button type="submit" class="primary">Register supplier</button></div>')
    print('</form>')
    print('</details>')

    # --- search bar ---
    print('<form method="get" action="suppliers.cgi" class="toolbar">')
    print('<label class="search">')
    print('<input type="search" name="search" value="{}" placeholder="Search by TIN, name or SKU">'
          .format(esc(search)))
    print('</label>')
    print('<button type="submit">Search</button>')
    print('</form>')

    # --- table ---
    print('<div class="directory">')
    if not suppliers:
        print('<p id="empty">No matching suppliers found.</p>')
    else:
        print('<div class="table-wrap"><table>')
        print('<thead><tr><th>TIN</th><th>Supplier</th><th>Product</th><th>Since</th>'
              '<th>Warehouses</th><th>Action</th></tr></thead>')
        print('<tbody>')
        for tin, name, address, sku, product_name, date, n_deliveries in suppliers:
            print('<tr>')
            print('<td class="nowrap">{}</td>'.format(esc(tin)))
            print('<td class="wrap"><div class="person"><div><strong>{}</strong><small>{}</small></div></div></td>'
                  .format(esc(name), esc(address) or '&mdash;'))
            if sku is None:
                print('<td>&mdash;</td>')
            else:
                print('<td class="wrap"><div class="person"><div><strong>{}</strong><small>{}</small></div></div></td>'
                      .format(esc(sku), esc(product_name)))
            print('<td class="nowrap">{}</td>'.format(esc(date) or '&mdash;'))
            print('<td>{}</td>'.format(n_deliveries))
            print('<td><form method="get" action="suppliers.cgi" class="inline">'
                  '<input type="hidden" name="action" value="confirm_remove">'
                  '<input type="hidden" name="tin" value="{}">'
                  '<button type="submit" class="remove">Remove</button>'
                  '</form></td>'.format(esc(tin)))
            print('</tr>')
        print('</tbody></table></div>')

    # --- pagination ---
    print('<footer>')
    print('<span>{} supplier(s)</span>'.format(total))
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
    return '<a class="button" href="suppliers.cgi?{}">{}</a>'.format(query, label)


# ------------------------------------------------------------------
# Main program
# ------------------------------------------------------------------
form = layout.read_form()
action = form.get('action', '')

layout.page_start('Suppliers', 'suppliers.cgi')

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
    print('suppliers.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, something went wrong with the database. '
          'Please try again later.</p>')
finally:
    if connection is not None:
        connection.close()

layout.page_end()
