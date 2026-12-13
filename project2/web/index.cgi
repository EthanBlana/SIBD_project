#!/usr/bin/python3
# ==================================================================
# index.cgi - home page of the web application (SIBD Project, Part 2)
#
# A simple menu with one link per feature of the assignment.
# It shows no data, so it does not connect to the database.
# ==================================================================

print('Content-type:text/html\n\n')
print('<html>')
print('<head>')
print('<meta charset="utf-8">')
print('<title>Online Shop - Home</title>')
print('</head>')
print('<body>')

print('<h1>Online Shop</h1>')
print('<p>Choose what you want to manage:</p>')

print('<ul>')
print('<li><a href="products.cgi">Products</a>'
      ' - register, remove, update price and description</li>')       # a), b)
print('<li><a href="suppliers.cgi">Suppliers</a>'
      ' - register and remove</li>')                                  # a)
print('<li><a href="customers.cgi">Customers</a>'
      ' - register and remove</li>')                                  # c)
print('<li><a href="orders.cgi">Orders</a>'
      ' - place a new order</li>')                                    # d)
print('<li><a href="payments.cgi">Payments</a>'
      ' - simulate the payment of an order</li>')                     # e)
print('</ul>')

print('</body>')
print('</html>')
