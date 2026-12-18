import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from django.test import Client
from core.models import User, Student

c = Client()
# Need to login as an admin
user = User.objects.filter(role='ADMIN').first()
c.force_login(user)
c.post('/set-language/', {'language': 'ar'})

response = c.get('/admin/dashboard/')
print("Admin Dashboard Status:", response.status_code)
if response.status_code == 500:
    print(response.content)

student = User.objects.filter(role='STUDENT').first()
c.force_login(student)
c.post('/set-language/', {'language': 'ar'})
response = c.get('/student/dashboard/')
print("Student Dashboard Status:", response.status_code)
if response.status_code == 500:
    print(response.content)
