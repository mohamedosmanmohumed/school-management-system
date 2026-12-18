#!/usr/bin/env python
import os
import django
from decimal import Decimal
from datetime import date

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import ExchangeRate, User

def create_initial_exchange_rate():
    """Create an initial exchange rate if none exists"""
    print("Creating initial exchange rate...")
    
    # Check if exchange rate already exists
    existing_rate = ExchangeRate.get_current_rate()
    if existing_rate:
        print(f"Exchange rate already exists: 1 USD = {existing_rate.usd_to_slsh} SLSH")
        return
    
    # Get admin user
    admin_user = User.objects.filter(is_superuser=True).first()
    if not admin_user:
        print("No admin user found!")
        return
    
    # Create initial exchange rate (example: 1 USD = 9000 SLSH)
    rate = ExchangeRate.objects.create(
        usd_to_slsh=Decimal('9000.00'),
        effective_date=date.today(),
        is_active=True,
        created_by=admin_user
    )
    
    print(f"Created initial exchange rate: 1 USD = {rate.usd_to_slsh} SLSH")
    print(f"Effective date: {rate.effective_date}")

if __name__ == "__main__":
    create_initial_exchange_rate()
