from django.db import models

from django.db.models import Q, Sum, Count

from django.contrib.auth.models import AbstractUser

from django.core.exceptions import ValidationError

from django.db.models.signals import post_save

from django.dispatch import receiver

from django.utils.translation import gettext_lazy as _

from django.utils import timezone

from decimal import Decimal



class User(AbstractUser):

    ROLES = (

        ('ADMIN', _('Admin')),

        ('TEACHER', _('Teacher')),

        ('REGISTRAR', _('Academic Registrar')),

        ('FINANCE', _('Finance Officer')),

        ('STUDENT', _('Student')),

        ('DRIVER', _('Driver')),

        ('DEVELOPER', _('Developer')),  # Hidden from admin UI

    )

    role = models.CharField(max_length=20, choices=ROLES, default='STUDENT')

    force_password_change = models.BooleanField(default=False)

    preferred_language = models.CharField(max_length=5, choices=(('en', _('English')), ('so', _('Somali')), ('ar', _('Arabic'))), default='en')

    specialized_subjects = models.ManyToManyField('Subject', blank=True, related_name='specialized_teachers')



    def __str__(self):

        return f"{self.username} ({self.get_role_display()})"



class AcademicYear(models.Model):

    STATUS_CHOICES = (

        ('ONGOING', _('School Session Ongoing')),

        ('HOLIDAY', _('Summer Holiday')),

        ('ENDED', _('Year Ended')),

    )

    TERM_CHOICES = (

        ('TERM1', _('Term 1')),

        ('TERM2', _('Term 2')),

    )

    name = models.CharField(max_length=50, unique=True) # e.g. 2025-2026

    is_active = models.BooleanField(default=False)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ONGOING')

    current_term = models.CharField(max_length=10, choices=TERM_CHOICES, default='TERM1')

    is_term2_initialized = models.BooleanField(default=False, help_text="Checked after registrar first switches to Term 2")

    term2_start_date = models.DateField(null=True, blank=True, help_text="The date when Term 2 was officially started")

    start_date = models.DateField()

    end_date = models.DateField(null=True, blank=True)



    class Meta:

        ordering = ['-start_date']



    def __str__(self):

        return f"{self.name} ({self.get_status_display()})"



class Level(models.Model):

    name = models.CharField(max_length=50)

    order = models.PositiveIntegerField(default=0)

    is_exit_level = models.BooleanField(default=False)



    class Meta:

        ordering = ['order']



    def __str__(self):

        return self.name



class Stream(models.Model):

    SHIFT_CHOICES = (

        ('MORNING', _('Morning')),

        ('AFTERNOON', _('Afternoon')),

    )

    name = models.CharField(max_length=50)

    level = models.ForeignKey(Level, on_delete=models.CASCADE, related_name='streams')

    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='MORNING')

    classroom = models.ForeignKey('Classroom', on_delete=models.SET_NULL, null=True, blank=True, related_name='streams')



    class Meta:

        unique_together = ('name', 'level', 'shift')



    def __str__(self):

        return f"{self.level.name} - {self.name} ({self.get_shift_display()})"



class Subject(models.Model):

    name = models.CharField(max_length=100)

    code = models.CharField(max_length=20, unique=True)



    def __str__(self):

        return f"{self.name} ({self.code})"



class Classroom(models.Model):

    name = models.CharField(max_length=50)

    capacity = models.PositiveIntegerField(default=40)



    def __str__(self):

        return self.name



class AcademicSession(models.Model):

    SHIFT_CHOICES = (

        ('MORNING', _('Morning')),

        ('AFTERNOON', _('Afternoon')),

    )

    name = models.CharField(max_length=50) # e.g., Session 1

    start_time = models.TimeField()

    end_time = models.TimeField()

    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='MORNING')



    def __str__(self):

        return f"{self.name} ({self.start_time} - {self.end_time}) - {self.get_shift_display()}"



class SchoolConfig(models.Model):

    SCHOOL_TYPES = (

        ('PRIMARY', _('Primary')),

        ('SECONDARY', _('Secondary')),

        ('BOTH', _('Both')),

    )

    name = models.CharField(max_length=255)

    logo = models.ImageField(upload_to='school_logos/', null=True, blank=True)

    address = models.TextField()

    contact_email = models.EmailField()

    school_type = models.CharField(max_length=20, choices=SCHOOL_TYPES)

    

    # Multi-Shift Support

    has_multi_shift = models.BooleanField(default=False, help_text=_("Support for 2 times of work (Morning/Afternoon)"))

    

    # Scheduling Defaults

    # Scheduling Defaults (Global/Morning)

    school_start_time = models.TimeField(default="08:00")

    morning_start_time = models.TimeField(default="08:00")

    morning_sessions_per_day = models.PositiveIntegerField(default=6)

    morning_session_duration = models.PositiveIntegerField(default=45) 

    morning_break_after = models.PositiveIntegerField(default=3) 

    morning_break_duration = models.PositiveIntegerField(default=30) 



    # Afternoon Shift Specifics

    afternoon_start_time = models.TimeField(default="13:00")

    afternoon_sessions_per_day = models.PositiveIntegerField(default=6)

    afternoon_session_duration = models.PositiveIntegerField(default=45) 

    afternoon_break_after = models.PositiveIntegerField(default=3) 

    afternoon_break_duration = models.PositiveIntegerField(default=30) 



    # Compat fields (can be deprecated later)

    sessions_per_day = models.PositiveIntegerField(default=6)

    session_duration = models.PositiveIntegerField(default=45)

    break_after_session = models.PositiveIntegerField(default=3)

    break_duration = models.PositiveIntegerField(default=30)



    def save(self, *args, **kwargs):

        if self.pk:

            old_instance = SchoolConfig.objects.get(pk=self.pk)

            if old_instance.school_type != self.school_type:

                raise ValidationError(_("The school_type field is immutable and cannot be changed."))

        super().save(*args, **kwargs)



    def __str__(self):

        return self.name



@receiver(post_save, sender=SchoolConfig)

def trigger_level_generation(sender, instance, created, **kwargs):

    if created:

        from .academic_utils import generate_default_levels

        generate_default_levels(instance.school_type)



    def __str__(self):

        return self.name



class Student(models.Model):

    STATUS_CHOICES = (

        ('ACTIVE', _('Active')),

        ('TRANSFERRED', _('Transferred')),

        ('GRADUATED', _('Graduated')),

    )

    SHIFT_CHOICES = (

        ('MORNING', _('Morning')),

        ('AFTERNOON', _('Afternoon')),

    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')

    admission_number = models.CharField(max_length=50, unique=True)

    current_level = models.ForeignKey(Level, on_delete=models.SET_NULL, null=True, blank=True)

    stream = models.ForeignKey(Stream, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')

    previous_stream = models.ForeignKey(Stream, on_delete=models.SET_NULL, null=True, blank=True, related_name='former_students')

    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='MORNING')

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')

    is_promoted_anyway = models.BooleanField(default=False, help_text=_("Override fail status to allow promotion by registrar."))

    previous_school = models.CharField(max_length=255, null=True, blank=True)

    transfer_reason = models.TextField(null=True, blank=True)

    transfer_letter = models.FileField(upload_to='transfers/', null=True, blank=True)

    class_8_certificate = models.FileField(upload_to='certificates/', null=True, blank=True)

    parent_contact_1 = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("Responsible Contact 1"))

    parent_contact_2 = models.CharField(max_length=20, null=True, blank=True, verbose_name=_("Responsible Contact 2"))

    

    # Bus/Transport preferences

    BUS_CHOICES = (

        ('NONE', _('No Bus Service')),

        ('MONTHLY', _('Monthly Bus Service')),

        ('ONE_WAY', _('One Way Only')),

    )

    bus_preference = models.CharField(max_length=20, choices=BUS_CHOICES, default='MONTHLY', 

                                    help_text=_("Student's bus service preference"))

    bus_route = models.CharField(max_length=100, null=True, blank=True, help_text=_("Assigned bus route"))



    def total_academic_percentage(self, year):

        """Calculates total percentage across all subjects for a specific year."""

        from decimal import Decimal

        if not year:

            return Decimal('0.00')

        grades = self.grades.filter(academic_year=year)

        if not grades.exists():

            return Decimal('0.00')

        

        total_earned = sum(g.total_score for g in grades)

        total_possible = grades.count() * Decimal('100.00')

        

        return (total_earned / total_possible * 100).quantize(Decimal('0.01')) if total_possible > 0 else Decimal('0.00')



    def level_up(self, year):

        """

        Processes student transition at year-end.

        Logic:

        - Exit Level: Graduate by default, Override to Repeat.

        - Standard Level: Promote if passed (or override), Repeat if failed (unless override).

        - Forced Repeat: Passing students can be forced to repeat via override.

        """

        if not self.current_level:

            return



        pct = self.total_academic_percentage(year)

        passed = pct >= 50

        override = self.is_promoted_anyway

        is_exit = self.current_level.is_exit_level

        

        # Determine Fate

        if is_exit:

            # Exit levels always graduate unless explicitly marked to repeat

            fate = 'REPEAT' if override else 'GRADUATE'

        else:

            # For standard levels:

            if passed:

                # Normal path: Promote. Override path: Repeat.

                fate = 'REPEAT' if override else 'PROMOTE'

            else:

                # Normal path: Repeat. Override path: Promote.

                fate = 'PROMOTE' if override else 'REPEAT'

        

        if fate == 'GRADUATE':

            self.status = 'GRADUATED'

            self.user.is_active = False

            self.user.save()

            self.save()

        elif fate == 'PROMOTE':

            next_level = Level.objects.filter(order__gt=self.current_level.order).order_by('order').first()

            if next_level:

                self.previous_stream = self.stream

                self.current_level = next_level

                # Maintain stream name if possible

                if self.stream:

                    target_stream = Stream.objects.filter(level=next_level, name=self.stream.name).first()

                    if target_stream:

                        self.stream = target_stream

                    else:

                        self.stream = Stream.objects.filter(level=next_level).first()

                else:

                    self.stream = Stream.objects.filter(level=next_level).first()

            self.is_promoted_anyway = False

            self.save()

        else: # REPEAT

            # Just reset the override flag and keep them in the same level/stream

            self.is_promoted_anyway = False

            self.save()



    def __str__(self):

        return f"{self.user.get_full_name()} ({self.admission_number})"



    @property

    def has_outstanding_balance(self):

        return self.finance.balance_usd > 0

    

    @property

    def unpaid_months(self):

        """Get list of unpaid months for this student"""

        from django.utils import timezone

        from core.models import MonthlyPaymentObligation, AcademicYear

        

        current_year = AcademicYear.objects.filter(is_active=True).first()

        if not current_year:

            return []

        

        # Get all unpaid obligations for this student

        unpaid_obligations = MonthlyPaymentObligation.objects.filter(

            student=self,

            academic_year=current_year,

            is_paid=False

        ).order_by('month')

        

        unpaid_months = []

        for obligation in unpaid_obligations:

            unpaid_months.append({

                'month': obligation.month,

                'month_name': obligation.get_month_display(),

                'year': obligation.year,

                'amount_required': obligation.amount_required,

                'amount_paid': obligation.amount_paid,

                'outstanding_amount': obligation.outstanding_amount,

                'due_date': obligation.due_date,

                'is_overdue': obligation.is_overdue

            })

        

        return unpaid_months



    @property

    def total_balance(self):

        """Get the student's current balance"""

        try:

            return self.finance.balance_usd

        except Finance.DoesNotExist:

            return 0.00



class Finance(models.Model):

    FEE_CATEGORIES = (

        ('FULL', _('Full Fee (Tuition + Bus)')),

        ('TUITION_ONLY', _('Tuition Only')),

        ('BUS_ONLY', _('Bus Only')),

        ('HALF_SCHOLAR', _('Half Scholar')),

        ('FREE', _('Free Student')),

    )

    

    student = models.OneToOneField(Student, on_delete=models.CASCADE, related_name='finance')

    balance_usd = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    fee_category = models.CharField(max_length=20, choices=FEE_CATEGORIES, default='FULL', 

                                  help_text=_("Student's fee payment category"))

    is_free_student = models.BooleanField(default=False, help_text="Students who don't pay fees (e.g., scholarship, staff children)")

    free_student_reason = models.CharField(max_length=255, null=True, blank=True, help_text="Reason for free education")

    free_status_changed_date = models.DateField(null=True, blank=True, help_text="Date when free status last changed")

    total_fees_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    total_fees_required = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    

    # Monthly tracking

    monthly_tuition_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, 

                                            help_text=_("Monthly tuition fee amount"))

    monthly_bus_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, 

                                         help_text=_("Monthly bus fee amount"))



    def __str__(self):

        return f"Balance for {self.student.admission_number}: ${self.balance_usd}"



    @property

    def outstanding_balance(self):

        if self.is_free_student:

            return Decimal('0.00')

        return max(Decimal('0.00'), self.total_fees_required - self.total_fees_paid)



    @property

    def payment_status(self):

        if self.is_free_student:

            return 'FREE'

        if self.outstanding_balance <= 0:

            return 'PAID'

        elif self.total_fees_paid > 0:

            return 'PARTIAL'

        else:

            return 'UNPAID'

    

    def calculate_monthly_fee(self):

        """Calculate the required monthly fee based on student's fee category"""

        if self.is_free_student:

            return 0.00

        

        # Get the monthly fee breakdown

        breakdown = self.get_monthly_fee_breakdown()

        return breakdown['total']

    

    def get_monthly_fee_breakdown(self):

        """Get detailed breakdown of monthly fees"""

        from decimal import Decimal

        

        # Free students get zero fees regardless of category

        if self.is_free_student:

            return {

                'tuition_fee': 0.0,

                'bus_fee': 0.0,

                'total': 0.0,

                'category': f"{self.get_fee_category_display()} (Free Student)"

            }

        

        tuition = self.monthly_tuition_fee or Decimal('0.00')

        bus = self.monthly_bus_fee or Decimal('0.00')

        

        if self.fee_category == 'HALF_SCHOLAR':

            tuition = tuition * Decimal('0.5')

            bus = bus * Decimal('0.5')

        elif self.fee_category == 'FREE':

            tuition = Decimal('0.00')

            bus = Decimal('0.00')

        elif self.fee_category == 'TUITION_ONLY':

            bus = Decimal('0.00')

        elif self.fee_category == 'BUS_ONLY':

            tuition = Decimal('0.00')

            

        return {

            'tuition_fee': float(tuition),

            'bus_fee': float(bus),

            'total': float(tuition + bus),

            'category': self.get_fee_category_display()

        }



    def save(self, *args, **kwargs):

        """Override save to track free status changes and update obligations"""

        from django.utils import timezone

        from .models import MonthlyPaymentObligation, AcademicYear

        

        # Check if this is an existing record

        is_new = self.pk is None

        

        if not is_new:

            # Get the old record to check if free status changed

            old_finance = Finance.objects.get(pk=self.pk)

            free_status_changed = old_finance.is_free_student != self.is_free_student

        else:

            free_status_changed = False

        

        # Save the finance record

        super().save(*args, **kwargs)

        

        # If free status changed, update the change date and adjust obligations

        if free_status_changed:

            self.free_status_changed_date = timezone.now().date()

            super().save(update_fields=['free_status_changed_date'])

            

            # Adjust existing obligations from this month forward

            self.adjust_obligations_for_status_change()

    

    def adjust_obligations_for_status_change(self):

        """Adjust monthly obligations when free status changes"""

        from django.utils import timezone

        from .models import MonthlyPaymentObligation, AcademicYear

        

        current_date = timezone.now().date()

        current_academic_year = AcademicYear.objects.filter(is_active=True).first()

        

        if not current_academic_year:

            return

        

        # Get obligations from current month forward

        obligations = MonthlyPaymentObligation.objects.filter(

            student=self.student,

            academic_year=current_academic_year,

            year__gte=current_date.year,

            month__gte=current_date.month if current_date.year == int(current_academic_year.name.split('-')[0]) else 1

        ).order_by('year', 'month')

        

        for obligation in obligations:

            # Recalculate amount based on new free status

            new_amount = self.calculate_monthly_fee()

            obligation.amount_required = new_amount

            

            # If student became free, mark as paid with zero amount

            if self.is_free_student:

                obligation.amount_paid = 0

                obligation.is_paid = True

                obligation.paid_date = timezone.now().date()

            else:

                # If student became paying, reset payment status

                obligation.amount_paid = 0

                obligation.is_paid = False

                obligation.paid_date = None

            

            obligation.save()



class FeeStructure(models.Model):

    """Defines fee amounts for different levels and academic years"""

    FEE_TYPES = (

        ('TUITION', _('Tuition Fee')),

        ('MONTHLY', _('Monthly Fee')),

        ('EXAMINATION', _('Examination Fee')),

        ('GRADUATION', _('Graduation Fee')),

        ('REGISTRATION', _('Registration Fee')),

        ('BUS', _('Bus/Transport Fee')),

        ('OTHER', _('Other Fee')),

    )

    

    name = models.CharField(max_length=100)

    fee_type = models.CharField(max_length=20, choices=FEE_TYPES, default='TUITION')

    level = models.ForeignKey(Level, on_delete=models.CASCADE, related_name='fee_structures')

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='fee_structures')

    amount = models.DecimalField(max_digits=10, decimal_places=2)

    is_mandatory = models.BooleanField(default=True, help_text="Mandatory fees cannot be waived")

    description = models.TextField(null=True, blank=True)

    

    class Meta:

        unique_together = ('name', 'level', 'academic_year', 'fee_type')

        ordering = ['level', 'fee_type', 'name']

    

    def clean(self):

        # Additional validation for graduation fee

        if self.fee_type == 'GRADUATION' and self.level and self.level.order < 4:

            from django.core.exceptions import ValidationError

            raise ValidationError({'fee_type': _('Graduation fees can only be applied to Form 4 and above')})

        super().clean()



    def __str__(self):

        return f"{self.name} - {self.level.name} ({self.academic_year.name}): ${self.amount}"



class ExchangeRate(models.Model):

    """Manages USD to SLSH exchange rates"""

    usd_to_slsh = models.DecimalField(max_digits=10, decimal_places=2, help_text="USD to Somaliland Shilling rate")

    effective_date = models.DateField(help_text="Date when this rate becomes effective")

    is_active = models.BooleanField(default=True, help_text="Whether this rate is currently active")

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    

    class Meta:

        ordering = ['-effective_date']

        verbose_name = "Exchange Rate"

        verbose_name_plural = "Exchange Rates"

    

    def __str__(self):

        return f"1 USD = {self.usd_to_slsh} SLSH (Effective: {self.effective_date})"

    

    @classmethod

    def get_current_rate(cls):

        """Get the current active exchange rate"""

        return cls.objects.filter(is_active=True).first()

    

    def convert_usd_to_slsh(self, usd_amount):

        """Convert USD amount to SLSH using this rate"""

        from decimal import Decimal

        return Decimal(str(usd_amount)) * self.usd_to_slsh



class Payment(models.Model):

    """Records individual payments made by students"""

    PAYMENT_METHODS = (

        ('CASH', _('Cash')),

        ('ZAAD', _('Zaad')),

        ('EDAHAB', _('Edahab')),

        ('HYBRID', _('Hybrid (Multiple Methods)')),

    )

    

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='payments')

    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.SET_NULL, null=True, blank=True)

    amount = models.DecimalField(max_digits=10, decimal_places=2)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)

    payment_date = models.DateField()

    payment_month = models.PositiveIntegerField(default=1, help_text="Month of payment (1-12)")

    payment_year = models.PositiveIntegerField(default=2024, help_text="Year of payment")

    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    receipt_number = models.CharField(max_length=50, unique=True)

    notes = models.TextField(blank=True, default='')

    months_covered = models.PositiveIntegerField(default=1, help_text="Number of months this payment covers")

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, null=True, blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    

    # Exchange rate and SLSH amount fields

    exchange_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, 

                                       help_text="Exchange rate used at time of payment (USD to SLSH)")

    amount_slsh = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True,

                                     help_text="Amount in Somaliland Shillings at time of payment")

    

    # For hybrid payments - store breakdown

    hybrid_breakdown = models.JSONField(null=True, blank=True, 

                                      help_text="Breakdown of hybrid payment methods and amounts")

    

    class Meta:

        ordering = ['-payment_date', '-created_at']

    

    def __str__(self):

        return f"Payment {self.receipt_number} - {self.student.admission_number}"

    

    def save(self, *args, **kwargs):

        if not self.receipt_number:

            self.receipt_number = self.generate_receipt_number()

        if not self.payment_year:

            self.payment_year = timezone.now().year

        

        # Auto-calculate SLSH amount if not provided

        if not self.exchange_rate or not self.amount_slsh:

            current_rate = ExchangeRate.get_current_rate()

            if current_rate:

                self.exchange_rate = current_rate.usd_to_slsh

                self.amount_slsh = current_rate.convert_usd_to_slsh(self.amount)

        

        super().save(*args, **kwargs)

        

        # Update student finance record after saving the payment

        from decimal import Decimal

        finance, created = Finance.objects.get_or_create(student=self.student)

        if created:

            finance.total_fees_required = Decimal('0.00')

            finance.total_fees_paid = Decimal('0.00')

        

        # Calculate total fees required from fee structures (remaining months only)

        from datetime import datetime

        total_required = Decimal('0.00')

        fee_structures = FeeStructure.objects.filter(

            level=self.student.current_level,

            academic_year__is_active=True

        )

        

        # Get current academic year

        current_year = AcademicYear.objects.filter(is_active=True).first()

        if current_year and current_year.start_date:

            # Calculate remaining months from current date to end of academic year

            current_date = datetime.now().date()

            months_passed = (current_date.year - current_year.start_date.year) * 12 + (current_date.month - current_year.start_date.month)

            remaining_months = max(1, 12 - months_passed)  # At least 1 month

            

            for fs in fee_structures:

                if fs.fee_type == 'MONTHLY':

                    # Monthly fees × remaining months

                    total_required += fs.amount * Decimal(str(remaining_months))

                else:

                    # One-time fees (tuition, registration, etc.)

                    total_required += fs.amount

        else:

            # Fallback to 12 months if no academic year info

            for fs in fee_structures:

                if fs.fee_type == 'MONTHLY':

                    total_required += fs.amount * Decimal('12')

                else:

                    total_required += fs.amount

        

        finance.total_fees_required = total_required

        

        # Calculate total paid from all payments

        total_paid = Payment.objects.filter(student=self.student).aggregate(

            total=models.Sum('amount')

        )['total'] or Decimal('0.00')

        finance.total_fees_paid = total_paid

        

        finance.balance_usd = finance.outstanding_balance

        finance.save()

        

        # Create or update monthly payment obligations

        self.create_monthly_obligations()

    

    def create_monthly_obligations(self):

        """Create or update monthly payment obligations for this payment"""

        from decimal import Decimal

        from datetime import date

        

        # Get current academic year

        current_year = AcademicYear.objects.filter(is_active=True).first()

        if not current_year:

            return

        

        # Calculate how many months this payment covers

        months_covered = getattr(self, 'months_covered', 1)

        

        # Create obligations for each month covered

        for i in range(months_covered):

            # Calculate the month and year for this obligation

            if self.payment_month + i <= 12:

                obligation_month = self.payment_month + i

                obligation_year = self.payment_year

            else:

                # Roll over to next year

                obligation_month = (self.payment_month + i) - 12

                obligation_year = self.payment_year + 1

            

            # Get monthly fee amount

            monthly_fee = self.get_monthly_fee_amount()

            

            # Create or update the obligation

            obligation, created = MonthlyPaymentObligation.objects.get_or_create(

                student=self.student,

                academic_year=current_year,

                month=obligation_month,

                year=obligation_year,

                defaults={

                    'amount_required': monthly_fee,

                    'amount_paid': Decimal('0.00'),

                    'is_paid': False,

                    'due_date': date(obligation_year, obligation_month, 5),  # Due on 5th of each month

                }

            )

            

            # Update the obligation with payment information

            if not obligation.is_paid or obligation.amount_paid < obligation.amount_required:

                # For advance payments, apply full amount to the month

                amount_to_apply = min(self.amount / months_covered, obligation.outstanding_amount)

                obligation.amount_paid += amount_to_apply

                obligation.is_paid = obligation.amount_paid >= obligation.amount_required

                obligation.paid_date = self.payment_date

                obligation.payment = self

                obligation.save()

    

    def get_monthly_fee_amount(self):

        """Get the monthly fee amount for this student"""

        from core.models import FeeStructure

        

        # Get current academic year

        current_year = AcademicYear.objects.filter(is_active=True).first()

        if not current_year:

            return Decimal('0.00')

        

        # Calculate monthly fee from fee structures

        monthly_fee = Decimal('0.00')

        fee_structures = FeeStructure.objects.filter(

            level=self.student.current_level,

            academic_year=current_year

        )

        

        for fs in fee_structures:

            if fs.fee_type == 'MONTHLY':

                monthly_fee += fs.amount

        

        return monthly_fee

    

    def get_payment_month_display(self):

        """Return the month name for the payment month"""

        months = {

            1: _('January'),

            2: _('February'),

            3: _('March'),

            4: _('April'),

            5: _('May'),

            6: _('June'),

            7: _('July'),

            8: _('August'),

            9: _('September'),

            10: _('October'),

            11: _('November'),

            12: _('December'),

        }

        return months.get(self.payment_month, _('Unknown'))

    

    def generate_receipt_number(self):

        import secrets

        import string

        while True:

            receipt = f"REC-{timezone.now().strftime('%Y%m%d')}-{''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))}"

            if not Payment.objects.filter(receipt_number=receipt).exists():

                return receipt



class MonthlyPaymentObligation(models.Model):

    """Tracks monthly payment obligations for each student"""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='monthly_obligations')

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='monthly_obligations')

    month = models.PositiveIntegerField(help_text="Month (1-12)")

    year = models.PositiveIntegerField(help_text="Year")

    amount_required = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount required for this month")

    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, help_text="Amount paid for this month")

    is_paid = models.BooleanField(default=False, help_text="Whether this month has been paid")

    due_date = models.DateField(help_text="Due date for this month's payment")

    paid_date = models.DateField(null=True, blank=True, help_text="Date when payment was made")

    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='monthly_obligations', help_text="Payment that covers this month")

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    

    class Meta:

        unique_together = ['student', 'academic_year', 'month']

        ordering = ['-year', '-month']

        indexes = [

            models.Index(fields=['student', 'academic_year', 'month']),

            models.Index(fields=['is_paid', 'due_date']),

        ]

    

    def __str__(self):

        return f"{self.student.admission_number} - {self.get_month_display()} {self.year}"

    

    def get_month_display(self):

        """Return month name"""

        months = {

            1: 'January', 2: 'February', 3: 'March', 4: 'April',

            5: 'May', 6: 'June', 7: 'July', 8: 'August',

            9: 'September', 10: 'October', 11: 'November', 12: 'December'

        }

        return months.get(self.month, 'Unknown')

    

    @property

    def outstanding_amount(self):

        """Calculate outstanding amount for this month"""

        return self.amount_required - self.amount_paid

    

    @property

    def is_overdue(self):

        """Check if this month's payment is overdue"""

        from django.utils import timezone

        return not self.is_paid and self.due_date < timezone.now().date()





class FeeWaiver(models.Model):

    """Records fee waivers or discounts for students"""

    WAIVER_TYPES = (

        ('SCHOLARSHIP', _('Scholarship')),

        ('STAFF_CHILD', _('Staff Child')),

        ('FINANCIAL_AID', _('Financial Aid')),

        ('DISABILITY', _('Disability Support')),

        ('MERIT', _('Merit-Based')),

        ('OTHER', _('Other')),

    )

    

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='fee_waivers')

    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.CASCADE, related_name='waivers', null=True, blank=True)

    waiver_type = models.CharField(max_length=20, choices=WAIVER_TYPES)

    percentage = models.DecimalField(max_digits=5, decimal_places=2, help_text="Percentage discount (0-100)")

    fixed_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, help_text="Fixed amount discount")

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='fee_waivers')

    reason = models.TextField()

    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='approved_waivers')

    approved_date = models.DateTimeField(auto_now_add=True)

    is_active = models.BooleanField(default=True)

    

    class Meta:

        unique_together = ('student', 'fee_structure', 'academic_year', 'waiver_type')



    def __str__(self):

        return f"Waiver for {self.student.user.get_full_name()}: {self.percentage}% or ${self.fixed_amount}"



class FeeInvoice(models.Model):

    """Generates invoices for students"""

    STATUS_CHOICES = (

        ('DRAFT', _('Draft')),

        ('SENT', _('Sent')),

        ('PARTIALLY_PAID', _('Partially Paid')),

        ('PAID', _('Paid')),

        ('OVERDUE', _('Overdue')),

        ('CANCELLED', _('Cancelled')),

    )

    

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='fee_invoices')

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name='fee_invoices')

    term = models.CharField(max_length=10, choices=AcademicYear.TERM_CHOICES, default='TERM1')

    invoice_number = models.CharField(max_length=50, unique=True)

    issue_date = models.DateTimeField(auto_now_add=True)

    due_date = models.DateField()

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    waiver_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')

    notes = models.TextField(null=True, blank=True)

    

    class Meta:

        ordering = ['-issue_date']



    def __str__(self):

        return f"Invoice {self.invoice_number} - {self.student.user.get_full_name()}: ${self.total_amount}"



    def calculate_totals(self):

        """Calculate invoice totals based on fee structures and waivers"""

        from decimal import Decimal

        

        # Get applicable fee structures for student's level

        student_level = self.student.current_level

        fee_structures = FeeStructure.objects.filter(

            level=student_level,

            academic_year=self.academic_year

        )

        

        self.subtotal = sum(fs.amount for fs in fee_structures)

        

        # Calculate total waivers for this student

        total_waiver = Decimal('0.00')

        for waiver in FeeWaiver.objects.filter(

            student=self.student,

            academic_year=self.academic_year,

            is_active=True

        ):

            if waiver.fee_structure:

                # Specific fee waiver

                if waiver.percentage > 0:

                    total_waiver += (waiver.fee_structure.amount * waiver.percentage / 100)

                else:

                    total_waiver += waiver.fixed_amount

            else:

                # General waiver - apply to subtotal

                if waiver.percentage > 0:

                    total_waiver += (self.subtotal * waiver.percentage / 100)

                else:

                    total_waiver += waiver.fixed_amount

        

        self.waiver_amount = min(total_waiver, self.subtotal)

        self.total_amount = self.subtotal - self.waiver_amount

        

        # Update student finance record

        finance, created = Finance.objects.get_or_create(student=self.student)

        finance.total_fees_required = self.total_amount

        finance.total_fees_paid += self.amount  # Add this payment to total paid

        finance.balance_usd = finance.outstanding_balance

        finance.save()



class TransferRecord(models.Model):

    TRANSFER_TYPES = (

        ('INBOUND', _('Inbound')),

        ('OUTBOUND', _('Outbound')),

    )

    student = models.ForeignKey(Student, on_delete=models.CASCADE)

    transfer_type = models.CharField(max_length=20, choices=TRANSFER_TYPES)

    date = models.DateTimeField(auto_now_add=True)

    completed = models.BooleanField(default=False)

    notes = models.TextField(null=True, blank=True)



    def __str__(self):

        return f"{self.transfer_type} - {self.student} on {self.date}"



class SubjectAssignment(models.Model):

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'TEACHER'})

    level = models.ForeignKey(Level, on_delete=models.CASCADE)

    stream = models.ForeignKey(Stream, on_delete=models.CASCADE)

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, null=True, blank=True)

    term = models.CharField(max_length=10, choices=AcademicYear.TERM_CHOICES, default='TERM1', null=True, blank=True)

    

    # Grading Configuration

    has_assessments = models.BooleanField(default=False)

    has_monthly_exams = models.BooleanField(default=False)



    class Meta:

        unique_together = ('subject', 'level', 'stream', 'teacher', 'academic_year', 'term')



    def __str__(self):

        return f"{self.subject} by {self.teacher} in {self.stream.name} ({self.stream.get_shift_display()})"



class Timetable(models.Model):

    DAYS = (

        ('SAT', _('Saturday')), ('SUN', _('Sunday')), ('MON', _('Monday')), 

        ('TUE', _('Tuesday')), ('WED', _('Wednesday')),

    )

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE)

    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, blank=True)

    day = models.CharField(max_length=3, choices=DAYS)

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, null=True, blank=True)

    term = models.CharField(max_length=10, choices=AcademicYear.TERM_CHOICES, default='TERM1')



    class Meta:

        constraints = [

            models.UniqueConstraint(fields=['assignment', 'day', 'session', 'term'], name='unique_class_slot'),

            models.UniqueConstraint(fields=['classroom', 'day', 'session', 'term'], name='unique_classroom_lock'),

        ]



    def clean(self):

        # Rule 1: Teacher cannot be in 2 places at once (within the same academic year)

        teacher = self.assignment.teacher

        year = self.assignment.academic_year

        conflicting_slot = Timetable.objects.filter(

            assignment__teacher=teacher, 

            assignment__academic_year=year,

            term=self.term,

            day=self.day, 

            session=self.session

        ).exclude(pk=self.pk).first()

        

        if conflicting_slot:

            raise ValidationError(f"Teacher {teacher.get_full_name()} is already assigned to {conflicting_slot.assignment.stream.name} during {self.get_day_display()} ({self.session.name})")

        

        # Rule 2: 1 Class (Stream) cannot have 2 subjects at once (within the same academic year)

        stream = self.assignment.stream

        if Timetable.objects.filter(

            assignment__stream=stream, 

            assignment__academic_year=year,

            day=self.day, 

            session=self.session

        ).exclude(pk=self.pk).exists():

            raise ValidationError(f"Stream {stream} already has a subject assigned during {self.get_day_display()} {self.session}")



    def __str__(self):

        return f"{self.assignment} | {self.day} {self.session}"



class GradeScale(models.Model):

    """Configurable grading scale for the institution (managed by the Academic Registrar)."""

    letter = models.CharField(max_length=5, help_text=_("Grade letter, e.g. A+, A, B, etc."))

    min_score = models.DecimalField(max_digits=5, decimal_places=2, help_text=_("Minimum score (inclusive)"))

    max_score = models.DecimalField(max_digits=5, decimal_places=2, help_text=_("Maximum score (inclusive)"))

    remark = models.CharField(max_length=50, blank=True, help_text=_("e.g. Excellent, Good, Pass, Fail"))



    class Meta:

        ordering = ['-min_score']



    def __str__(self):

        return f"{self.letter} ({self.min_score} – {self.max_score})"



class Grade(models.Model):

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='grades')

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, null=True, blank=True)

    mid_term = models.DecimalField(max_digits=5, decimal_places=2, help_text=_("40% weight"), default=0)

    final_exam = models.DecimalField(max_digits=5, decimal_places=2, help_text=_("60% weight"), default=0)

    # Flags to show optional columns in grid

    has_assessments = models.BooleanField(default=False)

    has_monthly_exams = models.BooleanField(default=False)



    class Meta:

        unique_together = ('student', 'subject', 'academic_year')



    def clean(self):

        # User defined: Mid and Final must validate to 100% total coverage

        # Actually, the user says Mid and Final are mandatory (40/60).

        # We can implement a property for total score.

        pass



    @property

    def quizzes(self):

        from decimal import Decimal

        scores = AssessmentScore.objects.filter(

            student=self.student,

            assessment__assignment__subject=self.subject,

            assessment__assignment__academic_year=self.academic_year,

            assessment__type='QUIZ'

        ).aggregate(models.Sum('score'))['score__sum']

        return Decimal(str(scores)) if scores else Decimal('0.00')



    @property

    def assignments(self):

        from decimal import Decimal

        scores = AssessmentScore.objects.filter(

            student=self.student,

            assessment__assignment__subject=self.subject,

            assessment__assignment__academic_year=self.academic_year,

            assessment__type='ASSIGNMENT'

        ).aggregate(models.Sum('score'))['score__sum']

        return Decimal(str(scores)) if scores else Decimal('0.00')



    @property

    def monthly_exams(self):

        from decimal import Decimal

        scores = AssessmentScore.objects.filter(

            student=self.student,

            assessment__assignment__subject=self.subject,

            assessment__assignment__academic_year=self.academic_year,

            assessment__type='MONTHLY_EXAM'

        ).aggregate(models.Sum('score'))['score__sum']

        return Decimal(str(scores)) if scores else Decimal('0.00')



    @property

    def assessment_total(self):

        return self.quizzes + self.assignments



    @property

    def mid_term_score(self):

        from decimal import Decimal

        scores = AssessmentScore.objects.filter(

            student=self.student,

            assessment__assignment__subject=self.subject,

            assessment__assignment__academic_year=self.academic_year,

            assessment__type='MID_TERM'

        ).aggregate(models.Sum('score'))['score__sum']

        return Decimal(str(scores)) if scores else Decimal('0.00')



    @property

    def final_exam_score(self):

        from decimal import Decimal

        scores = AssessmentScore.objects.filter(

            student=self.student,

            assessment__assignment__subject=self.subject,

            assessment__assignment__academic_year=self.academic_year,

            assessment__type='FINAL_EXAM'

        ).aggregate(models.Sum('score'))['score__sum']

        return Decimal(str(scores)) if scores else Decimal('0.00')



    @property

    def total_score(self):

        from decimal import Decimal

        # Use dynamic scores if they exist, otherwise fallback to fixed fields

        mid = self.effective_mid_term

        final = self.effective_final_exam

        t = self.assessment_total or Decimal('0.00')

        month = self.monthly_exams or Decimal('0.00')

        return mid + final + t + month



    @property

    def effective_mid_term(self):

        from decimal import Decimal

        return self.mid_term_score if self.mid_term_score and self.mid_term_score > 0 else (self.mid_term or Decimal('0.00'))



    @property

    def effective_final_exam(self):

        from decimal import Decimal

        return self.final_exam_score if self.final_exam_score and self.final_exam_score > 0 else (self.final_exam or Decimal('0.00'))



    def __str__(self):

        return f"{self.student.user.get_full_name()} - {self.subject.name}: {self.total_score}"



class Attendance(models.Model):

    STATUS_CHOICES = (

        ('PRESENT', _('Present')),

        ('ABSENT', _('Absent')),

        ('LATE', _('Late')),

    )

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_records')

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE)

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, null=True, blank=True)

    date = models.DateField()

    term = models.CharField(max_length=10, choices=AcademicYear.TERM_CHOICES, default='TERM1')

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PRESENT')



    class Meta:

        unique_together = ('student', 'assignment', 'date', 'session', 'term')



    def __str__(self):

        return f"{self.student.admission_number} - {self.date} - {self.status}"



class AttendanceLockOverride(models.Model):

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE)

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE)

    date = models.DateField()

    unlocked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    unlocked_at = models.DateTimeField(auto_now_add=True)

    

    class Meta:

        unique_together = ('assignment', 'session', 'date')



    def __str__(self):

        return f"Override for {self.assignment} on {self.date} ({self.session.name})"



class Assessment(models.Model):

    TYPE_CHOICES = (

        ('QUIZ', _('Quiz')),

        ('ASSIGNMENT', _('Assignment')),

        ('MONTHLY_EXAM', _('Monthly Exam')),

        ('MID_TERM', _('Mid-Term Exam')),

        ('FINAL_EXAM', _('Final Exam')),

    )

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE, related_name='assessments')

    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='QUIZ')

    name = models.CharField(max_length=150, help_text=_("e.g. Quiz 1, Chapter 3 Assignment"))

    description = models.TextField(help_text=_("Compulsory detailed description of the assessment."))

    max_marks = models.DecimalField(max_digits=5, decimal_places=2, default=10.00)

    due_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self._original_max_marks = self.max_marks



    def save(self, *args, **kwargs):

        is_new = self.pk is None

        old_max = self._original_max_marks

        new_max = self.max_marks

        

        super().save(*args, **kwargs)

        

        # Rescale scores if max_marks changed on an existing assessment

        if not is_new and old_max != new_max and old_max > 0:

            from decimal import Decimal

            scaling_factor = Decimal(str(new_max)) / Decimal(str(old_max))

            

            # Simple proportional rescaling: new_score = old_score * (new_max / old_max)

            scores = self.scores.all()

            for score_obj in scores:

                if score_obj.score is not None:

                    # Maintain the same percentage

                    score_obj.score = (Decimal(str(score_obj.score)) * scaling_factor).quantize(Decimal('0.01'))

                    score_obj.save()

            

            # Update original for next save in same instance

            self._original_max_marks = new_max



    class Meta:

        ordering = ['-created_at']



    def __str__(self):

        return f"{self.name} - {self.assignment.subject.name} ({self.assignment.stream.name})"



class AssessmentScore(models.Model):

    student = models.ForeignKey(Student, on_delete=models.CASCADE)

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='scores')

    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    graded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    graded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    

    class Meta:

        unique_together = ('student', 'assessment')



    def __str__(self):

        return f"{self.student.user.get_full_name()} - {self.assessment.name}: {self.score or 0}/{self.assessment.max_marks}"



class TeacherPerformance(models.Model):

    """Tracks teacher performance metrics for academic registrar evaluation"""

    PERFORMANCE_STATUS = (

        ('EXCELLENT', _('Excellent')),

        ('VERY_GOOD', _('Very Good')),

        ('GOOD', _('Good')),

        ('POOR', _('Poor')),

        ('BAD', _('Bad')),

    )

    

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'TEACHER'})

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE)

    term = models.CharField(max_length=10, choices=AcademicYear.TERM_CHOICES, default='TERM1')

    

    # Attendance Performance Metrics

    total_sessions = models.PositiveIntegerField(default=0)

    attendance_taken_sessions = models.PositiveIntegerField(default=0)

    attendance_compliance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    avg_attendance_time_minutes = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    

    # System Usage Metrics

    total_logins = models.PositiveIntegerField(default=0)

    last_login = models.DateTimeField(null=True, blank=True)

    avg_daily_usage_minutes = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    

    # Academic Performance Metrics

    assessments_created = models.PositiveIntegerField(default=0)

    grades_submitted = models.PositiveIntegerField(default=0)

    grade_submission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    

    # Overall Performance

    overall_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    performance_status = models.CharField(max_length=20, choices=PERFORMANCE_STATUS, default='GOOD')

    evaluation_date = models.DateTimeField(auto_now_add=True)

    notes = models.TextField(blank=True, null=True)

    

    class Meta:

        unique_together = ('teacher', 'academic_year', 'term')

        ordering = ['-academic_year', '-term', '-overall_score']

    

    def __str__(self):

        return f"{self.teacher.get_full_name()} - {self.academic_year.name} {self.term}: {self.performance_status}"



class TeacherActivityLog(models.Model):

    """Logs teacher activities for performance tracking"""

    ACTIVITY_TYPES = (

        ('LOGIN', _('Login')),

        ('LOGOUT', _('Logout')),

        ('ATTENDANCE_TAKEN', _('Attendance Taken')),

        ('ASSESSMENT_CREATED', _('Assessment Created')),

        ('GRADES_SUBMITTED', _('Grades Submitted')),

        ('TIMETABLE_VIEWED', _('Timetable Viewed')),

        ('STUDENT_RECORDS_VIEWED', _('Student Records Viewed')),

        ('REPORTS_GENERATED', _('Reports Generated')),

    )

    

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'TEACHER'})

    activity_type = models.CharField(max_length=30, choices=ACTIVITY_TYPES)

    timestamp = models.DateTimeField(auto_now_add=True)

    session_id = models.CharField(max_length=100, blank=True, null=True)

    ip_address = models.GenericIPAddressField(null=True, blank=True)

    user_agent = models.TextField(blank=True, null=True)

    duration_minutes = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    

    class Meta:

        ordering = ['-timestamp']

        indexes = [

            models.Index(fields=['teacher', 'timestamp']),

            models.Index(fields=['activity_type', 'timestamp']),

        ]

    

    def __str__(self):

        return f"{self.teacher.get_full_name()} - {self.activity_type} at {self.timestamp}"



class TeacherAttendanceSession(models.Model):

    """Tracks individual attendance taking sessions for performance metrics"""

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'TEACHER'})

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE)

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE)

    date = models.DateField()

    start_time = models.DateTimeField(null=True, blank=True)

    end_time = models.DateTimeField(null=True, blank=True)

    duration_minutes = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    students_marked = models.PositiveIntegerField(default=0)

    total_students = models.PositiveIntegerField(default=0)

    completion_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)

    

    class Meta:

        unique_together = ('teacher', 'assignment', 'session', 'date')

        ordering = ['-date', '-start_time']

    

    def __str__(self):

        return f"{self.teacher.get_full_name()} - {self.assignment.subject.name} on {self.date}"

    

    def calculate_performance_score(self):

        """Calculate overall performance score based on various metrics"""

        from decimal import Decimal

        

        # Attendance compliance weight (40%)

        attendance_score = Decimal(str(self.attendance_compliance_rate)) * Decimal('0.4')

        

        # System usage weight (20%)

        usage_score = min(Decimal('100.00'), Decimal(str(self.avg_daily_usage_minutes)) * Decimal('2')) * Decimal('0.2')

        

        # Academic activities weight (30%)

        academic_score = Decimal(str(self.grade_submission_rate)) * Decimal('0.3')

        

        # Timeliness weight (10%) - based on average attendance time

        timeliness_score = max(Decimal('0.00'), Decimal('100.00') - Decimal(str(self.avg_attendance_time_minutes))) * Decimal('0.1')

        

        total_score = attendance_score + usage_score + academic_score + timeliness_score

        return min(Decimal('100.00'), total_score)

    

    def update_performance_status(self):

        """Update performance status based on overall score"""

        score = self.overall_score

        

        if score >= 90:

            self.performance_status = 'EXCELLENT'

        elif score >= 80:

            self.performance_status = 'VERY_GOOD'

        elif score >= 70:

            self.performance_status = 'GOOD'

        elif score >= 50:

            self.performance_status = 'POOR'

        else:

            self.performance_status = 'BAD'

    

    def save(self, *args, **kwargs):

        # Calculate and update performance metrics before saving

        self.overall_score = self.calculate_performance_score()

        self.update_performance_status()

        super().save(*args, **kwargs)

    

    @classmethod

    def generate_performance_report(cls, academic_year, term=None):

        """Generate performance report for all teachers in a given academic year/term"""

        queryset = cls.objects.filter(academic_year=academic_year)

        if term:

            queryset = queryset.filter(term=term)

        

        return queryset.select_related('teacher', 'academic_year').order_by('-overall_score')

class UnlockRequest(models.Model):

    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name='unlock_requests')

    assignment = models.ForeignKey(SubjectAssignment, on_delete=models.CASCADE)

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE)

    date = models.DateField()

    created_at = models.DateTimeField(auto_now_add=True)

    is_resolved = models.BooleanField(default=False)

    resolved_at = models.DateTimeField(null=True, blank=True)



    class Meta:

        unique_together = ('teacher', 'assignment', 'session', 'date')



    def __str__(self):

        return f"Unlock request by {self.teacher.username} for {self.assignment.subject.name} on {self.date}"


# Transportation Management Models

class Vehicle(models.Model):
    """Represents a school transportation vehicle"""
    
    VEHICLE_TYPES = (
        ('BUS', _('School Bus')),
        ('VAN', _('Van')),
        ('MINIBUS', _('Minibus')),
        ('CAR', _('Car')),
        ('OTHER', _('Other')),
    )
    
    STATUS_CHOICES = (
        ('ACTIVE', _('Active')),
        ('MAINTENANCE', _('Under Maintenance')),
        ('RETIRED', _('Retired')),
        ('OUT_OF_SERVICE', _('Out of Service')),
    )
    
    name = models.CharField(max_length=100, unique=True, help_text=_("Vehicle name/identifier"))
    vehicle_type = models.CharField(max_length=20, choices=VEHICLE_TYPES, default='BUS')
    license_plate = models.CharField(max_length=20, unique=True, help_text=_("Vehicle license plate number"))
    capacity = models.PositiveIntegerField(help_text=_("Number of students the vehicle can carry"))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    
    # Driver and salary information
    driver_name = models.CharField(max_length=100, help_text=_("Driver's full name"))
    driver_salary = models.DecimalField(max_digits=10, decimal_places=2, help_text=_("Monthly driver salary"))
    driver_phone = models.CharField(max_length=20, help_text=_("Driver's contact number"))
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = _("Vehicle")
        verbose_name_plural = _("Vehicles")
    
    def __str__(self):
        return f"{self.name} ({self.get_vehicle_type_display()}) - {self.license_plate}"
    
    @property
    def current_students_count(self):
        """Get the number of students currently assigned to this vehicle"""
        return self.routes.aggregate(
            total_students=models.Count('student_transportations', filter=models.Q(student_transportations__is_active=True))
        )['total_students'] or 0
    
    @property
    def available_seats(self):
        """Get the number of available seats"""
        return max(0, self.capacity - self.current_students_count)
    
    @property
    def is_full(self):
        """Check if the vehicle is at full capacity"""
        return self.current_students_count >= self.capacity
    
    @property
    def monthly_transport_cost(self):
        """Get the total monthly cost for this vehicle (driver salary)"""
        return self.driver_salary


class Route(models.Model):
    """Represents a transportation route"""
    
    SHIFT_CHOICES = (
        ('MORNING', _('Morning')),
        ('AFTERNOON', _('Afternoon')),
        ('BOTH', _('Both Shifts')),
    )
    
    name = models.CharField(max_length=100, help_text=_("Route name/identifier"))
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name='routes')
    
    # Route details
    start_location = models.CharField(max_length=200, help_text=_("Starting location"))
    end_location = models.CharField(max_length=200, help_text=_("End location (usually school)"))
    major_stops = models.TextField(help_text=_("Major stops along the route (comma-separated)"))
    
    # Schedule
    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='BOTH')
    morning_departure_time = models.TimeField(null=True, blank=True, help_text=_("Morning departure time"))
    afternoon_departure_time = models.TimeField(null=True, blank=True, help_text=_("Afternoon departure time"))
    
    # Status
    is_active = models.BooleanField(default=True, help_text=_("Whether this route is currently active"))
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = _("Route")
        verbose_name_plural = _("Routes")
    
    def __str__(self):
        return f"{self.name} - {self.start_location} to {self.end_location}"
    
    @property
    def current_students_count(self):
        """Get the number of students currently assigned to this route"""
        return self.student_transportations.filter(is_active=True).count()
    
    @property
    def available_seats(self):
        """Get the number of available seats on this route"""
        return max(0, self.vehicle.capacity - self.current_students_count)
    
    @property
    def is_full(self):
        """Check if the route is at full capacity"""
        return self.current_students_count >= self.vehicle.capacity


class StudentTransportation(models.Model):
    """Represents a student's transportation assignment"""
    
    SERVICE_CHOICES = (
        ('NONE', _('No Transportation')),
        ('MORNING_ONLY', _('Morning Only')),
        ('AFTERNOON_ONLY', _('Afternoon Only')),
        ('BOTH_WAYS', _('Both Ways')),
    )
    
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='transportation')
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name='student_transportations')
    service_type = models.CharField(max_length=20, choices=SERVICE_CHOICES, default='BOTH_WAYS')
    
    # Pickup and drop-off details
    pickup_location = models.CharField(max_length=200, help_text=_("Student's pickup location"))
    dropoff_location = models.CharField(max_length=200, help_text=_("Student's drop-off location"))
    
    # Status
    is_active = models.BooleanField(default=True, help_text=_("Whether this transportation service is active"))
    start_date = models.DateField(help_text=_("Date when transportation service starts"))
    
    # Parent contact
    parent_contact_for_transport = models.CharField(max_length=20, help_text=_("Parent contact for transportation matters"))
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('student', 'route', 'start_date')
        ordering = ['route__name', 'student__user__last_name']
        verbose_name = _("Student Transportation")
        verbose_name_plural = _("Student Transportation")
    
    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.route.name}"
    
    @property
    def is_currently_active(self):
        """Check if transportation is currently active based on dates"""
        from django.utils import timezone
        today = timezone.now().date()
        return (self.is_active and 
                self.start_date <= today)
    
    def clean(self):
        """Validate that the route has available capacity"""
        if self.route and self.is_active:
            if self.route.is_full:
                from django.core.exceptions import ValidationError
                raise ValidationError(_('This route is already at full capacity'))
        super().clean()

