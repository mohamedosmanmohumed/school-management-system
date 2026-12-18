from django.utils import timezone
from django.db.models import Q, Count, Avg, Sum, F
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from decimal import Decimal
from datetime import datetime, timedelta
import logging

from .models import (
    TeacherPerformance, TeacherActivityLog, TeacherAttendanceSession,
    User, SubjectAssignment, Attendance, AcademicYear, Assessment, AssessmentScore
)

logger = logging.getLogger(__name__)

class TeacherPerformanceTracker:
    """Utility class to track and calculate teacher performance metrics"""
    
    @staticmethod
    def log_teacher_activity(teacher, activity_type, request=None, **metadata):
        """Log teacher activity for performance tracking"""
        try:
            log_data = {
                'teacher': teacher,
                'activity_type': activity_type,
                'metadata': metadata
            }
            
            if request:
                log_data.update({
                    'ip_address': TeacherPerformanceTracker._get_client_ip(request),
                    'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                    'session_id': request.session.session_key
                })
            
            TeacherActivityLog.objects.create(**log_data)
        except Exception as e:
            logger.error(f"Error logging teacher activity: {e}")
    
    @staticmethod
    def track_attendance_session(teacher, assignment, session, date, start_time, end_time=None):
        """Track attendance taking session for performance metrics"""
        try:
            # Calculate duration
            duration = None
            if start_time and end_time:
                duration = Decimal(str((end_time - start_time).total_seconds() / 60))
            
            # Get student count for this assignment
            total_students = Student.objects.filter(
                stream=assignment.stream,
                status='ACTIVE'
            ).count()
            
            # Count attendance records already marked
            students_marked = Attendance.objects.filter(
                assignment=assignment,
                session=session,
                date=date
            ).count()
            
            # Calculate completion rate
            completion_rate = Decimal('0.00')
            if total_students > 0:
                completion_rate = Decimal(str((students_marked / total_students) * 100))
            
            # Create or update attendance session record
            session_record, created = TeacherAttendanceSession.objects.update_or_create(
                teacher=teacher,
                assignment=assignment,
                session=session,
                date=date,
                defaults={
                    'start_time': start_time,
                    'end_time': end_time,
                    'duration_minutes': duration,
                    'students_marked': students_marked,
                    'total_students': total_students,
                    'completion_rate': completion_rate
                }
            )
            
            return session_record
        except Exception as e:
            logger.error(f"Error tracking attendance session: {e}")
            return None
    
    @staticmethod
    def calculate_teacher_metrics(teacher, academic_year, term):
        """Calculate comprehensive performance metrics for a teacher"""
        try:
            # Get or create performance record
            performance, created = TeacherPerformance.objects.get_or_create(
                teacher=teacher,
                academic_year=academic_year,
                term=term,
                defaults={}
            )
            
            # Calculate attendance metrics
            attendance_metrics = TeacherPerformanceTracker._calculate_attendance_metrics(
                teacher, academic_year, term
            )
            
            # Calculate system usage metrics
            usage_metrics = TeacherPerformanceTracker._calculate_usage_metrics(
                teacher, academic_year, term
            )
            
            # Calculate academic metrics
            academic_metrics = TeacherPerformanceTracker._calculate_academic_metrics(
                teacher, academic_year, term
            )
            
            # Update performance record
            performance.total_sessions = attendance_metrics['total_sessions']
            performance.attendance_taken_sessions = attendance_metrics['attendance_taken_sessions']
            performance.attendance_compliance_rate = attendance_metrics['compliance_rate']
            performance.avg_attendance_time_minutes = attendance_metrics['avg_time']
            
            performance.total_logins = usage_metrics['total_logins']
            performance.last_login = usage_metrics['last_login']
            performance.avg_daily_usage_minutes = usage_metrics['avg_daily_usage']
            
            performance.assessments_created = academic_metrics['assessments_created']
            performance.grades_submitted = academic_metrics['grades_submitted']
            performance.grade_submission_rate = academic_metrics['grade_submission_rate']
            
            performance.save()
            return performance
            
        except Exception as e:
            logger.error(f"Error calculating teacher metrics: {e}")
            return None
    
    @staticmethod
    def _calculate_attendance_metrics(teacher, academic_year, term):
        """Calculate attendance-related performance metrics"""
        # Get all assigned sessions for this teacher
        assignments = SubjectAssignment.objects.filter(
            teacher=teacher,
            academic_year=academic_year,
            term=term
        )
        
        total_sessions = 0
        attendance_taken_sessions = 0
        total_duration = Decimal('0.00')
        session_count = 0
        
        for assignment in assignments:
            # Count total scheduled sessions
            scheduled_sessions = Timetable.objects.filter(
                assignment=assignment,
                term=term
            ).count()
            total_sessions += scheduled_sessions
            
            # Count attendance sessions with actual attendance taken
            attendance_sessions = TeacherAttendanceSession.objects.filter(
                teacher=teacher,
                assignment=assignment,
                date__gte=academic_year.start_date,
                date__lte=academic_year.end_date or timezone.now().date()
            )
            
            attendance_taken_sessions += attendance_sessions.count()
            
            # Calculate average time taken
            for session in attendance_sessions:
                if session.duration_minutes:
                    total_duration += session.duration_minutes
                    session_count += 1
        
        avg_time = total_duration / session_count if session_count > 0 else Decimal('0.00')
        compliance_rate = Decimal('0.00')
        if total_sessions > 0:
            compliance_rate = Decimal(str((attendance_taken_sessions / total_sessions) * 100))
        
        return {
            'total_sessions': total_sessions,
            'attendance_taken_sessions': attendance_taken_sessions,
            'compliance_rate': compliance_rate.quantize(Decimal('0.01')),
            'avg_time': avg_time.quantize(Decimal('0.01'))
        }
    
    @staticmethod
    def _calculate_usage_metrics(teacher, academic_year, term):
        """Calculate system usage metrics"""
        # Get login activities within the academic year period
        logins = TeacherActivityLog.objects.filter(
            teacher=teacher,
            activity_type='LOGIN',
            timestamp__gte=academic_year.start_date,
            timestamp__lte=academic_year.end_date or timezone.now()
        )
        
        total_logins = logins.count()
        last_login = logins.first().timestamp if logins.exists() else None
        
        # Calculate average daily usage
        total_usage = TeacherActivityLog.objects.filter(
            teacher=teacher,
            timestamp__gte=academic_year.start_date,
            timestamp__lte=academic_year.end_date or timezone.now()
        ).aggregate(
            total_duration=Sum('duration_minutes')
        )['total_duration'] or Decimal('0.00')
        
        # Calculate days in academic year
        days_in_year = (academic_year.end_date or timezone.now().date() - academic_year.start_date).days + 1
        avg_daily_usage = total_usage / days_in_year if days_in_year > 0 else Decimal('0.00')
        
        return {
            'total_logins': total_logins,
            'last_login': last_login,
            'avg_daily_usage': avg_daily_usage.quantize(Decimal('0.01'))
        }
    
    @staticmethod
    def _calculate_academic_metrics(teacher, academic_year, term):
        """Calculate academic activity metrics"""
        assignments = SubjectAssignment.objects.filter(
            teacher=teacher,
            academic_year=academic_year,
            term=term
        )
        
        # Count assessments created
        assessments_created = Assessment.objects.filter(
            assignment__in=assignments
        ).count()
        
        # Count grades submitted
        grades_submitted = AssessmentScore.objects.filter(
            assessment__assignment__in=assignments,
            graded_by=teacher
        ).count()
        
        # Calculate grade submission rate (based on total possible grades)
        total_students = Student.objects.filter(
            stream__in=assignments.values('stream'),
            status='ACTIVE'
        ).distinct().count()
        
        grade_submission_rate = Decimal('0.00')
        if total_students > 0 and assignments.exists():
            total_possible_grades = total_students * assignments.count()
            if total_possible_grades > 0:
                grade_submission_rate = Decimal(str((grades_submitted / total_possible_grades) * 100))
        
        return {
            'assessments_created': assessments_created,
            'grades_submitted': grades_submitted,
            'grade_submission_rate': grade_submission_rate.quantize(Decimal('0.01'))
        }
    
    @staticmethod
    def _get_client_ip(request):
        """Get client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    @staticmethod
    def generate_performance_summary(academic_year, term=None):
        """Generate comprehensive performance summary for all teachers"""
        teachers = User.objects.filter(role='TEACHER', is_active=True)
        
        summary_data = []
        for teacher in teachers:
            performance = TeacherPerformanceTracker.calculate_teacher_metrics(
                teacher, academic_year, term or 'TERM1'
            )
            if performance:
                summary_data.append({
                    'teacher': teacher,
                    'performance': performance,
                    'detailed_metrics': TeacherPerformanceTracker._get_detailed_metrics(
                        teacher, academic_year, term or 'TERM1'
                    )
                })
        
        # Sort by overall score
        summary_data.sort(key=lambda x: x['performance'].overall_score, reverse=True)
        return summary_data
    
    @staticmethod
    def _get_detailed_metrics(teacher, academic_year, term):
        """Get detailed breakdown of teacher performance"""
        # Get recent activities
        recent_activities = TeacherActivityLog.objects.filter(
            teacher=teacher,
            timestamp__gte=timezone.now() - timedelta(days=30)
        ).order_by('-timestamp')[:10]
        
        # Get attendance sessions
        attendance_sessions = TeacherAttendanceSession.objects.filter(
            teacher=teacher,
            date__gte=timezone.now() - timedelta(days=30)
        ).order_by('-date')[:10]
        
        return {
            'recent_activities': recent_activities,
            'attendance_sessions': attendance_sessions,
            'activity_summary': TeacherActivityLog.objects.filter(
                teacher=teacher,
                timestamp__gte=timezone.now() - timedelta(days=30)
            ).values('activity_type').annotate(count=Count('id'))
        }

# Decorator for automatic activity logging
def track_teacher_activity(activity_type):
    """Decorator to automatically track teacher activities"""
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            if request.user.is_authenticated and request.user.role == 'TEACHER':
                TeacherPerformanceTracker.log_teacher_activity(
                    request.user, 
                    activity_type, 
                    request,
                    view_name=view_func.__name__,
                    args=args,
                    kwargs=kwargs
                )
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
