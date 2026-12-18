from django.core.management.base import BaseCommand
from django.utils import timezone
from decimal import Decimal
from datetime import date, timedelta
from core.models import Student, AcademicYear, MonthlyPaymentObligation, FeeStructure

class Command(BaseCommand):
    help = 'Generate monthly payment obligations for all students'

    def add_arguments(self, parser):
        parser.add_argument(
            '--month',
            type=int,
            help='Month to generate obligations for (1-12). Default: current month',
        )
        parser.add_argument(
            '--year',
            type=int,
            help='Year to generate obligations for. Default: current year',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be created without actually creating obligations',
        )

    def handle(self, *args, **options):
        # Get current month/year if not specified
        now = timezone.now().date()
        month = options.get('month', now.month)
        year = options.get('year', now.year)
        dry_run = options.get('dry_run', False)

        self.stdout.write(f"Generating obligations for {month}/{year}...")
        
        # Get current academic year
        current_year = AcademicYear.objects.filter(is_active=True).first()
        if not current_year:
            self.stdout.write(self.style.ERROR("No active academic year found"))
            return

        # Get all active students
        students = Student.objects.filter(status='ACTIVE')
        
        created_count = 0
        updated_count = 0
        skipped_count = 0

        for student in students:
            # Check if obligation already exists
            existing = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=current_year,
                month=month,
                year=year
            ).first()

            if existing:
                skipped_count += 1
                if not dry_run:
                    self.stdout.write(f"  Skipping {student.admission_number} - obligation already exists")
                continue

            # Calculate monthly fee amount
            monthly_fee = self.get_monthly_fee(student, current_year)
            
            if monthly_fee <= 0:
                skipped_count += 1
                self.stdout.write(f"  Skipping {student.admission_number} - no monthly fee required")
                continue

            # Create obligation
            if not dry_run:
                obligation = MonthlyPaymentObligation.objects.create(
                    student=student,
                    academic_year=current_year,
                    month=month,
                    year=year,
                    amount_required=monthly_fee,
                    amount_paid=Decimal('0.00'),
                    is_paid=False,
                    due_date=date(year, month, 5),  # Due on 5th of each month
                )
                created_count += 1
                self.stdout.write(f"  Created obligation for {student.admission_number} - ${monthly_fee}")
            else:
                created_count += 1
                self.stdout.write(f"  Would create obligation for {student.admission_number} - ${monthly_fee}")

        if dry_run:
            self.stdout.write(self.style.SUCCESS(f"DRY RUN: Would create {created_count} obligations, skip {skipped_count}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Created {created_count} obligations, skipped {skipped_count}"))

    def get_monthly_fee(self, student, academic_year):
        """Calculate monthly fee amount for a student"""
        monthly_fee = Decimal('0.00')
        fee_structures = FeeStructure.objects.filter(
            level=student.current_level,
            academic_year=academic_year
        )
        
        for fs in fee_structures:
            if fs.fee_type == 'MONTHLY':
                monthly_fee += fs.amount
        
        return monthly_fee
