# Mana Ouri Sarukulu

A mobile-friendly Django storefront for **మన ఊరి సరుకులు (Mana Ouri Sarukulu)**, an authentic village general store. It includes a session cart, product search and filters, guest checkout, order tracking for registered customers, admin inventory management, and repeatable sample data.

## Project structure

```text
django/
├── manage.py
├── requirements.txt
├── mana_ouri_sarukulu/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── store/
│   ├── admin.py
│   ├── cart.py
│   ├── context_processors.py
│   ├── forms.py
│   ├── models.py
│   ├── templatetags/
│   │   ├── __init__.py
│   │   └── admin_dashboard.py
│   ├── tests.py
│   ├── urls.py
│   ├── views.py
│   ├── migrations/
│   │   ├── __init__.py
│   │   ├── 0001_initial.py
│   │   └── 0002_order_payment_status.py
│   ├── management/commands/seed_data.py
│   └── templates/store/
│       ├── base.html
│       ├── home.html
│       ├── shop.html
│       ├── product_detail.html
│       ├── cart.html
│       ├── checkout.html
│       ├── order_success.html
│       ├── orders.html
│       ├── payment_demo.html
│       ├── login.html
│       ├── register.html
│       └── includes/
│           ├── product_card.html
│           └── order_progress.html
├── templates/admin/index.html
└── static/
    ├── css/admin-dashboard.css
    ├── css/style.css
    └── js/main.js
```

## Run on Windows PowerShell

From the project directory:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The Django admin is at `http://127.0.0.1:8000/admin/`.

If PowerShell does not allow script activation, use the Command Prompt instructions below or invoke the environment's Python executable directly. Do not weaken your machine's execution policy to run this project.

## Run on Windows Command Prompt

```bat
py -3 -m venv .venv
.\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py createsuperuser
python manage.py runserver
```

## Helpful commands

```powershell
python manage.py check
python manage.py test store
python manage.py seed_data
```

`seed_data` is safe to run more than once: it creates or updates the five categories, 22 sample products, and two pack-size variants per product. Product/category images use a unique Unsplash image URL mapping in the seed command; the storefront replaces unavailable image links with a local visual placeholder. The hero image and Google Fonts are also loaded remotely.

The checkout accepts Cash on Delivery or a **simulated UPI demo**. The demo offers simulated success and failure results, stores only the demo status, and never contacts a payment provider, requests payment credentials, or transfers money. Do not treat demo success as proof of a real payment. Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, and `DJANGO_ALLOWED_HOSTS` in the environment before deploying; the built-in server is for local development only.

## Admin CRUD

The branded Django admin supports add, view, change, and delete workflows for categories, products, variants, orders, and order items. Product variants are managed from the product inline or the searchable variant list. Variants referenced by order history cannot be deleted.

The admin home page is a responsive store dashboard with permission-aware inventory and order summaries, recent orders, and direct links to the existing model management pages.

Order items can be created, edited, or deleted only while the order is Pending. These actions reserve or return variant stock and recalculate the order subtotal, delivery fee, and total. Pending orders can be deleted with their items returned to stock; orders in other statuses and their line items are preserved as history. Creating an order in the admin starts with zero totals; add its line items from the Order items section to calculate them.

Product availability is calculated from active variants and current stock; 1–5 units on all stocked variants is labelled **Low stock**. Customers can filter the shop by availability, and the admin product list can filter In stock, Low stock, Out of stock, or Unavailable. Order fulfillment and payment statuses are shown in customer order history, with fulfillment progress tracked through Pending, Packed, Shipped, and Delivered; staff can update order and payment status in the admin list.
