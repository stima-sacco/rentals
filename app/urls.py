from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'app'

urlpatterns = [
    # Public site
    path('', views.index, name='index'),
    path('to-rent/', views.listings, {'listing_type': 'rent'}, name='to_rent'),
    path('for-sale/', views.listings, {'listing_type': 'sale'}, name='for_sale'),
    path('search/', views.listings, name='search'),
    path('property/<int:pk>/', views.property_detail, name='property_detail'),
    path('agency/<slug:slug>/', views.agency_page, name='agency'),
    path('products/', views.products, name='products'),
    path('contact/', views.contact, name='contact'),

    # Accounts
    path('signup/', views.signup, name='signup'),
    path('login/', auth_views.LoginView.as_view(redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('welcome/', views.after_login, name='after_login'),
    path('my-enquiries/', views.my_enquiries, name='my_enquiries'),

    # Landlord workspace
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/properties/', views.property_list, name='dash_properties'),
    path('dashboard/properties/new/', views.property_form, name='property_new'),
    path('dashboard/properties/<int:pk>/edit/', views.property_form, name='property_edit'),
    path('dashboard/properties/<int:pk>/delete/', views.property_delete, name='property_delete'),
    path('dashboard/leases/', views.lease_list, name='dash_leases'),
    path('dashboard/leases/new/', views.lease_form, name='lease_new'),
    path('dashboard/leases/<int:pk>/', views.lease_detail, name='lease_detail'),
    path('dashboard/leases/<int:pk>/edit/', views.lease_form, name='lease_edit'),
    path('dashboard/leases/<int:pk>/end/', views.lease_end, name='lease_end'),
    path('dashboard/payments/new/', views.payment_form, name='payment_new'),
    path('dashboard/expenses/', views.expense_list, name='dash_expenses'),
    path('dashboard/expenses/new/', views.expense_form, name='expense_new'),
    path('dashboard/expenses/<int:pk>/edit/', views.expense_form, name='expense_edit'),
    path('dashboard/expenses/<int:pk>/delete/', views.expense_delete, name='expense_delete'),
    path('dashboard/finance/', views.finance, name='dash_finance'),
    path('dashboard/enquiries/', views.enquiry_list, name='dash_enquiries'),
    path('dashboard/enquiries/<int:pk>/toggle/', views.enquiry_toggle, name='enquiry_toggle'),
    path('dashboard/team/', views.team, name='dash_team'),
    path('dashboard/settings/', views.agency_settings, name='dash_settings'),
]
