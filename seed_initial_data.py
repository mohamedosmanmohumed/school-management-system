import django
import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from django.contrib.auth import get_user_model
from core.models import Level, SchoolConfig

User = get_user_model()

def seed():
    # 1. Create Levels
    levels = [
        ('Form 1', 1, False),
        ('Form 2', 2, False),
        ('Form 3', 3, False),
        ('Form 4', 4, True),
    ]

    for name, order, is_exit in levels:
        Level.objects.get_or_create(name=name, order=order, is_exit_level=is_exit)

    print("Levels created.")

    # 2. Create School Config
    if not SchoolConfig.objects.exists():
        SchoolConfig.objects.create(
            name="EduManage Academy",
            address="123 Education Way, Nairobi",
            contact_email="admin@edumanage.com",
            school_type="SECONDARY"
        )
        print("School config created.")
    else:
        print("School config already exists.")

    # 3. Create Superuser
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser('admin', 'admin@example.com', 'admin123', role='ADMIN')
        print("Superuser created (admin/admin123).")
    else:
        print("Superuser already exists.")

if __name__ == "__main__":
    seed()
