from core.models import User, SubjectAssignment, Timetable, Stream, AcademicSession
import json

teachers = User.objects.filter(role='TEACHER')
all_assignments = SubjectAssignment.objects.all()
assigned_teacher_ids = set(all_assignments.values_list('teacher_id', flat=True))

print("--- TEACHER STATUS ---")
for t in teachers:
    specs = list(t.specialized_subjects.values_list('name', flat=True))
    status = "Assigned ✅" if t.id in assigned_teacher_ids else "IDLE ❌"
    print(f"{t.username}: {status} | Specs: {specs}")

print("\n--- TIMETABLE STATUS ---")
streams = Stream.objects.all()
sessions = AcademicSession.objects.exclude(name__icontains='Break')
days = [d[0] for d in Timetable.DAYS]
total_possible_slots = streams.count() * sessions.count() * len(days)
slots_filled = Timetable.objects.count()

print(f"Total Streams: {streams.count()}")
print(f"Sessions per Day: {sessions.count()}")
print(f"Total Possible Slots: {total_possible_slots}")
print(f"Slots Filled: {slots_filled}")
print(f"Empty Slots: {total_possible_slots - slots_filled}")
