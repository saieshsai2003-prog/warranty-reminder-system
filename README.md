# Warranty Reminder System

A full-stack **Django** web application designed to help users register purchased products, securely store invoices and warranty cards, automatically track warranty coverage and expiry dates, and receive timely in-app and SMTP email reminders before warranties expire.

Developed as an MCA academic portfolio project with a clean, responsive Bootstrap 5 dashboard, dark navy navigation, private document access control, and automated testing.

---

## Features

- **User Authentication & Profile Management**
  - User registration, login, CSRF-protected logout, password change, and profile editing.
  - Secure Django PBKDF2 password hashing and strict per-user data isolation.
  - Profile page displaying username, full name, registered email, and an **Email Notifications** toggle (disabling emails skips email delivery while keeping in-app reminders active).
  - Private profile avatar upload served through an authenticated ownership-checked endpoint.
- **Product & Warranty Management**
  - Register products with brand, category (Laptop, Mobile phone, Television, Refrigerator, Washing machine, Electronics, Home appliances, Other), model number, serial number, purchase date, price, store/seller, and description.
  - Automatic warranty expiry date calculation from warranty start date and duration (months) using exact calendar month arithmetic (`python-dateutil`), with live JavaScript calculation and optional manual override.
  - Search by product name, brand, model, serial, or store; filter by category and warranty status; sort and paginate results.
- **Private Document Vault**
  - Upload product images (`JPG`, `PNG`, `WEBP` up to 5 MB) and invoices/warranty cards (`PDF`, `JPG`, `PNG`, `WEBP` up to 10 MB).
  - Extension, size, Pillow image integrity, and PDF magic-header validation.
  - Files are served strictly through authenticated, ownership-verified Django views (never exposed via unauthenticated public URLs).
- **Interactive Dashboard**
  - KPI summary cards: Total Products, Active Warranties, Expiring Soon (next 30 days), and Expired Warranties.
  - Interactive Chart.js doughnut chart for warranty status distribution and category summary progress bars.
  - Upcoming warranty expirations, reminder alerts, recent products, and integrated search/filter bar.
- **Automated Warranty Reminder System**
  - Automatic status calculation: **Active** (`> 30` days), **Expiring Soon** (`0–30` days), and **Expired** (`< 0` days).
  - In-app reminders table showing Product Name, Expiry Date, Remaining Days, Reminder Status (`Unread`, `Read`, `Dismissed`), and Email Delivery status.
  - SMTP email reminders at **30 days**, **7 days**, and **1 day** before expiry, with database uniqueness constraints preventing duplicate emails for the same warranty and interval.
  - Responsive navy-and-white HTML email templates (`30-day`, `7-day`, and `1-day` stages) with plain-text fallback, HTML autoescaping, and one-click retry on failed deliveries.
  - Custom SMTP `AUTH LOGIN` fallback backend (`reminders.backends.LoginFallbackEmailBackend`) and structured error logging.
  - Django management command `python manage.py process_reminders` (honestly skips email sending and warns when SMTP is not configured).

---

## Technology Stack

- **Backend:** Python 3.11+, Django 5.2, Django ORM
- **Database:** MySQL (via `PyMySQL` + `cryptography`), with built-in SQLite fallback for quick local testing
- **Frontend:** HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, JavaScript (ES6+), Chart.js 4
- **Media & Utilities:** Pillow, `python-dateutil`, `python-dotenv`

---

## Screenshots

Add genuine screenshots of the running application to `static/images/screenshots/` and embed them here. Before committing screenshots, hide personal email addresses, product serial numbers, invoices, and other private user data.

Suggested screenshots:
- Dashboard
- Products list
- Product details and documents (use sample data only)
- Reminders center

---

## Installation & Setup (Windows 11)

### 1. Clone the Repository

```powershell
git clone https://github.com/saieshsai2003-prog/warranty-reminder-system.git
cd warranty-reminder-system
```

### 2. Create and Activate Virtual Environment

```powershell
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` and update values as needed:

```powershell
copy .env.example .env
```

#### Option A: SQLite (Quick Initial Testing)

In `.env`, keep:

```env
DB_ENGINE=sqlite
```

No external database server is required—Django will create `db.sqlite3` automatically on migration.

#### Option B: MySQL (Primary Production/Portfolio Database)

1. Ensure MySQL Server (e.g., MySQL 8.0) is installed and running on Windows 11.
2. Create the database in MySQL:

```sql
CREATE DATABASE warranty_reminder_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

3. Update `.env`:

```env
DB_ENGINE=mysql
DB_NAME=warranty_reminder_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

### 5. Run Database Migrations

```powershell
python manage.py makemigrations
python manage.py migrate
```

### 6. Create a Superuser (Optional, for Django Admin)

```powershell
python manage.py createsuperuser
```

### 7. Start the Development Server

```powershell
python manage.py runserver
```

Open your browser and visit `http://127.0.0.1:8000/`.

---

## Running Warranty Reminders & Email Processing

To scan all warranties, generate due in-app reminders, and dispatch SMTP emails (for 30, 7, and 1 day intervals):

```powershell
python manage.py process_reminders
```

To generate only in-app notifications without sending emails:

```powershell
python manage.py process_reminders --no-email
```

### SMTP Email Configuration

To enable real email notifications, set the following in `.env`:

```env
EMAIL_ENABLED=True
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_16_char_app_password
# Leave blank to automatically use EMAIL_HOST_USER as the sender address
DEFAULT_FROM_EMAIL=
APP_BASE_URL=http://127.0.0.1:8000
```

> **Note:** If `EMAIL_ENABLED=False` or SMTP credentials are incomplete, the application and management command will clearly report that SMTP is not configured and will **not** claim emails were sent.

On Windows 11, you can schedule `venv\Scripts\python.exe manage.py process_reminders` daily using **Windows Task Scheduler**.

---

## Running Tests & System Checks

```powershell
python manage.py check
python manage.py test -v 2
```

### Verified Test Results

- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py test -v 2`: **25/25 tests passed**, covering:
  - Registration, duplicate email rejection, login/logout, password change, profile validation, and authentication guards (`accounts`)
  - Product CRUD, auto-expiry calculation, upload validation, private file access, dashboard KPIs/filters, and user data isolation (`products`)
  - Month-end expiry date math, status classification (`Active`, `Expiring Soon`, `Expired`), and date validation (`warranties`)
  - 30/7/1-day reminder generation, HTML & plain-text email templates, HTML injection escaping, per-owner email routing, disabled-preference handling, duplicate prevention, SMTP fallback/retry, and unconfigured SMTP handling (`reminders`)

---

## Project Structure

```text
warranty-reminder-system/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── config/                  # Django project settings, root URLs, WSGI/ASGI
├── accounts/                # Registration, login, logout, profile, notification settings, password change
├── products/                # Product model, CRUD views, private widgets, private document serving
├── warranties/              # Warranty model, expiry & status calculation, management views
├── reminders/               # ReminderNotification model, SMTP service/backend, process_reminders command
├── templates/
│   ├── base.html
│   ├── partials/
│   ├── accounts/
│   ├── dashboard/
│   ├── emails/              # Responsive HTML & plain-text warranty reminder templates
│   ├── products/
│   ├── warranties/
│   └── reminders/
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── images/logo.svg
└── media/                   # Private user uploads (git-ignored)
```

---

## Future Enhancements

- Export product and warranty inventory reports to CSV / PDF.
- OCR extraction of purchase date and serial number from uploaded invoice PDFs/images.
- Extended warranty & service claim log tracking per product.
- Scheduled background task runner (Celery / Django-Q2) or WhatsApp/SMS reminder integration.


## Public Repository Safety

This repository intentionally excludes local `.env` files, database files, virtual environments, and uploaded media. Copy `.env.example` to `.env` for local development and use your own credentials. Never commit Gmail App Passwords, Django secret keys, database passwords, real invoices, or private user documents. The included `.env.example` contains placeholders only.
