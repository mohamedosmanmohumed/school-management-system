#!/usr/bin/env python
import os, sys, django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student
student = Student.objects.get(admission_number='1001')
print(f'Student 1001: {student.user.get_full_name()}')
print(f'Current fee status: {"Free" if student.finance.is_free_student else "Paying"}')
print(f'Unpaid months: {len(student.unpaid_months)}')
for month in student.unpaid_months:
    print(f'  {month["month_name"]} {month["year"]}: ${month["outstanding_amount"]:.2f}')
print(f'Outstanding Balance: ${student.finance.outstanding_balance:.2f}')
