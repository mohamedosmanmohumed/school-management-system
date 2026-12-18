from core.models import User, SubjectAssignment, Stream, Subject

def auto_distribute_teachers():
    print("Starting auto-distribution of idle teachers...")
    
    # 1. Targets
    idle_teachers = User.objects.filter(role='TEACHER').exclude(
        id__in=SubjectAssignment.objects.values_list('teacher_id', flat=True)
    )
    empty_streams = Stream.objects.annotate(ass_count=Count('subjectassignment')).filter(ass_count=0)
    
    if not idle_teachers:
        print("No idle teachers found.")
        return
    if not empty_streams:
        print("No empty classes found.")
        return

    print(f"Distributing {idle_teachers.count()} teachers across {empty_streams.count()} empty classes...")

    assignments_created = 0
    for stream in empty_streams:
        # For each empty class, try to give it some teachers based on what's available
        for teacher in idle_teachers:
            # Get teacher's specialized subjects
            specs = teacher.specialized_subjects.all()
            if not specs:
                # If no specialists, skip for now or assign a default subject
                continue
                
            for sub in specs:
                # Create the assignment
                SubjectAssignment.objects.get_or_create(
                    teacher=teacher,
                    subject=sub,
                    level=stream.level,
                    stream=stream
                )
                assignments_created += 1
                
    print(f"Success! Created {assignments_created} new mappings.")
    print("Now you can run the timetable population script again.")

from django.db.models import Count
auto_distribute_teachers()
