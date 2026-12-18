import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Finance
from decimal import Decimal

# Update some students to demonstrate different fee categories
students_to_update = [
    (1005, 'HALF_SCHOLAR', False),  # Half scholar - pays 50% of fees
    (1006, 'TUITION_ONLY', False),  # Tuition only - pays tuition only
    (1007, 'BUS_ONLY', False),      # Bus only - pays bus only  
    (1008, 'FREE', False),          # Free category - pays nothing
]

for student_id, category, is_free in students_to_update:
    try:
        student = Student.objects.get(admission_number=student_id)
        finance = student.finance
        finance.fee_category = category
        finance.is_free_student = is_free
        finance.save()
        
        print(f'Student {student_id}: Updated to {category}, Monthly Fee=${finance.calculate_monthly_fee()}')
    except Exception as e:
        print(f'Student {student_id}: Error - {e}')

print('\nFee Category Summary:')
print('1000: FREE (Free Student) - $0')
print('1001: FULL - $40 (Tuition $25 + Bus $15)')
print('1002: FULL - $25 (Tuition only, no bus)')
print('1005: HALF_SCHOLAR - $20 (50% of $40)')
print('1006: TUITION_ONLY - $25 (Tuition only)')
print('1007: BUS_ONLY - $15 (Bus only)')
print('1008: FREE - $0 (Free category)')
