from django import forms
from django.utils import timezone
from django.utils.translation import gettext as _
from .models import Payment, ExchangeRate, Student

class EnhancedPaymentForm(forms.ModelForm):
    """Enhanced payment form with student ID lookup and SLSH calculation"""
    student_id = forms.CharField(
        max_length=50,
        label=_('Student ID / Admission Number'),
        help_text=_('Enter student ID or admission number to fetch student details')
    )
    
    MONTH_CHOICES = [
        (1, _('January')),
        (2, _('February')),
        (3, _('March')),
        (4, _('April')),
        (5, _('May')),
        (6, _('June')),
        (7, _('July')),
        (8, _('August')),
        (9, _('September')),
        (10, _('October')),
        (11, _('November')),
        (12, _('December')),
    ]
    
    payment_month = forms.ChoiceField(
        choices=MONTH_CHOICES,
        label=_('Payment Month'),
        initial=lambda: timezone.now().month
    )
    
    payment_year = forms.IntegerField(
        label=_('Payment Year'),
        initial=lambda: timezone.now().year,
        min_value=2020,
        max_value=2030
    )
    
    # SLSH amount field (read-only, calculated automatically)
    amount_slsh = forms.DecimalField(
        label=_('Amount (SLSH)'),
        required=False,
        disabled=True,
        help_text=_('Automatically calculated based on current exchange rate')
    )
    
    # Exchange rate display field
    exchange_rate_display = forms.DecimalField(
        label=_('Current Exchange Rate (1 USD = SLSH)'),
        required=False,
        disabled=True,
        help_text=_('Current USD to SLSH exchange rate')
    )
    
    class Meta:
        model = Payment
        fields = ['amount', 'payment_method', 'payment_month', 'payment_year', 'notes']
        labels = {
            'amount': _('Amount ($)'),
            'payment_method': _('Payment Method'),
            'payment_month': _('Payment Month'),
            'payment_year': _('Payment Year'),
            'notes': _('Notes'),
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01', 'id': 'payment-amount'}),
            'payment_method': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'id': 'payment-method'}),
            'notes': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # If editing an existing payment, don't require student_id
        if self.instance and self.instance.pk:
            self.fields['student_id'].required = False
            self.fields['student_id'].widget.attrs['readonly'] = True
            # Pre-fill with existing student's admission number
            if self.instance.student:
                self.fields['student_id'].initial = self.instance.student.admission_number
        else:
            # Auto-set payment date to current date and time for new payments
            self.instance.payment_date = timezone.now().date()
            self.instance.created_at = timezone.now()
        
        # Set current exchange rate
        current_rate = ExchangeRate.get_current_rate()
        if current_rate:
            self.fields['exchange_rate_display'].initial = current_rate.usd_to_slsh
        
        # Update payment method choices to include new options
        self.fields['payment_method'].choices = Payment.PAYMENT_METHODS
    
    def clean(self):
        cleaned_data = super().clean()
        student_id = cleaned_data.get('student_id')
        
        # Only validate student_id for new payments (not editing)
        if not (self.instance and self.instance.pk):
            if student_id:
                # Validate that student exists
                try:
                    from django.db.models import Q
                    student = Student.objects.get(
                        Q(admission_number__iexact=student_id) | 
                        Q(user__username__iexact=student_id)
                    )
                    # Store the student instance for later use
                    self._student = student
                except Student.DoesNotExist:
                    raise forms.ValidationError(_('Student not found'))
            else:
                raise forms.ValidationError(_('Student ID is required'))
        
        return cleaned_data
    
    def save(self, commit=True):
        # Set the student before saving
        if hasattr(self, '_student'):
            self.instance.student = self._student
        
        # Auto-calculate SLSH amount if not provided
        if not self.instance.exchange_rate or not self.instance.amount_slsh:
            current_rate = ExchangeRate.get_current_rate()
            if current_rate:
                self.instance.exchange_rate = current_rate.usd_to_slsh
                self.instance.amount_slsh = current_rate.convert_usd_to_slsh(self.instance.amount)
        
        return super().save(commit=commit)


class HybridPaymentForm(forms.Form):
    """Form for hybrid payment breakdown"""
    cash_amount = forms.DecimalField(
        label=_('Cash Amount ($)'),
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'})
    )
    
    zaad_amount = forms.DecimalField(
        label=_('Zaad Amount ($)'),
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'})
    )
    
    edahab_amount = forms.DecimalField(
        label=_('Edahab Amount ($)'),
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'})
    )
    
    bank_amount = forms.DecimalField(
        label=_('Bank Transfer Amount ($)'),
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'})
    )


class ExchangeRateForm(forms.ModelForm):
    """Form for managing exchange rates"""
    class Meta:
        model = ExchangeRate
        fields = ['usd_to_slsh', 'effective_date', 'is_active']
        labels = {
            'usd_to_slsh': _('USD to SLSH Rate'),
            'effective_date': _('Effective Date'),
            'is_active': _('Active'),
        }
        widgets = {
            'usd_to_slsh': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'}),
            'effective_date': forms.DateInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'date'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'rounded border-slate-200 dark:border-slate-700'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields['effective_date'].initial = timezone.now().date()
    
    def save(self, commit=True):
        # If this rate is set to active, deactivate all other rates
        if self.cleaned_data.get('is_active', False):
            ExchangeRate.objects.filter(is_active=True).update(is_active=False)
        
        return super().save(commit=commit)
