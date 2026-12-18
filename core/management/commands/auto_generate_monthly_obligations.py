from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import models
from decimal import Decimal
from datetime import date, timedelta
from core.models import Student, AcademicYear, MonthlyPaymentObligation, FeeStructure, Finance

class Command(BaseCommand):
    help = 'Automatically generate monthly obligations and update finance records for the current month'

    def handle(self, *args, **options):
        now = timezone.now().date()
        current_month = now.month
        current_year = now.year
        
        self.stdout.write(f"Auto-generating obligations for {current_month}/{current_year}...")
        
        # Get current academic year
        current_academic_year = AcademicYear.objects.filter(is_active=True).first()
        if not current_academic_year:
            self.stdout.write(self.style.ERROR("No active academic year found"))
            return

        # Get all active students
        students = Student.objects.filter(status='ACTIVE')
        
        created_count = 0
        updated_count = 0
        finance_updated_count = 0
        skipped_count = 0

        for student in students:
            # Check if obligation already exists for current month
            existing = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=current_academic_year,
                month=current_month,
                year=current_year
            ).first()

            if existing:
                # Update existing obligation if needed
                monthly_fee = self.get_monthly_fee(student, current_academic_year, current_month, current_year)
                if existing.amount_required != monthly_fee:
                    existing.amount_required = monthly_fee
                    existing.save()
                    updated_count += 1
                    self.stdout.write(f"  Updated obligation for {student.admission_number} - ${monthly_fee}")
                else:
                    skipped_count += 1
            else:
                # Create new obligation
                monthly_fee = self.get_monthly_fee(student, current_academic_year, current_month, current_year)
                
                if monthly_fee > 0:
                    obligation = MonthlyPaymentObligation.objects.create(
                        student=student,
                        academic_year=current_academic_year,
                        month=current_month,
                        year=current_year,
                        amount_required=monthly_fee,
                        amount_paid=Decimal('0.00'),
                        is_paid=False,
                        due_date=date(current_year, current_month, 5),  # Due on 5th of each month
                    )
                    created_count += 1
                    self.stdout.write(f"  Created obligation for {student.admission_number} - ${monthly_fee}")
                else:
                    skipped_count += 1

            # Update student finance record with new required amounts
            self.update_student_finance(student, current_academic_year)
            finance_updated_count += 1

        self.stdout.write(self.style.SUCCESS(
            f"Completed: {created_count} created, {updated_count} updated, {finance_updated_count} finance records updated, {skipped_count} skipped"
        ))

    def update_student_finance(self, student, academic_year):
        """Update student's finance record with total required fees"""
        try:
            finance = student.finance
            
            # Calculate total required fees from all obligations
            total_required = Decimal('0.00')
            obligations = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=academic_year
            )
            
            for obligation in obligations:
                total_required += obligation.amount_required
            
            # Calculate total paid from all payments
            from core.models import Payment
            total_paid = Payment.objects.filter(student=student).aggregate(
                total=models.Sum('amount')
            )['total'] or Decimal('0.00')
            
            # Update finance record
            finance.total_fees_required = total_required
            finance.total_fees_paid = total_paid
            finance.balance_usd = max(Decimal('0.00'), total_required - total_paid)
            finance.save()
            
            self.stdout.write(f"  Updated finance for {student.admission_number} - Required: ${total_required}, Paid: ${total_paid}")
            
        except Finance.DoesNotExist:
            self.stdout.write(f"  No finance record for {student.admission_number}")
        except Exception as e:
            self.stdout.write(f"  Error updating finance for {student.admission_number}: {e}")

    def get_monthly_fee(self, student, academic_year, current_month, current_year):
        """Calculate monthly fee amount for a student based on their fee category and free status"""
        try:
            finance = student.finance
            
            # Check if student has free status change date and if current month is after that date
            current_date = date(current_year, current_month, 1)
            
            # If student became free and this month is after the change date, no fee
            if (finance.is_free_student and 
                finance.free_status_changed_date and 
                current_date >= finance.free_status_changed_date):
                return Decimal('0.00')
            
            # If student became paying and this month is after the change date, calculate fee
            if (not finance.is_free_student and 
                finance.free_status_changed_date and 
                current_date >= finance.free_status_changed_date):
                monthly_fee = finance.calculate_monthly_fee()
                return Decimal(str(monthly_fee))
            
            # Use student's fee category to calculate monthly fee
            monthly_fee = finance.calculate_monthly_fee()
            
            # Convert back to Decimal for consistency
            return Decimal(str(monthly_fee))
            
        except Finance.DoesNotExist:
            # Fallback to fee structure calculation if no finance record
            monthly_fee = Decimal('0.00')
            fee_structures = FeeStructure.objects.filter(
                level=student.current_level,
                academic_year=academic_year
            )
            
            for fs in fee_structures:
                if fs.fee_type == 'MONTHLY':
                    monthly_fee += fs.amount
            
            return monthly_fee
