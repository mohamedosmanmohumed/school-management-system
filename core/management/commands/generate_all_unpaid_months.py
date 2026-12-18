from django.core.management.base import BaseCommand
from django.utils import timezone
from decimal import Decimal
from datetime import date, timedelta
from core.models import Student, AcademicYear, MonthlyPaymentObligation, FeeStructure, Finance
from django.db import models

class Command(BaseCommand):
    help = 'Generate unpaid months for all students since academic year started'

    def add_arguments(self, parser):
        parser.add_argument(
            '--academic-year',
            type=int,
            help='Academic year ID (optional, defaults to current active year)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be created without actually creating',
        )

    def handle(self, *args, **options):
        # Get academic year
        academic_year_id = options.get('academic_year')
        if academic_year_id:
            current_academic_year = AcademicYear.objects.get(id=academic_year_id)
        else:
            current_academic_year = AcademicYear.objects.filter(is_active=True).first()
        
        if not current_academic_year:
            self.stdout.write(self.style.ERROR("No academic year found"))
            return

        self.stdout.write(f"Generating unpaid months for academic year: {current_academic_year.name}")
        
        # Get all active students
        students = Student.objects.filter(status='ACTIVE')
        
        created_count = 0
        updated_count = 0
        finance_updated_count = 0
        skipped_count = 0

        for student in students:
            student_created, student_updated, student_skipped = self.generate_student_obligations(
                student, current_academic_year, options.get('dry_run', False)
            )
            created_count += student_created
            updated_count += student_updated
            skipped_count += student_skipped
            
            # Update finance record
            if not options.get('dry_run', False):
                self.update_student_finance(student, current_academic_year)
                finance_updated_count += 1

        if options.get('dry-run', False):
            self.stdout.write(self.style.SUCCESS(
                f"DRY RUN: Would create {created_count} obligations, update {updated_count}, skip {skipped_count}"
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"Completed: {created_count} created, {updated_count} updated, "
                f"{finance_updated_count} finance records updated, {skipped_count} skipped"
            ))

    def generate_student_obligations(self, student, academic_year, dry_run=False):
        """Generate obligations for a student for all months since academic year started"""
        created_count = 0
        updated_count = 0
        skipped_count = 0
        
        # Get academic year start and end dates
        start_date = academic_year.start_date
        end_date = academic_year.end_date or date(2026, 12, 31)  # Default end if None
        
        # Calculate all months from start to current date
        current_date = timezone.now().date()
        month_iterator = date(start_date.year, start_date.month, 1)
        
        while month_iterator <= current_date and month_iterator <= end_date:
            year = month_iterator.year
            month = month_iterator.month
            
            # Check if obligation already exists
            existing = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=academic_year,
                month=month,
                year=year
            ).first()
            
            # Check if student has already paid for this month
            has_paid = self.check_month_paid(student, month, year)
            
            if has_paid:
                # Skip months that are already paid
                skipped_count += 1
                if not dry_run:
                    self.stdout.write(f"  Skipped {student.admission_number} - {month}/{year} (already paid)")
            elif existing:
                # Update existing obligation if needed
                monthly_fee = self.get_monthly_fee(student, academic_year)
                if existing.amount_required != monthly_fee:
                    existing.amount_required = monthly_fee
                    existing.save()
                    updated_count += 1
                    if not dry_run:
                        self.stdout.write(f"  Updated {student.admission_number} - {month}/{year} - ${monthly_fee}")
                else:
                    skipped_count += 1
            else:
                # Create new obligation for unpaid month
                monthly_fee = self.get_monthly_fee(student, academic_year)
                
                if monthly_fee > 0:
                    if not dry_run:
                        obligation = MonthlyPaymentObligation.objects.create(
                            student=student,
                            academic_year=academic_year,
                            month=month,
                            year=year,
                            amount_required=monthly_fee,
                            amount_paid=Decimal('0.00'),
                            is_paid=False,
                            due_date=date(year, month, 5),  # Due on 5th of each month
                        )
                        created_count += 1
                        self.stdout.write(f"  Created {student.admission_number} - {month}/{year} - ${monthly_fee}")
                    else:
                        created_count += 1
                else:
                    skipped_count += 1
            
            # Move to next month
            if month_iterator.month == 12:
                month_iterator = date(month_iterator.year + 1, 1, 1)
            else:
                month_iterator = date(month_iterator.year, month_iterator.month + 1, 1)
        
        return created_count, updated_count, skipped_count

    def check_month_paid(self, student, month, year):
        """Check if student has paid for a specific month"""
        from core.models import Payment
        return Payment.objects.filter(
            student=student,
            payment_month=month,
            payment_year=year
        ).exists()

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
            
        except Finance.DoesNotExist:
            self.stdout.write(f"  No finance record for {student.admission_number}")
        except Exception as e:
            self.stdout.write(f"  Error updating finance for {student.admission_number}: {e}")

    def get_monthly_fee(self, student, academic_year):
        """Calculate monthly fee amount for a student based on their fee category"""
        try:
            finance = student.finance
            
            # Use the student's fee category to calculate monthly fee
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
