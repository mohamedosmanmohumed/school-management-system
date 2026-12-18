import random
from .models import Level, Student, Stream, Timetable
from datetime import timedelta

def generate_default_levels(school_type):
    """
    Generates levels based on school type.
    Primary: Grade 1-8
    Secondary: Form 1-4
    """
    levels_to_create = []
    if school_type == 'PRIMARY':
        levels_to_create = [(f"Grade {i}", i, i == 8) for i in range(1, 9)]
    elif school_type == 'SECONDARY':
        levels_to_create = [(f"Form {i}", i, i == 4) for i in range(1, 5)]
    elif school_type == 'BOTH':
        primary = [(f"Grade {i}", i, False) for i in range(1, 9)]
        secondary = [(f"Form {i}", i + 8, i == 4) for i in range(1, 5)]
        levels_to_create = primary + secondary

    for name, order, is_exit in levels_to_create:
        Level.objects.get_or_create(
            name=name, 
            defaults={'order': order, 'is_exit_level': is_exit}
        )

def shuffle_students(source_stream_ids, target_stream_ids):
    """
    Shuffles students from source streams into target streams randomly.
    Ensures even distribution.
    """
    students = list(Student.objects.filter(stream_id__in=source_stream_ids, status='ACTIVE'))
    random.shuffle(students)

    target_streams = list(Stream.objects.filter(id__in=target_stream_ids))
    if not target_streams:
        return False

    num_targets = len(target_streams)
    for i, student in enumerate(students):
        target_stream = target_streams[i % num_targets]
        student.stream = target_stream
        # Ensure level matches stream level
        student.current_level = target_stream.level
        student.save()
    
    return True

def generate_academic_sessions():
    """
    Automates the creation of AcademicSession records based on SchoolConfig defaults.
    """
    from datetime import datetime, timedelta
    from .models import AcademicSession, SchoolConfig
    
    config = SchoolConfig.objects.first()
    if not config:
        return False
        
    # Clear existing sessions
    AcademicSession.objects.all().delete()
    
    def create_shift_sessions(start_time, shift_name, sessions_count, duration, break_after, break_duration):
        dummy_date = datetime.today()
        current_time = datetime.combine(dummy_date, start_time)
        
        for i in range(1, sessions_count + 1):
            s_start = current_time.time()
            current_time += timedelta(minutes=duration)
            s_end = current_time.time()
            
            AcademicSession.objects.create(
                name=f"Session {i}",
                start_time=s_start,
                end_time=s_end,
                shift=shift_name
            )
            
            if i == break_after:
                b_start = current_time.time()
                current_time += timedelta(minutes=break_duration)
                b_end = current_time.time()
                
                AcademicSession.objects.create(
                    name="Break",
                    start_time=b_start,
                    end_time=b_end,
                    shift=shift_name
                )

    if config.has_multi_shift:
        # Create Morning sessions
        create_shift_sessions(
            config.morning_start_time, 'MORNING', 
            config.morning_sessions_per_day, config.morning_session_duration,
            config.morning_break_after, config.morning_break_duration
        )
        # Create Afternoon sessions
        create_shift_sessions(
            config.afternoon_start_time, 'AFTERNOON',
            config.afternoon_sessions_per_day, config.afternoon_session_duration,
            config.afternoon_break_after, config.afternoon_break_duration
        )
    else:
        # Compatibility/Single Shift logic
        create_shift_sessions(
            config.school_start_time, 'MORNING',
            config.sessions_per_day, config.session_duration,
            config.break_after_session, config.break_duration
        )
    return True
def count_expected_sessions(assignment, start_date, end_date, active_year=None):
    """Counts total scheduled slots for an assignment between two dates, respecting term boundaries."""
    day_map = {'MON': 0, 'TUE': 1, 'WED': 2, 'THU': 3, 'FRI': 4, 'SAT': 5, 'SUN': 6}
    
    # We only care about slots for THIS specific assignment
    scheduled_slots = list(Timetable.objects.filter(assignment=assignment).values_list('day', flat=True))
    
    if not scheduled_slots:
        return 0
        
    total_expected = 0
    curr = start_date
    term2_start = active_year.term2_start_date if active_year else None
    assign_term = assignment.term

    while curr <= end_date:
        # Check if the current date matches the assignment's term
        is_date_in_term = True
        if assign_term == 'TERM1' and term2_start and curr >= term2_start:
            is_date_in_term = False
        elif assign_term == 'TERM2' and term2_start and curr < term2_start:
            is_date_in_term = False
        
        if is_date_in_term:
            weekday = curr.weekday()
            for day_code in scheduled_slots:
                if day_map.get(day_code) == weekday:
                    total_expected += 1
        curr += timedelta(days=1)
    return total_expected
