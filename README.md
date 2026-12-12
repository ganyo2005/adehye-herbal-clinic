# Adehye Herbal Clinic – Website & Management System

A complete Django website for **Adehye Herbal Clinic**:

- **Public website:** home, about, product catalogue (search, categories, sorting), product details, a guest-friendly shopping cart, checkout, order tracking, doctor appointment booking with live time slots, appointment status lookup, contact form, and a floating WhatsApp button. Customer accounts are optional.
- **Django Admin (back office):** products with image previews, categories, stock, orders, appointments and the consultation schedule, website settings, announcements, testimonials and contact messages.

Every price is in **Ghana Cedis (GH₵ / GHS)**. Prices are stored as `DecimalField` and are always recalculated on the server.

---

## 1. Requirements

- Python 3.10 or newer (built and tested with Python 3.12 and Django 6.1)
- The packages in `requirements.txt` (Django and Pillow)

## 2. Run it locally

```bash
# 1. Open a terminal in this folder
cd AdehyeHerbalClinic

# 2. (Recommended) create and activate a virtual environment
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS / Linux

# 3. Install the packages
pip install -r requirements.txt

# 4. Create the SQLite database (db.sqlite3)
python manage.py migrate

# 5. Create the clinic owner's admin login
python manage.py createsuperuser

# 6. (Optional) load sample products so you can try the shop
python manage.py seed_demo

# 7. Start the website
python manage.py runserver
```

Then open:

- Website: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/

Bootstrap, its icons and the Google fonts load from a CDN, so the computer needs an internet connection for the full design to show.

### Creating a superuser (admin login)

```bash
python manage.py createsuperuser
```

Enter a username, an email address (optional) and a strong password. Use these details to log in at `/admin/`.
To give a member of staff limited access, create a user in **Admin → Users**, tick **Staff status**, and give them only the permissions they need, for example *orders* and *appointments* but not *users*.

### Sample data

`python manage.py seed_demo` adds 4 categories and 8 **sample** products with drawn placeholder images. Each sample product's description says it is a sample. Remove them before launch:

```bash
python manage.py seed_demo --remove
```

The command does **not** create testimonials or contact details. Those must be real, so the owner adds them in Admin.

---

## 3. Everyday use for the clinic owner (no coding needed)

| Task | Where in Admin |
|---|---|
| Add a new product | **Products → Products → Add product**: enter the name, upload a photo, write the descriptions, choose a category, and enter the price in GH₵ and the stock. Save, and the product appears on the website straight away. |
| Change a price or stock | **Products → Products**: edit the *Price* and *Stock* columns directly in the list, then click **Save** at the bottom. |
| Hide a product | Untick *Show on website* (or use the *Hide selected products* action). |
| Add extra photos | Open the product and use the **Additional images** section. |
| Categories | **Products → Categories** |
| Orders | **Orders → Orders**: search by reference, name or phone; change *Status* and *Payment status*, or use the actions such as *Mark as Confirmed* or *Mark payment as Paid*. |
| Appointments | **Appointments → Appointments**: filter by *Today*, *Upcoming* and so on. Use the actions to approve, reject, complete or cancel. To **reschedule**, open the appointment, change the date/time, set the status to *Rescheduled* and save. |
| Consultation days | **Appointments → Weekly consultation days** (Mon–Fri are open by default) |
| Consultation times | **Appointments → Time slots** (9am–4pm hourly with a 1pm break by default) |
| Holidays / extra days | **Appointments → Special dates / closures** |
| Clinic details, logo, WhatsApp, delivery fee | **Core → Website settings** |
| Top-of-site banner | **Core → Announcements** |
| Testimonials | **Core → Testimonials** (only add real feedback, with the customer's permission) |
| Contact form messages | **Core → Contact messages** |

> **Before launch:** fill in **Website settings**: phone, WhatsApp number (e.g. `+233240000000`), email, address, opening hours and the Google Maps embed link. Until then the website shows "to be added" placeholders. No contact details have been invented.

---

## 4. How the important rules work

- **Products come only from the database.** The homepage shows products marked *Featured on homepage* (or the newest ones if none are featured). Inactive products, and products in a hidden category, are never shown.
- **Prices can't be tampered with.** The cart stores only product IDs and quantities. Prices and totals are read from the database again at checkout.
- **Stock**
  - Quantities are capped at the available stock when items are added to the cart.
  - Stock is checked again at checkout.
  - Stock is deducted once, when the order is placed. A conditional database update stops it going below zero, and the `stock_deducted` flag prevents a second deduction.
  - Cancelling an order puts the items back in stock, once. Re-opening a cancelled order takes the stock again, if it is still available.
- **Appointments**
  - Bookings are not allowed for past dates, closed days, or more than 90 days ahead.
  - A time slot that is already *Approved* or *Rescheduled* for someone else can't be booked or approved. This is enforced in the forms, in the admin, and by a database constraint (`unique_confirmed_appointment_slot`).
- **Privacy**
  - Customers can see an order or appointment only in these cases: straight after placing it (same browser session), when logged in as its owner, or by entering the reference **and** the matching phone number.
  - *Private staff notes* are never shown on the public website.
- **Security**
  - Django's built-in protections are used: CSRF protection, hashed passwords and the admin login.
  - Uploaded images must be real JPG, PNG or WEBP files under 5 MB. Large photos are resized automatically for faster loading on mobile data.
- **Health claims:** every product page shows the editable health disclaimer, and the site avoids claims that products cure diseases.

## 5. Payments

Three payment options are live: **Pay on delivery**, **Pay at the clinic** and **Arrange via WhatsApp**. No money is taken on the website. Staff mark orders *Paid* in Admin.

Online payments (Paystack or Hubtel for MTN MoMo, Telecel Cash and cards) are **not active yet**. See `orders/payments.py` for the integration plan. Never enable a payment option before it has been tested in the provider's test mode.

## 6. Run the tests

```bash
python manage.py test
```

There are 41 automated tests. They cover the verification list in the project brief:

- products added in Admin appear on the website
- price changes show on the website
- inactive products are hidden
- products with zero stock can't be bought
- orders are placed with correct GH₵ totals
- stock is never deducted twice
- appointments can be booked
- double-booking is blocked
- admins can manage orders and appointments
- image upload checks, privacy and customer accounts

## 7. Project structure

```
adehye/          settings and main URLs
core/            homepage, about, contact, website settings, announcements, testimonials,
                 GH₵ currency filter (|ghs), image validation, seed_demo command
products/        Category, Product, ProductImage, listing, search and details
orders/          session cart, checkout, Order/OrderItem, stock handling, tracking
appointments/    TimeSlot, WeeklyAvailability, SpecialDate, Appointment, booking and status
customers/       CustomerProfile, sign-up, log-in (username or email), account pages
templates/       all HTML (base layout, partials, one folder per app, admin branding)
static/          css/style.css, js/main.js, img/
media/           uploaded product images (created automatically)
```

## 8. Preparing for deployment

1. Set these environment variables on the server. You can put them in a `.env` file next to `manage.py` (copy `.env.example` to start). It is read automatically, is ignored by git, and real environment variables take priority over it:
   - `DJANGO_SECRET_KEY`: a long random value
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com`
   - `RECAPTCHA_SITE_KEY` and `RECAPTCHA_SECRET_KEY`: the "I'm not a robot" check on the contact form. Create them at https://www.google.com/recaptcha/admin (choose **reCAPTCHA v2 → "I'm not a robot" Checkbox** and add your domain). Locally, Google's test keys are used automatically.
2. Run `python manage.py collectstatic`. Serve `staticfiles/` and `media/` from the web server (for example Nginx), or use WhiteNoise for static files.
3. Run Django behind a production server such as Gunicorn or uWSGI, with HTTPS. HTTPS-only cookies, the SSL redirect and HSTS switch on automatically when `DEBUG` is `False`.
4. To send real emails, set `DJANGO_EMAIL_BACKEND` and the SMTP settings.
5. **Moving to PostgreSQL later:** install `psycopg`, change only the `DATABASES` block in `adehye/settings.py`, then run `python manage.py migrate`. Move existing data across with `dumpdata` / `loaddata`. No application code needs to change.
6. Back up `db.sqlite3` and the `media/` folder regularly.
