import builtins
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from .managers import CustomUserManager


# ---------------------------------------------------------------------------
# Multi-tenancy: every landlord / agency is a tenant ("Agency").
# All landlord-side data (properties, leases, payments, expenses, enquiries)
# hangs off an Agency and is always filtered by request.user.agency.
# ---------------------------------------------------------------------------
class Agency(models.Model):
    PLAN_FREE = 'free'
    PLAN_PRO = 'pro'
    PLAN_BUSINESS = 'business'
    PLAN_CHOICES = [
        (PLAN_FREE, 'Starter (Free)'),
        (PLAN_PRO, 'Pro'),
        (PLAN_BUSINESS, 'Business'),
    ]
    PLAN_LISTING_LIMITS = {PLAN_FREE: 5, PLAN_PRO: 50, PLAN_BUSINESS: None}

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    location = models.CharField(max_length=150, blank=True)
    about = models.TextField(blank=True)
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default=PLAN_FREE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'agencies'
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or 'agency'
            slug, n = base, 2
            while Agency.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('app:agency', args=[self.slug])

    @property
    def listing_limit(self):
        return self.PLAN_LISTING_LIMITS.get(self.plan)

    def can_add_listing(self):
        limit = self.listing_limit
        return limit is None or self.properties.count() < limit


class CustomUser(AbstractBaseUser, PermissionsMixin):
    ROLE_SEEKER = 'seeker'
    ROLE_LANDLORD = 'landlord'
    ROLE_CHOICES = [
        (ROLE_SEEKER, 'Looking for a home'),
        (ROLE_LANDLORD, 'Landlord / Agent'),
    ]

    email = models.EmailField(_('email address'), unique=True)
    name = models.CharField(max_length=255, default="")
    phone = models.CharField(max_length=30, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_SEEKER)
    agency = models.ForeignKey(Agency, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name='members')
    is_agency_admin = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    @property
    def is_landlord(self):
        return self.role == self.ROLE_LANDLORD and self.agency_id is not None

    @property
    def display_name(self):
        return self.name or self.email.split('@')[0]


class Property(models.Model):
    FOR_SALE = 'sale'
    FOR_RENT = 'rent'
    LISTING_CHOICES = [(FOR_RENT, 'To Rent'), (FOR_SALE, 'For Sale')]

    TYPE_CHOICES = [
        ('apartment', 'Apartment'),
        ('house', 'House'),
        ('bedsitter', 'Bedsitter'),
        ('studio', 'Studio'),
        ('townhouse', 'Townhouse'),
        ('land', 'Land / Plot'),
        ('commercial', 'Commercial'),
    ]

    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name='properties')
    created_by = models.ForeignKey(CustomUser, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name='properties')
    title = models.CharField(max_length=150)
    listing_type = models.CharField(max_length=10, choices=LISTING_CHOICES, default=FOR_RENT)
    property_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='apartment')
    location = models.CharField(max_length=150, help_text='e.g. Kilimani, Nairobi')
    bedrooms = models.PositiveSmallIntegerField(default=1)
    bathrooms = models.PositiveSmallIntegerField(default=1)
    size_sqm = models.PositiveIntegerField('Size (m²)', null=True, blank=True)
    price = models.DecimalField('Price (KES)', max_digits=14, decimal_places=2,
                                help_text='Monthly rent for rentals, asking price for sales')
    description = models.TextField(blank=True)
    image = models.FileField(upload_to='properties/', blank=True)
    is_published = models.BooleanField('Show on website', default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'properties'
        ordering = ['-is_featured', '-created_at']

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('app:property_detail', args=[self.pk])

    @property
    def is_rental(self):
        return self.listing_type == self.FOR_RENT

    @property
    def active_lease(self):
        return self.leases.filter(status=Lease.ACTIVE).first()

    @property
    def is_occupied(self):
        return self.leases.filter(status=Lease.ACTIVE).exists()


def months_between(start, end):
    """Number of rent months due from start to end (inclusive of start month)."""
    if end < start:
        return 0
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


class Lease(models.Model):
    PENDING = 'pending'
    ACTIVE = 'active'
    ENDED = 'ended'
    STATUS_CHOICES = [(PENDING, 'Pending'), (ACTIVE, 'Active'), (ENDED, 'Ended')]

    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name='leases')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='leases')
    tenant_name = models.CharField(max_length=150)
    tenant_phone = models.CharField(max_length=30, blank=True)
    tenant_email = models.EmailField(blank=True)
    tenant_id_number = models.CharField('Tenant ID no.', max_length=30, blank=True)
    start_date = models.DateField(default=date.today)
    end_date = models.DateField(null=True, blank=True)
    monthly_rent = models.DecimalField('Monthly rent (KES)', max_digits=12, decimal_places=2)
    deposit = models.DecimalField('Deposit (KES)', max_digits=12, decimal_places=2, default=0)
    due_day = models.PositiveSmallIntegerField('Rent due day', default=5)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f'{self.tenant_name} – {self.property}'

    def get_absolute_url(self):
        return reverse('app:lease_detail', args=[self.pk])

    @builtins.property  # plain @property is shadowed by the 'property' field
    def total_paid(self):
        return self.payments.aggregate(s=Sum('amount'))['s'] or Decimal('0')

    @builtins.property  # plain @property is shadowed by the 'property' field
    def months_due(self):
        if self.status == self.PENDING:
            return 0
        today = date.today()
        end = today
        if self.end_date and self.end_date < today:
            end = self.end_date
        return months_between(self.start_date, end)

    @builtins.property  # plain @property is shadowed by the 'property' field
    def amount_due(self):
        return self.monthly_rent * self.months_due

    @builtins.property  # plain @property is shadowed by the 'property' field
    def balance(self):
        """Positive = arrears owed, negative = paid in advance."""
        return self.amount_due - self.total_paid

    @builtins.property  # plain @property is shadowed by the 'property' field
    def days_to_expiry(self):
        if not self.end_date:
            return None
        return (self.end_date - date.today()).days


class Payment(models.Model):
    METHOD_CHOICES = [
        ('mpesa', 'M-Pesa'),
        ('bank', 'Bank transfer'),
        ('cash', 'Cash'),
        ('cheque', 'Cheque'),
    ]
    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name='payments')
    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField('Amount (KES)', max_digits=12, decimal_places=2)
    paid_on = models.DateField(default=date.today)
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default='mpesa')
    reference = models.CharField(max_length=60, blank=True, help_text='e.g. M-Pesa code')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-paid_on', '-created_at']

    def __str__(self):
        return f'KES {self.amount} – {self.lease.tenant_name}'


class Expense(models.Model):
    CATEGORY_CHOICES = [
        ('repairs', 'Repairs & maintenance'),
        ('utilities', 'Utilities'),
        ('security', 'Security'),
        ('cleaning', 'Cleaning'),
        ('tax', 'Tax & rates'),
        ('insurance', 'Insurance'),
        ('commission', 'Agent commission'),
        ('other', 'Other'),
    ]
    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name='expenses')
    property = models.ForeignKey(Property, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name='expenses')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='repairs')
    amount = models.DecimalField('Amount (KES)', max_digits=12, decimal_places=2)
    spent_on = models.DateField(default=date.today)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-spent_on']

    def __str__(self):
        return f'{self.get_category_display()} – KES {self.amount}'


class Enquiry(models.Model):
    """A message from a house-hunter to the agency that listed a property."""
    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name='enquiries')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='enquiries')
    user = models.ForeignKey(CustomUser, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name='enquiries')
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'enquiries'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} about {self.property}'


class ContactMessage(models.Model):
    """General message sent through the site's Contact page."""
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    subject = models.CharField(max_length=150)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.subject} – {self.name}'
