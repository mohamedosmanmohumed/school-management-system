#!/usr/bin/env python
import os
import sys
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, Payment, Finance
from decimal import Decimal

def fix_student_1001_balance():
    try:
        # Get student 1001
        student = Student.objects.get(admission_number='1001')
        print(f'Student: {student.user.get_full_name()} ({student.admission_number})')
        
        # Get the existing payment
        payment = Payment.objects.get(student=student, receipt_number='REC-20260321-VWEB8F')
        print(f'Found payment: ${payment.amount} - {payment.receipt_number}')
        
        # Save the payment to trigger the updated save method
        payment.save()
        print('Payment saved - should update finance record')
        
        # Check finance record again
        finance = student.finance
        print(f'Updated Total Fees Required: ${finance.total_fees_required}')
        print(f'Updated Total Fees Paid: ${finance.total_fees_paid}')
        print(f'Updated Outstanding Balance: ${finance.outstanding_balance}')
        print(f'Updated Balance USD: ${finance.balance_usd}')
        
    except Student.DoesNotExist:
        print('Student 1001 not found')
    except Payment.DoesNotExist:
        print('Payment not found')
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    fix_student_1001_balance()
