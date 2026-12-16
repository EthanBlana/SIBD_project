#!/usr/bin/python3
# ==================================================================
# layout.py - helpers shared by every .cgi page
#
#   read_form()        request parameters (GET and POST) as a dict
#   esc(value)         escape a value before putting it in the HTML
#   page_start(...)    HTTP header, <head>, sidebar and start of <main>
#   page_end()         end of <main> and of the page
#
# Imported by every .cgi script:
#     import layout
# ==================================================================
import html
import os
import sys
import urllib.parse

# Sidebar links: (file, label). The same menu appears on every page.
NAV = [
    ('index.cgi',     'Dashboard'),
    ('products.cgi',  'Products'),
    ('suppliers.cgi', 'Suppliers'),
    ('customers.cgi', 'Customers'),
    ('orders.cgi',    'Orders'),
    ('payments.cgi',  'Payments'),
]


def read_form():
    """Return the parameters of the request as a dict {name: value}.

    GET parameters come in the URL (QUERY_STRING); POST parameters come
    in the body of the request (standard input). Both are read, so a
    page can be called either way. Values are stripped of spaces.
    """
    data = os.environ.get('QUERY_STRING', '')
    if os.environ.get('REQUEST_METHOD') == 'POST':
        length = int(os.environ.get('CONTENT_LENGTH') or 0)
        data += '&' + sys.stdin.read(length)
    pairs = urllib.parse.parse_qsl(data, keep_blank_values=True)
    return {name: value.strip() for name, value in pairs}


def esc(value):
    """Escape a value for HTML, so that data such as '<script>' typed in
    a form is shown as text and never run by the browser (XSS)."""
    if value is None:
        return ''
    return html.escape(str(value))


def page_start(title, active):
    """Print the HTTP header and the top of the page, up to <main>."""
    # Portuguese names have accents: always write the page in UTF-8.
    sys.stdout.reconfigure(encoding='utf-8')

    print('Content-Type: text/html; charset=utf-8')
    print()                                  # empty line: end of the HTTP header
    print('<!DOCTYPE html>')
    print('<html lang="en">')
    print('<head>')
    print('<meta charset="UTF-8">')
    print('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    print('<title>{} | E-shop Blanadet</title>'.format(esc(title)))
    print('<link href="https://fonts.googleapis.com/css2?family=Anton&display=swap" rel="stylesheet">')
    print('<link rel="stylesheet" href="style.css">')
    print('</head>')
    print('<body>')

    print('<aside>')
    print('<h2><span>E-shop Blanadet</span></h2>')
    print('<nav>')
    for link, label in NAV:
        css_class = ' class="active"' if link == active else ''
        print('<a href="{}"{}>{}</a>'.format(link, css_class, label))
    print('</nav>')
    print('</aside>')

    print('<main>')


def page_end():
    """Print the end of the page."""
    print('</main>')
    print('</body>')
    print('</html>')
