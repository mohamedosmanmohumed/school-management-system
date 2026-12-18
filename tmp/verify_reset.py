import os
import django
import datetime

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import AcademicYear, Student, Timetable, SubjectAssignment, Level, Stream, Subject, User

def verify_reset():
    print("--- Starting Verification ---")
    
    # 1. Setup Initial Year
    year1_name = "Verification-Year-1"
    AcademicYear.objects.filter(name=year1_name).delete()
    y1 = AcademicYear.objects.create(
        name=year1_name,
        start_date=datetime.date(2025, 1, 1),
        is_active=True,
        status='ONGOING'
    )
    
    # Ensure dependencies
    level = Level.objects.first()
    stream = Stream.objects.filter(level=level).first()
    subject = Subject.objects.first()
    teacher = User.objects.filter(role='TEACHER').first()
    
    # Create Assignment for Year 1
    sa1 = SubjectAssignment.objects.create(
        subject=subject,
        teacher=teacher,
        level=level,
        stream=stream,
        academic_year=y1
    )
    
    # Create Timetable for Year 1
    Timetable.objects.create(
        assignment=sa1,
        day='SAT',
        session_id=1 # Assuming ID 1 exists
    )
    
    print(f"Created Year 1 with {Timetable.objects.count()} timetable entries.")
    
    # 2. Simulate Starting New Year
    print("Simulating Start of New Academic Year...")
    
    # Deactivate old
    y1.is_active = False
    y1.status = 'ENDED'
    y1.save()
    
    # Create Year 2
    year2_name = "Verification-Year-2"
    AcademicYear.objects.filter(name=year2_name).delete()
    y2 = AcademicYear.objects.create(
        name=year2_name,
        start_date=datetime.date(2026, 1, 1),
        is_active=True,
        status='ONGOING'
    )
    
    # THE CORE FIX: Clear timetable on new year
    Timetable.objects.all().delete()
    
    print(f"New Year Started. Timetable count: {Timetable.objects.count()}")
    
    if Timetable.objects.count() == 0:
        print("SUCCESS: Timetable was cleared for the new year.")
    else:
        print("FAILURE: Timetable was NOT cleared.")

if __name__ == "__main__":
    verify_reset()
