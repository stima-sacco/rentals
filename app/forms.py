from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import (Agency, ContactMessage, CustomUser, Enquiry, Expense, Lease,
                     Payment, Property)


class DateInput(forms.DateInput):
    input_type = 'date'


# --- Admin forms (kept from the original project) ---------------------------
class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('email', 'name')


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = CustomUser
        fields = ('email',)


# --- Public sign-up ----------------------------------------------------------
class SignUpForm(UserCreationForm):
    role = forms.ChoiceField(choices=CustomUser.ROLE_CHOICES, widget=forms.RadioSelect,
                             initial=CustomUser.ROLE_SEEKER, label='I am')
    agency_name = forms.CharField(
        required=False, max_length=150, label='Business / agency name',
        help_text='Landlords only. Your own private workspace is created with this name.')

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('name', 'email', 'phone')
        labels = {'name': 'Full name'}

    field_order = ['role', 'name', 'email', 'phone', 'agency_name', 'password1', 'password2']

    def clean(self):
        data = super().clean()
        if data.get('role') == CustomUser.ROLE_LANDLORD and not data.get('agency_name'):
            self.add_error('agency_name', 'Enter a business name (your own name is fine).')
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.cleaned_data['role']
        if user.role == CustomUser.ROLE_LANDLORD:
            agency = Agency.objects.create(
                name=self.cleaned_data['agency_name'], email=user.email, phone=user.phone)
            user.agency = agency
            user.is_agency_admin = True
        if commit:
            user.save()
        return user


# --- Search ------------------------------------------------------------------
class SearchForm(forms.Form):
    q = forms.CharField(required=False, label='Location',
                        widget=forms.TextInput(attrs={'placeholder': 'Area, town or keyword'}))
    listing = forms.ChoiceField(required=False, label='Buy or rent',
                                choices=[('', 'Buy or rent')] + Property.LISTING_CHOICES)
    type = forms.ChoiceField(required=False, label='Type',
                             choices=[('', 'Any type')] + Property.TYPE_CHOICES)
    beds = forms.ChoiceField(required=False, label='Bedrooms', choices=[
        ('', 'Any beds'), ('1', '1+'), ('2', '2+'), ('3', '3+'), ('4', '4+')])
    max_price = forms.IntegerField(required=False, min_value=0, label='Max price',
                                   widget=forms.NumberInput(attrs={'placeholder': 'Max KES'}))


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = Enquiry
        fields = ('name', 'phone', 'email', 'message')
        widgets = {'message': forms.Textarea(attrs={'rows': 3})}


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ('name', 'email', 'phone', 'subject', 'message')
        widgets = {'message': forms.Textarea(attrs={'rows': 4})}


# --- Landlord workspace forms (always scoped to one agency) -----------------
class AgencyScopedForm(forms.ModelForm):
    """Restricts every related-object dropdown to the current agency."""

    def __init__(self, *args, agency=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.agency = agency
        if 'property' in self.fields:
            qs = Property.objects.filter(agency=agency)
            if getattr(self, 'rentals_only', False):
                qs = qs.filter(listing_type=Property.FOR_RENT)
            self.fields['property'].queryset = qs
        if 'lease' in self.fields:
            self.fields['lease'].queryset = Lease.objects.filter(agency=agency).select_related('property')


class PropertyForm(AgencyScopedForm):
    class Meta:
        model = Property
        fields = ('title', 'listing_type', 'property_type', 'location', 'price', 'bedrooms',
                  'bathrooms', 'size_sqm', 'description', 'image', 'is_published', 'is_featured')
        widgets = {'description': forms.Textarea(attrs={'rows': 4}),
                   'image': forms.ClearableFileInput(attrs={'accept': 'image/*'})}


class LeaseForm(AgencyScopedForm):
    rentals_only = True

    class Meta:
        model = Lease
        fields = ('property', 'tenant_name', 'tenant_phone', 'tenant_email', 'tenant_id_number',
                  'start_date', 'end_date', 'monthly_rent', 'deposit', 'due_day', 'status', 'notes')
        widgets = {'start_date': DateInput(), 'end_date': DateInput(),
                   'notes': forms.Textarea(attrs={'rows': 3})}

    def clean(self):
        data = super().clean()
        start, end = data.get('start_date'), data.get('end_date')
        if start and end and end <= start:
            self.add_error('end_date', 'End date must be after the start date.')
        day = data.get('due_day')
        if day and not 1 <= day <= 28:
            self.add_error('due_day', 'Choose a day between 1 and 28.')
        prop = data.get('property')
        if prop and data.get('status') == Lease.ACTIVE:
            clash = prop.leases.filter(status=Lease.ACTIVE).exclude(pk=self.instance.pk)
            if clash.exists():
                self.add_error('property', 'This property already has an active lease.')
        return data


class PaymentForm(AgencyScopedForm):
    class Meta:
        model = Payment
        fields = ('lease', 'amount', 'paid_on', 'method', 'reference')
        widgets = {'paid_on': DateInput()}


class ExpenseForm(AgencyScopedForm):
    class Meta:
        model = Expense
        fields = ('property', 'category', 'amount', 'spent_on', 'note')
        widgets = {'spent_on': DateInput()}


class AgencyForm(forms.ModelForm):
    class Meta:
        model = Agency
        fields = ('name', 'phone', 'email', 'location', 'about')
        widgets = {'about': forms.Textarea(attrs={'rows': 3})}


class TeamMemberForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('name', 'email', 'phone')
