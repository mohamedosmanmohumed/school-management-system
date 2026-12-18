import io
from django.http import HttpResponse
from django.template.loader import get_template
from xhtml2pdf import pisa
import os
from django.conf import settings
from .models import SchoolConfig, Grade
from django.utils import timezone

def render_to_pdf(template_src, context_dict={}):
    template = get_template(template_src)
    html  = template.render(context_dict)
    result = io.BytesIO()
    pdf = pisa.pisaDocument(io.BytesIO(html.encode("utf-8")), result)
    if not pdf.err:
        return HttpResponse(result.getvalue(), content_type='application/pdf')
    return None

def generate_student_report_card(student, lang='en'):
    from .models import AcademicYear
    active_year = AcademicYear.objects.filter(is_active=True).first()
    grades = Grade.objects.filter(student=student)
    if active_year:
        grades = grades.filter(academic_year=active_year)
    
    config = SchoolConfig.objects.first()
    
    # Calculate Cumulative Attendance for the Year
    from .academic_utils import count_expected_sessions
    from .models import SubjectAssignment, Subject, Attendance
    from datetime import date
    
    today = date.today()
    start_date = active_year.start_date if active_year else today
    end_date = min(today, active_year.end_date) if active_year and active_year.end_date else today
    
    total_expected = 0
    total_absent = 0
    
    # Aggregate across all subjects assigned to student's stream this year
    subjects_assigned = Subject.objects.filter(
        subjectassignment__stream=student.stream,
        subjectassignment__academic_year=active_year
    ).distinct()
    
    for subject in subjects_assigned:
        all_assigns = SubjectAssignment.objects.filter(subject=subject, stream=student.stream, academic_year=active_year)
        for a in all_assigns:
            total_expected += count_expected_sessions(a, start_date, end_date, active_year)
            total_absent += Attendance.objects.filter(student=student, assignment=a, status='ABSENT', date__gte=start_date).count()
            
    attendance_pct = round(((total_expected - total_absent) / total_expected * 100) if total_expected > 0 else 100.0, 1)
    
    context = {
        'student': student,
        'grades': grades,
        'active_year': active_year,
        'config': config,
        'attendance_percentage': attendance_pct,
        'lang': lang,
        'date': timezone.now().strftime('%Y-%m-%d'),
        'font_regular': os.path.join(settings.BASE_DIR, 'core', 'static', 'fonts', 'Amiri-Regular.ttf').replace('\\', '/'),
        'font_bold': os.path.join(settings.BASE_DIR, 'core', 'static', 'fonts', 'Amiri-Bold.ttf').replace('\\', '/'),
    }
    
    return render_to_pdf('core/academic/report_card.html', context)
