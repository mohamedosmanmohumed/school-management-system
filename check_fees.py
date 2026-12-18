#!/usr/bin/env python
import os
import sys
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, FeeStructure, Finance
from decimal import Decimal

def check_fee_structures():
    try:
        # Get student 1001
        student = Student.objects.get(admission_number='1001')
        print(f'Student: {student.user.get_full_name()} ({student.admission_number})')
        print(f'Current Level: {student.current_level}')
        
        # Check what fee structures are found
        fee_structures = FeeStructure.objects.filter(
            level=student.current_level,
            academic_year__is_active=True
        )
        
        print(f'\nFound {fee_structures.count()} fee structures:')
        total_required = Decimal('0.00')
        for fs in fee_structures:
            print(f'  {fs.name}: ${fs.amount} - {fs.fee_type}')
            if fs.fee_type == 'MONTHLY':
                monthly_total = fs.amount * Decimal('12')
                print(f'    Monthly × 12 = ${monthly_total}')
                total_required += monthly_total
            else:
                total_required += fs.amount
        
        print(f'\nTotal Calculated: ${total_required}')
        print(f'Expected: $280 (7 months × $40)')
        
        # Check current academic year
        from core.models import AcademicYear
        current_year = AcademicYear.objects.filter(is_active=True).first()
        if current_year:
            print(f'\nCurrent Academic Year: {current_year}')
            print(f'Start_date: {current_year.start_date}')
            print(f'end_date: {current_year.end_date}')
        
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    check_fee_structures()
