from django.core.management.base import BaseCommand
from django.utils import timezone
from decimal import Decimal
from core.models import FeeStructure, Level, AcademicYear, Student, Finance
from django.db import transaction

class Command(BaseCommand):
    help = 'Set up monthly fee structures for all levels and assign students to fee categories'

    def add_arguments(self, parser):
        parser.add_argument('--academic-year', type=str, help='Academic year name (e.g., 2025-2026)')
        parser.add_argument('--tuition-fee', type=float, help='Monthly tuition fee amount')
        parser.add_argument('--bus-fee', type=float, help='Monthly bus fee amount')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be done without making changes')

    def handle(self, *args, **options):
        academic_year_name = options.get('academic_year')
        tuition_fee = options.get('tuition_fee', 50.00)  # Default values
        bus_fee = options.get('bus_fee', 20.00)
        dry_run = options.get('dry_run', False)

        if not academic_year_name:
            self.stdout.write(self.style.ERROR('Please provide an academic year name'))
            return

        try:
            academic_year = AcademicYear.objects.get(name=academic_year_name)
        except AcademicYear.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'Academic year "{academic_year_name}" not found'))
            return

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No changes will be made'))

        with transaction.atomic():
            # Create monthly fee structures for each level
            levels = Level.objects.all()
            created_structures = []
            updated_students = []

            for level in levels:
                # Create tuition fee structure
                tuition_structure, created = FeeStructure.objects.get_or_create(
                    name=f'Monthly Tuition - {level.name}',
                    fee_type='MONTHLY',
                    level=level,
                    academic_year=academic_year,
                    defaults={
                        'amount': Decimal(str(tuition_fee)),
                        'description': f'Monthly tuition fee for {level.name} students',
                        'is_mandatory': True
                    }
                )
                if created:
                    created_structures.append(f'Tuition: {level.name} - ${tuition_fee}')

                # Create bus fee structure
                bus_structure, created = FeeStructure.objects.get_or_create(
                    name=f'Monthly Bus - {level.name}',
                    fee_type='BUS',
                    level=level,
                    academic_year=academic_year,
                    defaults={
                        'amount': Decimal(str(bus_fee)),
                        'description': f'Monthly bus fee for {level.name} students',
                        'is_mandatory': False
                    }
                )
                if created:
                    created_structures.append(f'Bus: {level.name} - ${bus_fee}')

            # Update student finance records
            students = Student.objects.filter(status='ACTIVE', current_level__isnull=False)
            
            for student in students:
                finance, created = Finance.objects.get_or_create(
                    student=student,
                    defaults={
                        'monthly_tuition_fee': Decimal(str(tuition_fee)),
                        'monthly_bus_fee': Decimal(str(bus_fee)),
                    }
                )
                
                # Update fee amounts
                finance.monthly_tuition_fee = Decimal(str(tuition_fee))
                finance.monthly_bus_fee = Decimal(str(bus_fee))
                
                # Set fee category based on student's bus preference
                if student.bus_preference == 'NONE':
                    finance.fee_category = 'TUITION_ONLY'
                elif student.bus_preference == 'MONTHLY':
                    finance.fee_category = 'FULL'
                elif student.bus_preference == 'ONE_WAY':
                    finance.fee_category = 'TUITION_ONLY'  # One way handled separately
                else:
                    finance.fee_category = 'FULL'  # Default
                
                if not dry_run:
                    finance.save()
                
                updated_students.append(f'{student.admission_number} - {finance.get_fee_category_display()}')

            # Report results
            self.stdout.write(self.style.SUCCESS(f'Setup completed for academic year {academic_year_name}'))
            self.stdout.write(f'Created {len(created_structures)} fee structures:')
            for structure in created_structures:
                self.stdout.write(f'  - {structure}')
            
            self.stdout.write(f'Updated {len(updated_students)} student finance records:')
            for student in updated_students:
                self.stdout.write(f'  - {student}')

            if not dry_run:
                self.stdout.write(self.style.SUCCESS('Monthly fee setup completed successfully!'))
            else:
                self.stdout.write(self.style.WARNING('Dry run completed. Use without --dry-run to apply changes.'))

    def suggest_fee_categories(self):
        """Provide guidance on fee categorization"""
        self.stdout.write('\nFee Categories Guide:')
        self.stdout.write('1. FULL - Students paying both tuition and bus fees')
        self.stdout.write('2. TUITION_ONLY - Students paying only tuition (no bus)')
        self.stdout.write('3. BUS_ONLY - Students paying only bus fees')
        self.stdout.write('4. HALF_SCHOLAR - Students paying 50% of total fees')
        self.stdout.write('5. FREE - Students with full scholarship/staff children')
        
        self.stdout.write('\nBus Preferences:')
        self.stdout.write('1. NONE - Student does not use bus service')
        self.stdout.write('2. MONTHLY - Student uses monthly bus service')
        self.stdout.write('3. ONE_WAY - Student uses one-way bus service')
