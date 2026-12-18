#!/usr/bin/env python
"""
Test script to verify the free status change logic for student ID 1000
"""
import os
import sys
import django

# Add the project directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from django.utils import timezone
from decimal import Decimal
from core.models import Student, Finance, MonthlyPaymentObligation, AcademicYear
from datetime import date, datetime

def test_student_1000():
    """Test student ID 1000 specifically"""
    print("=== Testing Student ID 1000 ===\n")
    
    # Get current academic year
    current_year = AcademicYear.objects.filter(is_active=True).first()
    if not current_year:
        print("No active academic year found!")
        return
    
    print(f"Current Academic Year: {current_year.name}")
    print(f"Start Date: {current_year.start_date}")
    print()
    
    # Find student 1000
    try:
        student = Student.objects.get(admission_number="1000")
        print(f"Found student: {student.user.get_full_name()} ({student.admission_number})")
    except Student.DoesNotExist:
        print("Student 1000 not found!")
        return
    
    # Get student's finance record
    try:
        finance = student.finance
        print(f"Current fee status: {'Free/Non-Paying' if finance.is_free_student else 'Paying'}")
        print(f"Current balance: ${finance.balance_usd}")
        if finance.free_status_changed_date:
            print(f"Free status changed date: {finance.free_status_changed_date}")
        else:
            print("No free status change date recorded")
    except Finance.DoesNotExist:
        print("No finance record found for student!")
        return
    
    print("\n=== Current Unpaid Months ===")
    unpaid_months = student.unpaid_months
    if unpaid_months:
        for month in unpaid_months:
            print(f"{month['month_name']} {month['year']}: ${month['outstanding_amount']:.2f} (Due: {month['due_date']})")
    else:
        print("No unpaid months found.")
    
    print(f"\nOutstanding Balance: ${finance.outstanding_balance:.2f}")
    
    # Check all monthly obligations for this student
    print("\n=== All Monthly Obligations ===")
    all_obligations = MonthlyPaymentObligation.objects.filter(
        student=student,
        academic_year=current_year
    ).order_by('year', 'month')
    
    if all_obligations:
        for obligation in all_obligations:
            status = "Paid" if obligation.is_paid else "Unpaid"
            print(f"{obligation.get_month_display()} {obligation.year}: {status}")
            print(f"  - Required: ${obligation.amount_required}")
            print(f"  - Paid: ${obligation.amount_paid}")
            print(f"  - Outstanding: ${obligation.outstanding_amount}")
            if obligation.paid_date:
                print(f"  - Paid on: {obligation.paid_date}")
            print()
    else:
        print("No monthly obligations found for this student.")
    
    # If student is free and has unpaid months, test the status change
    if finance.is_free_student and unpaid_months:
        print("=== ISSUE DETECTED ===")
        print("Student is free but still showing unpaid months!")
        print("This indicates the status change logic may not have been applied.")
        
        print("\n=== Testing Status Change Fix ===")
        
        # Store current state
        old_is_free = finance.is_free_student
        old_change_date = finance.free_status_changed_date
        
        print(f"Changing student from free to paying status today ({timezone.now().date()})...")
        finance.is_free_student = False
        finance.save()  # This should trigger the status change logic
        
        print("Status change completed!")
        
        # Check the results
        print("\n=== Results After Status Change ===")
        unpaid_months_after = student.unpaid_months
        print(f"Unpaid months after status change: {len(unpaid_months_after)}")
        
        if unpaid_months_after:
            for month in unpaid_months_after:
                print(f"{month['month_name']} {month['year']}: ${month['outstanding_amount']:.2f}")
        else:
            print("No unpaid months found (historical months cleared!)")
        
        print(f"Outstanding Balance after status change: ${finance.outstanding_balance:.2f}")
        
        # Check if historical obligations were marked as paid
        print("\n=== Updated Obligations Status ===")
        updated_obligations = MonthlyPaymentObligation.objects.filter(
            student=student,
            academic_year=current_year
        ).order_by('year', 'month')
        
        for obligation in updated_obligations:
            status = "Paid" if obligation.is_paid else "Unpaid"
            print(f"{obligation.get_month_display()} {obligation.year}: {status}")
            if obligation.is_paid:
                print(f"  - Paid on: {obligation.paid_date}")
        
        # Restore original status
        finance.is_free_student = old_is_free
        finance.free_status_changed_date = old_change_date
        finance.save()
        print(f"\nRestored original fee status: {'Free' if old_is_free else 'Paying'}")
        
    elif not finance.is_free_student and unpaid_months:
        print("Student is paying and has unpaid months - this is normal.")
    elif finance.is_free_student and not unpaid_months:
        print("Student is free and has no unpaid months - working correctly!")
    else:
        print("Student is paying and has no unpaid months - working correctly!")

if __name__ == "__main__":
    test_student_1000()
