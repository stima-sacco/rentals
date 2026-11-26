from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import (AgencyForm, ContactForm, EnquiryForm, ExpenseForm, LeaseForm, PaymentForm,
                    PropertyForm, SearchForm, SignUpForm, TeamMemberForm)
from .models import Agency, CustomUser, Enquiry, Expense, Lease, Property
from .tenancy import agency_admin_required, get_for_agency, landlord_required


# =============================================================================
# Public website
# =============================================================================
def published():
    return Property.objects.filter(is_published=True).select_related('agency')


def filter_properties(qs, form):
    if not form.is_valid():
        return qs
    d = form.cleaned_data
    if d.get('q'):
        qs = qs.filter(Q(location__icontains=d['q']) | Q(title__icontains=d['q']) |
                       Q(description__icontains=d['q']))
    if d.get('listing'):
        qs = qs.filter(listing_type=d['listing'])
    if d.get('type'):
        qs = qs.filter(property_type=d['type'])
    if d.get('beds'):
        qs = qs.filter(bedrooms__gte=int(d['beds']))
    if d.get('max_price'):
        qs = qs.filter(price__lte=d['max_price'])
    return qs


def index(request):
    context = {
        'search_form': SearchForm(),
        'featured': published().filter(is_featured=True)[:6],
        'latest_rent': published().filter(listing_type=Property.FOR_RENT).order_by('-created_at')[:4],
        'latest_sale': published().filter(listing_type=Property.FOR_SALE).order_by('-created_at')[:4],
        'popular_areas': (published().values('location').annotate(n=Count('id'))
                          .order_by('-n')[:8]),
    }
    return render(request, 'app/index.html', context)


def listings(request, listing_type=None):
    data = request.GET.copy()
    if listing_type:
        data['listing'] = listing_type
    form = SearchForm(data)
    qs = filter_properties(published(), form)
    sort = request.GET.get('sort', 'new')
    qs = qs.order_by({'low': 'price', 'high': '-price'}.get(sort, '-created_at'))
    page = Paginator(qs, 12).get_page(request.GET.get('page'))
    titles = {Property.FOR_RENT: 'Houses to rent', Property.FOR_SALE: 'Houses for sale'}
    return render(request, 'app/listings.html', {
        'form': form, 'page': page, 'sort': sort, 'listing_type': listing_type,
        'title': titles.get(listing_type or data.get('listing'), 'All properties'),
    })


def property_detail(request, pk):
    prop = get_object_or_404(published(), pk=pk)
    initial = {}
    if request.user.is_authenticated:
        initial = {'name': request.user.name, 'email': request.user.email,
                   'phone': request.user.phone}
    initial['message'] = f'Hi, I\'m interested in "{prop.title}". Is it still available?'
    form = EnquiryForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        enquiry = form.save(commit=False)
        enquiry.property = prop
        enquiry.agency = prop.agency
        if request.user.is_authenticated:
            enquiry.user = request.user
        enquiry.save()
        messages.success(request, f'Message sent to {prop.agency.name}. They will contact you soon.')
        return redirect(prop)
    similar = (published().filter(listing_type=prop.listing_type, property_type=prop.property_type)
               .exclude(pk=prop.pk)[:4])
    return render(request, 'app/property_detail.html',
                  {'p': prop, 'form': form, 'similar': similar})


def agency_page(request, slug):
    agency = get_object_or_404(Agency, slug=slug)
    props = published().filter(agency=agency)
    return render(request, 'app/agency.html', {'agency': agency, 'props': props})


PLANS = [
    {'key': Agency.PLAN_FREE, 'name': 'Starter', 'price': 0, 'tag': 'For individual landlords',
     'features': ['Up to 5 listings', 'Lease & rent tracking', 'Basic income reports',
                  'Enquiries inbox']},
    {'key': Agency.PLAN_PRO, 'name': 'Pro', 'price': 2500, 'tag': 'Most popular', 'popular': True,
     'features': ['Up to 50 listings', 'Featured listings', 'Full financial analysis',
                  'Arrears & lease-expiry alerts', 'Up to 5 team members']},
    {'key': Agency.PLAN_BUSINESS, 'name': 'Business', 'price': 7500, 'tag': 'Agencies & developers',
     'features': ['Unlimited listings', 'Unlimited team members', 'Agency profile page',
                  'Priority support', 'Data export']},
]


def products(request):
    return render(request, 'app/products.html', {'plans': PLANS})


def contact(request):
    form = ContactForm(request.POST or None, initial={'subject': request.GET.get('subject', '')})
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Thanks! Your message has been received. We reply within 24 hours.')
        return redirect('app:contact')
    return render(request, 'app/contact.html', {'form': form})


def signup(request):
    if request.user.is_authenticated:
        return redirect('app:dashboard' if request.user.is_landlord else 'app:index')
    initial = {'role': request.GET.get('role', CustomUser.ROLE_SEEKER)}
    form = SignUpForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, f'Welcome, {user.display_name}!')
        return redirect('app:dashboard' if user.is_landlord else 'app:index')
    return render(request, 'registration/signup.html', {'form': form})


@login_required
def after_login(request):
    """Landlords land on their dashboard, house-hunters on the home page."""
    return redirect('app:dashboard' if request.user.is_landlord else 'app:index')


@login_required
def my_enquiries(request):
    items = request.user.enquiries.select_related('property', 'agency')
    return render(request, 'app/my_enquiries.html', {'items': items})


# =============================================================================
# Landlord workspace — every query below is scoped to request.agency
# =============================================================================
def month_start(d):
    return d.replace(day=1)


@landlord_required
def dashboard(request):
    a = request.agency
    today = date.today()
    active = a.leases.filter(status=Lease.ACTIVE).select_related('property')
    rentals = a.properties.filter(listing_type=Property.FOR_RENT)
    occupied = rentals.filter(leases__status=Lease.ACTIVE).distinct().count()
    arrears = [lease for lease in active if lease.balance > 0]
    context = {
        'stats': {
            'listings': a.properties.count(),
            'published': a.properties.filter(is_published=True).count(),
            'active_leases': active.count(),
            'occupancy': round(occupied * 100 / rentals.count()) if rentals.exists() else 0,
            'income_month': a.payments.filter(paid_on__gte=month_start(today))
                             .aggregate(s=Sum('amount'))['s'] or 0,
            'expected_month': active.aggregate(s=Sum('monthly_rent'))['s'] or 0,
            'arrears_total': sum((lease.balance for lease in arrears), Decimal('0')),
            'unread': a.enquiries.filter(is_read=False).count(),
        },
        'arrears': sorted(arrears, key=lambda lease: -lease.balance)[:5],
        'expiring': active.filter(end_date__isnull=False,
                                  end_date__lte=today + timedelta(days=60)).order_by('end_date')[:5],
        'recent_payments': a.payments.select_related('lease')[:5],
        'recent_enquiries': a.enquiries.select_related('property')[:5],
    }
    return render(request, 'dashboard/home.html', context)


# ---- Properties -------------------------------------------------------------
@landlord_required
def property_list(request):
    props = request.agency.properties.annotate(
        n_enquiries=Count('enquiries', distinct=True),
        n_active=Count('leases', filter=Q(leases__status=Lease.ACTIVE), distinct=True))
    return render(request, 'dashboard/properties.html', {'props': props})


@landlord_required
def property_form(request, pk=None):
    prop = get_for_agency(request, Property, pk=pk) if pk else None
    if prop is None and not request.agency.can_add_listing():
        messages.warning(request, f'Your {request.agency.get_plan_display()} plan allows '
                                  f'{request.agency.listing_limit} listings. Upgrade to add more.')
        return redirect('app:products')
    form = PropertyForm(request.POST or None, request.FILES or None, instance=prop,
                        agency=request.agency)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.agency = request.agency
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.save()
        messages.success(request, 'Listing saved.')
        return redirect('app:dash_properties')
    return render(request, 'dashboard/form.html', {
        'form': form, 'title': 'Edit listing' if prop else 'Add a listing',
        'back': reverse('app:dash_properties'), 'multipart': True,
        'delete_url': reverse('app:property_delete', args=[prop.pk]) if prop else None})


@landlord_required
@require_POST
def property_delete(request, pk):
    get_for_agency(request, Property, pk=pk).delete()
    messages.success(request, 'Listing deleted.')
    return redirect('app:dash_properties')


# ---- Leases -----------------------------------------------------------------
@landlord_required
def lease_list(request):
    status = request.GET.get('status', Lease.ACTIVE)
    leases = request.agency.leases.select_related('property').prefetch_related('payments')
    if status != 'all':
        leases = leases.filter(status=status)
    return render(request, 'dashboard/leases.html', {
        'leases': leases, 'status': status,
        'statuses': Lease.STATUS_CHOICES + [('all', 'All')]})


@landlord_required
def lease_form(request, pk=None):
    lease = get_for_agency(request, Lease, pk=pk) if pk else None
    initial = {}
    if not lease and request.GET.get('property', '').isdigit():
        prop = request.agency.properties.filter(pk=request.GET['property']).first()
        if prop:
            initial = {'property': prop, 'monthly_rent': prop.price, 'deposit': prop.price}
    form = LeaseForm(request.POST or None, instance=lease, initial=initial, agency=request.agency)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.agency = request.agency
        obj.save()
        messages.success(request, 'Lease saved.')
        return redirect(obj)
    return render(request, 'dashboard/form.html', {
        'form': form, 'title': 'Edit lease' if lease else 'New lease',
        'back': lease.get_absolute_url() if lease else reverse('app:dash_leases')})


@landlord_required
def lease_detail(request, pk):
    lease = get_for_agency(request, Lease, pk=pk)
    return render(request, 'dashboard/lease_detail.html',
                  {'lease': lease, 'payments': lease.payments.all()})


@landlord_required
@require_POST
def lease_end(request, pk):
    lease = get_for_agency(request, Lease, pk=pk)
    lease.status = Lease.ENDED
    if not lease.end_date or lease.end_date > date.today():
        lease.end_date = date.today()
    lease.save()
    messages.success(request, f'Lease for {lease.tenant_name} ended.')
    return redirect(lease)


# ---- Payments & expenses ----------------------------------------------------
@landlord_required
def payment_form(request):
    initial = {}
    back = reverse('app:dash_leases')
    if request.GET.get('lease', '').isdigit():
        lease = request.agency.leases.filter(pk=request.GET['lease']).first()
        if lease:
            initial = {'lease': lease, 'amount': lease.monthly_rent}
            back = lease.get_absolute_url()
    form = PaymentForm(request.POST or None, initial=initial, agency=request.agency)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.agency = request.agency
        obj.save()
        messages.success(request, f'Payment of KES {obj.amount:,.0f} recorded.')
        return redirect(obj.lease)
    return render(request, 'dashboard/form.html',
                  {'form': form, 'title': 'Record rent payment', 'back': back})


@landlord_required
def expense_list(request):
    expenses = request.agency.expenses.select_related('property')
    total = expenses.aggregate(s=Sum('amount'))['s'] or 0
    return render(request, 'dashboard/expenses.html', {'expenses': expenses[:100], 'total': total})


@landlord_required
def expense_form(request, pk=None):
    exp = get_for_agency(request, Expense, pk=pk) if pk else None
    form = ExpenseForm(request.POST or None, instance=exp, agency=request.agency)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.agency = request.agency
        obj.save()
        messages.success(request, 'Expense saved.')
        return redirect('app:dash_expenses')
    return render(request, 'dashboard/form.html', {
        'form': form, 'title': 'Edit expense' if exp else 'Add expense',
        'back': reverse('app:dash_expenses'),
        'delete_url': reverse('app:expense_delete', args=[exp.pk]) if exp else None})


@landlord_required
@require_POST
def expense_delete(request, pk):
    get_for_agency(request, Expense, pk=pk).delete()
    messages.success(request, 'Expense deleted.')
    return redirect('app:dash_expenses')


# ---- Financial analysis -----------------------------------------------------
@landlord_required
def finance(request):
    a = request.agency
    today = date.today()
    try:
        year = int(request.GET.get('year', today.year))
    except ValueError:
        year = today.year

    pay_y = a.payments.filter(paid_on__year=year)
    exp_y = a.expenses.filter(spent_on__year=year)

    income_by_m = {r['m'].month: r['s'] for r in pay_y.annotate(m=TruncMonth('paid_on'))
                   .values('m').annotate(s=Sum('amount'))}
    expense_by_m = {r['m'].month: r['s'] for r in exp_y.annotate(m=TruncMonth('spent_on'))
                    .values('m').annotate(s=Sum('amount'))}
    months = []
    for m in range(1, 13):
        inc = income_by_m.get(m) or Decimal('0')
        exp = expense_by_m.get(m) or Decimal('0')
        months.append({'label': date(year, m, 1).strftime('%b'), 'income': inc, 'expense': exp,
                       'net': inc - exp})
    peak = max([max(r['income'], r['expense']) for r in months] + [Decimal('1')])
    for r in months:
        r['income_pct'] = round(r['income'] * 100 / peak)
        r['expense_pct'] = round(r['expense'] * 100 / peak)

    income = sum((r['income'] for r in months), Decimal('0'))
    expenses = sum((r['expense'] for r in months), Decimal('0'))

    active = list(a.leases.filter(status=Lease.ACTIVE))
    expected_month = sum((lease.monthly_rent for lease in active), Decimal('0'))
    collected_month = (a.payments.filter(paid_on__gte=month_start(today))
                       .aggregate(s=Sum('amount'))['s'] or Decimal('0'))
    arrears = sum((lease.balance for lease in active if lease.balance > 0), Decimal('0'))

    per_property = []
    for p in a.properties.filter(listing_type=Property.FOR_RENT):
        inc = pay_y.filter(lease__property=p).aggregate(s=Sum('amount'))['s'] or Decimal('0')
        exp = exp_y.filter(property=p).aggregate(s=Sum('amount'))['s'] or Decimal('0')
        per_property.append({'p': p, 'income': inc, 'expense': exp, 'net': inc - exp,
                             'occupied': p.is_occupied})
    per_property.sort(key=lambda r: -r['net'])

    cat_labels = dict(Expense.CATEGORY_CHOICES)
    categories = [{'label': cat_labels.get(c['category'], c['category']), 'total': c['s'],
                   'pct': round(c['s'] * 100 / expenses) if expenses else 0}
                  for c in exp_y.values('category').annotate(s=Sum('amount')).order_by('-s')]

    years = sorted({d.year for d in a.payments.dates('paid_on', 'year')} |
                   {d.year for d in a.expenses.dates('spent_on', 'year')} | {today.year},
                   reverse=True)
    return render(request, 'dashboard/finance.html', {
        'year': year, 'years': years, 'months': months,
        'income': income, 'expenses': expenses, 'net': income - expenses,
        'margin': round((income - expenses) * 100 / income) if income else 0,
        'expected_month': expected_month, 'collected_month': collected_month,
        'collection_rate': round(collected_month * 100 / expected_month) if expected_month else 0,
        'arrears': arrears, 'per_property': per_property, 'categories': categories,
    })


# ---- Enquiries, team, settings ----------------------------------------------
@landlord_required
def enquiry_list(request):
    items = request.agency.enquiries.select_related('property')
    return render(request, 'dashboard/enquiries.html', {'items': items})


@landlord_required
@require_POST
def enquiry_toggle(request, pk):
    e = get_for_agency(request, Enquiry, pk=pk)
    e.is_read = not e.is_read
    e.save(update_fields=['is_read'])
    return redirect('app:dash_enquiries')


@landlord_required
def team(request):
    form = None
    if request.user.is_agency_admin:
        form = TeamMemberForm(request.POST or None)
        if request.method == 'POST' and form.is_valid():
            member = form.save(commit=False)
            member.role = CustomUser.ROLE_LANDLORD
            member.agency = request.agency
            member.save()
            messages.success(request, f'{member.email} can now sign in to your workspace.')
            return redirect('app:dash_team')
    return render(request, 'dashboard/team.html',
                  {'members': request.agency.members.all(), 'form': form})


@agency_admin_required
def agency_settings(request):
    form = AgencyForm(request.POST or None, instance=request.agency)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Workspace details updated.')
        return redirect('app:dash_settings')
    return render(request, 'dashboard/form.html', {
        'form': form, 'title': 'Workspace settings', 'back': reverse('app:dashboard'),
        'note': f'Plan: {request.agency.get_plan_display()} · '
                f'Public page: {request.agency.get_absolute_url()}'})
