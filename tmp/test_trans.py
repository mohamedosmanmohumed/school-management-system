import os
import django
from django.utils import translation
from django.conf import settings

# Setup django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

translation.activate('ar')
print("Active language:", translation.get_language())
print("Dashboard ->", translation.gettext("Dashboard"))
print("My Dashboard ->", translation.gettext("My Dashboard"))

translation.activate('so')
print("Active language:", translation.get_language())
print("Dashboard ->", translation.gettext("Dashboard"))
print("My Dashboard ->", translation.gettext("My Dashboard"))

translation.activate('en')
