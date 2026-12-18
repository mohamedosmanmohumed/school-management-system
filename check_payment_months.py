#!/usr/bin/env python
import os
import sys
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Payment

def check_payment_months():
    print("Checking recent payments and their month values:")
    print("=" * 50)
    
    # Get recent payments
    payments = Payment.objects.all().order_by('-created_at')[:10]
    
    for payment in payments:
        print(f"Receipt: {payment.receipt_number}")
        print(f"Student: {payment.student.user.get_full_name()} ({payment.student.admission_number})")
        print(f"Amount: ${payment.amount}")
        print(f"payment_month field: {payment.payment_month}")
        print(f"payment_year field: {payment.payment_year}")
        print(f"Payment date: {payment.payment_date}")
        print(f"Created at: {payment.created_at}")
        print("-" * 30)

if __name__ == '__main__':
    check_payment_months()
