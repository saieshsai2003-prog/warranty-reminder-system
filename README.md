# Warranty Reminder System

A full-stack **Django** web application designed to help users register purchased products, securely store invoices and warranty cards, automatically track warranty coverage and expiry dates, and receive timely in-app and SMTP email reminders before warranties expire.

Developed as an MCA academic portfolio project with a clean, responsive Bootstrap 5 dashboard, dark navy navigation, private document access control, and automated testing.

## Abstract

The **Warranty Reminder System** is a web-based application developed to simplify product warranty management and help users avoid missing warranty expiration deadlines. Managing warranty information for multiple purchased products manually can be difficult and time-consuming. This system provides a centralized platform where users can register their purchased products, maintain warranty details, and monitor warranty validity efficiently.

The application allows users to create accounts, manage product information, record purchase dates, warranty durations and expiration dates, and upload supporting documents such as purchase invoices and warranty cards. It automatically calculates warranty expiration dates and monitors the remaining warranty period for each registered product.

A key feature of the system is its automated notification mechanism, which generates in-app notifications and sends email reminders **30 days, 7 days, and 1 day** before a warranty expires. This helps users take timely action, such as contacting the seller or manufacturer for warranty-related services. The dashboard provides a centralized overview of registered products, active warranties, expiring warranties and expired warranties.

The system is developed using **Python and Django** for backend processing, with **HTML, CSS, Bootstrap and JavaScript** for the user interface. Database integration is implemented using Django ORM, with MySQL support and SQLite for initial testing. Gmail SMTP is used for email notifications.

Overall, the Warranty Reminder System provides an organized, user-friendly and efficient solution for managing product warranties, tracking expiration dates and delivering timely reminders through a centralized web application.

---

## Features

- **User Authentication & Profile Management**
  - User registration, login, POST-only CSRF-protected logout, password change, and profile editing (`first_name`, `last_name`, `email`, `phone_number`, `location`, `avatar`).
  - Django PBKDF2 password hashing, password validators, and strict per-user data isolation.
  - Profile page with an **Email Notifications** toggle (`email_reminders_enabled` — disabling emails skips email delivery while keeping in-app reminders active).
  - Private profile avatar upload (`JPG`, `PNG`, `WEBP` up to 3 MB) served through an authenticated ownership-checked endpoint (`/accounts/profile/avatar/`).
- **Product & Warranty Management**
  - Register products with brand, category (`Laptop`, `Mobile phone`, `Television`, `Refrigerator`, `Washing machine`, `Electronics`, `Home appliances`, `Other`), model number, serial number, purchase date, price, store/seller, and description.
  - Automatic warranty expiry date calculation from warranty start date and duration (months) using exact calendar-month arithmetic (`python-dateutil`), with live JavaScript calculation and optional manual override.
  - Search by product name, brand, model, serial, or store; filter by category and warranty status; sort and paginate results (12 per page).
- **Private Document Vault**
  - Upload product images (`JPG`, `PNG`, `WEBP` up to 5 MB) and invoices/warranty cards (`PDF`, `JPG`, `PNG`, `WEBP` up to 10 MB).
  - Extension, size, Pillow image integrity, and `%PDF-` magic-header validation (`products/validators.py`).
  - Files are stored under `media/uploads/` and served strictly through authenticated, ownership-verified Django views (`/products/<id>/files/<doc_type>/`), never exposed as unauthenticated public media URLs.
- **Interactive Dashboard**
  - KPI summary cards: Total Products, Active Warranties, Expiring Soon (next 30 days), and Expired Warranties.
  - Interactive Chart.js doughnut chart for warranty status distribution and category summary progress bars.
  - Upcoming warranty expirations, active reminder alerts, recent products, and integrated search/filter bar.
- **Automated Warranty Reminder System**
  - Automatic status calculation: **Active** (`> 30` days), **Expiring Soon** (`0–30` days), and **Expired** (`< 0` days).
  - In-app reminders table showing Product Name, Expiry Date, Remaining Days, Reminder Status (`Unread`, `Read`, `Dismissed`), and Email Delivery status across `30-day`, `7-day`, `1-day`, and `Expired` stages.
  - SMTP email reminders at **30 days**, **7 days**, and **1 day** before expiry, with a database uniqueness constraint (`unique_warranty_interval_expiry_reminder`) preventing duplicate reminders/emails for the same warranty, interval, and expiry date.
  - Responsive HTML email templates (`30-day`, `7-day`, and `1-day` stages) with plain-text fallback, Django template autoescaping, and one-click retry on failed deliveries.
  - Custom SMTP `AUTH LOGIN` fallback backend (`reminders.backends.LoginFallbackEmailBackend`) and structured `reminders` logger output.
  - Django management command `python manage.py process_reminders` (skips email sending and clearly reports status when `EMAIL_ENABLED=False` or SMTP settings are incomplete).

---

## Technology Stack

- **Backend:** Python 3.10+ (tested on Python 3.11), Django 5.x (`Django>=5.0,<6.0`), Django ORM
- **Database:** SQLite (default local configuration via `DB_ENGINE=sqlite`) and MySQL (via `DB_ENGINE=mysql` with `PyMySQL` + `cryptography`)
- **Frontend:** HTML5, CSS3, Bootstrap 5.3.3 (CDN), Bootstrap Icons 1.11.3 (CDN), JavaScript (ES6+), Chart.js 4.4.3 (CDN)
- **Media & Utilities:** `Pillow`, `python-dateutil`, `python-dotenv`

---


## Screenshots

### Dashboard
![Dashboard](static/images/screenshots/dashboard.png)

### Products List
![Products](static/images/screenshots/products.png)

### Product Details
![Product Details](static/images/screenshots/products-details.png)

### Reminders Center
![Reminders](static/images/screenshots/reminders.png)
---


## Installation & Setup (Windows 11)

### Prerequisites

- **Python 3.10+** (Python 3.11 recommended; ensure `Add python.exe to PATH` is enabled during installation)
- **Git for Windows**
- *(Optional)* **MySQL Server 8.0+** if using MySQL instead of the default SQLite database

### 1. Clone the Repository

Open **Windows PowerShell** and run:

```powershell
git clone https://github.com/saieshsai2003-prog/warranty-reminder-system.git
cd warranty-reminder-system
```

### 2. Create and Activate Virtual Environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution with an `ExecutionPolicy` error, allow locally created/signed scripts for the current user once and retry:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
.\venv\Scripts\Activate.ps1
```

*(If using Command Prompt `cmd.exe` instead of PowerShell, run `venv\Scripts\activate.bat`.)*

### 3. Install Dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> **Note:** `config/__init__.py` registers `PyMySQL` as `MySQLdb`, so installing database dependencies on Windows 11 does not require `mysqlclient` or Microsoft C++ Build Tools.

### 4. Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Generate a strong `DJANGO_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Open `.env` and set `DJANGO_SECRET_KEY` to the generated value, then configure your database and optional SMTP settings.

### 5. Configure the Database

#### Option A: SQLite (Default Quick Local Setup)

In `.env`, keep:

```env
DB_ENGINE=sqlite
```

No external database server is required. Django will create `db.sqlite3` in the project root when you run migrations.

#### Option B: MySQL (e.g., MySQL Server 8.0 on Windows 11)

1. Ensure the MySQL Server service is running on Windows 11.
2. Open MySQL Command Line Client (or MySQL Shell / Workbench) and create the database:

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

`config/settings.py` automatically configures `utf8mb4` and `SET sql_mode='STRICT_TRANS_TABLES'` when `DB_ENGINE=mysql`.

### 6. Apply Database Migrations

All initial app migrations (`accounts`, `products`, `warranties`, `reminders`) are already included in the repository:

```powershell
python manage.py migrate
```

### 7. Create a Superuser (Optional, for Django Admin)

```powershell
python manage.py createsuperuser
```

### 8. Start the Development Server

```powershell
python manage.py runserver
```

Open your browser and visit `http://127.0.0.1:8000/` (or `http://127.0.0.1:8000/admin/` for Django Admin).

> **Note:** The UI templates load Bootstrap, Bootstrap Icons, Chart.js, and Google Fonts (`Inter`) from CDNs, so browser internet access is needed for full styling and charts.

---

## Environment Variables Reference

All settings in `config/settings.py` are loaded from `.env` via `python-dotenv`:

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Dev fallback when `DJANGO_DEBUG=True` | **Required** when `DJANGO_DEBUG=False` (raises `ImproperlyConfigured` if empty). |
| `DJANGO_DEBUG` | `True` | Enables debug mode. Setting `False` also enables `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` (requiring HTTPS). |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | Comma-separated list of allowed hostnames. |
| `DJANGO_TIME_ZONE` | `Asia/Kolkata` | Django `TIME_ZONE` used for date calculations (`timezone.localdate()`). |
| `DB_ENGINE` | `sqlite` | Set to `mysql` for MySQL or `sqlite` for local `db.sqlite3`. |
| `DB_NAME` | `warranty_reminder_db` | MySQL database name (used when `DB_ENGINE=mysql`). |
| `DB_USER` | `root` | MySQL username (used when `DB_ENGINE=mysql`). |
| `DB_PASSWORD` | *(empty)* | MySQL password (used when `DB_ENGINE=mysql`). |
| `DB_HOST` | `127.0.0.1` | MySQL host (used when `DB_ENGINE=mysql`). |
| `DB_PORT` | `3306` | MySQL port (used when `DB_ENGINE=mysql`). |
| `EMAIL_ENABLED` | `False` | When `False`, uses Django's dummy backend and skips SMTP delivery. |
| `EMAIL_HOST` | *(empty)* | SMTP server host (e.g., `smtp.gmail.com`). |
| `EMAIL_PORT` | `587` | SMTP server port (`587` for STARTTLS, `465` for SSL). |
| `EMAIL_USE_TLS` | `True` | Use STARTTLS (automatically forced `False` when `EMAIL_USE_SSL=True`). |
| `EMAIL_USE_SSL` | `False` | Use implicit SSL/TLS. |
| `EMAIL_HOST_USER` | *(empty)* | SMTP login username / sender email address. |
| `EMAIL_HOST_PASSWORD` | *(empty)* | SMTP password or 16-character Gmail App Password. |
| `DEFAULT_FROM_EMAIL` | `EMAIL_HOST_USER` or `Warranty Reminder <noreply@example.com>` | Optional override for outgoing `From` address. |
| `APP_BASE_URL` | `http://127.0.0.1:8000` | Base URL used to build product links inside reminder emails. |

---

## Running Warranty Reminders & Email Processing

To scan all warranties, generate due in-app reminders, and dispatch SMTP emails (for 30, 7, and 1 day intervals):

```powershell
python manage.py process_reminders
```

To generate only in-app notifications without attempting email delivery:

```powershell
python manage.py process_reminders --no-email
```

### SMTP Email Configuration (Optional)

To enable real email notifications with Gmail SMTP, turn on 2-Step Verification on your Google account, generate a **16-character App Password**, and update `.env`:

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

> **Note:** If `EMAIL_ENABLED=False` or any of `EMAIL_HOST`, `EMAIL_HOST_USER`, or `EMAIL_HOST_PASSWORD` is missing, the application and management command skip SMTP delivery and report that SMTP is not configured.

### Scheduling Daily Reminders on Windows 11

You can schedule daily reminder runs using **Windows Task Scheduler**:
1. Open **Task Scheduler** -> **Create Basic Task** (daily trigger).
2. Action: **Start a program**.
3. **Program/script**: `D:\path\to\warranty-reminder-system\venv\Scripts\python.exe`
4. **Add arguments**: `manage.py process_reminders`
5. **Start in**: `D:\path\to\warranty-reminder-system`

---

## Running Tests & System Checks

After installing dependencies and configuring `.env`, run Django's system check and test suite:

```powershell
python manage.py check
python manage.py test -v 2
```

The test suite contains **25 test methods** across the four apps:
- `accounts/tests.py` (7 tests): registration, duplicate email rejection, login/logout, authentication guards, profile updates, email validation/isolation, and password change.
- `products/tests.py` (5 tests): product creation with auto-expiry and uploads, edit/delete cleanup, invalid upload rejection, per-user isolation across views/files, and dashboard KPIs/filters.
- `warranties/tests.py` (3 tests): month-length expiry calculation, `Active`/`Expiring Soon`/`Expired` status classification, and expiry-before-start validation.
- `reminders/tests.py` (10 tests): unconfigured SMTP handling, 30/7/1-day reminder generation and duplicate prevention, ownership checks, escalating interval behavior, delayed SMTP recovery, per-owner email routing, `LoginFallbackEmailBackend` `AUTH LOGIN` fallback, retry on failure, HTML/plain-text rendering with autoescaping, and user email preference opt-out.

---

## Project Structure

```text
warranty-reminder-system/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── config/                  # Django project settings, root URLs, WSGI/ASGI, PyMySQL setup
├── accounts/                # Registration, login, logout, profile, avatar, password change
├── products/                # Product model, CRUD views, upload validators, private file serving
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
│   └── images/
│       ├── logo.svg
│       └── screenshots/     # Add sanitized screenshots here
└── media/                   # Private user uploads (git-ignored)
```

---

## Future Enhancements

- Export product and warranty inventory reports to CSV / PDF.
- OCR extraction of purchase date and serial number from uploaded invoice PDFs/images.
- Extended warranty & service claim log tracking per product.
- Scheduled background task runner (Celery / Django-Q2) or WhatsApp/SMS reminder integration.

---

## Public Repository Safety

This repository intentionally excludes local `.env` files, database files, virtual environments, and uploaded media. Copy `.env.example` to `.env` for local development and use your own credentials. Never commit Gmail App Passwords, Django secret keys, database passwords, real invoices, or private user documents. The included `.env.example` contains placeholders only.


## 👨‍💻 Author

**Saiesh M**

MCA Student | Python & Django Developer

- GitHub: https://github.com/saieshsai2003-prog
- LinkedIn: https://linkedin.com/in/saiesh-m-156bb1351
- Email: saieshsai2003@gmail.com

  

