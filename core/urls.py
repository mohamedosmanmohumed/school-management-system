from django.urls import path
from django.shortcuts import redirect
from django.contrib.auth import views as auth_views
from . import views_admin
from . import views_academic
from . import views_registrar
from . import views_student
from . import views_teacher
from . import views_developer
from . import views_finance
from . import views_transportation

urlpatterns = [
    # Auth
    path('login/', auth_views.LoginView.as_view(template_name='core/registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),

    # Root URL
    path('', views_admin.dashboard_redirect, name='dashboard_redirect'),

    # Security & Dashboard Redirection
    path('password-change/', views_admin.password_change, name='password_change'),
    path('dashboard/', views_admin.dashboard_redirect, name='dashboard_redirect_home'),

    # Admin Module
    path('admin/dashboard/', views_admin.admin_dashboard, name='admin_dashboard'),
    path('admin/users/', views_admin.user_list, name='user_list'),
    path('admin/users/create/', views_admin.user_create, name='user_create'),
    path('admin/users/<int:user_id>/edit/', views_admin.user_edit, name='user_edit'),
    path('admin/users/<int:user_id>/toggle/', views_admin.user_toggle_status, name='user_toggle_status'),
    path('admin/users/<int:user_id>/reset-password/', views_admin.generate_temp_password, name='generate_temp_password'),
    path('admin/config/', views_admin.school_config, name='school_config'),
    path('admin/admission/', views_admin.student_admission, name='student_admission'),
    path('admin/transfers/', views_admin.transfer_hub, name='transfer_hub'),
    path('admin/transfers/<int:student_id>/initiate-out/', views_admin.initiate_transfer_out, name='initiate_transfer_out'),

    # Developer Module (hidden from admin)
    path('developer/dashboard/', views_developer.developer_dashboard, name='developer_dashboard'),

    # Academic Module
    path('academic/dashboard/', views_academic.academic_dashboard, name='academic_dashboard'),
    path('academic/shuffle/', views_academic.stream_shuffle, name='stream_shuffle'),
    path('academic/classes/', views_academic.manage_classes, name='manage_classes'),
    path('academic/classes/<int:class_id>/edit/', views_academic.edit_class, name='edit_class'),
    path('academic/classes/<int:class_id>/delete/', views_academic.delete_class, name='delete_class'),
    path('academic/gradebook/<int:assignment_id>/', views_academic.gradebook_entry, name='gradebook_entry'),
    path('academic/assignment/<int:assignment_id>/assessments/', views_academic.assessment_list, name='assessment_list'),
    path('academic/assessment/<int:assessment_id>/edit/', views_academic.edit_assessment, name='edit_assessment'),
    path('academic/assessment/<int:assessment_id>/delete/', views_academic.delete_assessment, name='delete_assessment'),
    path('academic/assessment/<int:assessment_id>/scores/', views_academic.assessment_scoring, name='assessment_scoring'),
    path('academic/report-card/<int:student_id>/', views_academic.student_report_card, name='student_report_card'),
    path('academic/promotion/', views_academic.promotion_wizard, name='promotion_wizard'),
    path('academic/farewell/', views_academic.graduation_farewell, name='graduation_farewell'),
    path('academic/timetable/', views_academic.timetable_builder, name='timetable_builder'),
    path('academic/timetable/clear/', views_academic.clear_timetable, name='clear_timetable'),
    path('academic/schedule-config/', views_academic.schedule_config, name='schedule_config'),
    path('academic/generate-sessions/', views_academic.generate_sessions_view, name='generate_sessions_view'),

    # Registrar Module
    path('registrar/dashboard/', views_registrar.registrar_dashboard, name='registrar_dashboard'),
    path('registrar/students/register/', views_registrar.student_registration, name='student_registration'),
    path('registrar/students/register/download-template/', views_registrar.download_student_template, name='download_student_template'),
    path('registrar/students/register/bulk-upload/', views_registrar.bulk_student_upload, name='bulk_student_upload'),
    path('registrar/students/list/', views_registrar.student_list, name='student_list'),
    path('registrar/students/<int:student_id>/edit/', views_registrar.student_edit, name='student_edit'),
    path('registrar/students/<int:student_id>/delete/', views_registrar.student_delete, name='student_delete'),
    path('registrar/teacher-registration/', views_registrar.teacher_registration, name='teacher_registration'),
    path('registrar/teachers/', views_registrar.teacher_list, name='teacher_list'),
    path('registrar/teachers/<int:teacher_id>/update-expertise/', views_registrar.update_teacher_expertise, name='update_teacher_expertise'),
    path('registrar/teachers/<int:teacher_id>/delete/', views_registrar.teacher_delete, name='teacher_delete'),
    path('registrar/attendance/', views_registrar.attendance_management, name='attendance_management'),
    path('registrar/assessments/', views_registrar.assessments_overview, name='assessments_overview'),
    path('registrar/mark-entry-hub/', views_registrar.mark_entry_hub, name='mark_entry_hub'),
    path('registrar/attendance/missed/', views_registrar.missed_attendance_report, name='missed_attendance_report'),
    # Backward-compatible alias used by older templates.
    path('registrar/attendance/teacher-report/', views_registrar.missed_attendance_report, name='teacher_attendance_report'),
    path('registrar/attendance/unlock/', views_registrar.unlock_attendance_session, name='unlock_attendance_session'),
    path('registrar/attendance/absent-report/', views_registrar.absent_students_report, name='absent_students_report'),
    path('registrar/marks-audit/', views_registrar.marks_audit, name='marks_audit'),
    path('registrar/marks-audit/export/', views_registrar.export_marks_audit, name='export_marks_audit'),
    path('registrar/grade-scale/', views_registrar.grade_scale_management, name='grade_scale_management'),
    path('registrar/sessions/', views_registrar.session_list, name='session_list'),
    path('registrar/sessions/create/', views_registrar.session_create, name='session_create'),
    path('registrar/subjects/', views_registrar.subject_list, name='subject_list'),
    path('registrar/subjects/create/', views_registrar.subject_create, name='subject_create'),
    
    # Academic Year Management
    path('registrar/years/', views_registrar.academic_year_list, name='academic_year_list'),
    path('registrar/years/start/', views_registrar.start_academic_year, name='start_academic_year'),
    path('registrar/years/edit/<int:year_id>/', views_registrar.update_academic_year, name='edit_academic_year'),
    path('registrar/years/end/<int:year_id>/', views_registrar.end_academic_year, name='end_academic_year'),
    path('registrar/years/reopen/<int:year_id>/', views_registrar.reopen_academic_year, name='reopen_academic_year'),
    path('registrar/years/set-term/', views_registrar.switch_term, name='switch_term'),
    path('registrar/promotion-review/', views_registrar.promotion_review, name='promotion_review'),
    path('registrar/promotion-override/<int:student_id>/', views_registrar.toggle_promotion_override, name='toggle_promotion_override'),
    path('registrar/bulk-promotion-override/', views_registrar.bulk_toggle_promotion_override, name='bulk_promotion_override'),

    # Historical Data
    path('registrar/history/', views_registrar.historical_data_overview, name='historical_data_overview'),
    path('registrar/history/<int:year_id>/', views_registrar.year_historical_data, name='year_historical_data'),
    path('registrar/history/<int:year_id>/subject/<int:assignment_id>/', views_registrar.subject_attendance_detail, name='subject_attendance_detail'),
    
    # Teacher Performance Analytics
    path('registrar/teacher-performance/', views_registrar.teacher_performance_dashboard, name='teacher_performance_dashboard'),
    path('registrar/teacher-attendance-report/', views_registrar.missed_attendance_report, name='teacher_attendance_report'),
    path('registrar/teacher-performance/<int:teacher_id>/', views_registrar.teacher_performance_detail, name='teacher_performance_detail'),
    path('registrar/teacher-performance/refresh/', views_registrar.refresh_teacher_performance, name='refresh_teacher_performance'),
    path('registrar/teacher-performance/export/', views_registrar.export_teacher_performance, name='export_teacher_performance'),
    
    # Teacher Module
    path('teacher/dashboard/', views_teacher.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/schedule/', views_teacher.teacher_schedule, name='teacher_schedule'),
    path('teacher/request-unlock/', views_teacher.request_unlock, name='request_unlock'),
    path('teacher/assessments/', views_teacher.teacher_assessments, name='teacher_assessments'),
    path('teacher/attendance/<int:timetable_id>/', views_teacher.take_attendance, name='take_attendance'),
    path('registrar/unlock-requests/<int:request_id>/resolve/', views_registrar.resolve_unlock_request, name='resolve_unlock_request'),

    # Student Module
    path('student/dashboard/', views_student.student_dashboard, name='student_dashboard'),
    path('student/subjects/', views_student.student_subjects, name='student_subjects'),
    path('student/assessments/', views_student.student_assessments, name='student_assessments'),
    path('student/attendance/analytics/', views_student.student_attendance_analytics, name='student_attendance_analytics'),
    path('student/attendance/leaves/', views_student.student_leave_history, name='student_leave_history'),
    path('student/history/', views_student.student_history, name='student_history'),
    path('student/assessment/<int:assignment_id>/', views_student.student_assessment_detail, name='student_assessment_detail'),
    path('student/timetable/', views_student.student_timetable, name='student_timetable'),

    # Language Switcher
    path('set-language/', views_admin.set_language, name='set_language'),

    # Finance Module
    path('finance/dashboard/', views_finance.finance_dashboard, name='finance_dashboard'),
    path('finance/students/', views_finance.student_finance_list, name='student_finance_list'),
    path('finance/students/<int:student_id>/', views_finance.student_finance_detail, name='student_finance_detail'),
    path('finance/payments/create/', views_finance.create_payment, name='create_payment'),
    path('finance/payments/create/<int:student_id>/', views_finance.create_payment, name='create_payment_for_student'),
    path('finance/payments/<int:payment_id>/receipt/', views_finance.payment_receipt, name='payment_receipt'),
    path('finance/fee-structures/', views_finance.fee_structure_list, name='fee_structure_list'),
    path('finance/fee-structures/create/', views_finance.create_fee_structure, name='create_fee_structure'),
    path('finance/fee-structures/<int:fee_id>/edit/', views_finance.edit_fee_structure, name='edit_fee_structure'),
    path('finance/waivers/create/<int:student_id>/', views_finance.create_waiver, name='create_waiver'),
    path('finance/invoices/generate/', views_finance.generate_invoices, name='generate_invoices'),
    path('finance/reports/payments/', views_finance.payment_report, name='payment_report'),
    path('finance/reports/payments/export/', views_finance.export_payments_csv, name='export_payments_csv'),
    path('finance/free-students/', views_finance.free_students_list, name='free_students_list'),
    path('finance/setup-guide/', views_finance.fee_setup_guide, name='fee_setup_guide'),
    path('finance/monthly-class-report/', views_finance.monthly_class_report, name='monthly_class_report'),
    path('finance/monthly-class-report/print/', views_finance.monthly_class_report_printable, name='monthly_class_report_printable'),
    path('finance/monthly-class-report/pdf/', views_finance.monthly_class_report_pdf, name='monthly_class_report_pdf'),
    path('finance/student-fee-dashboard/', views_finance.student_fee_dashboard, name='student_fee_dashboard'),
    path('finance/monthly-setup/', views_finance.monthly_fee_setup, name='monthly_fee_setup'),
    path('finance/monthly-dashboard/', views_finance.monthly_dashboard, name='monthly_dashboard'),
    path('finance/enhanced-payment/', views_finance.enhanced_payment, name='enhanced_payment'),
    path('finance/payment-history/', views_finance.payment_history, name='payment_history'),
    path('finance/payment/<int:payment_id>/edit/', views_finance.payment_edit, name='payment_edit'),
    path('api/student-lookup/<str:student_id>/', views_finance.student_lookup_api, name='student_lookup_api'),
    path('finance/receipt/<int:payment_id>/', views_finance.payment_receipt, name='payment_receipt'),
    path('finance/receipt/<int:payment_id>/print/', views_finance.payment_receipt_printable, name='payment_receipt_printable'),
    path('finance/exchange-rates/', views_finance.exchange_rate_list, name='exchange_rate_list'),
    path('finance/exchange-rates/create/', views_finance.exchange_rate_create, name='exchange_rate_create'),
    path('finance/exchange-rates/<int:rate_id>/edit/', views_finance.exchange_rate_edit, name='exchange_rate_edit'),
    path('api/exchange-rate/', views_finance.exchange_rate_api, name='exchange_rate_api'),

    # Transportation Module
    path('transportation/dashboard/', views_transportation.transportation_dashboard, name='transportation_dashboard'),
    path('transportation/vehicles/', views_transportation.VehicleListView.as_view(), name='vehicle_list'),
    path('transportation/vehicles/create/', views_transportation.VehicleCreateView.as_view(), name='vehicle_create'),
    path('transportation/vehicles/<int:pk>/edit/', views_transportation.VehicleUpdateView.as_view(), name='vehicle_edit'),
    path('transportation/vehicles/<int:pk>/delete/', views_transportation.VehicleDeleteView.as_view(), name='vehicle_delete'),
    path('transportation/routes/', views_transportation.RouteListView.as_view(), name='route_list'),
    path('transportation/routes/create/', views_transportation.RouteCreateView.as_view(), name='route_create'),
    path('transportation/routes/<int:pk>/edit/', views_transportation.RouteUpdateView.as_view(), name='route_edit'),
    path('transportation/routes/<int:pk>/delete/', views_transportation.RouteDeleteView.as_view(), name='route_delete'),
    path('transportation/students/', views_transportation.StudentTransportationListView.as_view(), name='student_transportation_list'),
    path('transportation/students/create/', views_transportation.StudentTransportationCreateView.as_view(), name='student_transportation_create'),
    path('transportation/students/<int:pk>/edit/', views_transportation.StudentTransportationUpdateView.as_view(), name='student_transportation_edit'),
    path('transportation/students/<int:pk>/delete/', views_transportation.StudentTransportationDeleteView.as_view(), name='student_transportation_delete'),
    path('transportation/reports/', views_transportation.transportation_reports, name='transportation_reports'),
    path('api/transportation/route/<int:route_id>/capacity/', views_transportation.get_route_capacity, name='route_capacity_api'),
    path('api/transportation/vehicle/<int:vehicle_id>/details/', views_transportation.get_vehicle_details, name='vehicle_details_api'),
]
