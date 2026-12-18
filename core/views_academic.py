from django.utils.translation import gettext as _
from django.db import models
from django.db.models import Count
import random
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.core.exceptions import ValidationError
from .models import User, Student, Level, Stream, Subject, SubjectAssignment, Grade, Timetable, Classroom, SchoolConfig, AcademicSession, AcademicYear, Assessment, AssessmentScore
from .academic_utils import shuffle_students, generate_academic_sessions
from .forms import GradeEntryForm, GradebookToggleForm, ScheduleSettingsForm, AssessmentForm
from .utils_reports import generate_student_report_card

def is_academic(user):
    return user.is_authenticated and user.role in ['ADMIN', 'REGISTRAR', 'TEACHER', 'DEVELOPER']

@user_passes_test(is_academic)
def schedule_config(request):
    config = SchoolConfig.objects.first()
    if request.method == 'POST':
        form = ScheduleSettingsForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            generate_academic_sessions() # Auto-generate to show immediate results
            messages.success(request, _("Schedule parameters updated and sessions regenerated successfully."))

            return redirect('schedule_config')
    else:
        form = ScheduleSettingsForm(instance=config)
    
    sessions = AcademicSession.objects.all().order_by('start_time')
    return render(request, 'core/academic/schedule_config.html', {
        'form': form,
        'sessions': sessions,
        'config': config
    })

@user_passes_test(is_academic)
def generate_sessions_view(request):
    if request.method == 'POST':
        success = generate_academic_sessions()
        if success:
            messages.success(request, _("Academic sessions have been automatically generated based on your settings."))

        else:
            messages.error(request, _("Failed to generate sessions. Please check school configuration."))

    return redirect('schedule_config')
@user_passes_test(is_academic)
def academic_dashboard(request):
    levels = Level.objects.all()
    config = SchoolConfig.objects.first()
    total_students = Student.objects.filter(status='ACTIVE').count()
    context = {
        'levels': levels,
        'total_students': total_students,
        'streams': Stream.objects.count(),
        'subjects': Subject.objects.count(),
        'config': config
    }
    return render(request, 'core/academic/dashboard.html', context)

@user_passes_test(is_academic)
def stream_shuffle(request):
    if request.method == 'POST':
        source_streams = request.POST.getlist('source_streams')
        target_streams = request.POST.getlist('target_streams') # Existing streams
        target_level_id = request.POST.get('target_level')
        new_stream_name = request.POST.get('new_stream_name')
        
        if not source_streams:
            messages.error(request, _("Please select at least one source stream."))
            return redirect('stream_shuffle')

        # Scenario 1: Merge into a NEW stream
        if new_stream_name and target_level_id:
            target_level = get_object_or_404(Level, id=target_level_id)
            # Create new stream (default to MORNING, but we could add a shift choice if needed)
            # For simplicity, we'll try to match the first source stream's shift
            first_source = Stream.objects.get(id=source_streams[0])
            new_stream, created = Stream.objects.get_or_create(
                level=target_level,
                name=new_stream_name,
                shift=first_source.shift
            )
            target_stream_ids = [new_stream.id]
            msg = _(f"Students merged into new class '{new_stream_name}'.")
        
        # Scenario 2: Distribute into EXISTING target streams
        elif target_streams:
            target_stream_ids = target_streams
            msg = _("Students redistributed into selected target streams.")
        
        else:
            messages.error(request, _("Please provide a target stream or a new stream name."))
            return redirect('stream_shuffle')

        # Execute Movement - All students regardless of status
        students = list(Student.objects.filter(stream_id__in=source_streams))
        if not students:
            messages.warning(request, _("No students found in selected source streams."))
            return redirect('stream_shuffle')

        random.shuffle(students)
        targets = list(Stream.objects.filter(id__in=target_stream_ids))
        num_targets = len(targets)
        
        for i, student in enumerate(students):
            target = targets[i % num_targets]
            student.previous_stream = student.stream # Track EX
            student.stream = target
            student.current_level = target.level
            student.save()
            
        messages.success(request, msg)
        return redirect('academic_dashboard')
    
    streams = Stream.objects.all().select_related('level').prefetch_related('students__previous_stream').order_by('level__order', 'name')
    levels = Level.objects.all().order_by('order')
    config = SchoolConfig.objects.first()
    return render(request, 'core/academic/stream_shuffle.html', {
        'streams': streams, 
        'levels': levels,
        'config': config
    })

@user_passes_test(is_academic)
def manage_classes(request):
    levels = Level.objects.all().order_by('order')
    config = SchoolConfig.objects.first()
    if request.method == 'POST':
        level_id = request.POST.get('level')
        name = request.POST.get('name')
        shift = request.POST.get('shift', 'MORNING')
        classroom_id = request.POST.get('classroom')
        level = get_object_or_404(Level, id=level_id)
        classroom = get_object_or_404(Classroom, id=classroom_id) if classroom_id else None
        
        if Stream.objects.filter(level=level, name=name, shift=shift).exists():
            messages.error(request, _(f"Class '{name}' already exists for {level.name} in the {shift.lower()} shift."))

        else:
            Stream.objects.create(level=level, name=name, shift=shift, classroom=classroom)
            messages.success(request, _(f"Class '{name}' added to {level.name}."))

        return redirect('manage_classes')
        
    if request.method == 'POST':
        all_classrooms = Classroom.objects.all()
        return render(request, 'core/academic/class_management.html', {
            'levels': levels, 
            'config': config,
            'classrooms': all_classrooms
        })

@user_passes_test(is_academic)
def edit_class(request, class_id):
    stream = get_object_or_404(Stream, id=class_id)
    if request.method == 'POST':
        new_name = request.POST.get('name')
        new_shift = request.POST.get('shift')
        new_classroom_id = request.POST.get('classroom')
        stream.name = new_name
        if new_shift:
            stream.shift = new_shift
        if new_classroom_id:
            stream.classroom = get_object_or_404(Classroom, id=new_classroom_id)
        elif 'classroom' in request.POST:
            stream.classroom = None
        stream.save()
        messages.success(request, _(f"Class updated successfully."))

        return redirect('manage_classes')
    return redirect('manage_classes')

@user_passes_test(is_academic)
def delete_class(request, class_id):
    stream = get_object_or_404(Stream, id=class_id)
    name = stream.name
    # Check if students are assigned to this class
    if stream.student_set.exists():
        messages.error(request, _(f"Cannot delete '{name}' as students are assigned to it. Move them first."))

    else:
        stream.delete()
        messages.success(request, _(f"Class '{name}' deleted successfully."))

    return redirect('manage_classes')

@user_passes_test(is_academic)
def gradebook_entry(request, assignment_id):
    assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
    
    # Security: Teachers can only see their own gradebooks
    if request.user.role == 'TEACHER' and assignment.teacher != request.user:
        messages.error(request, _("You are not authorized to access this gradebook."))
        return redirect('teacher_dashboard')

    # Get all active students in this specific stream
    students = Student.objects.filter(stream=assignment.stream, status='ACTIVE')
    
    if request.method == 'POST':
        if 'toggle_columns' in request.POST:
            toggle_form = GradebookToggleForm(request.POST)
            if toggle_form.is_valid():
                assignment.has_assessments = toggle_form.cleaned_data['has_assessments']
                assignment.has_monthly_exams = toggle_form.cleaned_data['has_monthly_exams']
                assignment.save()
                messages.success(request, _("Gradebook layout updated."))

        else:
            # Use the active year's current term for grade recording
            active_year = AcademicYear.objects.filter(is_active=True).first()
            for student in students:
                prefix = f"student_{student.id}_"
                grade, created = Grade.objects.get_or_create(
                    student=student, 
                    subject=assignment.subject,
                    academic_year=assignment.academic_year
                )
                
                mid = request.POST.get(f"{prefix}mid_term")
                final = request.POST.get(f"{prefix}final_exam")
                
                if mid is not None: grade.mid_term = mid
                if final is not None: grade.final_exam = final
                grade.save()
            messages.success(request, _("Grades updated successfully."))

        return redirect('gradebook_entry', assignment_id=assignment.id)

    # Prepare data for the grid
    grade_data = []
    active_year = AcademicYear.objects.filter(is_active=True).first()
    for student in students:
        grade, created = Grade.objects.get_or_create(
            student=student, 
            subject=assignment.subject, 
            academic_year=assignment.academic_year,
            defaults={'mid_term': 0, 'final_exam': 0}
        )
        grade_data.append({
            'student': student,
            'grade': grade
        })
    
    toggle_form = GradebookToggleForm(initial={
        'has_assessments': assignment.has_assessments,
        'has_monthly_exams': assignment.has_monthly_exams
    })
    
    return render(request, 'core/academic/gradebook_grid.html', {
        'assignment': assignment,
        'grade_data': grade_data,
        'toggle_form': toggle_form
    })

@user_passes_test(is_academic)
def assessment_list(request, assignment_id):
    assignment = get_object_or_404(SubjectAssignment, id=assignment_id)
    
    # Security: Teachers can only see their own assessment hub
    if request.user.role == 'TEACHER' and assignment.teacher != request.user:
        messages.error(request, _("You are not authorized to access this assessment hub."))
        return redirect('teacher_dashboard')

    assessments = assignment.assessments.all()
    
    if request.method == 'POST':
        form = AssessmentForm(request.POST)
        if form.is_valid():
            assessment = form.save(commit=False)
            assessment.assignment = assignment
            assessment.save()
            messages.success(request, _(f"Assessment '{assessment.name}' created effectively."))
            return redirect('assessment_list', assignment_id=assignment.id)
    else:
        form = AssessmentForm()
        
    return render(request, 'core/academic/assessment_list.html', {
        'assignment': assignment,
        'assessments': assessments,
        'form': form
    })

@user_passes_test(is_academic)
def assessment_scoring(request, assessment_id):
    assessment = get_object_or_404(Assessment, id=assessment_id)
    assignment = assessment.assignment
    
    # SecurityCheck: Teachers can only score their own assessments
    if request.user.role == 'TEACHER' and assignment.teacher != request.user:
        messages.error(request, _("You are not authorized to score this assessment."))
        return redirect('teacher_dashboard')

    students = Student.objects.filter(stream=assignment.stream, status='ACTIVE')
    
    if request.method == 'POST':
        for student in students:
            score_val = request.POST.get(f"student_{student.id}_score")
            comments = request.POST.get(f"student_{student.id}_comments")
            
            if score_val is not None and score_val.strip() != '':
                try:
                    score_val = float(score_val)
                    if score_val > assessment.max_marks:
                        score_val = assessment.max_marks
                except ValueError:
                    continue
                    
                AssessmentScore.objects.update_or_create(
                    assessment=assessment,
                    student=student,
                    defaults={
                        'score': score_val,
                        'comments': comments
                    }
                )
            else:
                # Allow clearing scores
                AssessmentScore.objects.filter(assessment=assessment, student=student).delete()
                
        messages.success(request, _(f"Scores saved for '{assessment.name}'."))
        return redirect('assessment_scoring', assessment_id=assessment.id)
        
    # Prepare grid data
    score_data = []
    for student in students:
        score_obj = AssessmentScore.objects.filter(assessment=assessment, student=student).first()
        score_data.append({
            'student': student,
            'score_obj': score_obj
        })
        
    return render(request, 'core/academic/assessment_scoring.html', {
        'assessment': assessment,
        'score_data': score_data
    })

@user_passes_test(is_academic)
def edit_assessment(request, assessment_id):
    assessment = get_object_or_404(Assessment, id=assessment_id)
    assignment = assessment.assignment
    
    # Security: Teachers can only edit their own assessments
    if request.user.role == 'TEACHER' and assignment.teacher != request.user:
        messages.error(request, _("You are not authorized to edit this assessment."))
        return redirect('teacher_dashboard')

    if request.method == 'POST':
        form = AssessmentForm(request.POST, instance=assessment)
        if form.is_valid():
            form.save()
            messages.success(request, _(f"Assessment '{assessment.name}' updated successfully. Scores have been rescaled if total marks changed."))
            return redirect('assessment_list', assignment_id=assessment.assignment.id)
    else:
        form = AssessmentForm(instance=assessment)
    
    return render(request, 'core/academic/assessment_edit.html', {
        'assessment': assessment,
        'form': form
    })

@user_passes_test(is_academic)
def delete_assessment(request, assessment_id):
    assessment = get_object_or_404(Assessment, id=assessment_id)
    assignment = assessment.assignment
    
    # Security: Teachers can only delete their own assessments
    if request.user.role == 'TEACHER' and assignment.teacher != request.user:
        messages.error(request, _("You are not authorized to delete this assessment."))
        return redirect('teacher_dashboard')

    assignment_id = assessment.assignment.id
    name = assessment.name
    if request.method == 'POST':
        # Trigger rescaling or score zeroing logic if needed (handled by models/delete)
        assessment.delete()
        messages.success(request, _(f"Assessment '{name}' deleted successfully. Student totals have been updated."))
        return redirect('assessment_list', assignment_id=assignment_id)
    return redirect('assessment_list', assignment_id=assignment_id)

@user_passes_test(is_academic)
def student_report_card(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    lang = request.GET.get('lang', 'en')
    return generate_student_report_card(student, lang=lang)

@user_passes_test(is_academic)
def promotion_wizard(request):
    levels = Level.objects.all().order_by('order')
    if request.method == 'POST':
        source_level_id = request.POST.get('source_level')
        source_level = get_object_or_404(Level, id=source_level_id)
        
        # Identify target level
        next_level = Level.objects.filter(order__gt=source_level.order).order_by('order').first()
        
        students = Student.objects.filter(current_level=source_level, status='ACTIVE')
        active_year = AcademicYear.objects.filter(is_active=True).first()
        for student in students:
            # The model method now handles all rules (thresholds, exit-level graduation, and overrides)
            student.level_up(active_year)
            
        messages.success(request, _(f"Promotion wizard completed for {students.count()} students in {source_level.name}."))
        return redirect('academic_dashboard')
        
    config = SchoolConfig.objects.first()
    return render(request, 'core/academic/promotion_wizard.html', {'levels': levels, 'config': config})

def graduation_farewell(request):
    config = SchoolConfig.objects.first()
    return render(request, 'core/academic/graduation_farewell.html', {'config': config, 'user': request.user})


@user_passes_test(is_academic)
def timetable_builder(request):
    selected_stream_id = request.GET.get('stream')
    config = SchoolConfig.objects.first()
    
    if request.method == 'POST':
        subject_id = request.POST.get('subject')
        teacher_id = request.POST.get('teacher')
        day = request.POST.get('day')
        session_id = request.POST.get('session')
        stream_id = request.POST.get('stream_id')
        
        subject = get_object_or_404(Subject, id=subject_id)
        teacher = get_object_or_404(User, id=teacher_id)
        session = get_object_or_404(AcademicSession, id=session_id)
        stream = get_object_or_404(Stream, id=stream_id)

        # Use class-level classroom instead of per-session selection
        classroom = stream.classroom
        
        try:
            # 1. Get or Create SubjectAssignment (Allows multiple teachers per subject)
            active_year = AcademicYear.objects.filter(is_active=True).first()
            assignment, created = SubjectAssignment.objects.get_or_create(
                subject=subject,
                level=stream.level,
                stream=stream,
                teacher=teacher,
                academic_year=active_year,
                term=active_year.current_term
            )
            
            # 2. Handle Override: Delete existing slot if it exists
            Timetable.objects.filter(
                assignment__stream=stream,
                day=day,
                session=session,
                term=active_year.current_term
            ).delete()
            
            # 3. Create New Slot
            timetable = Timetable(
                assignment=assignment,
                classroom=classroom,
                day=day,
                session=session,
                term=active_year.current_term
            )
            timetable.full_clean()
            timetable.save()
            messages.success(request, _(f"Slot updated: {assignment.subject.name} by {assignment.teacher.get_full_name()}."))

        except ValidationError as e:
            messages.error(request, _(f"Conflict: {e.messages[0]}"))

        except Exception as e:
            messages.error(request, _(f"Error: {str(e)}"))

            
        return redirect(f"{request.path}?stream={stream_id}")

    # Querysets
    active_year = AcademicYear.objects.filter(is_active=True).first()
    streams = Stream.objects.all().select_related('level', 'classroom').order_by('level__order', 'name')
    timetables = Timetable.objects.filter(assignment__academic_year=active_year).select_related('assignment__subject', 'assignment__teacher', 'assignment__stream', 'classroom', 'session')
    
    if selected_stream_id:
        timetables = timetables.filter(assignment__stream_id=selected_stream_id, term=active_year.current_term) # Filter by current term
        selected_stream = get_object_or_404(Stream, id=selected_stream_id)
    else:
        selected_stream = None

    classrooms = Classroom.objects.all()
    sessions = AcademicSession.objects.all().order_by('start_time')
    
    if selected_stream and config.has_multi_shift:
        sessions = sessions.filter(shift=selected_stream.shift)
        
    days = Timetable.DAYS
    
    # Pass all subjects and teachers for the dynamic dropdowns
    subjects = Subject.objects.all().order_by('name')
    teachers = User.objects.filter(role='TEACHER').prefetch_related('specialized_subjects').order_by('first_name', 'last_name')
    
    # Prepare a 2D grid: days (rows) x sessions (columns)
    grid = []
    for day_code, day_name in days:
        row = []
        for session in sessions:
            # Find timetable entry for this specific stream, day and session
            tt = next((item for item in timetables if item.day == day_code and item.session_id == session.id), None)
            row.append((session, tt))
        grid.append(row)

    return render(request, 'core/academic/timetable_builder.html', {
        'days_with_grid': zip(days, grid),
        'subjects': subjects,
        'teachers': teachers,
        'classrooms': classrooms,
        'days': days,
        'sessions': sessions,
        'streams': streams,
        'selected_stream': selected_stream,
        'config': config,
        'active_year': active_year,
        'terms': AcademicYear.TERM_CHOICES,
    })

@user_passes_test(is_academic)
def clear_timetable(request):
    if request.method == 'POST':
        stream_id = request.POST.get('stream_id')
        clear_all = request.POST.get('clear_all') == 'true'
        active_year = AcademicYear.objects.filter(is_active=True).first()
        
        if not active_year:
            messages.error(request, _("No active year found."))
            return redirect('timetable_builder')

        if clear_all:
            Timetable.objects.filter(assignment__academic_year=active_year, term=active_year.current_term).delete()
            messages.success(request, _(f"Timetable for {active_year.get_current_term_display()} has been cleared."))

            return redirect('timetable_builder')
        elif stream_id:
            Timetable.objects.filter(assignment__stream_id=stream_id, term=active_year.current_term).delete()
            messages.success(request, _(f"Timetable for this class in {active_year.get_current_term_display()} cleared successfully."))

            return redirect(f"{reverse('timetable_builder')}?stream={stream_id}")
            
    return redirect('timetable_builder')
