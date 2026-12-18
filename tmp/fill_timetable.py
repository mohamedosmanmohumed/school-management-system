import random
from django.db import transaction
from django.db.models import Count
from core.models import User, Stream, Subject, SubjectAssignment, Timetable, AcademicSession

def fill_timetable():
    print("Starting timetable population...")
    
    # 1. Setup
    streams = list(Stream.objects.all().select_related('level'))
    sessions = list(AcademicSession.objects.exclude(name__icontains='Break').order_by('start_time'))
    days = [d[0] for d in Timetable.DAYS]
    all_assignments = list(SubjectAssignment.objects.all().select_related('teacher', 'subject', 'stream'))
    
    if not all_assignments:
        print("Error: No SubjectAssignments found. Please register teachers and assign them to classes first.")
        return

    # Cleanup existing
    Timetable.objects.all().delete()
    print("Existing timetable cleared.")

    # 2. Tracking
    global_busy = set() # (teacher_id, day, session_id)
    teacher_global_daily_load = {} # (teacher_id, day) -> count
    teacher_stream_daily_load = {} # (teacher_id, stream_id, day) -> count
    teacher_run_stream_load = {} # (teacher_id, stream_id) -> total in this run (for fairness)

    # Weights
    teacher_ids = {a.teacher_id for a in all_assignments}
    spec_map = {
        t['id']: t['spec_count'] 
        for t in User.objects.filter(id__in=teacher_ids).annotate(spec_count=Count('specialized_subjects')).values('id', 'spec_count')
    }
    teacher_weights = {t_id: (3 if spec_map.get(t_id, 0) == 1 else 1) for t_id in teacher_ids}

    # Group assignments for fast lookup
    stream_to_assignments = {}
    for a in all_assignments:
        stream_to_assignments.setdefault(a.stream_id, []).append(a)

    # 3. All potential slots
    all_slots = []
    for stream in streams:
        for d in days:
            for s in sessions:
                all_slots.append((stream, d, s))
    
    random.shuffle(all_slots)
    
    slots_filled = 0
    with transaction.atomic():
        for stream, day, session in all_slots:
            candidates = stream_to_assignments.get(stream.id, [])
            if not candidates:
                continue
            
            # Determine dynamic limit based on total assignments for this stream
            # If a stream only has 1 teacher, let them teach more sessions to avoid gaps
            teachers_in_stream = len({a.teacher_id for a in candidates})
            stream_daily_limit = 2 if teachers_in_stream > 3 else (4 if teachers_in_stream > 1 else 7)

            valid = []
            for a in candidates:
                # Rule 1: Not busy elsewhere
                if (a.teacher_id, day, session.id) in global_busy:
                    continue
                # Rule 2: Global daily limit (8)
                if teacher_global_daily_load.get((a.teacher_id, day), 0) >= 8:
                    continue
                # Rule 3: Stream daily variety (Dynamic limit)
                if teacher_stream_daily_load.get((a.teacher_id, stream.id, day), 0) >= stream_daily_limit:
                    continue
                valid.append(a)
            
            if not valid:
                continue

            # Fairness: Pick teacher with least sessions in this stream so far
            candidate_teachers = {v.teacher_id for v in valid}
            min_load = min(teacher_run_stream_load.get((t_id, stream.id), 0) for t_id in candidate_teachers)
            fair_teachers = [t_id for t_id in candidate_teachers if teacher_run_stream_load.get((t_id, stream.id), 0) <= min_load + 1]
            
            # Weighted choice
            weights = [teacher_weights[t_id] for t_id in fair_teachers]
            chosen_teacher_id = random.choices(fair_teachers, weights=weights, k=1)[0]
            
            # Pick a random assignment for this teacher in this stream
            possible_ass = [v for v in valid if v.teacher_id == chosen_teacher_id]
            chosen_ass = random.choice(possible_ass)

            # Create slot
            Timetable.objects.create(
                assignment=chosen_ass,
                day=day,
                session=session
            )
            
            # Update trackers
            global_busy.add((chosen_teacher_id, day, session.id))
            teacher_global_daily_load[(chosen_teacher_id, day)] = teacher_global_daily_load.get((chosen_teacher_id, day), 0) + 1
            teacher_stream_daily_load[(chosen_teacher_id, stream.id, day)] = teacher_stream_daily_load.get((chosen_teacher_id, stream.id, day), 0) + 1
            teacher_run_stream_load[(chosen_teacher_id, stream.id)] = teacher_run_stream_load.get((chosen_teacher_id, stream.id), 0) + 1
            slots_filled += 1

    print(f"Success! Filled {slots_filled} timetable slots across {len(streams)} classes.")

fill_timetable()
