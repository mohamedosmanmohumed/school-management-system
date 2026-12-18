from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import Finance

class Command(BaseCommand):
    help = 'Manually trigger free status change adjustments for testing'

    def add_arguments(self, parser):
        parser.add_argument('--student-id', type=int, help='Student ID to test with')
        parser.add_argument('--all', action='store_true', help='Process all students with free status changes')

    def handle(self, *args, **options):
        if options['student_id']:
            self.process_student(options['student_id'])
        elif options['all']:
            self.process_all()
        else:
            self.stdout.write(self.style.ERROR("Please provide --student-id or --all"))

    def process_student(self, student_id):
        """Process a single student"""
        try:
            from core.models import Student
            student = Student.objects.get(id=student_id)
            finance = student.finance
            
            if finance.free_status_changed_date:
                self.stdout.write(f"Processing {student.admission_number} - Free status changed on: {finance.free_status_changed_date}")
                finance.adjust_obligations_for_status_change()
                self.stdout.write(self.style.SUCCESS(f"Adjusted obligations for {student.admission_number}"))
            else:
                self.stdout.write(f"No free status change recorded for {student.admission_number}")
                
        except Student.DoesNotExist:
            self.stdout.write(self.style.ERROR(f"Student {student_id} not found"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error processing student {student_id}: {e}"))

    def process_all(self):
        """Process all students with free status changes"""
        finances = Finance.objects.exclude(free_status_changed_date__isnull=True)
        
        for finance in finances:
            try:
                self.stdout.write(f"Processing {finance.student.admission_number} - Status: {'Free' if finance.is_free_student else 'Paying'} - Changed: {finance.free_status_changed_date}")
                finance.adjust_obligations_for_status_change()
                self.stdout.write(self.style.SUCCESS(f"✓ Adjusted obligations for {finance.student.admission_number}"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"✗ Error processing {finance.student.admission_number}: {e}"))
