#!/usr/bin/env python
import os
import django
from decimal import Decimal
from datetime import datetime, date
from django.utils import timezone

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Finance, Payment, AcademicYear

def mark_previous_months_unpaid():
    """Mark all students as having unpaid previous months"""
    print("Starting to mark previous months as unpaid...")
    
    # Get current date
    current_date = timezone.now().date()
    current_month = current_date.month
    current_year = current_date.year
    
    # Get current academic year
    current_academic_year = AcademicYear.objects.filter(is_active=True).first()
    if not current_academic_year:
        print("No active academic year found!")
        return
    
    print(f"Current date: {current_date}")
    print(f"Current academic year: {current_academic_year}")
    
    # Get all active students
    students = Student.objects.filter(status='ACTIVE')
    print(f"Found {students.count()} active students")
    
    updated_count = 0
    
    for student in students:
        try:
            finance = student.finance
            
            # Calculate monthly fee
            monthly_fee = finance.get_monthly_fee_breakdown()
            total_monthly = monthly_fee['total']
            
            # Calculate how many months have passed in the academic year (excluding current month)
            academic_start_date = current_academic_year.start_date
            start_month = academic_start_date.month
            start_year = academic_start_date.year
            
            # Calculate months from academic start to current month (excluding current month)
            months_to_charge = 0
            
            if current_year == start_year:
                # Same year as academic year start
                months_to_charge = current_month - start_month
            elif current_year > start_year:
                # Academic year spans to next year
                months_this_year = 12 - start_month + 1
                months_next_year = current_month - 1
                months_to_charge = months_this_year + months_next_year
            
            # Don't charge for current month and ensure we don't go negative
            if months_to_charge > 0:
                total_owed = total_monthly * months_to_charge
                
                # Update finance record
                finance.balance_usd = total_owed
                finance.total_fees_required = total_owed
                finance.total_fees_paid = Decimal('0.00')
                finance.save()
                
                updated_count += 1
                print(f"Updated {student.admission_number} - {student.user.get_full_name()}: Owed ${total_owed:.2f} for {months_to_charge} months")
            else:
                print(f"No months to charge for {student.admission_number} (academic year just started)")
            
        except Finance.DoesNotExist:
            print(f"No finance record for student {student.admission_number}")
        except Exception as e:
            print(f"Error processing student {student.admission_number}: {str(e)}")
    
    print(f"\nCompleted! Updated {updated_count} students with outstanding balances.")

if __name__ == "__main__":
    mark_previous_months_unpaid()
