# NyumbaHub – Rentals & Sales (Django, mobile-first)

A simple site where house-hunters find homes **to rent** or **for sale**, and landlords/agents
advertise properties and run their rentals from a private workspace.

## Run it
```bash
# from C:\_django_II\env_rentals with your virtualenv active
cd rentals
python manage.py migrate
python manage.py seed_demo        # optional: demo landlords, listings, leases, rent, expenses
python manage.py createsuperuser  # optional: for /admin/
python manage.py runserver
```
Demo sign-ins (password `demo12345`): `admin@demo.co.ke` (superuser), `landlord@demo.co.ke`, `agent@demo.co.ke`, `staff@demo.co.ke` (team member), `seeker@demo.co.ke`.

## Public pages
| URL | Page |
|---|---|
| `/` | Home: search, featured, latest to rent / for sale |
| `/to-rent/`, `/for-sale/`, `/search/` | Listings with filters (area, type, beds, max price, sort) |
| `/property/<id>/` | Property details, Call / WhatsApp / enquiry form |
| `/products/` | Landlord products & pricing plans |
| `/contact/` | Contact form |
| `/agency/<slug>/` | Public page for each landlord/agency |
| `/signup/`, `/login/` | Accounts (choose *Looking for a home* or *Landlord / Agent*) |

## Landlord workspace (`/dashboard/`)
- **Listings** – add/edit/hide/delete properties with a photo.
- **Lease management** – tenants, rent, deposit, dates, due day; arrears, credit, leases ending in 60 days, end lease, SMS reminder.
- **Rent payments** – M-Pesa / bank / cash / cheque with reference codes.
- **Expenses** – per property and category.
- **Financial analysis** – income vs expenses chart, net profit & margin, this month's collection rate, arrears, profit per property, expenses by category, month-by-month table, per year.
- **Enquiries inbox**, **Team** (add staff), **Settings**.

## Multi-tenant SaaS
Each landlord or agency is an `Agency` (the tenant). Every property, lease, payment, expense and
enquiry belongs to one Agency, and every dashboard query is filtered by `request.user.agency`
(see `app/tenancy.py`). One landlord can never open another's records (they get a 404).
Plans (Starter 5 listings / Pro 50 / Business unlimited) are set per agency in `/admin/`.

## Where things live
- `app/models.py` – data model · `app/views.py` – pages · `app/forms.py` – forms
- `app/templates/` – `base.html`, public pages in `app/`, workspace in `dashboard/`
- `app/static/app/css/style.css` – mobile-first CSS (phones first, then 600px and 900px breakpoints)
- Uploaded photos go to `media/` (served automatically while `DEBUG = True`)
