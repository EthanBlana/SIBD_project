#!/usr/bin/python3
# ==================================================================
# test_db.cgi - tiny test page: checks that db.py can connect
# and shows the name of one customer. Not part of the final app.
# ==================================================================
import db

print('Content-type:text/html\n\n')
print('<html>')
print('<head><meta charset="utf-8"><title>Database test</title></head>')
print('<body>')
print('<h1>Database test</h1>')

connection = None
try:
    connection = db.connect()
    cursor = connection.cursor()

    sql = 'SELECT name FROM customer WHERE cust_no = %s;'
    cursor.execute(sql, [1])
    row = cursor.fetchone()

    if row is None:
        print('<p>Connected, but customer 1 does not exist.</p>')
    else:
        print('<p>Connected! Customer 1 is: {}</p>'.format(row[0]))

    cursor.close()
except Exception as error:
    print('<p>Connection failed: {}</p>'.format(error))
finally:
    if connection is not None:
        connection.close()

print('<p><a href="index.cgi">Back to home</a></p>')
print('</body>')
print('</html>')
