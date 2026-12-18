import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Student, MonthlyPaymentObligation

student = Student.objects.get(admission_number=1001)
obligations = MonthlyPaymentObligation.objects.filter(student=student).order_by('year', 'month')

print(f"Student: {student.user.get_full_name()} ({student.admission_number})")
print(f"Total Required: ${student.finance.total_fees_required}")
print(f"Total Paid: ${student.finance.total_fees_paid}")
print(f"Outstanding Balance: ${student.finance.balance_usd}")
print()

print("Monthly Obligations:")
for obligation in obligations:
    status = "PAID" if obligation.is_paid else "UNPAID"
    if obligation.is_paid:
        print(f"  {obligation.get_month_display()} {obligation.year}: ${obligation.amount_required} - {status} (Paid: ${obligation.amount_paid})")
    else:
        print(f"  {obligation.get_month_display()} {obligation.year}: ${obligation.amount_required} - {status}")

print(f"\nTotal months: {obligations.count()} months")
print(f"Unpaid months: {obligations.filter(is_paid=False).count()} months")
print(f"Paid months: {obligations.filter(is_paid=True).count()} months")
