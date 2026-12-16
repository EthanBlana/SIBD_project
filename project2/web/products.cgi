#!/usr/bin/python3
# ==================================================================
# products.cgi - register, list, change and remove products (items a, b)
#
# What the page does depends on the 'action' parameter:
#   (none)            list the products, with search and pagination
#   register          insert a new product (POST)
#   edit              form to change the price and description
#   update            save the new price and description (POST)
#   confirm_remove    ask for confirmation before removing a product
#   remove            remove the product and what depends on it (POST)
#
# Same rules as customers.cgi: values always as %s parameters (no SQL
# injection), output always through esc() (no XSS), one transaction
# per change (commit / rollback).
# ==================================================================
import sys
import urllib.parse
from decimal import Decimal, InvalidOperation

import psycopg2
import psycopg2.errors

import db
import layout
from layout import esc

PAGE_SIZE = 10          # products per page of the list


class InputError(Exception):
    """A problem with the data typed by the user (shown in the page)."""


# ------------------------------------------------------------------
# Register a product  (item a)
# ------------------------------------------------------------------
def register(connection, form):
    sku         = form.get('sku', '')
    name        = form.get('name', '')
    description = form.get('description', '') or None   # optional
    ean_text    = form.get('ean', '')                   # optional

    # --- validation (same limits as the table product in schema.sql) ---
    if not sku or len(sku) > 25:
        raise InputError('The SKU is required (at most 25 characters).')
    if not name or len(name) > 200:
        raise InputError('The name is required (at most 200 characters).')
    price = read_price(form.get('price', ''))
    ean = None
    if ean_text:
        if not (ean_text.isdigit() and len(ean_text) == 13):
            raise InputError('The EAN has exactly 13 digits.')
        ean = int(ean_text)

    # --- insert, in a transaction ---
    cursor = connection.cursor()
    try:
        cursor.execute(
            'INSERT INTO product (SKU, name, description, price, ean) '
            'VALUES (%s, %s, %s, %s, %s);',
            [sku, name, description, price, ean])
        connection.commit()
    except psycopg2.errors.UniqueViolation as error:
        connection.rollback()
        # which UNIQUE failed: the primary key (SKU) or the EAN?
        if error.diag.constraint_name == 'product_pkey':
            raise InputError('There is already a product with the SKU {}.'.format(sku))
        raise InputError('There is already a product with the EAN {}.'.format(ean_text))
    except psycopg2.Error:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Product {} ({}) registered.'.format(sku, name)


# ------------------------------------------------------------------
# List of products (search + pagination)
# ------------------------------------------------------------------
def show_list(connection, form):
    search = form.get('search', '')
    try:
        page = max(int(form.get('page', '1')), 1)
    except ValueError:
        page = 1

    # Search by SKU, name (part of it, any case) or exact EAN.
    where = ''
    params = []
    if search:
        where = ('WHERE LOWER(SKU) LIKE LOWER(%s) '
                 '   OR LOWER(name) LIKE LOWER(%s) '
                 '   OR CAST(ean AS VARCHAR) = %s ')
        pattern = '%' + search + '%'
        params = [pattern, pattern, search]

    cursor = connection.cursor()
    cursor.execute('SELECT COUNT(*) FROM product ' + where + ';', params)
    total = cursor.fetchone()[0]

    n_pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    page = min(page, n_pages)

    cursor.execute(
        'SELECT SKU, name, description, price, ean FROM product ' + where +
        'ORDER BY SKU '
        'OFFSET %s ROWS FETCH FIRST %s ROWS ONLY;',
        params + [(page - 1) * PAGE_SIZE, PAGE_SIZE])
    products = cursor.fetchall()
    cursor.close()

    # --- header ---
    print('<header class="page-header">')
    print('<h1>Products <span id="total">{}</span></h1>'.format(total))
    print('</header>')

    # --- registration form (kept filled in if the registration failed) ---
    failed = form.get('action') == 'register'
    def old(field):
        return esc(form.get(field)) if failed else ''

    print('<details class="panel"{}>'.format(' open' if failed else ''))
    print('<summary class="button primary">&#xFF0B; Register product</summary>')
    print('<form method="post" action="products.cgi" class="register">')
    print('<input type="hidden" name="action" value="register">')
    print('<label>SKU <input type="text" name="sku" maxlength="25" required '
          'placeholder="ELE-0010" value="{}"></label>'.format(old('sku')))
    print('<label>Name <input type="text" name="name" maxlength="200" required '
          'value="{}"></label>'.format(old('name')))
    print('<label>Description (optional) <input type="text" name="description" '
          'value="{}"></label>'.format(old('description')))
    print('<label>Price (&euro;) <input type="text" name="price" inputmode="decimal" required '
          'placeholder="12.50" value="{}"></label>'.format(old('price')))
    print('<label>EAN (optional, 13 digits) <input type="text" name="ean" inputmode="numeric" '
          'maxlength="13" value="{}"></label>'.format(old('ean')))
    print('<div class="actions"><button type="submit" class="primary">Register product</button></div>')
    print('</form>')
    print('</details>')

    # --- search bar ---
    print('<form method="get" action="products.cgi" class="toolbar">')
    print('<label class="search">')
    print('<input type="search" name="search" value="{}" placeholder="Search by SKU, name or EAN">'
          .format(esc(search)))
    print('</label>')
    print('<button type="submit">Search</button>')
    print('</form>')

    # --- table ---
    print('<div class="directory">')
    if not products:
        print('<p id="empty">No matching products found.</p>')
    else:
        print('<div class="table-wrap"><table>')
        print('<thead><tr><th>SKU</th><th>Product</th><th>Price</th><th>EAN</th><th>Action</th></tr></thead>')
        print('<tbody>')
        for sku, name, description, price, ean in products:
            print('<tr>')
            print('<td class="nowrap">{}</td>'.format(esc(sku)))
            print('<td class="wrap"><div class="person"><div><strong>{}</strong><small>{}</small></div></div></td>'
                  .format(esc(name), esc(description) or '&mdash;'))
            print('<td class="nowrap">{} &euro;</td>'.format(esc(price)))
            print('<td class="nowrap">{}</td>'.format(esc(ean) or '&mdash;'))
            # two small forms: Edit (GET, only shows a form) and Remove (asks first)
            print('<td class="nowrap">'
                  '<form method="get" action="products.cgi" class="inline">'
                  '<input type="hidden" name="action" value="edit">'
                  '<input type="hidden" name="sku" value="{0}">'
                  '<button type="submit">Edit</button></form> '
                  '<form method="get" action="products.cgi" class="inline">'
                  '<input type="hidden" name="action" value="confirm_remove">'
                  '<input type="hidden" name="sku" value="{0}">'
                  '<button type="submit" class="remove">Remove</button></form>'
                  '</td>'.format(esc(sku)))
            print('</tr>')
        print('</tbody></table></div>')

    # --- pagination ---
    print('<footer>')
    print('<span>{} product(s)</span>'.format(total))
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
    return '<a class="button" href="products.cgi?{}">{}</a>'.format(query, label)


# ------------------------------------------------------------------
# Change price and description  (item b)
# ------------------------------------------------------------------
def read_price(text):
    """The price typed by the user, as a Decimal with 2 decimal places."""
    try:
        price = Decimal(text.replace(',', '.'))
    except InvalidOperation:
        raise InputError('The price must be a number, e.g. 12.50.')
    if (not price.is_finite() or price <= 0 or price >= Decimal('100000000')
            or price != price.quantize(Decimal('0.01'))):
        raise InputError('The price must be positive, with at most 2 decimal places.')
    return price


def product_exists(connection, sku):
    cursor = connection.cursor()
    cursor.execute('SELECT 1 FROM product WHERE SKU = %s;', [sku])
    found = cursor.fetchone() is not None
    cursor.close()
    return found


def show_edit(connection, form):
    """Form to change the price and description of one product."""
    sku = form.get('sku', '')
    cursor = connection.cursor()
    cursor.execute('SELECT name, description, price FROM product WHERE SKU = %s;', [sku])
    row = cursor.fetchone()
    cursor.close()
    if row is None:
        raise InputError('Product {} does not exist.'.format(sku))
    name, description, price = row

    # after a failed update, show what the user typed, not the old values
    if form.get('action') == 'update':
        description = form.get('description', '')
        price = form.get('price', '')

    print('<header class="page-header"><h1>Edit product</h1></header>')
    print('<section class="panel">')
    print('<p><strong>{}</strong> <small>{}</small></p>'.format(esc(name), esc(sku)))
    print('<form method="post" action="products.cgi" class="register">')
    print('<input type="hidden" name="action" value="update">')
    print('<input type="hidden" name="sku" value="{}">'.format(esc(sku)))
    print('<label>Price (&euro;) <input type="text" name="price" inputmode="decimal" required '
          'value="{}"></label>'.format(esc(price)))
    print('<label>Description <input type="text" name="description" '
          'value="{}"></label>'.format(esc(description)))
    print('<div class="actions">')
    print('<a class="button" href="products.cgi">Cancel</a>')
    print('<button type="submit" class="primary">Save changes</button>')
    print('</div>')
    print('</form>')
    print('</section>')


def update(connection, form):
    sku = form.get('sku', '')
    price = read_price(form.get('price', ''))
    description = form.get('description', '') or None     # empty -> NULL

    cursor = connection.cursor()
    try:
        cursor.execute('UPDATE product SET price = %s, description = %s WHERE SKU = %s;',
                       [price, description, sku])
        if cursor.rowcount == 0:                           # no row with this SKU
            raise InputError('Product {} does not exist.'.format(sku))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Product {} updated: price {:.2f} euros.'.format(sku, price)


# ------------------------------------------------------------------
# Remove a product
#
# ON DELETE CASCADE is not allowed, so the rows that depend on the
# product are deleted by hand, children before parents. One transaction.
#
#  1. orders that ONLY have this product would be left empty, which
#     EXTRA-B forbids, so they are removed completely:
#         pay -> sale -> process -> contains -> "order"
#  2. the lines with this product in the other orders:   contains
#  3. the suppliers of this product:                      delivery -> supplier
#  4. the product itself
# ------------------------------------------------------------------

# orders whose only product is this one (the parameter is the SKU)
ONLY_THIS_PRODUCT = '''
    SELECT order_no FROM contains
    GROUP BY order_no
    HAVING COUNT(*) = 1 AND MAX(SKU) = %s'''


def show_confirmation(connection, form):
    sku = form.get('sku', '')
    cursor = connection.cursor()
    cursor.execute(
        'SELECT p.name, '
        '       (SELECT COUNT(*) FROM contains c WHERE c.SKU = p.SKU), '
        '       (SELECT COUNT(*) FROM (' + ONLY_THIS_PRODUCT + ') AS o), '
        '       (SELECT COUNT(*) FROM supplier s WHERE s.SKU = p.SKU) '
        'FROM product p WHERE p.SKU = %s;',
        [sku, sku])
    row = cursor.fetchone()
    cursor.close()
    if row is None:
        raise InputError('Product {} does not exist.'.format(sku))
    name, n_orders, n_only, n_suppliers = row

    print('<header class="page-header"><h1>Remove product?</h1></header>')
    print('<section class="panel">')
    print('<p>You are about to remove <strong>{}</strong> <small>{}</small></p>'
          .format(esc(name), esc(sku)))
    if n_orders or n_suppliers:
        print('<p class="warning">This product is in {} order(s); {} of them have no other '
              'product and will be removed completely. Its {} supplier(s) will also be '
              'removed.</p>'.format(n_orders, n_only, n_suppliers))
    else:
        print('<p>This product is not in any order and has no suppliers.</p>')
    print('<form method="post" action="products.cgi" class="actions">')
    print('<input type="hidden" name="action" value="remove">')
    print('<input type="hidden" name="sku" value="{}">'.format(esc(sku)))
    print('<a class="button" href="products.cgi">Cancel</a>')
    print('<button type="submit" class="danger">Remove product</button>')
    print('</form>')
    print('</section>')


def remove(connection, form):
    sku = form.get('sku', '')

    cursor = connection.cursor()
    try:
        # 1. orders that would be left without products
        cursor.execute(ONLY_THIS_PRODUCT + ';', [sku])
        gone = [row[0] for row in cursor.fetchall()]      # list of order numbers
        for table in ('pay', 'sale', 'process', 'contains', '"order"'):
            cursor.execute('DELETE FROM ' + table + ' WHERE order_no = ANY(%s);', [gone])
        # 2. this product in the other orders
        cursor.execute('DELETE FROM contains WHERE SKU = %s;', [sku])
        # 3. its suppliers
        cursor.execute('DELETE FROM delivery WHERE TIN IN '
                       '(SELECT TIN FROM supplier WHERE SKU = %s);', [sku])
        cursor.execute('DELETE FROM supplier WHERE SKU = %s;', [sku])
        # 4. the product
        cursor.execute('DELETE FROM product  WHERE SKU = %s RETURNING name;', [sku])
        row = cursor.fetchone()
        if row is None:
            raise InputError('Product {} does not exist.'.format(sku))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()

    return 'Product {} ({}) removed.'.format(sku, row[0])


# ------------------------------------------------------------------
# Main program
# ------------------------------------------------------------------
form = layout.read_form()
action = form.get('action', '')

layout.page_start('Products', 'products.cgi')

connection = None
try:
    connection = db.connect()
    message = None
    try:
        if action == 'register':
            message = register(connection, form)
            form = {}                              # empty the form after success
        elif action == 'update':
            message = update(connection, form)
        elif action == 'remove':
            message = remove(connection, form)

        if action == 'edit':
            show_edit(connection, form)
        elif action == 'confirm_remove':
            show_confirmation(connection, form)
        else:
            if message:
                print('<p class="message ok">{}</p>'.format(esc(message)))
            show_list(connection, form)

    except InputError as error:                    # wrong data typed by the user
        print('<p class="message error">{}</p>'.format(esc(error)))
        if action == 'update' and product_exists(connection, form.get('sku', '')):
            show_edit(connection, form)            # show the form again
        else:
            show_list(connection, form)

except psycopg2.Error as error:                    # problem in the database
    # The details go to the server log (stderr), not to the browser:
    # error messages could help an attacker (lecture W05/H4).
    print('products.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, something went wrong with the database. '
          'Please try again later.</p>')
finally:
    if connection is not None:
        connection.close()

layout.page_end()
