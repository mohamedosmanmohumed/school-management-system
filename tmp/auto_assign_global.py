from core.models import User, SubjectAssignment, Stream, Subject
from django.db.models import Count

def global_assign_all():
    print("Starting global teacher assignment...")
    
    teachers = User.objects.filter(role='TEACHER').prefetch_related('specialized_subjects')
    streams = Stream.objects.all()
    
    count = 0
    for teacher in teachers:
        specs = teacher.specialized_subjects.all()
        if not specs:
            continue
            
        for stream in streams:
            for sub in specs:
                ass, created = SubjectAssignment.objects.get_or_create(
                    teacher=teacher,
                    subject=sub,
                    level=stream.level,
                    stream=stream
                )
                if created:
                    count += 1
                    
    print(f"Global distribution complete. Created {count} new teacher-class mappings.")

global_assign_all()
