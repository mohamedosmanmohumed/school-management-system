from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from .models import (
    User, SchoolConfig, Student, Level, Grade, Subject, Stream, Assessment,
    FeeStructure, Payment, FeeWaiver, FeeInvoice, Finance, AcademicYear
)

class UserCreationForm(forms.ModelForm):
    password = forms.CharField(label=_('Password'), widget=forms.PasswordInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    
    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'role', 'password']
        labels = {
            'username': _('Username'),
            'first_name': _('First Name'),
            'last_name': _('Last Name'),
            'email': _('Email'),
            'role': _('Role'),
        }
        widgets = {
            'username': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'first_name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'email': forms.EmailInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'role': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Hide DEVELOPER role from admin-facing UI
        self.fields['role'].choices = [
            (value, label)
            for value, label in self.fields['role'].choices
            if value != 'DEVELOPER'
        ]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if user.role != 'ADMIN':
            user.force_password_change = True
        if commit:
            user.save()
        return user

class UserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'role', 'is_active']
        labels = {
            'first_name': _('First Name'),
            'last_name': _('Last Name'),
            'email': _('Email'),
            'role': _('Role'),
            'is_active': _('Is Active'),
        }
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'email': forms.EmailInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'role': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'rounded text-primary focus:ring-primary'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Hide DEVELOPER role from admin-facing UI
        self.fields['role'].choices = [
            (value, label)
            for value, label in self.fields['role'].choices
            if value != 'DEVELOPER'
        ]

class SchoolConfigForm(forms.ModelForm):
    class Meta:
        model = SchoolConfig
        fields = ['name', 'logo', 'address', 'contact_email', 'school_type', 'has_multi_shift']
        labels = {
            'name': _('School Name'),
            'logo': _('Logo'),
            'address': _('Address'),
            'contact_email': _('Contact Email'),
            'school_type': _('School Type'),
            'has_multi_shift': _('Support 2 Times of Work (Morning/Afternoon)'),
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'logo': forms.FileInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'address': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
            'contact_email': forms.EmailInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'school_type': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'has_multi_shift': forms.CheckboxInput(attrs={'class': 'rounded text-primary focus:ring-primary'}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['school_type'].disabled = True
            self.fields['school_type'].required = False

class StudentRegistrationForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            'admission_number', 'current_level', 'shift', 'previous_school', 
            'transfer_reason', 'transfer_letter', 'class_8_certificate',
            'parent_contact_1', 'parent_contact_2'
        ]
        labels = {
            'admission_number': _('Admission Number'),
            'current_level': _('Current Level'),
            'shift': _('Shift'),
            'previous_school': _('Previous School'),
            'transfer_reason': _('Transfer Reason'),
            'transfer_letter': _('Transfer Letter'),
            'class_8_certificate': _('Class 8 Certificate'),
            'parent_contact_1': _('Responsible Contact 1'),
            'parent_contact_2': _('Responsible Contact 2'),
        }
        widgets = {
            'admission_number': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'current_level': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'shift': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'previous_school': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'transfer_reason': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
            'transfer_letter': forms.FileInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'class_8_certificate': forms.FileInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'parent_contact_1': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'parent_contact_2': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
        }

class StudentAdmissionWizardForm(forms.Form):
    # User fields
    username = forms.CharField(label=_('Username'), max_length=150, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    first_name = forms.CharField(label=_('First Name'), max_length=150, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    last_name = forms.CharField(label=_('Last Name'), max_length=150, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    password = forms.CharField(label=_('Password'), widget=forms.PasswordInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    
    # Student fields
    admission_number = forms.CharField(label=_('Admission Number'), max_length=50, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    current_level = forms.ModelChoiceField(label=_('Current Level'), queryset=Level.objects.all(), widget=forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    shift = forms.ChoiceField(label=_('Shift'), choices=Student.SHIFT_CHOICES, widget=forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    previous_school = forms.CharField(label=_('Previous School'), required=False, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    transfer_letter = forms.FileField(label=_('Transfer Letter'), required=False, widget=forms.FileInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    class_8_certificate = forms.FileField(label=_('Class 8 Certificate'), required=False, widget=forms.FileInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    parent_contact_1 = forms.CharField(label=_('Responsible Contact 1'), required=False, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    parent_contact_2 = forms.CharField(label=_('Responsible Contact 2'), required=False, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))

    def clean_admission_number(self):
        admission_number = self.cleaned_data.get('admission_number')
        if Student.objects.filter(admission_number=admission_number).exists() or User.objects.filter(username=admission_number).exists():
            raise forms.ValidationError(_("This Admission Number is already in use."))
        return admission_number

class GradeEntryForm(forms.ModelForm):
    class Meta:
        model = Grade
        fields = ['mid_term', 'final_exam']
        labels = {
            'mid_term': _('Mid-Term'),
            'final_exam': _('Final Exam'),
        }
        widgets = {
            'mid_term': forms.NumberInput(attrs={'class': 'w-20 px-2 py-1 rounded border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm focus:ring-1 focus:ring-primary outline-none'}),
            'final_exam': forms.NumberInput(attrs={'class': 'w-20 px-2 py-1 rounded border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm focus:ring-1 focus:ring-primary outline-none'}),
        }

class GradebookToggleForm(forms.Form):
    has_assessments = forms.BooleanField(label=_('Show Quizzes/Assignments'), required=False, widget=forms.CheckboxInput(attrs={'class': 'size-4 rounded border-slate-300 text-primary focus:ring-primary'}))
    has_monthly_exams = forms.BooleanField(label=_('Show Monthly Exams'), required=False, widget=forms.CheckboxInput(attrs={'class': 'size-4 rounded border-slate-300 text-primary focus:ring-primary'}))

class StudentEditForm(forms.ModelForm):
    first_name = forms.CharField(label=_('First Name'), max_length=150, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    last_name = forms.CharField(label=_('Last Name'), max_length=150, widget=forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    email = forms.EmailField(label=_('Email'), required=False, widget=forms.EmailInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}))
    is_active = forms.BooleanField(label=_('Is Active'), required=False, widget=forms.CheckboxInput(attrs={'class': 'rounded text-primary focus:ring-primary'}))

    class Meta:
        model = Student
        fields = ['admission_number', 'current_level', 'shift', 'stream', 'previous_school', 'parent_contact_1', 'parent_contact_2']
        labels = {
            'admission_number': _('Admission Number'),
            'current_level': _('Current Level'),
            'shift': _('Shift'),
            'stream': _('Stream'),
            'previous_school': _('Previous School'),
            'parent_contact_1': _('Responsible Contact 1'),
            'parent_contact_2': _('Responsible Contact 2'),
        }
        widgets = {
            'admission_number': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'current_level': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'shift': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'stream': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'previous_school': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'parent_contact_1': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'parent_contact_2': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['is_active'].initial = self.instance.user.is_active

    def save(self, commit=True):
        student = super().save(commit=False)
        user = student.user
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        user.is_active = self.cleaned_data['is_active']
        # Sync username with admission number if it changed
        user.username = self.cleaned_data['admission_number']
        
        if commit:
            user.save()
            student.save()
        if commit:
            user.save()
            student.save()
        return student

class ScheduleSettingsForm(forms.ModelForm):
    class Meta:
        model = SchoolConfig
        fields = [
            'morning_start_time', 'morning_sessions_per_day', 'morning_session_duration', 
            'morning_break_after', 'morning_break_duration',
            'afternoon_start_time', 'afternoon_sessions_per_day', 'afternoon_session_duration', 
            'afternoon_break_after', 'afternoon_break_duration',
            'sessions_per_day', 'session_duration', 'break_after_session', 'break_duration'
        ]
        widgets = {
            'morning_start_time': forms.TimeInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'time'}),
            'morning_sessions_per_day': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'morning_session_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'morning_break_after': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'morning_break_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            
            'afternoon_start_time': forms.TimeInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'time'}),
            'afternoon_sessions_per_day': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'afternoon_session_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'afternoon_break_after': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'afternoon_break_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),

            'sessions_per_day': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'session_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'break_after_session': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'break_duration': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
        }
        labels = {
            'morning_start_time': _('Morning Shift Starts At'),
            'morning_sessions_per_day': _('Morning Sessions per Day'),
            'morning_session_duration': _('Morning Session Duration (m)'),
            'morning_break_after': _('Morning Break after Session X'),
            'morning_break_duration': _('Morning Break Duration (m)'),

            'afternoon_start_time': _('Afternoon Shift Starts At'),
            'afternoon_sessions_per_day': _('Afternoon Sessions per Day'),
            'afternoon_session_duration': _('Afternoon Session Duration (m)'),
            'afternoon_break_after': _('Afternoon Break after Session X'),
            'afternoon_break_duration': _('Afternoon Break Duration (m)'),

            'sessions_per_day': _('Number of Sessions per Day'),
            'session_duration': _('Session Duration (Minutes)'),
            'break_after_session': _('Break occurs after Session X'),
            'break_duration': _('Break Duration (Minutes)'),
        }

class AssessmentForm(forms.ModelForm):
    class Meta:
        model = Assessment
        fields = ['type', 'name', 'description', 'max_marks', 'due_date']
        labels = {
            'type': _('Exam/Assessment Type'),
            'name': _('Exam/Assessment Name'),
            'description': _('Description'),
            'max_marks': _('Total Marks'),
            'due_date': _('Due Date (Optional)'),
        }
        widgets = {
            'type': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'placeholder': _('e.g. Mid-Term Exam, Quiz 1, Calculus Assignment')}),
            'description': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
            'max_marks': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'due_date': forms.DateInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'date'}),
        }

# Finance Forms
class FeeStructureForm(forms.ModelForm):
    class Meta:
        model = FeeStructure
        fields = ['name', 'fee_type', 'level', 'academic_year', 'amount', 'is_mandatory', 'description']
        labels = {
            'name': _('Fee Name'),
            'fee_type': _('Fee Type'),
            'level': _('Level'),
            'academic_year': _('Academic Year'),
            'amount': _('Amount ($)'),
            'is_mandatory': _('Mandatory Fee'),
            'description': _('Description'),
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'fee_type': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'level': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'academic_year': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'}),
            'is_mandatory': forms.CheckboxInput(attrs={'class': 'rounded border-slate-200 dark:border-slate-700'}),
            'description': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }

class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['student', 'fee_structure', 'amount', 'payment_method', 'payment_date', 'months_covered', 'notes', 'academic_year']
        labels = {
            'student': _('Student'),
            'fee_structure': _('Fee Structure (Optional)'),
            'amount': _('Amount ($)'),
            'payment_method': _('Payment Method'),
            'payment_date': _('Payment Date'),
            'months_covered': _('Months Covered'),
            'notes': _('Notes'),
            'academic_year': _('Academic Year'),
        }
        widgets = {
            'student': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'fee_structure': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'payment_date': forms.DateInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'date'}),
            'months_covered': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'min': '1', 'max': '12'}),
            'notes': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
            'academic_year': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = Student.objects.filter(status='ACTIVE').select_related('user', 'current_level')
        
        # Get current academic year for prioritization
        current_year = AcademicYear.objects.filter(is_active=True).first()
        
        # Order fee structures by academic year (current first) then by level and fee type
        if current_year:
            self.fields['fee_structure'].queryset = FeeStructure.objects.select_related('level', 'academic_year').order_by(
                '-academic_year__is_active', 'academic_year__name', 'level__name', 'fee_type'
            )
        else:
            self.fields['fee_structure'].queryset = FeeStructure.objects.select_related('level', 'academic_year').order_by(
                'academic_year__name', 'level__name', 'fee_type'
            )
        
        self.fields['academic_year'].queryset = AcademicYear.objects.all().order_by('-is_active', '-name')
        
        # Set default payment date to today
        if not self.instance.pk:
            self.fields['payment_date'].initial = timezone.now().date()
        
        # Auto-select current academic year
        if current_year and not self.instance.pk:
            self.fields['academic_year'].initial = current_year

class FeeWaiverForm(forms.ModelForm):
    class Meta:
        model = FeeWaiver
        fields = ['fee_structure', 'waiver_type', 'percentage', 'fixed_amount', 'academic_year', 'reason']
        labels = {
            'fee_structure': _('Fee Structure (Leave blank for general waiver)'),
            'waiver_type': _('Waiver Type'),
            'percentage': _('Percentage (%)'),
            'fixed_amount': _('Fixed Amount ($)'),
            'academic_year': _('Academic Year'),
            'reason': _('Reason'),
        }
        widgets = {
            'fee_structure': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'waiver_type': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'percentage': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01', 'min': '0', 'max': '100'}),
            'fixed_amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01', 'min': '0'}),
            'academic_year': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'reason': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 4}),
        }

class FeeInvoiceForm(forms.ModelForm):
    class Meta:
        model = FeeInvoice
        fields = ['student', 'academic_year', 'term', 'due_date', 'notes']
        labels = {
            'student': _('Student'),
            'academic_year': _('Academic Year'),
            'term': _('Term'),
            'due_date': _('Due Date'),
            'notes': _('Notes'),
        }
        widgets = {
            'student': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'academic_year': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'term': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'due_date': forms.DateInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }

class StudentFinanceForm(forms.ModelForm):
    class Meta:
        model = Finance
        fields = ['is_free_student', 'free_student_reason']
        labels = {
            'is_free_student': _('Free Student'),
            'free_student_reason': _('Reason for Free Education'),
        }
        widgets = {
            'is_free_student': forms.CheckboxInput(attrs={'class': 'rounded border-slate-200 dark:border-slate-700'}),
            'free_student_reason': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }


class EnhancedPaymentForm(forms.ModelForm):
    """Enhanced payment form with student ID lookup and month selection"""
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
    
    class Meta:
        model = Payment
        fields = ['amount', 'payment_method', 'notes']
        labels = {
            'amount': _('Amount ($)'),
            'payment_method': _('Payment Method'),
            'notes': _('Notes'),
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'notes': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Auto-set payment date to current date and time
        if not self.instance.pk:
            self.instance.payment_date = timezone.now().date()
            self.instance.created_at = timezone.now()

class MonthlyFeeSetupForm(forms.Form):
    """Form for setting up monthly fee structures"""
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.all().order_by('-is_active', '-name'),
        label=_('Academic Year'),
        widget=forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'})
    )
    
    monthly_tuition_fee = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        label=_('Monthly Tuition Fee'),
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5 pl-8', 'step': '0.01', 'min': '0'})
    )
    
    monthly_bus_fee = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        label=_('Monthly Bus Fee'),
        widget=forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5 pl-8', 'step': '0.01', 'min': '0'})
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Auto-select current academic year
        current_year = AcademicYear.objects.filter(is_active=True).first()
        if current_year:
            self.fields['academic_year'].initial = current_year

class StudentFeeCategoryForm(forms.ModelForm):
    """Form for updating student fee categories"""
    class Meta:
        model = Finance
        fields = ['fee_category', 'monthly_tuition_fee', 'monthly_bus_fee', 'is_free_student', 'free_student_reason']
        labels = {
            'fee_category': _('Fee Category'),
            'monthly_tuition_fee': _('Monthly Tuition Fee'),
            'monthly_bus_fee': _('Monthly Bus Fee'),
            'is_free_student': _('Free Student'),
            'free_student_reason': _('Reason for Free Education'),
        }
        widgets = {
            'fee_category': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'monthly_tuition_fee': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01', 'min': '0'}),
            'monthly_bus_fee': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01', 'min': '0'}),
            'is_free_student': forms.CheckboxInput(attrs={'class': 'rounded border-slate-200 dark:border-slate-700'}),
            'free_student_reason': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }


class EnhancedPaymentForm(forms.ModelForm):
    """Enhanced payment form with student ID lookup and month selection"""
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
    
    class Meta:
        model = Payment
        fields = ['amount', 'payment_method', 'notes']
        labels = {
            'amount': _('Amount ($)'),
            'payment_method': _('Payment Method'),
            'notes': _('Notes'),
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5'}),
            'notes': forms.Textarea(attrs={'class': 'w-full rounded-lg border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:ring-primary focus:border-primary px-4 py-2.5', 'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Auto-set payment date to current date and time
        if not self.instance.pk:
            self.instance.payment_date = timezone.now().date()
            self.instance.created_at = timezone.now()
