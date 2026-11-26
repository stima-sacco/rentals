from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import CustomUserChangeForm, CustomUserCreationForm
from .models import (Agency, ContactMessage, CustomUser, Enquiry, Expense, Lease,
                     Payment, Property)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    model = CustomUser
    list_display = ('email', 'name', 'role', 'agency', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Profile', {'fields': ('name', 'phone', 'role', 'agency', 'is_agency_admin')}),
        ('Permissions', {'fields': ('is_staff', 'is_active', 'is_superuser')}),
    )
    add_fieldsets = (
        (None, {'classes': ('wide',),
                'fields': ('email', 'name', 'password1', 'password2', 'is_staff', 'is_active')}),
    )
    search_fields = ('email', 'name')
    ordering = ('email',)


@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
    list_display = ('name', 'plan', 'phone', 'email', 'created_at')
    list_filter = ('plan',)
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ('title', 'agency', 'listing_type', 'property_type', 'location', 'price',
                    'is_published', 'is_featured')
    list_filter = ('listing_type', 'property_type', 'is_published', 'agency')
    search_fields = ('title', 'location')


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0


@admin.register(Lease)
class LeaseAdmin(admin.ModelAdmin):
    list_display = ('tenant_name', 'property', 'agency', 'monthly_rent', 'start_date',
                    'end_date', 'status')
    list_filter = ('status', 'agency')
    inlines = [PaymentInline]


admin.site.register(Payment)
admin.site.register(Expense)
admin.site.register(Enquiry)
admin.site.register(ContactMessage)

admin.site.site_header = 'NyumbaHub'
admin.site.site_title = 'NyumbaHub'
admin.site.index_title = 'Site administration'
