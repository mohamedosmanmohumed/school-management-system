from django.contrib import admin
from .models import (
    User, Student, Finance, FeeStructure, Payment, FeeWaiver, FeeInvoice,
    AcademicYear, Level, Stream, Subject, Classroom, SchoolConfig,
    SubjectAssignment, Timetable, GradeScale, Grade, Attendance,
    AttendanceLockOverride, Assessment, AssessmentScore, UnlockRequest,
    TransferRecord
)

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ['username', 'first_name', 'last_name', 'email', 'role', 'is_active']
    list_filter = ['role', 'is_active']
    search_fields = ['username', 'first_name', 'last_name', 'email']
    ordering = ['username']

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['user', 'admission_number', 'current_level', 'stream', 'status']
    list_filter = ['status', 'current_level', 'stream']
    search_fields = ['user__first_name', 'user__last_name', 'admission_number']
    ordering = ['admission_number']

@admin.register(Finance)
class FinanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'is_free_student', 'balance_usd', 'total_fees_paid', 'total_fees_required']
    list_filter = ['is_free_student']
    search_fields = ['student__user__first_name', 'student__user__last_name', 'student__admission_number']
    ordering = ['student__admission_number']

@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = ['name', 'fee_type', 'level', 'academic_year', 'amount', 'is_mandatory']
    list_filter = ['fee_type', 'level', 'academic_year', 'is_mandatory']
    search_fields = ['name', 'level__name']
    ordering = ['level', 'fee_type', 'name']

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['receipt_number', 'student', 'amount', 'payment_method', 'payment_date', 'processed_by']
    list_filter = ['payment_method', 'payment_date']
    search_fields = ['receipt_number', 'student__user__first_name', 'student__user__last_name', 'student__admission_number']
    ordering = ['-payment_date']
    readonly_fields = ['receipt_number', 'payment_date']

@admin.register(FeeWaiver)
class FeeWaiverAdmin(admin.ModelAdmin):
    list_display = ['student', 'waiver_type', 'percentage', 'fixed_amount', 'academic_year', 'approved_by', 'is_active']
    list_filter = ['waiver_type', 'academic_year', 'is_active']
    search_fields = ['student__user__first_name', 'student__user__last_name', 'student__admission_number']
    ordering = ['-approved_date']

@admin.register(FeeInvoice)
class FeeInvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'student', 'academic_year', 'term', 'total_amount', 'status', 'due_date']
    list_filter = ['status', 'term', 'academic_year']
    search_fields = ['invoice_number', 'student__user__first_name', 'student__user__last_name', 'student__admission_number']
    ordering = ['-issue_date']
    readonly_fields = ['invoice_number', 'issue_date']

@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'status', 'current_term', 'start_date', 'end_date']
    list_filter = ['is_active', 'status', 'current_term']
    ordering = ['-start_date']

@admin.register(Level)
class LevelAdmin(admin.ModelAdmin):
    list_display = ['name', 'order', 'is_exit_level']
    ordering = ['order']

@admin.register(Stream)
class StreamAdmin(admin.ModelAdmin):
    list_display = ['name', 'level', 'shift', 'classroom']
    list_filter = ['shift', 'level']
    ordering = ['level', 'name']

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'code']
    search_fields = ['name', 'code']
    ordering = ['name']

@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ['name', 'capacity']
    ordering = ['name']

@admin.register(SchoolConfig)
class SchoolConfigAdmin(admin.ModelAdmin):
    list_display = ['name', 'school_type', 'has_multi_shift']
    list_filter = ['school_type', 'has_multi_shift']

@admin.register(SubjectAssignment)
class SubjectAssignmentAdmin(admin.ModelAdmin):
    list_display = ['subject', 'teacher', 'level', 'stream', 'academic_year', 'term']
    list_filter = ['academic_year', 'term', 'level', 'subject']
    search_fields = ['subject__name', 'teacher__first_name', 'teacher__last_name']
    ordering = ['-academic_year', 'level', 'stream', 'subject']

@admin.register(Timetable)
class TimetableAdmin(admin.ModelAdmin):
    list_display = ['assignment', 'day', 'session', 'classroom', 'term']
    list_filter = ['day', 'term', 'assignment__academic_year']
    ordering = ['day', 'session']

@admin.register(GradeScale)
class GradeScaleAdmin(admin.ModelAdmin):
    list_display = ['letter', 'min_score', 'max_score', 'remark']
    ordering = ['-min_score']

@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ['student', 'subject', 'academic_year', 'total_score']
    list_filter = ['academic_year', 'subject']
    search_fields = ['student__user__first_name', 'student__user__last_name', 'subject__name']
    ordering = ['-academic_year', 'student', 'subject']

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'assignment', 'date', 'status', 'term']
    list_filter = ['status', 'date', 'term']
    search_fields = ['student__user__first_name', 'student__user__last_name']
    ordering = ['-date']

@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'assignment', 'type', 'max_marks', 'due_date', 'created_at']
    list_filter = ['type', 'assignment__academic_year', 'due_date']
    search_fields = ['name', 'assignment__subject__name']
    ordering = ['-created_at']

@admin.register(AssessmentScore)
class AssessmentScoreAdmin(admin.ModelAdmin):
    list_display = ['assessment', 'student', 'score']
    list_filter = ['assessment__type']
    search_fields = ['student__user__first_name', 'student__user__last_name', 'assessment__name']
    ordering = ['-assessment__created_at']

@admin.register(UnlockRequest)
class UnlockRequestAdmin(admin.ModelAdmin):
    list_display = ['teacher', 'assignment', 'session', 'date', 'created_at', 'is_resolved']
    list_filter = ['is_resolved', 'date']
    search_fields = ['teacher__first_name', 'teacher__last_name', 'assignment__subject__name']
    ordering = ['-created_at']

@admin.register(TransferRecord)
class TransferRecordAdmin(admin.ModelAdmin):
    list_display = ['student', 'transfer_type', 'date', 'completed']
    list_filter = ['transfer_type', 'completed']
    search_fields = ['student__user__first_name', 'student__user__last_name']
    ordering = ['-date']
