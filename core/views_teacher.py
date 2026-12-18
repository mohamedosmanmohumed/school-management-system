from django.utils.translation import gettext as _
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.utils import timezone
from .models import Student, Attendance, SubjectAssignment, Timetable, AcademicSession, AttendanceLockOverride, AcademicYear, Assessment, AssessmentScore

def is_teacher(user):
    return user.is_authenticated and user.role in ['TEACHER', 'ADMIN', 'DEVELOPER']

@user_passes_test(is_teacher)
def take_attendance(request, timetable_id):
    tt = get_object_or_404(Timetable, id=timetable_id)
    
    # Security check: Teacher must be assigned to this slot
    if tt.assignment.teacher != request.user and not request.user.is_superuser:
        messages.error(request, _("You are not authorized to mark attendance for this class."))

        return redirect('teacher_schedule')
        
    assignment = tt.assignment
    students = Student.objects.filter(stream=assignment.stream, current_level=assignment.level).select_related('user')
    
    # Allow specifying a date (e.g. from schedule or registrar link)
    date_str = request.GET.get('date')
    if date_str:
        try:
            from datetime import datetime
            date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            date = timezone.localdate()
    else:
        date = timezone.localdate()
    
    from datetime import datetime, timedelta
    
    # Get existing attendance for today and this specific session
    existing_attendance = Attendance.objects.filter(assignment=assignment, date=date, session=tt.session)
    attendance_map = {att.student_id: att.status for att in existing_attendance}
    
    # Attendance Window Enforcement
    now = timezone.now()
    # Combine today's date with session times and make them timezone-aware
    session_start = timezone.make_aware(datetime.combine(date, tt.session.start_time))
    session_end = timezone.make_aware(datetime.combine(date, tt.session.end_time))
    
    window_start = session_start - timedelta(minutes=5)
    window_end = session_end + timedelta(minutes=10)
    
    # Check for Registrar Override
    override = AttendanceLockOverride.objects.filter(
        assignment=assignment, 
        session=tt.session, 
        date=date
    ).first()
    
    is_unlocked_by_registrar = False
    remaining_seconds = 0
    
    if override:
        # Check if the override is still within the 10-minute window
        now = timezone.now()
        elapsed_time = (now - override.unlocked_at).total_seconds()
        if elapsed_time <= 600: # 10 minutes
            is_unlocked_by_registrar = True
            remaining_seconds = int(600 - elapsed_time)
        else:
            # Optionally: we could delete expired overrides here to keep DB clean
            # override.delete()
            pass
            
    is_submitted = existing_attendance.exists()
    is_in_window = window_start <= now <= window_end
    
    # A session is locked if (it's already submitted OR outside window) AND NO registrar override
    is_locked = (is_submitted or not is_in_window) and not is_unlocked_by_registrar
    
    if request.method == 'POST':
        if is_locked:
            messages.error(request, _("This attendance session is locked. Please contact the Academic Registrar to unlock it."))

            return redirect('teacher_schedule')
            
        for student in students:
            status = request.POST.get(f'status_{student.id}')
            if status:
                Attendance.objects.update_or_create(
                    student=student,
                    assignment=assignment,
                    date=date,
                    session=tt.session,
                    term=tt.term,
                    defaults={'status': status}
                )
        
        # If there was a registrar override, delete it now that they've submitted
        if override:
            override.delete()
            
        messages.success(request, _(f"Attendance for {assignment.subject.name} has been submitted and locked."))

        return redirect('teacher_schedule')
        messages.success(request, _(f"Attendance for {assignment.subject.name} ({assignment.stream.name}) has been submitted and locked for today."))

        return redirect('teacher_schedule')
        
    from .models import SchoolConfig
    config = SchoolConfig.objects.first()
    return render(request, 'core/teacher/take_attendance.html', {
        'tt': tt,
        'students': students,
        'attendance_map': attendance_map,
        'today': date,
        'is_locked': is_locked,
        'remaining_seconds': remaining_seconds,
        'config': config
    })

@user_passes_test(is_teacher)
@user_passes_test(is_teacher)
def teacher_dashboard(request):
    from .models import SchoolConfig, AcademicYear, SubjectAssignment, Timetable, AcademicSession, UnlockRequest
    config = SchoolConfig.objects.first()
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    if active_year and active_year.status in ['HOLIDAY', 'ENDED']:
        return render(request, 'core/teacher/dashboard_holiday.html', {
            'active_year': active_year,
            'config': config,
            'status_display': active_year.get_status_display()
        })
    
    # Get subjects this teacher teaches for the active year and CURRENT TERM
    # (Filtering by term ensures they only see the active schedule)
    assignments = SubjectAssignment.objects.filter(
        teacher=request.user, 
        academic_year=active_year,
        term=active_year.current_term
    ).select_related('subject', 'stream', 'level')
    
    # Get the teacher's schedule for the week (filtered by active year AND term)
    timetables = Timetable.objects.filter(
        assignment__teacher=request.user, 
        assignment__academic_year=active_year,
        term=active_year.current_term
    ).select_related(
        'assignment__subject', 'assignment__stream', 'classroom', 'session'
    ).order_by('day', 'session__start_time')

    # Track Missed Attendance for this teacher today
    today = timezone.localdate()
    now = timezone.now()
    from datetime import datetime, timedelta

    day_map = {
        'SATURDAY': 'SAT', 'SUNDAY': 'SUN', 'MONDAY': 'MON', 
        'TUESDAY': 'TUE', 'WEDNESDAY': 'WED', 'THURSDAY': 'THU', 'FRIDAY': 'FRI'
    }
    day_code = day_map.get(today.strftime('%A').upper())
    
    missed_sessions = []
    if active_year and day_code:
        # Get today's scheduled slots for this teacher
        today_slots = timetables.filter(day=day_code)
        
        # Get attendance already marked by this teacher today
        attendance_marked = set(Attendance.objects.filter(
            date=today,
            assignment__teacher=request.user
        ).values_list('assignment_id', 'session_id'))
        
        # Get active overrides for today
        overrides = set(AttendanceLockOverride.objects.filter(
            date=today,
            assignment__teacher=request.user
        ).values_list('assignment_id', 'session_id'))

        # Get pending unlock requests
        pending_requests = set(UnlockRequest.objects.filter(
            teacher=request.user,
            date=today,
            is_resolved=False
        ).values_list('assignment_id', 'session_id'))

        for slot in today_slots:
            if (slot.assignment_id, slot.session_id) not in attendance_marked:
                # Determine if specifically locked
                session_start = timezone.make_aware(datetime.combine(today, slot.session.start_time))
                session_end = timezone.make_aware(datetime.combine(today, slot.session.end_time))
                
                is_in_window = (session_start - timedelta(minutes=5)) <= now <= (session_end + timedelta(minutes=10))
                is_unlocked_by_registrar = (slot.assignment_id, slot.session_id) in overrides
                
                is_locked = not is_in_window and not is_unlocked_by_registrar
                has_requested = (slot.assignment_id, slot.session_id) in pending_requests

                slot.is_locked = is_locked
                slot.has_requested = has_requested
                missed_sessions.append(slot)

    context = {
        'assignments': assignments,
        'total_classes': assignments.count(),
        'total_sessions': timetables.count(),
        'active_year': active_year,
        'config': config,
        'missed_sessions': missed_sessions,
        'today': today,
    }
    
    return render(request, 'core/teacher/dashboard.html', context)

@user_passes_test(is_teacher)
def request_unlock(request):
    from .models import SubjectAssignment, AcademicSession, UnlockRequest
    if request.method == 'POST':
        assignment_id = request.POST.get('assignment_id')
        session_id = request.POST.get('session_id')
        date = request.POST.get('date')
        
        assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
        session = get_object_or_404(AcademicSession, id=session_id)
        
        UnlockRequest.objects.get_or_create(
            teacher=request.user,
            assignment=assignment,
            session=session,
            date=date
        )
        messages.success(request, _("Unlock request sent to Academic Registrar."))
    return redirect('teacher_dashboard')


@user_passes_test(is_teacher)
def teacher_schedule(request):
    from .models import AcademicSession, Timetable, AttendanceLockOverride, Attendance, SchoolConfig
    from django.utils import timezone
    import datetime
    
    config = SchoolConfig.objects.first()
    
    # Get reference date from params or use today
    date_str = request.GET.get('date')
    if date_str:
        try:
            today = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            today = timezone.localdate()
    else:
        today = timezone.localdate()
        
    now = timezone.now()
    
    active_year = AcademicYear.objects.filter(is_active=True).first()
    # Get the teacher's schedule for the week (filtered by active year AND term)
    timetables = Timetable.objects.filter(
        assignment__teacher=request.user, 
        assignment__academic_year=active_year,
        term=active_year.current_term
    ).select_related(
        'assignment__subject', 'assignment__stream', 'classroom', 'session'
    ).order_by('day', 'session__start_time')
    
    # Get all academic sessions
    # Get active shifts: priority to shifts that actually have scheduled sessions
    assigned_shifts_qs = Timetable.objects.filter(
        assignment__teacher=request.user, 
        assignment__academic_year=active_year,
        term=active_year.current_term
    ).values_list('assignment__stream__shift', flat=True).distinct()
    
    assigned_shifts = [s for s in assigned_shifts_qs if s]
    
    # Fallback to SubjectAssignment if no timetable entries yet
    if not assigned_shifts:
        assigned_shifts_qs = SubjectAssignment.objects.filter(
            teacher=request.user, 
            academic_year=active_year
        ).values_list('stream__shift', flat=True).distinct()
        assigned_shifts = [s for s in assigned_shifts_qs if s]
    
    # Default to MORNING if absolutely no assignments, otherwise first assigned shift
    default_shift = 'MORNING'
    if assigned_shifts:
        if 'MORNING' in assigned_shifts:
            default_shift = 'MORNING'
        else:
            default_shift = assigned_shifts[0]
            
    selected_shift = request.GET.get('shift', default_shift)
    
    # Security/UX: Force to valid shift if trying to access an empty one
    if assigned_shifts and selected_shift not in assigned_shifts:
        selected_shift = default_shift

    sessions = AcademicSession.objects.all().order_by('start_time')
    
    if config.has_multi_shift:
        sessions = sessions.filter(shift=selected_shift)
        
    days = Timetable.DAYS
    
    # Calculate Week Range (Assuming SAT-FRI week)
    day_indices = {d[0]: i for i, d in enumerate(days)}
    today_code = today.strftime('%a').upper()
    today_index = day_indices.get(today_code, 0)
    
    # Map to first day of week (Saturday)
    week_start_date = today - datetime.timedelta(days=today_index)
    week_end_date = week_start_date + datetime.timedelta(days=len(days)-1)
    
    # Navigation Dates
    prev_week = today - datetime.timedelta(days=7)
    next_week = today + datetime.timedelta(days=7)
    
    # Prepare a 2D grid: days (rows) x sessions (columns)
    grid = []
    
    # Day mapping for date calculation (SAT=0, SUN=1, ...)
    day_indices = {d[0]: i for i, d in enumerate(days)}
    today_code = today.strftime('%a').upper()
    today_index = day_indices.get(today_code, 0)
    
    for day_code, day_name in days:
        row = []
        # Calculate the specific date for this day in the current week
        slot_index = day_indices.get(day_code)
        slot_date = today + datetime.timedelta(days=(slot_index - today_index))
        
        for session in sessions:
            # Find timetable entry for this specific teacher, day and session
            tt = next((item for item in timetables if item.day == day_code and item.session_id == session.id), None)
            
            # Check for existing attendance even if no timetable entry (historical record)
            existing_records = Attendance.objects.filter(
                assignment__teacher=request.user,
                date=slot_date,
                session=session
            ).select_related('assignment__subject', 'assignment__stream')
            
            is_submitted = existing_records.exists()
            
            # If no TT but has records, we use the first record to identify the class
            historical_assignment = None
            if not tt and is_submitted:
                historical_assignment = existing_records.first().assignment
            
            is_locked = False
            is_overridden = False
            
            effective_assignment = tt.assignment if tt else historical_assignment
            
            if effective_assignment:
                # Check timing for the specific slot_date
                s_start = timezone.make_aware(datetime.datetime.combine(slot_date, session.start_time))
                s_end = timezone.make_aware(datetime.datetime.combine(slot_date, session.end_time))
                
                in_window = (s_start - datetime.timedelta(minutes=5)) <= now <= (s_end + datetime.timedelta(minutes=10))
                
                # Check for override on THAT date
                override = AttendanceLockOverride.objects.filter(assignment_id=effective_assignment.id, session_id=session.id, date=slot_date).first()
                if override and (now - override.unlocked_at).total_seconds() <= 600:
                    is_overridden = True
                
                # A session is locked if (it's already submitted OR outside window) AND NO registrar override
                is_locked = (is_submitted or not in_window) and not is_overridden
            
            row.append({
                'session': session,
                'tt': tt,
                'historical_assignment': historical_assignment,
                'is_locked': is_locked,
                'is_overridden': is_overridden,
                'is_submitted': is_submitted
            })
        grid.append(row)

    context = {
        'days_with_grid': zip(days, grid),
        'days': days,
        'sessions': sessions,
        'total_sessions': timetables.count(),
        'week_range': f"{week_start_date.strftime('%d %b')} - {week_end_date.strftime('%d %b %Y')}",
        'prev_week': prev_week.strftime('%Y-%m-%d'),
        'next_week': next_week.strftime('%Y-%m-%d'),
        'current_date': today,
        'config': config,
        'active_year': active_year,
        'selected_shift': selected_shift,
        'assigned_shifts': assigned_shifts
    }
    
    return render(request, 'core/teacher/schedule.html', context)

@user_passes_test(is_teacher)
def teacher_assessments(request):
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Get all assessments created by this teacher for the active year and CURRENT TERM
    assessments = Assessment.objects.filter(
        assignment__teacher=request.user,
        assignment__academic_year=active_year,
        assignment__term=active_year.current_term
    ).select_related(
        'assignment__subject', 
        'assignment__stream'
    ).order_by('-created_at')
    
    return render(request, 'core/teacher/my_assessments.html', {
        'assessments': assessments
    })
