from core.models import User, SubjectAssignment
import io

teachers = User.objects.filter(role='TEACHER').order_by('username')
assignments = SubjectAssignment.objects.select_related('teacher', 'subject', 'stream', 'level')
mapping = {}
for a in assignments:
    mapping.setdefault(a.teacher_id, []).append(f"{a.subject.name} (Class: {a.level.name}-{a.stream.name})")

with io.open('tmp/final_report.txt', 'w', encoding='utf-8') as f:
    f.write("--- TEACHER ASSIGNMENT REPORT ---\n")
    for t in teachers:
        name = t.get_full_name() or t.username
        subjects = mapping.get(t.id)
        if subjects:
            f.write(f"✅ {name}: {', '.join(subjects)}\n")
        else:
            f.write(f"❌ {name}: No assignments yet (IDLE)\n")
    f.write("---------------------------------\n")
