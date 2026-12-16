#!/usr/bin/python3
# ==================================================================
# index.cgi - home page (dashboard) of the web application
#
# Shows a few numbers about the shop and one card per feature of the
# assignment, each one linking to its page. It only reads the
# database (one SELECT), so there is no transaction to commit.
# ==================================================================
import sys

import psycopg2

import db
import layout
from layout import esc

# (page, title, what it does, item of the assignment)
FEATURES = [
    ('products.cgi',  'Products',  'Register and remove products; change their price and description.', 'a), b)'),
    ('suppliers.cgi', 'Suppliers', 'Register and remove suppliers and the warehouses they deliver to.', 'a)'),
    ('customers.cgi', 'Customers', 'Register and remove customers.', 'c)'),
    ('orders.cgi',    'Orders',    'Place new orders and see the products and total of each one.', 'd)'),
    ('payments.cgi',  'Payments',  'Simulate the payment of an order by its customer.', 'e)'),
]

layout.page_start('Dashboard', 'index.cgi')

print('<header class="page-header"><h1>Dashboard</h1></header>')
print('<p>Back-office of the shop: everything the staff needs to manage '
      'products, suppliers, customers, orders and payments.</p>')

connection = None
try:
    connection = db.connect()
    cursor = connection.cursor()
    cursor.execute(
        'SELECT (SELECT COUNT(*) FROM customer), '
        '       (SELECT COUNT(*) FROM product), '
        '       (SELECT COUNT(*) FROM supplier), '
        '       (SELECT COUNT(*) FROM "order"), '
        '       (SELECT COUNT(*) FROM "order" o '
        '         WHERE NOT EXISTS (SELECT 1 FROM pay p WHERE p.order_no = o.order_no)), '
        '       (SELECT COALESCE(SUM(c.qty * p.price), 0) '
        '          FROM pay y JOIN contains c ON c.order_no = y.order_no '
        '                     JOIN product p ON p.SKU = c.SKU);')
    customers, products, suppliers, orders, unpaid, revenue = cursor.fetchone()
    cursor.close()

    stats = [
        ('customers.cgi', 'Customers', customers),
        ('products.cgi', 'Products', products),
        ('suppliers.cgi', 'Suppliers', suppliers),
        ('orders.cgi', 'Orders', orders),
        ('payments.cgi', 'Orders to pay', unpaid),
        ('payments.cgi?show=paid', 'Paid (&euro;)', '{:.2f}'.format(revenue)),
    ]
    print('<div class="stats">')
    for link, label, value in stats:
        print('<a class="stat" href="{}"><strong>{}</strong><span>{}</span></a>'
              .format(link, esc(value), label))
    print('</div>')

except psycopg2.Error as error:
    # The details go to the server log (stderr), not to the browser.
    print('index.cgi: database error:', error, file=sys.stderr)
    print('<p class="message error">Sorry, the numbers could not be read from the database.</p>')
finally:
    if connection is not None:
        connection.close()

# The menu works even if the database is down.
print('<div class="cards">')
for link, title, text, item in FEATURES:
    print('<a class="card" href="{}"><small>Item {}</small><strong>{}</strong><span>{}</span></a>'
          .format(link, item, title, text))
print('</div>')

layout.page_end()
