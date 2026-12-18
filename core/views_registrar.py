from django.utils.translation import gettext as _
from django.shortcuts import render, redirect, get_object_or_404, reverse
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.db import models, transaction
from django.http import HttpResponse
from django.utils import timezone
import pandas as pd
import io
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from .models import User, Student, Level, Stream, Subject, SubjectAssignment, AcademicSession, Attendance, Grade, Timetable, AttendanceLockOverride, AcademicYear, SchoolConfig, Assessment, AssessmentScore, GradeScale, TeacherPerformance, TeacherActivityLog, TeacherAttendanceSession
from .forms import UserCreationForm, UserEditForm, StudentEditForm
from .teacher_performance_utils import TeacherPerformanceTracker
from django.db.models import Q, F, Count
from xhtml2pdf import pisa
from django.template.loader import get_template

def is_registrar(user):
    return user.is_authenticated and user.role in ['REGISTRAR', 'ACADEMIC', 'ADMIN', 'DEVELOPER']

def is_academic(user):
    return user.is_authenticated and user.role in ['ADMIN', 'REGISTRAR', 'TEACHER', 'DEVELOPER']

@user_passes_test(is_registrar)
def registrar_dashboard(request):
    total_students = Student.objects.count()
    total_teachers = User.objects.filter(role='TEACHER').count()
    active_sessions = AcademicSession.objects.count()
    
    # Track Missed Attendance
    active_year = AcademicYear.objects.filter(is_active=True).first()
    today = timezone.localdate()
    # Missing attendance logic ...
    # (keeping existing logic for missed_attendance)
    day_map = {
        'SATURDAY': 'SAT', 'SUNDAY': 'SUN', 'MONDAY': 'MON', 
        'TUESDAY': 'TUE', 'WEDNESDAY': 'WED'
    }
    day_code = day_map.get(today.strftime('%A').upper())
    
    missed_attendance = []
    if active_year and day_code:
        # ... (rest of the existing registrar_dashboard logic)
        timetable_entries = Timetable.objects.filter(
            assignment__academic_year=active_year,
            day=day_code
        ).select_related('assignment__teacher', 'assignment__stream', 'assignment__subject', 'session')
        
        attendance_taken = set(Attendance.objects.filter(
            date=today,
            assignment__academic_year=active_year
        ).values_list('assignment_id', 'session_id'))

        for entry in timetable_entries:
            if (entry.assignment_id, entry.session_id) not in attendance_taken:
                missed_attendance.append({
                    'teacher': entry.assignment.teacher,
                    'stream': entry.assignment.stream,
                    'subject': entry.assignment.subject,
                    'session': entry.session,
                })

    # Pending Unlock Requests
    from .models import UnlockRequest
    pending_unlock_requests = UnlockRequest.objects.filter(is_resolved=False).select_related('teacher', 'assignment__subject', 'assignment__stream', 'session')

    return render(request, 'core/registrar/dashboard.html', {
        'total_students': total_students,
        'total_teachers': total_teachers,
        'active_sessions': active_sessions,
        'missed_attendance': missed_attendance,
        'pending_unlock_requests': pending_unlock_requests,
        'today': today,
    })

@user_passes_test(is_registrar)
def resolve_unlock_request(request, request_id):
    from .models import UnlockRequest, AttendanceLockOverride
    unlock_req = get_object_or_404(UnlockRequest, id=request_id)
    action = request.POST.get('action')
    
    if action == 'approve':
        # Create the override
        AttendanceLockOverride.objects.get_or_create(
            assignment=unlock_req.assignment,
            session=unlock_req.session,
            date=unlock_req.date,
            defaults={'unlocked_by': request.user}
        )
        unlock_req.is_resolved = True
        unlock_req.resolved_at = timezone.now()
        unlock_req.save()
        messages.success(request, _(f"Session unlocked for {unlock_req.teacher.get_full_name()}."))
    elif action == 'deny':
        unlock_req.delete()
        messages.info(request, _("Unlock request dismissed."))
        
    return redirect('registrar_dashboard')

@user_passes_test(is_registrar)
def student_registration(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        admission_number = request.POST.get('admission_number')
        level_id = request.POST.get('level')
        stream_id = request.POST.get('stream')
        shift = request.POST.get('shift', 'MORNING')
        
        # Uniqueness Check
        if User.objects.filter(username=admission_number).exists() or Student.objects.filter(admission_number=admission_number).exists():
            messages.error(request, _(f"Student ID / Admission Number '{admission_number}' already exists."))
            return render(request, 'core/registrar/student_registration.html', {
                'levels': Level.objects.all(), 
                'streams': Stream.objects.all(),
                'post_data': request.POST,
                'config': SchoolConfig.objects.first()
            })

        try:
            with transaction.atomic():
                # 1. Create User
                # Username = Student ID (admission_number)
                # Temp Password = ID + 123
                username = admission_number
                temp_password = f"{admission_number}123"
                
                user = User.objects.create_user(
                    username=username,
                    password=temp_password,
                    role='STUDENT',
                    first_name=full_name.split(' ')[0] if ' ' in full_name else full_name,
                    last_name=' '.join(full_name.split(' ')[1:]) if ' ' in full_name else '',
                    force_password_change=True
                )
                
                # 2. Create Student Profile
                level = Level.objects.get(id=level_id)
                stream = Stream.objects.get(id=stream_id)
                
                Student.objects.create(
                    user=user,
                    admission_number=admission_number,
                    current_level=level,
                    stream=stream,
                    shift=shift,
                    parent_contact_1=request.POST.get('parent_contact_1'),
                    parent_contact_2=request.POST.get('parent_contact_2')
                )
                
                messages.success(request, _(f"Student {full_name} registered. Username: {username}, Temp Password: {temp_password}"))

                return redirect('student_registration')
        except Exception as e:
            messages.error(request, _(f"Error registering student: {str(e)}"))

            
    levels = Level.objects.all()
    streams = Stream.objects.all()
    return render(request, 'core/registrar/student_registration.html', {
        'levels': levels, 
        'streams': streams,
        'post_data': request.POST if request.method == 'POST' else None,
        'config': SchoolConfig.objects.first()
    })

@user_passes_test(is_registrar)
def teacher_registration(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        username = request.POST.get('username')
        email = request.POST.get('email')
        subject_ids = request.POST.getlist('subjects')
        level_id = request.POST.get('level')
        stream_id = request.POST.get('stream')
        
        try:
            with transaction.atomic():
                # 1. Create Teacher User
                temp_password = "Teacher@123"
                user = User.objects.create_user(
                    username=username,
                    password=temp_password,
                    email=email,
                    role='TEACHER',
                    first_name=full_name.split(' ')[0] if ' ' in full_name else full_name,
                    last_name=' '.join(full_name.split(' ')[1:]) if ' ' in full_name else '',
                    force_password_change=True,
                )
                
                # 2. Assign Specialized Subjects (Expertise)
                if subject_ids:
                    user.specialized_subjects.set(subject_ids)
                
                messages.success(request, _(f"Teacher {full_name} registered successfully with specialized expertise."))

                return redirect('teacher_registration')
        except Exception as e:
            messages.error(request, _(f"Error registering teacher: {str(e)}"))

            
    subjects = Subject.objects.all()
    levels = Level.objects.all()
    streams = Stream.objects.all()
    config = SchoolConfig.objects.first()
    return render(request, 'core/registrar/teacher_registration.html', {
        'subjects': Subject.objects.all(),
        'levels': levels,
        'streams': Stream.objects.all().select_related('level'),
        'config': config
    })

@user_passes_test(is_registrar)
def session_list(request):
    sessions = AcademicSession.objects.all().order_by('start_time')
    config = SchoolConfig.objects.first()
    return render(request, 'core/registrar/session_list.html', {'sessions': sessions, 'config': config})

@user_passes_test(is_registrar)
def session_create(request):
    config = SchoolConfig.objects.first()
    if request.method == 'POST':
        name = request.POST.get('name')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')
        shift = request.POST.get('shift', 'MORNING')
        AcademicSession.objects.create(name=name, start_time=start_time, end_time=end_time, shift=shift)
        messages.success(request, _(f"Session {name} created successfully."))

        return redirect('session_list')
    return render(request, 'core/registrar/session_form.html', {'config': config})

@user_passes_test(is_registrar)
def attendance_management(request):
    levels = Level.objects.all()
    
    level_id = request.GET.get('level', '')
    shift = request.GET.get('shift', 'MORNING')
    stream_id = request.GET.get('stream', '')
    assignment_id = request.GET.get('assignment', '')
    session_id = request.GET.get('session', '')
    date = request.GET.get('date', '')
    term_filter = request.GET.get('term', '')
    
    config = SchoolConfig.objects.first()
    
    streams = Stream.objects.none()
    if level_id:
        streams = Stream.objects.filter(level_id=level_id)
        if config.has_multi_shift:
            streams = streams.filter(shift=shift)
            
    # Validate stream_id belongs to the selected shift
    if stream_id and config.has_multi_shift:
        if not streams.filter(id=stream_id).exists():
            stream_id = ''
            assignment_id = ''
            session_id = ''
        
    active_year = AcademicYear.objects.filter(is_active=True).first()
    assignments = SubjectAssignment.objects.filter(stream_id=stream_id, timetable__isnull=False, academic_year=active_year).distinct() if stream_id else []
    
    # Get available sessions for this subject/class and DATE from the timetable
    available_sessions = []
    if date and assignment_id:
        import datetime
        dt = datetime.datetime.strptime(date, '%Y-%m-%d')
        # Map day name to Timetable day code
        day_map = {
            'SATURDAY': 'SAT', 'SUNDAY': 'SUN', 'MONDAY': 'MON', 
            'TUESDAY': 'TUE', 'WEDNESDAY': 'WED', 'THURSDAY': 'THU', 'FRIDAY': 'FRI'
        }
        day_code = day_map.get(dt.strftime('%A').upper())
        
        if day_code:
            # 1. Get sessions from current timetable
            tt_ids = list(Timetable.objects.filter(
                assignment_id=assignment_id, 
                day=day_code
            ).values_list('session_id', flat=True))
            
            # 2. Get sessions that actually have attendance records for this date
            hist_ids = list(Attendance.objects.filter(
                assignment_id=assignment_id,
                date=date
            ).values_list('session_id', flat=True))
            
            # Combine both sets to ensure we can see current AND old records
            all_ids = set(tt_ids + hist_ids)
            sessions_qs = AcademicSession.objects.filter(id__in=all_ids).order_by('start_time')
            
            available_sessions = []
            for s in sessions_qs:
                s.is_current = s.id in tt_ids
                available_sessions.append(s)

    selected_assignment = None
    selected_session = None
    students = []
    existing_attendance = {}

    if assignment_id and date and session_id:
        selected_assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
        selected_session = get_object_or_404(AcademicSession, id=session_id)
        students = Student.objects.filter(stream=selected_assignment.stream, current_level=selected_assignment.level).select_related('user')
        
        # Fetch existing marking for this date and assignment and session
        attendance_records = Attendance.objects.filter(
            assignment=selected_assignment, 
            date=date,
            session=selected_session
        )
        if term_filter:
            attendance_records = attendance_records.filter(term=term_filter)
        existing_attendance = {a.student_id: a.status for a in attendance_records}

    if request.method == 'POST':
        target_date = request.POST.get('date')
        target_session_id = request.POST.get('session_id')
        
        if assignment_id and target_date and target_session_id:
            selected_assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
            selected_session = get_object_or_404(AcademicSession, id=target_session_id)
            students = Student.objects.filter(stream=selected_assignment.stream, current_level=selected_assignment.level)
            
            for student in students:
                status = request.POST.get(f'status_{student.id}')
                if status:
                    # Determine term for this date/session
                    import datetime as dt_mod
                    try:
                        dt_obj = dt_mod.datetime.strptime(target_date, '%Y-%m-%d')
                        day_map_post = {
                            'SATURDAY': 'SAT', 'SUNDAY': 'SUN', 'MONDAY': 'MON', 
                            'TUESDAY': 'TUE', 'WEDNESDAY': 'WED', 'THURSDAY': 'THU', 'FRIDAY': 'FRI'
                        }
                        day_code_post = day_map_post.get(dt_obj.strftime('%A').upper())
                        tt_slot = Timetable.objects.filter(
                            assignment=selected_assignment,
                            day=day_code_post,
                            session=selected_session
                        ).first()
                        term_to_save = tt_slot.term if tt_slot else active_year.current_term
                    except:
                        term_to_save = active_year.current_term

                    Attendance.objects.update_or_create(
                        student=student,
                        assignment=selected_assignment,
                        date=target_date,
                        session=selected_session,
                        term=term_to_save,
                        defaults={'status': status}
                    )
            messages.success(request, _(f"Attendance audit for {selected_assignment.subject.name} on {target_date} ({selected_session.name}) updated successfully."))

            return redirect(f"{request.path}?level={level_id}&stream={stream_id}&assignment={assignment_id}&date={target_date}&session={target_session_id}")

    # Check for Registrar Override (must be within 10 minutes)
    is_locked_manually = False
    is_unlocked = False
    if selected_assignment and date and selected_session:
        override = AttendanceLockOverride.objects.filter(
            assignment=selected_assignment,
            session=selected_session,
            date=date
        ).first()
        
        if override:
            now = timezone.now()
            elapsed = (now - override.unlocked_at).total_seconds()
            if elapsed <= 600:
                is_unlocked = True
            else:
                is_locked_manually = True # It was unlocked but now it's expired

    context = {
        'levels': Level.objects.all(),
        'streams': streams,
        'assignments': assignments,
        'sessions': available_sessions,
        'level_id': level_id,
        'shift': shift,
        'stream_id': stream_id,
        'assignment_id': assignment_id,
        'session_id': session_id,
        'selected_date': date,
        'students': students,
        'selected_assignment': selected_assignment,
        'selected_session': selected_session,
        'existing_attendance': existing_attendance,
        'is_unlocked': is_unlocked,
        'config': config,
        'selected_term': term_filter,
        'term_choices': AcademicYear.TERM_CHOICES,
    }
    return render(request, 'core/registrar/attendance_list.html', context)

@user_passes_test(is_registrar)
def unlock_attendance_session(request):
    if request.method == 'POST':
        assignment_id = request.POST.get('assignment_id')
        session_id = request.POST.get('session_id')
        date = request.POST.get('date')
        
        assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
        session = get_object_or_404(AcademicSession, id=session_id)
        
        override, created = AttendanceLockOverride.objects.get_or_create(
            assignment=assignment,
            session=session,
            date=date,
            defaults={'unlocked_by': request.user}
        )
        
        if not created:
            # If it was already unlocked, let's reset the time to give a fresh 10 minutes
            # or toggle back to locked if they click it again? 
            # The user said "unless it will be locked again", implying a toggle.
            # But they also said "unlocked is only unlocked with in 10 minutes".
            # Let's keep the toggle behavior but update the timestamp if they re-unlock an expired one.
            import datetime
            now = timezone.now()
            is_expired = (now - override.unlocked_at).total_seconds() > 600
            
            if is_expired:
                # Refresh the timer
                override.unlocked_at = now
                override.save()
                messages.success(request, _("Attendance window has been refreshed for another 10 minutes."))

            else:
                # Toggle lock if clicked within the active window
                override.delete()
                messages.info(request, _("Attendance session has been locked again."))

        else:
            messages.success(request, _("Attendance session has been unlocked for the teacher (10 min window)."))

        # Support redirection back to report or management grid
        next_url = request.POST.get('next')
        if next_url:
            return redirect(next_url)
            
        return redirect(f"{reverse('attendance_management')}?level={assignment.level_id}&stream={assignment.stream_id}&assignment={assignment_id}&date={date}&session={session_id}")
    return redirect('attendance_management')

@user_passes_test(is_registrar)
def missed_attendance_report(request):
    """Dedicated report for Registrar to see all missing attendance sessions."""
    today = timezone.localdate()
    date_str = request.GET.get('date', today.strftime('%Y-%m-%d'))
    term_filter = request.GET.get('term', '')
    try:
        import datetime
        target_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        target_date = timezone.localdate()

    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Map day name to Timetable day code
    day_map = {
        'SATURDAY': 'SAT', 'SUNDAY': 'SUN', 'MONDAY': 'MON', 
        'TUESDAY': 'TUE', 'WEDNESDAY': 'WED', 'THURSDAY': 'THU', 'FRIDAY': 'FRI'
    }
    day_code = day_map.get(target_date.strftime('%A').upper())
    
    missed_attendance = []
    if active_year and day_code:
        # Find all expected timetable entries for the target date/term
        tt_query = {
            'assignment__academic_year': active_year,
            'day': day_code
        }
        if term_filter:
            tt_query['term'] = term_filter
        else:
            tt_query['term'] = active_year.current_term

        timetable_entries = Timetable.objects.filter(**tt_query).select_related(
            'assignment__teacher', 'assignment__stream__level', 
            'assignment__subject', 'session'
        )
        
        # Check for each entry if attendance was taken
        attendance_taken = set(Attendance.objects.filter(
            date=target_date,
            assignment__academic_year=active_year
        ).values_list('assignment_id', 'session_id'))

        # Get existing lock overrides to show if it's already "unlocked"
        overrides = set(AttendanceLockOverride.objects.filter(
            date=target_date,
            assignment__academic_year=active_year
        ).values_list('assignment_id', 'session_id'))

        for entry in timetable_entries:
            if (entry.assignment_id, entry.session_id) not in attendance_taken:
                is_unlocked = (entry.assignment_id, entry.session_id) in overrides
                missed_attendance.append({
                    'assignment_id': entry.assignment_id,
                    'session_id': entry.session_id,
                    'teacher': entry.assignment.teacher,
                    'stream': entry.assignment.stream,
                    'subject': entry.assignment.subject,
                    'session': entry.session,
                    'is_unlocked': is_unlocked,
                })

    return render(request, 'core/registrar/missed_attendance_report.html', {
        'missed_attendance': missed_attendance,
        'target_date': target_date,
        'today': today,
        'selected_term': term_filter,
        'term_choices': AcademicYear.TERM_CHOICES,
        'active_year': active_year,
        'config': SchoolConfig.objects.first(),
    })

@user_passes_test(is_registrar)
def absent_students_report(request):
    """
    Report for Registrar showing students who are absent.
    Calculates total sessions absent for a specific date.
    Includes PDF export functionality.
    """
    date_str = request.GET.get('date', timezone.localdate().strftime('%Y-%m-%d'))
    shift_id = request.GET.get('shift')
    level_id = request.GET.get('level')
    stream_id = request.GET.get('stream')
    export_pdf = request.GET.get('export') == 'pdf'
    active_year = AcademicYear.objects.filter(is_active=True).first()

    try:
        import datetime
        target_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        target_date = timezone.localdate()

    # Base queryset for absent records on the target date
    absent_records = Attendance.objects.filter(
        date=target_date,
        status='ABSENT'
    ).select_related(
        'student__user', 
        'student__current_level', 
        'student__stream'
    )

    # Filtering
    if shift_id:
        absent_records = absent_records.filter(student__shift=shift_id)
    if level_id:
        absent_records = absent_records.filter(student__current_level_id=level_id)
    if stream_id:
        absent_records = absent_records.filter(student__stream_id=stream_id)

    # Aggregate by student to count absent sessions
    student_absences = absent_records.values(
        'student__id',
        'student__user__first_name',
        'student__user__last_name',
        'student__admission_number',
        'student__current_level__name',
        'student__stream__name',
        'student__parent_contact_1',
        'student__parent_contact_2'
    ).annotate(
        absent_count=Count('id')
    ).order_by('student__current_level__order', 'student__stream__name', 'student__user__first_name')

    # Pre-fetch filter options with DEPENDENCIES
    levels = Level.objects.all().order_by('order')
    
    # Streams depend on Level and Shift
    streams = Stream.objects.all()
    if level_id:
        streams = streams.filter(level_id=level_id)
    if shift_id:
        streams = streams.filter(shift=shift_id)
    streams = streams.order_by('level__order', 'name')

    config = SchoolConfig.objects.first()

    context = {
        'student_absences': student_absences,
        'target_date': target_date,
        'levels': levels,
        'streams': streams,
        'selected_shift': shift_id,
        'selected_level': int(level_id) if level_id else None,
        'selected_stream': int(stream_id) if stream_id else None,
        'config': config,
        'today': timezone.now(),
        'active_year': active_year,
    }

    if export_pdf:
        template = get_template('core/registrar/absent_students_pdf.html')
        html = template.render(context)
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Absent_Report_{target_date}.pdf"'
        
        # create a pdf
        pisa_status = pisa.CreatePDF(html, dest=response)
        
        if pisa_status.err:
            return HttpResponse('We had some errors <pre>' + html + '</pre>')
        return response

    return render(request, 'core/registrar/absent_students_report.html', context)

@user_passes_test(is_registrar)
def grade_scale_management(request):
    """Manage the institutional grading scale (Add/Delete entries)."""
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            letter = request.POST.get('letter', '').strip().upper()
            min_score = request.POST.get('min_score')
            max_score = request.POST.get('max_score')
            remark = request.POST.get('remark', '').strip()
            if letter and min_score and max_score:
                try:
                    GradeScale.objects.create(
                        letter=letter,
                        min_score=min_score,
                        max_score=max_score,
                        remark=remark
                    )
                    messages.success(request, _(f"Grade '{letter}' added."))
                except Exception as e:
                    messages.error(request, _(f"Error: {str(e)}"))
            else:
                messages.error(request, _("All fields are required."))
        elif action == 'delete':
            scale_id = request.POST.get('scale_id')
            GradeScale.objects.filter(id=scale_id).delete()
            messages.success(request, _("Grade entry deleted."))
        elif action == 'clear_all':
            GradeScale.objects.all().delete()
            messages.success(request, _("All grade entries cleared."))
        return redirect('grade_scale_management')

    grade_scales = GradeScale.objects.all()  # ordered by -min_score from Meta
    return render(request, 'core/registrar/grade_scale.html', {
        'grade_scales': grade_scales,
    })

@user_passes_test(is_registrar)
def marks_audit(request):
    config = SchoolConfig.objects.first()
    
    # Filter Parameters
    shift_filter = request.GET.get('shift')
    level_filter = request.GET.get('level')
    stream_filter = request.GET.get('stream')
    subject_filter = request.GET.get('subject')
    teacher_filter = request.GET.get('teacher')

    active_year = AcademicYear.objects.filter(is_active=True).first()
    # Initial Queryset
    grades_qs = Grade.objects.filter(academic_year=active_year).select_related(
        'student__user', 
        'student__current_level', 
        'student__stream', 
        'subject'
    ).all()

    # Apply Filters
    if shift_filter:
        grades_qs = grades_qs.filter(student__shift=shift_filter)
    if level_filter:
        grades_qs = grades_qs.filter(student__current_level__id=level_filter)
    if stream_filter:
        grades_qs = grades_qs.filter(student__stream__id=stream_filter)
    if subject_filter:
        grades_qs = grades_qs.filter(subject__id=subject_filter)
    if teacher_filter:
        # Teacher is found through SubjectAssignment for the student's stream/level
        grades_qs = grades_qs.filter(
            subject__subjectassignment__teacher__id=teacher_filter,
            subject__subjectassignment__stream=F('student__stream'),
            subject__subjectassignment__academic_year__is_active=True
        ).distinct()

    # Pre-fetch filter options with DEPENDENCIES
    levels = Level.objects.all().order_by('order')
    
    # Streams depend on Level and Shift
    streams = Stream.objects.all()
    if level_filter:
        streams = streams.filter(level_id=level_filter)
    if shift_filter:
        streams = streams.filter(shift=shift_filter)
    streams = streams.order_by('name')

    # Subjects depend on Level (and indirectly Stream)
    subjects = Subject.objects.all()
    if level_filter:
        # Show subjects assigned to this level's streams
        subjects = subjects.filter(subjectassignment__level_id=level_filter).distinct()
    elif stream_filter:
        subjects = subjects.filter(subjectassignment__stream_id=stream_filter).distinct()
    subjects = subjects.order_by('name')

    # Teachers depend on selections
    teachers = User.objects.filter(role='TEACHER')
    if level_filter:
        teachers = teachers.filter(subjectassignment__level_id=level_filter).distinct()
    if stream_filter:
        teachers = teachers.filter(subjectassignment__stream_id=stream_filter).distinct()
    if subject_filter:
        teachers = teachers.filter(subjectassignment__subject_id=subject_filter).distinct()
    teachers = teachers.order_by('first_name', 'last_name')

    # Calculate Advanced Metrics (Python side due to property usage)
    total_students = grades_qs.count()
    total_score_sum = 0
    passed_count = 0
    failed_count = 0
    avg_score = 0

    grade_scales_list = list(GradeScale.objects.all())

    if total_students > 0:
        for g in grades_qs:
            score = float(g.total_score)
            total_score_sum += score
            if score >= 50.0:
                passed_count += 1
            else:
                failed_count += 1

            # Determine dynamic grade letter
            g.audit_grade_letter = "-"
            g.audit_grade_remark = ""
            for scale in grade_scales_list:
                if score >= scale.min_score:
                    g.audit_grade_letter = scale.letter
                    g.audit_grade_remark = scale.remark
                    break

        avg_score = round(float(total_score_sum) / float(total_students), 1)

    return render(request, 'core/registrar/marks_audit.html', {
        'grades': grades_qs,
        'config': config,
        'levels': levels,
        'streams': streams,
        'subjects': subjects,
        'teachers': teachers,
        'total_students': total_students,
        'avg_score': avg_score,
        'passed_count': passed_count,
        'failed_count': failed_count,
        'shift_filter': shift_filter,
        'level_filter': level_filter,
        'stream_filter': stream_filter,
        'subject_filter': subject_filter,
        'teacher_filter': teacher_filter,
        'grade_scales': grade_scales_list,
    })

@user_passes_test(is_registrar)
def export_marks_audit(request):
    """Export the filtered marks audit data to an Excel file with styling."""
    # 1. Fetch same filters as marks_audit
    shift_filter = request.GET.get('shift')
    level_filter = request.GET.get('level')
    stream_filter = request.GET.get('stream')
    subject_filter = request.GET.get('subject')
    teacher_filter = request.GET.get('teacher')

    active_year = AcademicYear.objects.filter(is_active=True).first()
    grades_qs = Grade.objects.filter(academic_year=active_year).select_related(
        'student__user', 
        'student__current_level', 
        'student__stream', 
        'subject'
    ).all()

    # Apply Filters
    filters_applied = {}
    if shift_filter:
        grades_qs = grades_qs.filter(student__shift=shift_filter)
        filters_applied['Shift'] = shift_filter
    if level_filter:
        grades_qs = grades_qs.filter(student__current_level__id=level_filter)
        level_obj = Level.objects.filter(id=level_filter).first()
        if level_obj: filters_applied['Level'] = level_obj.name
    if stream_filter:
        grades_qs = grades_qs.filter(student__stream__id=stream_filter)
        stream_obj = Stream.objects.filter(id=stream_filter).first()
        if stream_obj: filters_applied['Class'] = stream_obj.name
    if subject_filter:
        grades_qs = grades_qs.filter(subject__id=subject_filter)
        subj_obj = Subject.objects.filter(id=subject_filter).first()
        if subj_obj: filters_applied['Subject'] = subj_obj.name
    if teacher_filter:
        grades_qs = grades_qs.filter(
            subject__subjectassignment__teacher__id=teacher_filter,
            subject__subjectassignment__stream=F('student__stream'),
            subject__subjectassignment__academic_year__is_active=True
        ).distinct()
        teacher_obj = User.objects.filter(id=teacher_filter).first()
        if teacher_obj: filters_applied['Teacher'] = teacher_obj.get_full_name()

    grades_qs = grades_qs.order_by('student__user__first_name', 'student__user__last_name')
    grade_scales_list = list(GradeScale.objects.all())

    # 2. Build Excel File
    import pandas as pd
    from io import BytesIO
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    
    output = BytesIO()
    
    # We will manually construct openpyxl workbook for full styling control
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Marks Audit"

    # Define Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid") # slate-700
    title_font = Font(bold=True, size=16, color="0f172a") # slate-900
    filter_font = Font(italic=True, color="64748b") # slate-500
    filter_value_font = Font(bold=True, color="334155")
    center_align = Alignment(horizontal="center", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    left_align = Alignment(horizontal="left", vertical="center")
    thin_border = Border(left=Side(style='thin'), 
                         right=Side(style='thin'), 
                         top=Side(style='thin'), 
                         bottom=Side(style='thin'))

    # Title Row
    ws.merge_cells('A1:J1')
    ws['A1'] = "Academic Marks Audit Report"
    ws['A1'].font = title_font
    ws['A1'].alignment = left_align

    # Filter Rows
    row_idx = 3
    if filters_applied:
        ws.cell(row=row_idx, column=1, value="Active Filters:").font = filter_value_font
        for key, val in filters_applied.items():
            row_idx += 1
            ws.cell(row=row_idx, column=1, value=f"{key}:").font = filter_font
            ws.cell(row=row_idx, column=1).alignment = right_align
            ws.cell(row=row_idx, column=2, value=str(val)).font = filter_value_font
        row_idx += 2
    else:
        ws.cell(row=row_idx, column=1, value="Filters: None (Showing all records)").font = filter_font
        row_idx += 2

    # Table Headers
    headers = [
        "Student ID", "Student Name", "Class", "Subject", 
        "Q&A", "Monthly Exam", "Mid Exam", "Final Exam", 
        "Total", "Grade"
    ]
    
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=row_idx, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border

    # Data Rows
    row_idx += 1
    for g in grades_qs:
        score = float(g.total_score)
        grade_letter = "-"
        for scale in grade_scales_list:
            if score >= scale.min_score:
                grade_letter = scale.letter
                break

        row_data = [
            g.student.admission_number,
            g.student.user.get_full_name(),
            g.student.stream.name if g.student.stream else "-",
            g.subject.name if g.subject else "-",
            round(float(g.assignments + g.quizzes), 1),
            round(float(g.monthly_exams), 1),
            round(float(g.mid_term), 1),
            round(float(g.final_exam), 1),
            round(score, 1),
            grade_letter
        ]

        for col_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            if col_idx in [5, 6, 7, 8, 9, 10]: # Score columns
                cell.alignment = center_align
            else:
                cell.alignment = left_align
                
        row_idx += 1

    # Adjust Column Widths
    column_widths = {'A': 15, 'B': 35, 'C': 15, 'D': 25, 'E': 10, 'F': 15, 'G': 15, 'H': 15, 'I': 10, 'J': 10}
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width

    wb.save(output)
    output.seek(0)
    
    # Construct descriptive filename
    filename_parts = []
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if active_year:
        filename_parts.append(active_year.name.replace(" ", "_"))
    if stream_filter and 'Class' in filters_applied:
        filename_parts.append(filters_applied['Class'].replace(" ", "_"))
    if shift_filter:
        filename_parts.append(shift_filter)
    if subject_filter and 'Subject' in filters_applied:
        filename_parts.append(filters_applied['Subject'].replace(" ", "_"))
        
    if not filename_parts:
        filename_parts.append("All_Records")
        
    timestamp = timezone.now().strftime("%Y-%m-%d_%H%M")
    filename = f"Marks_{'_'.join(filename_parts)}_{timestamp}.xlsx"
    
    response = HttpResponse(
        output.read(), 
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

@user_passes_test(is_registrar)
def download_student_template(request):
    config = SchoolConfig.objects.first()
    # 'Admission Number' is now first, added 'Shift' conditionally
    headers = ['Admission Number', 'Full Name', 'Level Name', 'Class Name']
    if config and config.has_multi_shift:
        headers.append('Shift')
    headers.extend(['Parent Contact 1', 'Parent Contact 2'])
    
    df = pd.DataFrame(columns=headers)
    
    # Reference data for users
    ref_data = []
    streams = Stream.objects.all().select_related('level')
    for s in streams:
        ref_data.append({
            'Level Name': s.level.name,
            'Class Name': s.name
        })
    df_ref = pd.DataFrame(ref_data)
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Registration Form')
        df_ref.to_excel(writer, index=False, sheet_name='Available Levels and Classes')
        
        ws_form = writer.book['Registration Form']
        ws_ref = writer.book['Available Levels and Classes']
        
        # Professional Styling with openpyxl
        for sheet_name in ['Registration Form', 'Available Levels and Classes']:
            ws = writer.book[sheet_name]
            
            # Header styling
            header_fill = PatternFill(start_color='4F46E5', end_color='4F46E5', fill_type='solid')
            header_font = Font(color='FFFFFF', bold=True, size=12)
            alignment = Alignment(horizontal='center', vertical='center')
            thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = alignment
                cell.border = thin_border
            
            # Column widths
            for col in ws.columns:
                max_length = 0
                column = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except: pass
                ws.column_dimensions[column].width = max_length + 15

        # --- DATA VALIDATION (Dropdowns) ---
        # Level Dropdown (Source: 'Available Levels and Classes'!A2:A...)
        unique_levels = sorted(list(set(df_ref['Level Name'].tolist())))
        # We'll just use the ref sheet directly for the dropdown source
        # But to be safe, we'll write unique levels to a specific area if needed.
        # However, Column A of ws_ref already has Level Name.
        
        last_ref_row = len(df_ref) + 1
        level_validation = DataValidation(type="list", formula1=f"'Available Levels and Classes'!$A$2:$A${max(2, last_ref_row)}", allow_blank=True)
        class_validation = DataValidation(type="list", formula1=f"'Available Levels and Classes'!$B$2:$B${max(2, last_ref_row)}", allow_blank=True)
        shift_validation = DataValidation(type="list", formula1='"MORNING,AFTERNOON"', allow_blank=True)
        
        ws_form.add_data_validation(level_validation)
        ws_form.add_data_validation(class_validation)
        
        level_validation.add(f'C2:C500') # Column C is Level Name
        class_validation.add(f'D2:D500') # Column D is Class Name
        
        if config and config.has_multi_shift:
            ws_form.add_data_validation(shift_validation)
            # Shift is at Column E (index 5) if has_multi_shift
            shift_validation.add(f'E2:E500') 

    output.seek(0)
    response = HttpResponse(output.read(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=student_registration_template.xlsx'
    return response

@user_passes_test(is_registrar)
def bulk_student_upload(request):
    if request.method == 'POST' and request.FILES.get('excel_file'):
        file = request.FILES['excel_file']
        if not file.name.endswith('.xlsx'):
            messages.error(request, _("Please upload only Excel (.xlsx) files."))

            return redirect('student_registration')
        try:
            config = SchoolConfig.objects.first()
            df = pd.read_excel(file)
            required_columns = ['Admission Number', 'Full Name', 'Level Name', 'Class Name']
            if config and config.has_multi_shift:
                required_columns.append('Shift')
            required_columns.extend(['Parent Contact 1', 'Parent Contact 2'])
                
            if not all(col in df.columns for col in required_columns):
                messages.error(request, _(f"Excel must contain: {', '.join(required_columns)}"))
                return redirect('student_registration')
            
            # --- PERFORMANCE OPTIMIZATION: Pre-fetching ---
            # 1. Fetch all levels into a lookup dictionary
            level_map = {l.name.lower(): l for l in Level.objects.all()}
            
            # 2. Fetch all streams into a lookup dictionary keyed by (level_id, stream_name_lower, shift)
            stream_map = {(s.level_id, s.name.lower(), s.shift): s for s in Stream.objects.all()}
            
            # 3. Fetch all existing usernames into a set for O(1) existence checks
            existing_usernames = set(User.objects.values_list('username', flat=True))
            
            success_count = 0
            # We use atomic transaction to ensure data integrity
            with transaction.atomic():
                for index, row in df.iterrows():
                    row_num = index + 2
                    try:
                        admission_number = str(row['Admission Number']).replace('.0', '').strip()
                        full_name = str(row['Full Name']).strip()
                        level_name = str(row['Level Name']).strip().lower()
                        stream_name = str(row['Class Name']).strip().lower()

                        if not admission_number or admission_number == 'nan':
                            raise ValueError(f"Admission Number is missing.")
                        
                        if admission_number in existing_usernames:
                            raise ValueError(f"Student ID '{admission_number}' is already registered.")

                        level = level_map.get(level_name)
                        if not level:
                            raise ValueError(f"Level '{row['Level Name']}' does not exist.")

                        shift = 'MORNING'
                        if config and config.has_multi_shift and 'Shift' in df.columns:
                            excel_shift = str(row['Shift']).strip().upper()
                            if excel_shift in ['MORNING', 'AFTERNOON']:
                                shift = excel_shift

                        # For stream lookup, we now need to consider the shift to find the correct stream instance
                        # Since multiple streams can have same name if shifts are different
                        stream = stream_map.get((level.id, stream_name, shift))
                        
                        # Fallback: if we didn't find precisely that shift, try any stream with that name 
                        # (for backward compatibility or if user didn't specify shift correctly in excel)
                        if not stream:
                            # Try finding any stream with that name for that level (unpacking correct key size)
                            stream = next((s for (lid, name, shft), s in stream_map.items() if lid == level.id and name == stream_name), None)

                        if not stream:
                            raise ValueError(f"Class '{row['Class Name']}' does not exist under level '{row['Level Name']}'.")

                        # Create User
                        user = User.objects.create_user(
                            username=admission_number,
                            password=f"{admission_number}123",
                            role='STUDENT',
                            first_name=full_name.split(' ')[0] if ' ' in full_name else full_name,
                            last_name=' '.join(full_name.split(' ')[1:]) if ' ' in full_name else '',
                            force_password_change=True
                        )
                        # Create Student
                        Student.objects.create(
                            user=user, 
                            admission_number=admission_number, 
                            current_level=level, 
                            stream=stream,
                            shift=shift,
                            parent_contact_1=str(row.get('Parent Contact 1', '')).strip() if pd.notna(row.get('Parent Contact 1')) else '',
                            parent_contact_2=str(row.get('Parent Contact 2', '')).strip() if pd.notna(row.get('Parent Contact 2')) else ''
                        )
                        
                        # Add to our local set to prevent duplicates within the same file
                        existing_usernames.add(admission_number)
                        success_count += 1
                    except Exception as row_err:
                        # Re-raise to trigger atomic rollback and catch in outer block
                        raise Exception(f"Row {row_num}: {str(row_err)}")

            messages.success(request, _(f"Successfully registered {success_count} students."))

        except Exception as e:
            messages.error(request, _(f"Upload Failed! {str(e)}"))

    return redirect('student_registration')

@user_passes_test(is_registrar)
def teacher_list(request):
    teachers = User.objects.filter(role='TEACHER').prefetch_related('specialized_subjects').order_by('username')
    subjects = Subject.objects.all()
    
    # Get all assignments for these teachers to show classes
    assignments = SubjectAssignment.objects.select_related('stream', 'level', 'subject')
    teacher_assignments = {}
    for a in assignments:
        teacher_assignments.setdefault(a.teacher_id, []).append(a)
        
    config = SchoolConfig.objects.first()
    return render(request, 'core/registrar/teacher_list.html', {
        'teachers': teachers,
        'subjects': subjects,
        'teacher_assignments': teacher_assignments,
        'config': config
    })

@user_passes_test(is_registrar)
def update_teacher_expertise(request, teacher_id):
    if request.method == 'POST':
        teacher = get_object_or_404(User, id=teacher_id, role='TEACHER')
        subject_ids = request.POST.getlist('subjects')
        
        with transaction.atomic():
            teacher.specialized_subjects.set(subject_ids)
            
        messages.success(request, _(f"Expertise for {teacher.get_full_name() or teacher.username} updated successfully."))

        
    return redirect('teacher_list')

@user_passes_test(is_registrar)
def teacher_delete(request, teacher_id):
    if request.method == 'POST':
        teacher = get_object_or_404(User, id=teacher_id, role='TEACHER')
        name = teacher.get_full_name() or teacher.username
        
        with transaction.atomic():
            # Cascade for SubjectAssignment and Timetable is handled by Django models
            teacher.delete()
            
        messages.success(request, _(f"Teacher {name} and all their records have been deleted."))

        
    return redirect('teacher_list')

@user_passes_test(is_registrar)
def student_list(request):
    query = request.GET.get('q', '')
    level_filter = request.GET.get('level', '')
    stream_filter = request.GET.get('stream', '')
    shift_filter = request.GET.get('shift', '')
    
    students = Student.objects.all().select_related('user', 'current_level', 'stream')
    
    if query:
        students = students.filter(
            Q(user__first_name__icontains=query) | 
            Q(user__last_name__icontains=query) | 
            Q(admission_number__icontains=query)
        )
    
    if level_filter:
        students = students.filter(current_level_id=level_filter)
        
    if stream_filter:
        students = students.filter(stream_id=stream_filter)
        
    if shift_filter:
        students = students.filter(shift=shift_filter)
        
    levels = Level.objects.all()
    streams = Stream.objects.all()
    if level_filter:
        streams = streams.filter(level_id=level_filter)
    if shift_filter:
        streams = streams.filter(shift=shift_filter)
    
    context = {
        'students': students,
        'level_filter': level_filter,
        'stream_filter': stream_filter,
        'shift_filter': shift_filter,
        'levels': levels,
        'streams': streams,
        'config': SchoolConfig.objects.first(),
    }
    return render(request, 'core/registrar/student_list.html', context)

@user_passes_test(is_registrar)
def student_edit(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    if request.method == 'POST':
        form = StudentEditForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, _(f"Student {student.admission_number} updated successfully."))

            return redirect('student_list')
    else:
        form = StudentEditForm(instance=student)
    
    return render(request, 'core/registrar/student_edit.html', {
        'form': form,
        'student': student,
        'config': SchoolConfig.objects.first()
    })

@user_passes_test(is_registrar)
def student_delete(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    if request.method == 'POST':
        user = student.user
        student.delete()
        user.delete() # Also delete the associated user account
        messages.success(request, _("Student and user account deleted successfully."))

        return redirect('student_list')
    return render(request, 'core/registrar/student_confirm_delete.html', {'student': student})

@user_passes_test(is_registrar)
def subject_list(request):
    subjects = Subject.objects.all().order_by('name')
    return render(request, 'core/registrar/subject_list.html', {'subjects': subjects})

@user_passes_test(is_registrar)
def subject_create(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code')
        if Subject.objects.filter(name__iexact=name).exists():
            messages.error(request, _(f"Subject '{name}' already exists."))

        else:
            Subject.objects.create(name=name, code=code)
            messages.success(request, _(f"Subject '{name}' created successfully."))

    return redirect('subject_list')
@user_passes_test(is_registrar)
def academic_year_list(request):
    years = AcademicYear.objects.all()
    active_year = AcademicYear.objects.filter(is_active=True).first()
    return render(request, 'core/registrar/academic_year_list.html', {
        'years': years,
        'active_year': active_year
    })

@user_passes_test(is_registrar)
def start_academic_year(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        start_date = request.POST.get('start_date')
        
        with transaction.atomic():
            # 1. Identify and deactivate old year
            old_year = AcademicYear.objects.filter(is_active=True).first()
            if old_year:
                old_year.is_active = False
                old_year.status = 'ENDED'
                old_year.save()
            
            # 2. Level up all students based on results from the old year
            students = Student.objects.filter(status='ACTIVE')
            for student in students:
                student.level_up(old_year)
            
            # 3. Create new year
            active_year = AcademicYear.objects.create(
                name=name,
                start_date=start_date,
                is_active=True,
                status='ONGOING'
            )

            # 4. Clear the live timetable for the fresh year
            Timetable.objects.all().delete()
            
            messages.success(request, _(f"Academic Year {name} started. All students have been automatically leveled up/graduated based on previous marks. Timetable has been zeroed out."))

            return redirect('academic_year_list')
    return render(request, 'core/registrar/academic_year_form.html')

@user_passes_test(is_registrar)
def end_academic_year(request, year_id):
    if request.method == 'POST':
        year = get_object_or_404(AcademicYear, id=year_id)
        year.status = 'HOLIDAY'
        year.save()
        messages.success(request, _(f"Academic Year {year.name} has been moved to Summer Holiday status."))

        return redirect('academic_year_list')
    return redirect('academic_year_list')

@user_passes_test(is_registrar)
def update_academic_year(request, year_id):
    year = get_object_or_404(AcademicYear, id=year_id)
    if request.method == 'POST':
        name = request.POST.get('name')
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        
        if name:
            year.name = name
        if start_date:
            year.start_date = start_date
        if end_date:
            year.end_date = end_date
        elif 'end_date' in request.POST and not end_date:
            year.end_date = None
            
        year.save()
        messages.success(request, _(f"Academic Year {year.name} updated successfully."))
        return redirect('academic_year_list')
    
    return render(request, 'core/registrar/academic_year_form.html', {'year': year, 'is_edit': True})

@user_passes_test(is_registrar)
def reopen_academic_year(request, year_id):
    if request.method == 'POST':
        year = get_object_or_404(AcademicYear, id=year_id)
        if year.status in ['HOLIDAY', 'ENDED']:
            year.status = 'ONGOING'
            year.is_active = True
            # Deactivate any other year that might be active
            AcademicYear.objects.filter(is_active=True).exclude(id=year.id).update(is_active=False)
            year.save()
            messages.success(request, _(f"Academic Year {year.name} has been reopened."))
        else:
            messages.error(request, _("Only ended or holiday years can be reopened."))
    return redirect('academic_year_list')

@user_passes_test(is_registrar)
def promotion_review(request):
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if not active_year:
        messages.warning(request, _("No active academic year found."))
        return redirect('academic_year_list')
    
    level_id = request.GET.get('level')
    stream_id = request.GET.get('stream')
    search_query = request.GET.get('q', '')
    failed_only = request.GET.get('failed_only') == 'on'
    
    students = Student.objects.filter(status='ACTIVE').select_related('user', 'current_level', 'stream')
    
    if level_id:
        students = students.filter(current_level_id=level_id)
    if stream_id:
        students = students.filter(stream_id=stream_id)
    if search_query:
        students = students.filter(
            Q(user__first_name__icontains=search_query) | 
            Q(user__last_name__icontains=search_query) | 
            Q(admission_number__icontains=search_query)
        )
        
    review_list = []
    for student in students:
        pct = student.total_academic_percentage(active_year)
        is_exit = student.current_level.is_exit_level
        
        # Calculate Default Status
        if is_exit:
            default_status = 'GRADUATE'
        elif pct >= 50:
            default_status = 'PROMOTE'
        else:
            default_status = 'REPEAT'
            
        # Final Status based on override
        if student.is_promoted_anyway:
            if default_status == 'GRADUATE': fate = 'REPEAT'
            elif default_status == 'PROMOTE': fate = 'REPEAT'
            else: fate = 'PROMOTE'
        else:
            fate = default_status
            
        if failed_only and pct >= 50:
            continue
            
        review_list.append({
            'student': student,
            'percentage': pct,
            'is_promoted_anyway': student.is_promoted_anyway,
            'default_status': default_status,
            'fate': fate,
            'is_exit': is_exit
        })
            
    levels = Level.objects.all().order_by('order')
    streams = Stream.objects.all().order_by('name')
    if level_id:
        streams = streams.filter(level_id=level_id)
        
    return render(request, 'core/registrar/promotion_review.html', {
        'selected_level': level_id,
        'selected_stream': stream_id,
        'search_query': search_query,
        'failed_only': failed_only,
        'active_year': active_year
    })

@user_passes_test(is_registrar)
def bulk_toggle_promotion_override(request):
    if request.method == 'POST':
        student_ids = request.POST.getlist('student_ids')
        action = request.POST.get('action') # 'permit' or 'revoke'
        
        if student_ids:
            students = Student.objects.filter(id__in=student_ids)
            if action == 'permit':
                students.update(is_promoted_anyway=True)
                messages.success(request, _(f"Promotion override granted for {students.count()} students."))
            elif action == 'revoke':
                students.update(is_promoted_anyway=False)
                messages.success(request, _(f"Promotion override revoked for {students.count()} students."))
                
    return redirect('promotion_review')

@user_passes_test(is_registrar)
def toggle_promotion_override(request, student_id):
    if request.method == 'POST':
        student = get_object_or_404(Student, id=student_id)
        student.is_promoted_anyway = not student.is_promoted_anyway
        student.save()
        status = "granted" if student.is_promoted_anyway else "revoked"
        messages.success(request, _(f"Promotion permission {status} for {student.user.get_full_name()}."))
    return redirect('promotion_review')


# ─── Historical Data ────────────────────────────────────────────────────────

@user_passes_test(is_academic)
def historical_data_overview(request):
    """List all academic years so the registrar can browse historical records."""
    years = AcademicYear.objects.all().order_by('-start_date')
    return render(request, 'core/registrar/historical_overview.html', {'years': years})


@user_passes_test(is_academic)
def year_historical_data(request, year_id):
    """Show attendance records and grade summaries for a specific academic year."""
    year = get_object_or_404(AcademicYear, id=year_id)

    # Determine the date range for this year
    date_from = year.start_date
    date_to = year.end_date  # may be None for the current active year

    # Filter attendance within this year's range
    attendance_qs = Attendance.objects.select_related(
        'student__user', 'student__current_level', 'assignment__subject'
    )
    if date_from:
        attendance_qs = attendance_qs.filter(date__gte=date_from)
    if date_to:
        attendance_qs = attendance_qs.filter(date__lte=date_to)
    
    term_filter = request.GET.get('term')
    if term_filter:
        attendance_qs = attendance_qs.filter(term=term_filter)

    # Summary stats
    total_records = attendance_qs.count()
    total_present = attendance_qs.filter(status='PRESENT').count()
    total_absent = attendance_qs.filter(status='ABSENT').count()

    # Per-student attendance breakdown (top 50 for performance)
    from django.db.models import Count
    student_summary = (
        attendance_qs
        .values('student__user__first_name', 'student__user__last_name',
                'student__current_level__name', 'student__id')
        .annotate(
            total=Count('id'),
            present=Count('id', filter=Q(status='PRESENT')),
            absent=Count('id', filter=Q(status='ABSENT')),
        )
        .order_by('student__current_level__name', 'student__user__last_name')[:100]
    )
    for s in student_summary:
        s['pct'] = round((s['present'] / s['total'] * 100) if s['total'] > 0 else 0, 1)

    # All grades recorded (by students active in this period)
    grade_qs = Grade.objects.select_related(
        'student__user', 'student__current_level', 'subject'
    ).order_by('student__current_level__name', 'student__user__last_name')[:200]

    # Per-subject attendance breakdown
    subject_summary = (
        attendance_qs
        .values('assignment__subject__name', 'assignment__stream__name', 
                'assignment__stream__level__name', 'assignment__id')
        .annotate(
            total=Count('id'),
            present=Count('id', filter=Q(status='PRESENT')),
            absent=Count('id', filter=Q(status='ABSENT')),
        )
        .order_by('assignment__stream__level__order', 'assignment__stream__name', 'assignment__subject__name')
    )
    for sub in subject_summary:
        sub['pct'] = round((sub['present'] / sub['total'] * 100) if sub['total'] > 0 else 0, 1)

    return render(request, 'core/registrar/year_historical_data.html', {
        'year': year,
        'total_records': total_records,
        'total_present': total_present,
        'total_absent': total_absent,
        'student_summary': student_summary,
        'subject_summary': subject_summary,
        'grade_qs': grade_qs,
        'term_filter': term_filter,
        'config': SchoolConfig.objects.first(),
    })

@user_passes_test(is_academic)
def subject_attendance_detail(request, year_id, assignment_id):
    """Show detailed attendance logs for a specific subject in a specific year."""
    year = get_object_or_404(AcademicYear, id=year_id)
    assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
    
    # Filter attendance for this assignment and this year
    attendance_logs = Attendance.objects.filter(
        assignment=assignment,
        date__gte=year.start_date
    ).select_related('student__user', 'session').order_by('-date', 'session__start_time')
    
    if year.end_date:
        attendance_logs = attendance_logs.filter(date__lte=year.end_date)
        
    return render(request, 'core/registrar/subject_attendance_detail.html', {
        'year': year,
        'assignment': assignment,
        'attendance_logs': attendance_logs
    })

@user_passes_test(is_registrar)
def assessments_overview(request):
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Get all assessments for the active year
    assessments = Assessment.objects.filter(
        assignment__academic_year=active_year
    ).select_related(
        'assignment__subject', 
        'assignment__stream', 
        'assignment__stream__level',
        'assignment__teacher'
    ).order_by('-created_at')
    
    # Filters
    level_filter = request.GET.get('level')
    if level_filter:
        assessments = assessments.filter(assignment__stream__level__id=level_filter)

    stream_filter = request.GET.get('stream')
    if stream_filter:
        assessments = assessments.filter(assignment__stream__name=stream_filter)
        
    subject_filter = request.GET.get('subject')
    if subject_filter:
        assessments = assessments.filter(assignment__subject__id=subject_filter)
        
    teacher_filter = request.GET.get('teacher')
    if teacher_filter:
        assessments = assessments.filter(assignment__teacher__id=teacher_filter)

    type_filter = request.GET.get('type')
    if type_filter:
        assessments = assessments.filter(type=type_filter)
        
    levels = Level.objects.all().order_by('order')
    streams = Stream.objects.values('name').distinct().order_by('name')
    subjects = Subject.objects.all().order_by('name')
    teachers = User.objects.filter(role='TEACHER').order_by('first_name', 'last_name')

    # Identify "Direct Entry" Subjects (Grades recorded but no Assessment objects)
    recorded_grade_assignments = Grade.objects.filter(
        academic_year=active_year
    ).filter(
        models.Q(mid_term__gt=0) | models.Q(final_exam__gt=0)
    ).values_list('subject_id', 'student__stream_id').distinct()

    direct_assignments = []
    for sub_id, stream_id in recorded_grade_assignments:
        assign = SubjectAssignment.objects.filter(
            subject_id=sub_id, 
            stream_id=stream_id,
            academic_year=active_year,
            term=active_year.current_term
        ).select_related('subject', 'stream', 'stream__level', 'teacher').first()
        
        if assign:
            # Check filters
            if level_filter and assign.stream.level_id != int(level_filter): continue
            if stream_filter and assign.stream.name != stream_filter: continue
            if subject_filter and assign.subject_id != int(subject_filter): continue
            if teacher_filter and assign.teacher_id != int(teacher_filter): continue
            
            if not Assessment.objects.filter(assignment=assign).exists():
                direct_assignments.append(assign)

    return render(request, 'core/registrar/assessments_overview.html', {
        'assessments': assessments,
        'direct_assignments': direct_assignments,
        'levels': levels,
        'streams': streams,
        'subjects': subjects,
        'teachers': teachers,
        'types': Assessment.TYPE_CHOICES
    })

@user_passes_test(is_registrar)
def mark_entry_hub(request):
    """
    Central hub for the academic registrar to enter marks (gradebook and assessments)
    for any class or subject in the school.
    """
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Filter Parameters
    shift = request.GET.get('shift')
    level_id = request.GET.get('level')
    stream_id = request.GET.get('stream')
    subject_id = request.GET.get('subject')
    
    # Base Queryset: only assignments that are actually on the timetable for the active year
    assignments = SubjectAssignment.objects.filter(
        academic_year=active_year,
        timetable__isnull=False
    ).select_related(
        'subject', 'teacher', 'stream', 'level'
    ).order_by('level__order', 'stream__name', 'subject__name').distinct()
    
    # Apply Filters
    if shift:
        assignments = assignments.filter(stream__shift=shift)
    if level_id:
        assignments = assignments.filter(level_id=level_id)
    if stream_id:
        assignments = assignments.filter(stream_id=stream_id)
    if subject_id:
        assignments = assignments.filter(subject_id=subject_id)
        
    # Dropdowns for filters (Dependent Logic)
    levels = Level.objects.all().order_by('order')
    streams = Stream.objects.all().order_by('name')
    
    # If shift is selected, only show levels and streams that have that shift
    if shift:
        levels = levels.filter(streams__shift=shift).distinct()
        streams = streams.filter(shift=shift)
        
    # If level is selected, only show streams in that level
    if level_id:
        streams = streams.filter(level_id=level_id)
        
    subjects = Subject.objects.all().order_by('name')
    
    return render(request, 'core/registrar/mark_entry_hub.html', {
        'assignments': assignments,
        'levels': levels,
        'streams': streams,
        'subjects': subjects,
        'selected_shift': shift,
        'selected_level': level_id,
        'selected_stream': stream_id,
        'selected_subject': subject_id,
        'active_year': active_year,
        'shift_choices': Stream.SHIFT_CHOICES
    })

@user_passes_test(is_registrar)
def switch_term(request):
    """
    Toggle or set the current term for the active academic year.
    """
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if not active_year:
        messages.error(request, _("No active academic year found."))
        return redirect('academic_year_list')
    
    new_term = request.POST.get('term')
    copy_schedule = request.POST.get('copy_schedule') == 'true'

    if new_term in dict(AcademicYear.TERM_CHOICES):
        old_term = active_year.current_term
        if old_term == new_term:
            messages.info(request, _("Term is already set to this value."))
            return redirect(request.META.get('HTTP_REFERER', 'timetable_builder'))

        active_year.current_term = new_term
        if new_term == 'TERM2':
            active_year.is_term2_initialized = True
            if not active_year.term2_start_date:
                active_year.term2_start_date = timezone.localdate()
        active_year.save()
        
        if copy_schedule:
            # Clone timetable entries from old_term to new_term for the active year
            # We must also ensure we have cloned assignments for the new term if they don't exist
            old_slots = Timetable.objects.filter(assignment__academic_year=active_year, term=old_term)
            
            # Clear existing slots for new term first to avoid duplicates
            Timetable.objects.filter(assignment__academic_year=active_year, term=new_term).delete()
            
            new_slots = []
            assignment_cache = {} # To avoid redundant DB lookups/creates

            for slot in old_slots:
                old_assign = slot.assignment
                cache_key = f"{old_assign.subject_id}_{old_assign.stream_id}"
                
                if cache_key not in assignment_cache:
                    # Get or create new assignment for THIS term
                    new_assign, created = SubjectAssignment.objects.get_or_create(
                        subject=old_assign.subject,
                        level=old_assign.level,
                        stream=old_assign.stream,
                        academic_year=active_year,
                        term=new_term,
                        defaults={'teacher': old_assign.teacher}
                    )
                    assignment_cache[cache_key] = new_assign
                
                new_slots.append(Timetable(
                    assignment=assignment_cache[cache_key],
                    classroom=slot.classroom,
                    day=slot.day,
                    session=slot.session,
                    term=new_term
                ))
            
            if new_slots:
                Timetable.objects.bulk_create(new_slots)
                messages.success(request, _(f"Schedule and assignments from {dict(AcademicYear.TERM_CHOICES)[old_term]} copied correctly."))
        
        messages.success(request, _(f"School switched to {active_year.get_current_term_display()} successfully."))
    
    return redirect(request.META.get('HTTP_REFERER', 'timetable_builder'))

# Teacher Performance Analytics Views
@user_passes_test(is_registrar)
def teacher_performance_dashboard(request):
    """Main dashboard for teacher performance analytics"""
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if not active_year:
        messages.error(request, _("No active academic year found."))
        return redirect('academic_year_list')
    
    selected_term = request.GET.get('term', active_year.current_term)
    
    # Generate performance summary for all teachers
    performance_summary = TeacherPerformanceTracker.generate_performance_summary(
        active_year, selected_term
    )
    
    # Calculate overall statistics
    total_teachers = len(performance_summary)
    excellent_count = len([p for p in performance_summary if p['performance'].performance_status == 'EXCELLENT'])
    very_good_count = len([p for p in performance_summary if p['performance'].performance_status == 'VERY_GOOD'])
    good_count = len([p for p in performance_summary if p['performance'].performance_status == 'GOOD'])
    poor_count = len([p for p in performance_summary if p['performance'].performance_status == 'POOR'])
    bad_count = len([p for p in performance_summary if p['performance'].performance_status == 'BAD'])
    
    context = {
        'academic_year': active_year,
        'selected_term': selected_term,
        'performance_summary': performance_summary,
        'total_teachers': total_teachers,
        'excellent_count': excellent_count,
        'very_good_count': very_good_count,
        'good_count': good_count,
        'poor_count': poor_count,
        'bad_count': bad_count,
        'term_choices': AcademicYear.TERM_CHOICES,
    }
    
    return render(request, 'core/registrar/teacher_performance_dashboard.html', context)

@user_passes_test(is_registrar)
def teacher_performance_detail(request, teacher_id):
    """Detailed performance view for a specific teacher"""
    teacher = get_object_or_404(User, id=teacher_id, role='TEACHER')
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    if not active_year:
        messages.error(request, _("No active academic year found."))
        return redirect('teacher_performance_dashboard')
    
    selected_term = request.GET.get('term', active_year.current_term)
    
    # Get performance record
    performance = TeacherPerformanceTracker.calculate_teacher_metrics(
        teacher, active_year, selected_term
    )
    
    # Get detailed metrics
    detailed_metrics = TeacherPerformanceTracker._get_detailed_metrics(
        teacher, active_year, selected_term
    )
    
    # Get recent attendance sessions
    recent_attendance_sessions = TeacherAttendanceSession.objects.filter(
        teacher=teacher,
        date__gte=timezone.now() - timezone.timedelta(days=30)
    ).select_related('assignment__subject', 'assignment__stream', 'session').order_by('-date')[:20]
    
    # Get subject assignments
    assignments = SubjectAssignment.objects.filter(
        teacher=teacher,
        academic_year=active_year,
        term=selected_term
    ).select_related('subject', 'stream', 'level')
    
    context = {
        'teacher': teacher,
        'performance': performance,
        'detailed_metrics': detailed_metrics,
        'recent_attendance_sessions': recent_attendance_sessions,
        'assignments': assignments,
        'academic_year': active_year,
        'selected_term': selected_term,
        'term_choices': AcademicYear.TERM_CHOICES,
    }
    
    return render(request, 'core/registrar/teacher_performance_detail.html', context)

@user_passes_test(is_registrar)
def refresh_teacher_performance(request):
    """Refresh performance metrics for all teachers"""
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if not active_year:
        messages.error(request, _("No active academic year found."))
        return redirect('teacher_performance_dashboard')
    
    selected_term = request.POST.get('term', active_year.current_term)
    
    # Refresh metrics for all teachers
    teachers = User.objects.filter(role='TEACHER', is_active=True)
    refreshed_count = 0
    
    for teacher in teachers:
        performance = TeacherPerformanceTracker.calculate_teacher_metrics(
            teacher, active_year, selected_term
        )
        if performance:
            refreshed_count += 1
    
    messages.success(request, _(f"Performance metrics refreshed for {refreshed_count} teachers."))
    return redirect('teacher_performance_dashboard') + f'?term={selected_term}'

@user_passes_test(is_registrar)
def export_teacher_performance(request):
    """Export teacher performance data to Excel"""
    active_year = AcademicYear.objects.filter(is_active=True).first()
    if not active_year:
        messages.error(request, _("No active academic year found."))
        return redirect('teacher_performance_dashboard')
    
    selected_term = request.GET.get('term', active_year.current_term)
    
    # Get performance data
    performance_data = TeacherPerformanceTracker.generate_performance_summary(
        active_year, selected_term
    )
    
    # Create DataFrame for export
    export_data = []
    for data in performance_data:
        p = data['performance']
        export_data.append({
            'Teacher Name': p.teacher.get_full_name(),
            'Teacher ID': p.teacher.username,
            'Email': p.teacher.email,
            'Overall Score': float(p.overall_score),
            'Performance Status': p.get_performance_status_display(),
            'Attendance Compliance Rate (%)': float(p.attendance_compliance_rate),
            'Total Sessions': p.total_sessions,
            'Attendance Taken Sessions': p.attendance_taken_sessions,
            'Avg Attendance Time (minutes)': float(p.avg_attendance_time_minutes),
            'Total Logins': p.total_logins,
            'Avg Daily Usage (minutes)': float(p.avg_daily_usage_minutes),
            'Assessments Created': p.assessments_created,
            'Grades Submitted': p.grades_submitted,
            'Grade Submission Rate (%)': float(p.grade_submission_rate),
            'Last Login': p.last_login.strftime('%Y-%m-%d %H:%M') if p.last_login else 'Never',
            'Evaluation Date': p.evaluation_date.strftime('%Y-%m-%d %H:%M'),
        })
    
    df = pd.DataFrame(export_data)
    
    # Create Excel response
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Teacher Performance', index=False)
        
        # Apply formatting
        worksheet = writer.sheets['Teacher Performance']
        
        # Header formatting
        for cell in worksheet[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            cell.font = Font(color="FFFFFF", bold=True)
        
        # Auto-adjust column widths
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width
    
    output.seek(0)
    response = HttpResponse(
        output.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename=teacher_performance_{active_year.name}_{selected_term}_{timezone.now().strftime("%Y%m%d")}.xlsx'
    
    return response
