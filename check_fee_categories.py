import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Finance

students = [1000, 1001, 1002, 1003, 1004]
for student_id in students:
    try:
        student = Student.objects.get(admission_number=student_id)
        finance = student.finance
        print(f'Student {student_id}: Category={finance.fee_category}, Free={finance.is_free_student}, Monthly Fee=${finance.calculate_monthly_fee()}')
        print(f'  Tuition: ${finance.monthly_tuition_fee}, Bus: ${finance.monthly_bus_fee}')
    except Exception as e:
        print(f'Student {student_id}: Error - {e}')
