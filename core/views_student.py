from django.utils.translation import gettext as _
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import models
from .models import Student, Attendance, Grade, SubjectAssignment, AcademicYear, Timetable, Subject, Assessment, AssessmentScore
from .academic_utils import count_expected_sessions
from datetime import date, timedelta


@login_required
def student_dashboard(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    # --- Academic Year Context ---
    all_years = AcademicYear.objects.all()
    active_year = all_years.filter(is_active=True).first()
    previous_years = all_years.exclude(is_active=True).order_by('-start_date')
    is_holiday = active_year.status in ['HOLIDAY', 'ENDED'] if active_year else True
    is_new_year = active_year and active_year.status == 'ONGOING' and previous_years.exists()

    if is_holiday:
        return render(request, 'core/student/dashboard_holiday.html', {
            'student': student,
            'active_year': active_year,
            'status_display': active_year.get_status_display() if active_year else _("No Active Year")
        })

    # --- Current Year Stats (Timetable-based) ---
    today = date.today()
    start_date = active_year.start_date if active_year else today
    end_date = min(today, active_year.end_date) if active_year and active_year.end_date else today
    
    # Find all subjects taught in this stream this year (for attendance aggregation)
    all_year_subjects = Subject.objects.filter(
        subjectassignment__stream=student.stream,
        subjectassignment__academic_year=active_year
    ).distinct()
    
    # For display, show all subjects assigned to the stream this year
    # (Ensures continuity even if Term 2 timetable is not yet finalized)
    subjects_taught = all_year_subjects
    
    total_sessions = 0
    total_absent = 0
    
    # Calculate attendance based on ALL subjects from this year (Persistence)
    for subject in all_year_subjects:
        # Sum up sessions and absences for ALL teachers of this subject in this year
        assigns = SubjectAssignment.objects.filter(subject=subject, stream=student.stream, academic_year=active_year)
        for assign in assigns:
            total_sessions += count_expected_sessions(assign, start_date, end_date, active_year)
            absent_count = Attendance.objects.filter(student=student, assignment=assign, status='ABSENT')
            if active_year:
                absent_count = absent_count.filter(date__gte=active_year.start_date)
            total_absent += absent_count.count()
    
    attendance_percentage = round(((total_sessions - total_absent) / total_sessions * 100) if total_sessions > 0 else 100.0, 1)
    present_days = total_sessions - total_absent

    # Current year grades
    recent_grades = Grade.objects.filter(student=student)
    if active_year:
        recent_grades = recent_grades.filter(academic_year=active_year)
    recent_grades = recent_grades.select_related('subject').order_by('-id')[:5]

    # Upcoming level for holiday preview
    next_level = None
    if student.current_level and is_holiday:
        from .models import Level
        next_level = Level.objects.filter(order__gt=student.current_level.order).order_by('order').first()

    context = {
        'student': student,
        'active_year': active_year,
        'previous_years': previous_years,
        'is_holiday': is_holiday,
        'is_new_year': is_new_year,
        'attendance_percentage': attendance_percentage,
        'total_sessions': total_sessions,
        'present_days': present_days,
        'recent_grades': recent_grades,
        'next_level': next_level,
    }
    return render(request, 'core/student/dashboard.html', context)


@login_required
def student_history(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    active_year = AcademicYear.objects.filter(is_active=True).first()
    all_years = AcademicYear.objects.all().order_by('-start_date')
    all_grades = Grade.objects.filter(student=student).select_related('subject', 'academic_year').order_by('academic_year__start_date', 'subject__name')
    all_attendance = Attendance.objects.filter(student=student).select_related('assignment__subject')

    total_sessions = all_attendance.count()
    total_present = all_attendance.filter(status='PRESENT').count()
    total_absent = all_attendance.filter(status='ABSENT').count()
    overall_pct = round((total_present / total_sessions * 100) if total_sessions > 0 else 0, 1)

    # Attendance grouped by subject
    subject_breakdown = {}
    for log in all_attendance:
        name = log.assignment.subject.name
        if name not in subject_breakdown:
            subject_breakdown[name] = {'present': 0, 'absent': 0, 'total': 0}
        subject_breakdown[name]['total'] += 1
        if log.status == 'PRESENT':
            subject_breakdown[name]['present'] += 1
        elif log.status == 'ABSENT':
            subject_breakdown[name]['absent'] += 1
    for v in subject_breakdown.values():
        v['pct'] = round((v['present'] / v['total'] * 100) if v['total'] > 0 else 0, 1)

    context = {
        'student': student,
        'all_years': all_years,
        'all_grades': all_grades,
        'total_sessions': total_sessions,
        'total_present': total_present,
        'total_absent': total_absent,
        'overall_pct': overall_pct,
        'subject_breakdown': subject_breakdown,
    }
    return render(request, 'core/student/history.html', context)

@login_required
def student_subjects(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # All subjects for this year (primary source for "My Subjects")
    subjects_assigned = Subject.objects.filter(
        subjectassignment__stream=student.stream,
        subjectassignment__academic_year=active_year
    ).distinct()

    today = date.today()
    start_date = active_year.start_date if active_year else today
    end_date = min(today, active_year.end_date) if active_year and active_year.end_date else today

    subject_stats = {}
    assignments_list = []
    
    for subject in subjects_assigned:
        # Get the assignment for the CURRENT TERM if it exists, otherwise fallback to any assignment this year
        latest_assign = SubjectAssignment.objects.filter(
            subject=subject, 
            stream=student.stream, 
            academic_year=active_year,
            term=active_year.current_term
        ).first()

        if not latest_assign:
            # Fallback to general assignment (where term is null or Term 1)
            latest_assign = SubjectAssignment.objects.filter(
                subject=subject, 
                stream=student.stream, 
                academic_year=active_year
            ).order_by('-id').first()
        
        if latest_assign:
            assignments_list.append(latest_assign)
            # Aggregate attendance for ALL teachers of this subject this year
            all_assigns = SubjectAssignment.objects.filter(subject=subject, stream=student.stream, academic_year=active_year)
            total_expected = 0
            total_absent = 0
            for a in all_assigns:
                total_expected += count_expected_sessions(a, start_date, end_date, active_year)
                total_absent += Attendance.objects.filter(student=student, assignment=a, status='ABSENT', date__gte=start_date).count()
            
            percent = round(((total_expected - total_absent) / total_expected * 100) if total_expected > 0 else 100.0, 1)
            subject_stats[latest_assign.id] = percent

    context = {
        'student': student,
        'total_subjects_count': len(assignments_list),
        'teachers_list': assignments_list,
        'subject_stats': subject_stats,
    }
    return render(request, 'core/student/my_subjects.html', context)

@login_required
def student_attendance_analytics(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    # Only count attendance for the current academic year
    active_year = AcademicYear.objects.filter(is_active=True).first()
    today = date.today()
    start_date = active_year.start_date if active_year else today
    end_date = min(today, active_year.end_date) if active_year and active_year.end_date else today

    # Group assignments by subject to handle teacher changes (Persistence)
    subjects_taught = Subject.objects.filter(
        subjectassignment__stream=student.stream,
        subjectassignment__academic_year=active_year
    ).distinct()

    subject_attendance = {}
    total_sessions = 0
    total_absent = 0
    
    for subject in subjects_taught:
        subject_assigns = SubjectAssignment.objects.filter(
            subject=subject,
            stream=student.stream,
            academic_year=active_year
        ).select_related('teacher')
        
        # Determine the "Main" teacher (prioritize current term, fallback to any)
        main_assign = subject_assigns.filter(timetable__term=active_year.current_term).first() or subject_assigns.first()
        
        if not main_assign:
            continue
            
        subj_expected = 0
        subj_absent = 0
        for assign in subject_assigns:
            subj_expected += count_expected_sessions(assign, start_date, end_date, active_year)
            abs_count = Attendance.objects.filter(student=student, assignment=assign, status='ABSENT')
            if active_year:
                abs_count = abs_count.filter(date__gte=active_year.start_date)
            subj_absent += abs_count.count()
            
        subj_present = subj_expected - subj_absent
        subj_perc = round((subj_present / subj_expected * 100), 1) if subj_expected > 0 else 100.0
        
        subject_attendance[subject.name] = {
            'present': subj_present, 
            'absent': subj_absent, 
            'total': subj_expected, 
            'percent': subj_perc,
            'assignment': main_assign # For teacher info
        }
        total_sessions += subj_expected
        total_absent += subj_absent

    present_days = total_sessions - total_absent
    absent_days = total_absent
    attendance_percentage = round(((total_sessions - total_absent) / total_sessions * 100) if total_sessions > 0 else 100.0, 1)

    context = {
        'student': student,
        'active_year': active_year,
        'attendance_percentage': attendance_percentage,
        'total_sessions': total_sessions,
        'present_days': present_days,
        'absent_days': absent_days,
        'subject_attendance': subject_attendance,
    }
    return render(request, 'core/student/attendance_stats.html', context)

@login_required
def student_leave_history(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    # Only show absences from the current academic year
    active_year = AcademicYear.objects.filter(is_active=True).first()
    qs = Attendance.objects.filter(student=student, status='ABSENT').order_by('-date')
    if active_year:
        qs = qs.filter(date__gte=active_year.start_date)

    context = {
        'student': student,
        'active_year': active_year,
        'absent_days': qs.count(),
        'leave_history': qs,
    }
    return render(request, 'core/student/leave_history.html', context)

@login_required
def student_timetable(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    from .models import AcademicSession
    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Needs a stream to have a timetable
    if not student.stream or not active_year:
        return render(request, 'core/student/timetable.html', {
            'student': student,
            'sessions_with_grid': [],
            'sessions': [],
            'days': Timetable.DAYS,
            'active_year': active_year,
        })

    # Fetch all timetable entries for the student's stream
    timetables = Timetable.objects.filter(
        assignment__stream=student.stream,
        assignment__academic_year=active_year,
        term=active_year.current_term
    ).select_related('assignment__subject', 'assignment__teacher', 'classroom', 'session')

    sessions = AcademicSession.objects.filter(shift=student.shift).order_by('start_time')
    days = Timetable.DAYS

    # Create a fast lookup dict mapping (day_code, session_id) -> Timetable
    tt_dict = {(tt.day, tt.session_id): tt for tt in timetables if tt.session}

    # Build grid: [(day_code, day_name, [(session, tt), ...]), ...]
    days_with_grid = []
    for day_code, day_name in days:
        row = []
        for session in sessions:
            tt = tt_dict.get((day_code, session.id))
            row.append((session, tt))
        days_with_grid.append((day_code, day_name, row))

    # Fetch classmates from the same stream
    classmates = Student.objects.filter(
        stream=student.stream
    ).select_related('user').exclude(pk=student.pk).order_by('user__last_name', 'user__first_name')

    context = {
        'student': student,
        'days_with_grid': days_with_grid,
        'sessions': sessions,
        'days': days,
        'active_year': active_year,
        'classmates': classmates,
    }
    return render(request, 'core/student/timetable.html', context)

@login_required
def student_assessment_detail(request, assignment_id):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    from .models import SubjectAssignment, Assessment, AssessmentScore
    assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
    
    # Security check: Ensure this assignment belongs to the student's stream/level
    if student.stream and assignment.stream != student.stream:
        return render(request, 'core/403.html', status=403)
    elif not student.stream and assignment.level != student.current_level:
         return render(request, 'core/403.html', status=403)

    # Fetch all assessments for this assignment
    assessments = Assessment.objects.filter(assignment=assignment).order_by('created_at')
    
    # Fetch student scores
    scores_qs = AssessmentScore.objects.filter(student=student, assessment__assignment=assignment)
    scores_dict = {score.assessment_id: score for score in scores_qs}
    
    # Group by type
    grouped_assessments = {}
    segment_totals = {}
    
    for assessment in assessments:
        atype = assessment.type
        if atype not in grouped_assessments:
            grouped_assessments[atype] = []
            segment_totals[atype] = {'earned': 0, 'max': 0}
        
        score_obj = scores_dict.get(assessment.id)
        earned = score_obj.score if score_obj and score_obj.score is not None else 0
        
        grouped_assessments[atype].append({
            'assessment': assessment,
            'score': score_obj,
            'earned': earned
        })
        
        segment_totals[atype]['earned'] += earned
        segment_totals[atype]['max'] += assessment.max_marks

    # Add Core Performance (Direct grades from the Gradebook)
    active_year = AcademicYear.objects.filter(is_active=True).first()
    core_grade = Grade.objects.filter(
        student=student,
        subject=assignment.subject,
        academic_year=assignment.academic_year
    ).first()

    context = {
        'student': student,
        'assignment': assignment,
        'grouped_assessments': grouped_assessments,
        'segment_totals': segment_totals,
        'assessment_types': Assessment.TYPE_CHOICES,
        'core_grade': core_grade,
    }
    return render(request, 'core/student/assessment_detail.html', context)

@login_required
def student_assessments(request):
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return render(request, 'core/dashboard_coming_soon.html', {'role': 'Student'})

    active_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Fetch all subjects assigned to the stream for this year
    if not student.stream:
        subjects_assigned = Subject.objects.none()
    else:
        subjects_assigned = Subject.objects.filter(
            subjectassignment__stream=student.stream,
            subjectassignment__academic_year=active_year
        ).distinct()

    assignments = []
    for subject in subjects_assigned:
        # Get the assignment relevant to the current term (fallback available)
        assign = SubjectAssignment.objects.filter(
            subject=subject, 
            stream=student.stream, 
            academic_year=active_year,
            term=active_year.current_term
        ).first()
        
        if not assign:
            assign = SubjectAssignment.objects.filter(
                subject=subject, 
                stream=student.stream, 
                academic_year=active_year
            ).order_by('-id').first()
            
        if assign:
            # Check if it has Assessments OR any Grade entries with scores
            has_assessments = Assessment.objects.filter(assignment=assign).exists()
            grade_exists = Grade.objects.filter(
                student=student, 
                subject=subject, 
                academic_year=active_year
            ).filter(models.Q(mid_term__gt=0) | models.Q(final_exam__gt=0)).exists()
            
            if has_assessments or grade_exists:
                # Add custom flags for the template
                assign.has_any_data = True
                assign.is_direct_only = grade_exists and not has_assessments
                assignments.append(assign)

    context = {
        'student': student,
        'assignments': assignments,
    }
    return render(request, 'core/student/assessments.html', context)
