"""Load demo data:  python manage.py seed_demo

Creates two separate landlord workspaces (to show multi-tenancy), sample
listings for rent and sale, leases, rent payments and expenses.
Demo sign-ins:  landlord@demo.co.ke / demo12345   and   agent@demo.co.ke / demo12345
"""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from app.models import Agency, CustomUser, Enquiry, Expense, Lease, Payment, Property

PASSWORD = 'demo12345'

RENTALS = [
    ('Modern 2 bedroom apartment', 'apartment', 'Kilimani, Nairobi', 2, 2, 85, 65000),
    ('Spacious 3 bedroom with DSQ', 'apartment', 'Kileleshwa, Nairobi', 3, 3, 140, 120000),
    ('Cosy studio near Sarit', 'studio', 'Westlands, Nairobi', 0, 1, 32, 28000),
    ('Bedsitter with parking', 'bedsitter', 'Ruaka, Kiambu', 1, 1, 24, 12000),
    ('4 bedroom family townhouse', 'townhouse', 'Lavington, Nairobi', 4, 4, 260, 250000),
    ('1 bedroom by the lake', 'apartment', 'Milimani, Kisumu', 1, 1, 48, 25000),
    ('Beach-side 2 bedroom', 'apartment', 'Nyali, Mombasa', 2, 2, 95, 70000),
    ('Shop space on main road', 'commercial', 'Thika Road, Nairobi', 0, 1, 60, 45000),
]
SALES = [
    ('3 bedroom bungalow on 1/8 acre', 'house', 'Syokimau, Machakos', 3, 2, 180, 9_500_000),
    ('5 bedroom maisonette with pool', 'house', 'Karen, Nairobi', 5, 5, 450, 65_000_000),
    ('2 bedroom apartment, title ready', 'apartment', 'Kilimani, Nairobi', 2, 2, 90, 11_800_000),
    ('50x100 plot, ready title', 'land', 'Rabuor, Kisumu', 0, 0, 465, 1_200_000),
]
TENANTS = ['Wanjiku Kamau', 'Otieno Ouma', 'Achieng Atieno', 'Mutua Musyoka', 'Chebet Kiprono',
           'Njeri Mwangi', 'Baraka Mwita']


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


class Command(BaseCommand):
    help = 'Create demo landlords, listings, leases, payments and expenses.'

    @transaction.atomic
    def handle(self, *args, **opts):
        random.seed(7)
        today = date.today()
        a1 = self.workspace('Makao Bora Properties', 'landlord@demo.co.ke', 'Grace Wambui',
                            '0722 000 111', 'Kilimani, Nairobi', Agency.PLAN_PRO)
        a2 = self.workspace('Pwani Homes Agency', 'agent@demo.co.ke', 'Hassan Ali',
                            '0733 000 222', 'Nyali, Mombasa', Agency.PLAN_FREE)
        CustomUser.objects.filter(email='seeker@demo.co.ke').exists() or \
            CustomUser.objects.create_user('seeker@demo.co.ke', PASSWORD, name='Brian Kip')
        # Team member: works in a workspace but is not its admin
        CustomUser.objects.filter(email='staff@demo.co.ke').exists() or \
            CustomUser.objects.create_user('staff@demo.co.ke', PASSWORD, name='Mary Akinyi',
                                           phone='0700 000 333', role=CustomUser.ROLE_LANDLORD,
                                           agency=a1, is_agency_admin=False)
        # Platform superuser for /admin/
        CustomUser.objects.filter(email='admin@demo.co.ke').exists() or \
            CustomUser.objects.create_superuser('admin@demo.co.ke', PASSWORD, name='Site Admin')

        for i, row in enumerate(RENTALS):
            agency = a2 if 'Mombasa' in row[2] else a1
            self.listing(agency, row, Property.FOR_RENT, featured=i in (0, 4, 6))
        for i, row in enumerate(SALES):
            self.listing(a1, row, Property.FOR_SALE, featured=i == 1)

        # Leases + 10 months of rent history for most rentals
        for agency in (a1, a2):
            if agency.leases.exists():
                continue
            rentals = list(agency.properties.filter(listing_type=Property.FOR_RENT))
            for idx, prop in enumerate(rentals[:-1] if len(rentals) > 1 else rentals):
                start = add_months(today.replace(day=1), -random.randint(5, 11))
                lease = Lease.objects.create(
                    agency=agency, property=prop, tenant_name=TENANTS[idx % len(TENANTS)],
                    tenant_phone=f'07{random.randint(10, 99)} {random.randint(100, 999)} {random.randint(100, 999)}',
                    start_date=start, end_date=start + timedelta(days=365 if idx % 3 else 330),
                    monthly_rent=prop.price, deposit=prop.price, status=Lease.ACTIVE)
                months = (today.year - start.year) * 12 + today.month - start.month + 1
                skip_last = idx % 3 == 1  # some tenants are behind
                for m in range(months - (1 if skip_last else 0)):
                    paid = add_months(start, m) + timedelta(days=random.randint(0, 6))
                    if paid > today:
                        paid = today
                    Payment.objects.create(
                        agency=agency, lease=lease, amount=prop.price, paid_on=paid,
                        method=random.choice(['mpesa', 'mpesa', 'mpesa', 'bank']),
                        reference=f'S{random.randint(10**8, 10**9 - 1)}K')
                for m in range(0, months, 2):
                    Expense.objects.create(
                        agency=agency, property=prop,
                        category=random.choice(['repairs', 'utilities', 'security', 'cleaning']),
                        amount=Decimal(random.randint(15, 60) * 100) * (2 if prop.price > 60000 else 1),
                        spent_on=min(add_months(start, m) + timedelta(days=12), today),
                        note=random.choice(['Plumbing fix', 'Water bill', 'Guard wages', 'Painting', '']))
            Expense.objects.create(agency=agency, category='tax', amount=Decimal('18000'),
                                   spent_on=today.replace(day=1), note='County land rates')

        prop = a1.properties.filter(listing_type=Property.FOR_RENT).last()
        if prop and not prop.enquiries.exists():
            Enquiry.objects.create(agency=a1, property=prop, name='Brian Kip', phone='0711 222 333',
                                   email='seeker@demo.co.ke',
                                   message=f'Hi, is "{prop.title}" still available? Can I view on Saturday?')

        self.stdout.write(self.style.SUCCESS(
            'Demo data ready. Sign in as admin@demo.co.ke (superuser), landlord@demo.co.ke, '
            'agent@demo.co.ke, staff@demo.co.ke or seeker@demo.co.ke '
            f'(password: {PASSWORD}).'))

    def workspace(self, name, email, person, phone, location, plan):
        agency, _ = Agency.objects.get_or_create(
            name=name, defaults={'phone': phone, 'email': email, 'location': location, 'plan': plan,
                                 'about': f'{name} lets and sells quality homes in {location}.'})
        if not CustomUser.objects.filter(email=email).exists():
            CustomUser.objects.create_user(email, PASSWORD, name=person, phone=phone,
                                           role=CustomUser.ROLE_LANDLORD, agency=agency,
                                           is_agency_admin=True)
        return agency

    def listing(self, agency, row, listing_type, featured=False):
        title, ptype, loc, beds, baths, size, price = row
        Property.objects.get_or_create(
            agency=agency, title=title,
            defaults=dict(listing_type=listing_type, property_type=ptype, location=loc, bedrooms=beds,
                          bathrooms=baths, size_sqm=size, price=Decimal(price), is_featured=featured,
                          description=f'{title} in {loc}. Secure compound, reliable water and '
                                      f'electricity, close to shops, schools and public transport.'))
