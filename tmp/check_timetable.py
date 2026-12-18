import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'management.settings')
django.setup()

from core.models import Timetable, SubjectAssignment, AcademicYear, User

print(f"Total Academic Years: {AcademicYear.objects.count()}")
active_year = AcademicYear.objects.filter(is_active=True).first()
print(f"Active Year: {active_year}")

print(f"Total Timetable records: {Timetable.objects.count()}")
if Timetable.objects.exists():
    print("Sample Timetable records:")
    for tt in Timetable.objects.all()[:10]:
        print(f"  - {tt.assignment.subject} in {tt.assignment.stream} on {tt.day} {tt.session} (Teacher: {tt.assignment.teacher})")

teacher_name = "xamse wacays"
teacher = User.objects.filter(first_name__icontains="xamse").first()
if teacher:
    print(f"\nChecking assignments for {teacher.get_full_name()}...")
    tt_teacher = Timetable.objects.filter(assignment__teacher=teacher)
    print(f"  Timetable records found: {tt_teacher.count()}")
    for tt in tt_teacher:
        print(f"    - {tt.assignment.subject} in {tt.assignment.stream} on {tt.day} {tt.session} (Year: {tt.assignment.academic_year})")
else:
    print(f"\nTeacher '{teacher_name}' not found.")
