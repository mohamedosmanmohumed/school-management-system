#!/usr/bin/env python
import os
import sys
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Payment, Finance
from decimal import Decimal

def check_student_1001():
    try:
        # Get student 1001
        student = Student.objects.get(admission_number='1001')
        print(f'Student: {student.user.get_full_name()} ({student.admission_number})')
        
        # Check finance record
        if hasattr(student, 'finance'):
            finance = student.finance
            print(f'Total Fees Required: ${finance.total_fees_required}')
            print(f'Total Fees Paid: ${finance.total_fees_paid}')
            print(f'Outstanding Balance: ${finance.outstanding_balance}')
            print(f'Balance USD: ${finance.balance_usd}')
            print(f'Is Free Student: {finance.is_free_student}')
        else:
            print('No finance record found')
        
        # Check payments
        payments = Payment.objects.filter(student=student).order_by('-payment_date')
        print(f'\nPayment History ({payments.count()} payments):')
        total_paid = Decimal('0.00')
        for payment in payments:
            print(f'  {payment.payment_date}: ${payment.amount} - {payment.payment_method} - {payment.receipt_number}')
            total_paid += payment.amount
        
        print(f'Total from payments: ${total_paid}')
        
        # Check March payments specifically
        march_payments = Payment.objects.filter(student=student, payment_month=3, payment_year=2025)
        print(f'\nMarch 2025 Payments ({march_payments.count()}):')
        for payment in march_payments:
            print(f'  ${payment.amount} - {payment.payment_method} - {payment.receipt_number}')
        
    except Student.DoesNotExist:
        print('Student 1001 not found')
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    check_student_1001()
