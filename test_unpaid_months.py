#!/usr/bin/env python
import os
import django
from datetime import datetime
from django.utils import timezone

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Finance, Payment, AcademicYear

def test_unpaid_months():
    """Test unpaid months calculation"""
    print("Testing unpaid months calculation...")
    
    # Get current date and academic year
    current_date = timezone.now().date()
    current_month = current_date.month  # March (3)
    current_year = current_date.year   # 2026
    
    current_academic_year = AcademicYear.objects.filter(is_active=True).first()
    if current_academic_year:
        print(f"Current academic year: {current_academic_year}")
        print(f"Academic year start date: {current_academic_year.start_date}")
        print(f"Start month: {current_academic_year.start_date.month}")
        print(f"Current month: {current_month}")
        
        # Test with a paying student
        student = Student.objects.filter(status='ACTIVE').first()
        if student:
            print(f"\nTesting with student: {student.admission_number} - {student.user.get_full_name()}")
            
            finance = student.finance
            print(f"Is free student: {finance.is_free_student}")
            print(f"Fee category: {finance.fee_category}")
            
            # Get paid months
            paid_months = set(p.payment_month for p in Payment.objects.filter(
                student=student,
                payment_year=current_year
            ))
            print(f"Paid months: {paid_months}")
            
            # Calculate unpaid months
            start_month = current_academic_year.start_date.month
            start_year = current_academic_year.start_date.year
            unpaid_months = []
            month_names = ['January', 'February', 'March', 'April', 'May', 'June', 
                          'July', 'August', 'September', 'October', 'November', 'December']
            
            print(f"\nStart year: {start_year}, Current year: {current_year}")
            
            # Handle academic year spanning across two years
            if start_year == current_year:
                # Academic year started this year
                print(f"Academic year started this year, calculating months {start_month} to {current_month - 1}")
                for month in range(start_month, current_month):
                    if month not in paid_months:
                        month_name = month_names[month - 1]
                        unpaid_months.append(month_name)
                        print(f"Month {month} ({month_name}) is UNPAID")
                    else:
                        print(f"Month {month} ({month_names[month - 1]}) is PAID")
            else:
                # Academic year spans across two years
                print(f"Academic year spans across years")
                # Months from start month to December of start year
                print(f"Months from {start_month} to December {start_year}")
                for month in range(start_month, 13):
                    if month not in paid_months:
                        month_name = month_names[month - 1]
                        unpaid_months.append(month_name)
                        print(f"Month {month} ({month_name}) {start_year} is UNPAID")
                    else:
                        print(f"Month {month} ({month_names[month - 1]}) {start_year} is PAID")
                
                # Months from January to current month of current year
                print(f"Months from January to {current_month - 1} {current_year}")
                for month in range(1, current_month):
                    if month not in paid_months:
                        month_name = month_names[month - 1]
                        unpaid_months.append(month_name)
                        print(f"Month {month} ({month_name}) {current_year} is UNPAID")
                    else:
                        print(f"Month {month} ({month_names[month - 1]}) {current_year} is PAID")
            
            print(f"\nUnpaid months: {unpaid_months}")
            
            # Test with a paying student too
            paying_student = Student.objects.filter(status='ACTIVE').exclude(finance__is_free_student=True).first()
            if paying_student:
                print(f"\n--- Testing with PAYING student: {paying_student.admission_number} - {paying_student.user.get_full_name()} ---")
                paying_finance = paying_student.finance
                print(f"Is free student: {paying_finance.is_free_student}")
                print(f"Fee category: {paying_finance.fee_category}")
                print(f"Balance: ${paying_student.total_balance}")
                
                # This should show unpaid months for paying students
    else:
        print("No active academic year found!")

if __name__ == "__main__":
    test_unpaid_months()
