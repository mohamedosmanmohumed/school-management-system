from django.utils.translation import gettext as _
import secrets
import string
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test, login_required
from django.contrib import messages
from django.db.models import Sum, Q, Count
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from datetime import datetime, date
from django.core.paginator import Paginator
from decimal import Decimal
import csv

from .models import (
    User, Student, Finance, FeeStructure, Payment, FeeWaiver, 
    FeeInvoice, AcademicYear, Level, ExchangeRate, Stream, SchoolConfig,
    MonthlyPaymentObligation
)
from .utils_reports import render_to_pdf
from .forms import (
    FeeStructureForm, PaymentForm, FeeWaiverForm, FeeInvoiceForm,
    StudentFinanceForm, MonthlyFeeSetupForm, StudentFeeCategoryForm, EnhancedPaymentForm
)
from .enhanced_forms import EnhancedPaymentForm as NewEnhancedPaymentForm, HybridPaymentForm, ExchangeRateForm

def is_finance(user):
    return user.is_authenticated and user.role in ('FINANCE', 'ADMIN', 'DEVELOPER')

def is_finance_or_admin(user):
    return user.is_authenticated and user.role in ('FINANCE', 'ADMIN', 'DEVELOPER')

@user_passes_test(is_finance)
def finance_dashboard(request):
    """Main dashboard for finance officers"""
    current_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Get statistics
    total_students = Student.objects.filter(status='ACTIVE').count()
    total_fees_collected = Payment.objects.filter(
        payment_date__year=timezone.now().year
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    
    outstanding_balance = Finance.objects.aggregate(
        total=Sum('balance_usd')
    )['total'] or Decimal('0.00')
    
    free_students = Finance.objects.filter(is_free_student=True).count()
    
    # Recent payments
    recent_payments = Payment.objects.all().order_by('-payment_date')[:10]
    
    # Overdue invoices
    overdue_invoices = FeeInvoice.objects.filter(
        due_date__lt=date.today(),
        status__in=['SENT', 'PARTIALLY_PAID']
    ).count()
    
    context = {
        'total_students': total_students,
        'total_fees_collected': total_fees_collected,
        'outstanding_balance': outstanding_balance,
        'free_students': free_students,
        'recent_payments': recent_payments,
        'overdue_invoices': overdue_invoices,
        'current_year': current_year,
    }
    
    return render(request, 'core/finance/dashboard.html', context)

@user_passes_test(is_finance)
def student_finance_list(request):
    """List all students with their financial status"""
    search = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    level_filter = request.GET.get('level', '')
    
    students = Student.objects.select_related('user', 'current_level', 'finance').all()
    
    if search:
        students = students.filter(
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(admission_number__icontains=search)
        )
    
    if status_filter:
        if status_filter == 'FREE':
            students = students.filter(finance__is_free_student=True)
        elif status_filter == 'PAID':
            students = students.filter(finance__balance_usd__lte=0)
        elif status_filter == 'PARTIAL':
            students = students.filter(
                finance__balance_usd__gt=0,
                finance__total_fees_paid__gt=0
            )
        elif status_filter == 'UNPAID':
            students = students.filter(
                finance__balance_usd__gt=0,
                finance__total_fees_paid__lte=0
            )
    
    if level_filter:
        students = students.filter(current_level__id=level_filter)
    
    paginator = Paginator(students, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    levels = Level.objects.all()
    
    context = {
        'page_obj': page_obj,
        'levels': levels,
        'search': search,
        'status_filter': status_filter,
        'level_filter': level_filter,
    }
    
    return render(request, 'core/finance/student_finance_list.html', context)

@user_passes_test(is_finance)
def student_finance_detail(request, student_id):
    """Detailed view of a student's financial status"""
    student = get_object_or_404(Student, id=student_id)
    finance, created = Finance.objects.get_or_create(student=student)
    
    # Get payment history
    payments = Payment.objects.filter(student=student).order_by('-payment_date')
    
    # Get invoices
    invoices = FeeInvoice.objects.filter(student=student).order_by('-issue_date')
    
    # Get waivers
    waivers = FeeWaiver.objects.filter(student=student).order_by('-approved_date')
    
    if request.method == 'POST':
        form_type = request.POST.get('form_type', 'basic')
        
        if form_type == 'fee_category':
            form = StudentFeeCategoryForm(request.POST, instance=finance)
            if form.is_valid():
                form.save()
                messages.success(request, _("Student fee category updated successfully."))
                return redirect('student_finance_detail', student_id=student_id)
        else:
            form = StudentFinanceForm(request.POST, instance=finance)
            if form.is_valid():
                form.save()
                messages.success(request, _("Student finance information updated successfully."))
                return redirect('student_finance_detail', student_id=student_id)
    else:
        form = StudentFinanceForm(instance=finance)
    
    # Initialize fee category form
    fee_category_form = StudentFeeCategoryForm(instance=finance)
    
    # Calculate fee breakdown
    fee_breakdown = finance.get_monthly_fee_breakdown()
    
    # Get payment statistics
    current_year = AcademicYear.objects.filter(is_active=True).first()
    current_year_payments = payments.filter(academic_year=current_year) if current_year else payments.none()
    current_year_total = current_year_payments.aggregate(total=Sum('amount'))['total'] or 0
    
    context = {
        'student': student,
        'finance': finance,
        'payments': payments,
        'invoices': invoices,
        'waivers': waivers,
        'form': form,
        'fee_category_form': fee_category_form,
        'fee_breakdown': fee_breakdown,
        'current_year_payments': current_year_payments,
        'current_year_total': current_year_total,
        'current_year': current_year,
    }
    
    return render(request, 'core/finance/student_finance_detail_enhanced.html', context)

@user_passes_test(is_finance)
def create_payment(request, student_id=None):
    """Create a new payment record"""
    student = None
    if student_id:
        student = get_object_or_404(Student, id=student_id)
    
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            payment = form.save(commit=False)
            
            # Generate receipt number
            while True:
                receipt_num = f"RCPT{datetime.now().strftime('%Y%m%d')}{secrets.randbelow(10000):04d}"
                if not Payment.objects.filter(receipt_number=receipt_num).exists():
                    payment.receipt_number = receipt_num
                    break
            
            payment.processed_by = request.user
            payment.save()
            
            messages.success(request, _("Payment recorded successfully. Receipt: {}").format(payment.receipt_number))
            return redirect('payment_receipt', payment_id=payment.id)
    else:
        initial = {}
        if student:
            initial['student'] = student
        form = PaymentForm(initial=initial)
    
    context = {
        'form': form,
        'student': student,
    }
    
    return render(request, 'core/finance/create_payment.html', context)

@user_passes_test(is_finance)
def payment_receipt(request, payment_id):
    """View payment receipt"""
    payment = get_object_or_404(Payment, id=payment_id)
    
    context = {
        'payment': payment,
    }
    return render(request, 'core/finance/payment_receipt.html', context)

@user_passes_test(is_finance)
def payment_receipt_printable(request, payment_id):
    """View printable A5 payment receipt"""
    payment = get_object_or_404(Payment, id=payment_id)
    
    from .models import SchoolConfig
    school_config = SchoolConfig.objects.first()
    
    context = {
        'payment': payment,
        'school_config': school_config
    }
    return render(request, 'core/finance/payment_receipt_printable.html', context)

@user_passes_test(is_finance)
def fee_structure_list(request):
    """List all fee structures"""
    academic_year_filter = request.GET.get('academic_year', '')
    level_filter = request.GET.get('level', '')
    
    # Default to current academic year if no filter is provided
    if not academic_year_filter:
        current_year = AcademicYear.objects.filter(is_active=True).first()
        if current_year:
            academic_year_filter = str(current_year.id)
    
    fee_structures = FeeStructure.objects.select_related('level', 'academic_year').all()
    
    if academic_year_filter:
        fee_structures = fee_structures.filter(academic_year__id=academic_year_filter)
    
    if level_filter:
        fee_structures = fee_structures.filter(level__id=level_filter)
    
    # Order academic years with current first
    academic_years = AcademicYear.objects.all().order_by('-is_active', '-name')
    levels = Level.objects.all()
    
    # Calculate total value
    total_value = fee_structures.aggregate(total=Sum('amount'))['total'] or 0
    
    # Calculate mandatory fees count
    mandatory_fees_count = fee_structures.filter(is_mandatory=True).count()
    
    context = {
        'fee_structures': fee_structures,
        'academic_years': academic_years,
        'levels': levels,
        'academic_year_filter': academic_year_filter,
        'level_filter': level_filter,
        'total_value': total_value,
        'mandatory_fees_count': mandatory_fees_count,
    }
    
    return render(request, 'core/finance/fee_structure_list.html', context)

@user_passes_test(is_finance)
def create_fee_structure(request):
    """Create a new fee structure"""
    if request.method == 'POST':
        form = FeeStructureForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _("Fee structure created successfully."))
            return redirect('fee_structure_list')
    else:
        form = FeeStructureForm()
    
    return render(request, 'core/finance/fee_structure_form.html', {'form': form})

@user_passes_test(is_finance)
def edit_fee_structure(request, fee_id):
    """Edit fee structure"""
    fee_structure = get_object_or_404(FeeStructure, id=fee_id)
    
    if request.method == 'POST':
        form = FeeStructureForm(request.POST, instance=fee_structure)
        if form.is_valid():
            form.save()
            messages.success(request, _("Fee structure updated successfully."))
            return redirect('fee_structure_list')
    else:
        form = FeeStructureForm(instance=fee_structure)
    
    context = {
        'form': form,
        'fee_structure': fee_structure,
    }
    
    return render(request, 'core/finance/fee_structure_form.html', context)

@user_passes_test(is_finance)
def create_waiver(request, student_id):
    """Create a fee waiver for a student"""
    student = get_object_or_404(Student, id=student_id)
    
    if request.method == 'POST':
        form = FeeWaiverForm(request.POST)
        if form.is_valid():
            waiver = form.save(commit=False)
            waiver.student = student
            waiver.approved_by = request.user
            waiver.save()
            
            messages.success(request, _("Fee waiver created successfully."))
            return redirect('student_finance_detail', student_id=student_id)
    else:
        form = FeeWaiverForm(initial={'student': student})
    
    context = {
        'form': form,
        'student': student,
    }
    
    return render(request, 'core/finance/waiver_form.html', context)

@user_passes_test(is_finance)
def generate_invoices(request):
    """Generate invoices for all students"""
    current_year = AcademicYear.objects.filter(is_active=True).first()
    if not current_year:
        messages.error(request, _("No active academic year found."))
        return redirect('finance_dashboard')
    
    term = request.GET.get('term', 'TERM1')
    level_filter = request.GET.get('level', '')
    
    students = Student.objects.filter(status='ACTIVE')
    if level_filter:
        students = students.filter(current_level__id=level_filter)
    
    generated_count = 0
    errors = []
    
    for student in students:
        try:
            # Check if invoice already exists
            existing_invoice = FeeInvoice.objects.filter(
                student=student,
                academic_year=current_year,
                term=term
            ).first()
            
            if existing_invoice:
                continue
            
            # Create new invoice
            invoice_number = f"INV{datetime.now().strftime('%Y%m%d')}{student.admission_number}{secrets.randbelow(100):02d}"
            
            invoice = FeeInvoice.objects.create(
                student=student,
                academic_year=current_year,
                term=term,
                invoice_number=invoice_number,
                due_date=date.today().replace(month=date.today().month + 1),
                status='DRAFT'
            )
            
            invoice.calculate_totals()
            invoice.status = 'SENT'
            invoice.save()
            
            generated_count += 1
            
        except Exception as e:
            errors.append(f"Error for student {student.admission_number}: {str(e)}")
    
    if errors:
        messages.error(request, _("Generated {} invoices with {} errors.").format(generated_count, len(errors)))
    else:
        messages.success(request, _("Successfully generated {} invoices.").format(generated_count))
    
    return redirect('finance_dashboard')

@user_passes_test(is_finance)
def payment_report(request):
    """Generate payment reports"""
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    payment_method = request.GET.get('payment_method', '')
    
    # Default to current academic year date range if no dates provided
    if not start_date or not end_date:
        current_year = AcademicYear.objects.filter(is_active=True).first()
        if current_year:
            if not start_date:
                start_date = current_year.start_date.strftime('%Y-%m-%d')
            if not end_date:
                end_date = (current_year.end_date or timezone.now().date()).strftime('%Y-%m-%d')
    
    payments = Payment.objects.all()
    
    if start_date:
        payments = payments.filter(payment_date__gte=start_date)
    
    if end_date:
        payments = payments.filter(payment_date__lte=end_date)
    
    if payment_method:
        payments = payments.filter(payment_method=payment_method)
    
    # Calculate totals
    total_amount = payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_count = payments.count()
    average_payment = total_amount / total_count if total_count > 0 else Decimal('0.00')
    
    # Group by payment method
    method_totals = payments.values('payment_method').annotate(
        total=Sum('amount'),
        count=Count('id')
    ).order_by('-total')
    
    # Add display names for payment methods
    for method_total in method_totals:
        method_total['payment_method_display'] = dict(Payment.PAYMENT_METHODS).get(method_total['payment_method'], method_total['payment_method'])
    
    # Get academic years for filter dropdown
    academic_years = AcademicYear.objects.all().order_by('-is_active', '-name')
    
    context = {
        'payments': payments.order_by('-payment_date')[:100],  # Last 100 payments
        'total_amount': total_amount,
        'total_count': total_count,
        'average_payment': average_payment,
        'method_totals': method_totals,
        'start_date': start_date,
        'end_date': end_date,
        'payment_method': payment_method,
        'payment_methods': Payment.PAYMENT_METHODS,
        'academic_years': academic_years,
    }
    
    return render(request, 'core/finance/payment_report.html', context)

@user_passes_test(is_finance)
def export_payments_csv(request):
    """Export payments to CSV"""
    payments = Payment.objects.all().order_by('-payment_date')
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="payments.csv"'
    
    writer = csv.writer(response)
    writer.writerow([
        'Receipt Number', 'Student Name', 'Admission Number', 'Amount', 
        'Payment Method', 'Payment Date', 'Processed By'
    ])
    
    for payment in payments:
        writer.writerow([
            payment.receipt_number,
            payment.student.user.get_full_name(),
            payment.student.admission_number,
            payment.amount,
            payment.get_payment_method_display(),
            payment.payment_date.strftime('%Y-%m-%d %H:%M'),
            payment.processed_by.get_full_name() if payment.processed_by else ''
        ])
    
    return response

@user_passes_test(is_finance)
def monthly_class_report(request):
    """Generate monthly payment report by class with comprehensive filtering"""
    level_filter = request.GET.get('level', '')
    stream_filter = request.GET.get('stream', '')
    shift_filter = request.GET.get('shift', '')
    month_filter = request.GET.get('month', '')
    year_filter = request.GET.get('year', '')
    status_filter = request.GET.get('status', '')
    
    # Set default values if not provided
    if not month_filter:
        month_filter = timezone.now().month
    if not year_filter:
        year_filter = timezone.now().year
    try:
        month_filter = int(month_filter)
    except (TypeError, ValueError):
        month_filter = timezone.now().month
    try:
        year_filter = int(year_filter)
    except (TypeError, ValueError):
        year_filter = timezone.now().year
    
    # Get base filter options
    levels_all = Level.objects.all()
    all_streams = Stream.objects.select_related('level').all()
    
    # Filter streams for dropdown based on selected level and shift
    streams = all_streams
    if level_filter:
        streams = streams.filter(level_id=level_filter)
    if shift_filter:
        streams = streams.filter(shift=shift_filter)
    if stream_filter:
        streams = (streams | Stream.objects.filter(pk=stream_filter)).distinct()
    
    # Levels shown in dropdown depend on shift (classes exist for that shift + level)
    levels_for_dropdown = levels_all
    if shift_filter:
        levels_for_dropdown = levels_all.filter(
            id__in=Stream.objects.filter(shift=shift_filter).values_list('level_id', flat=True).distinct()
        )
    
    # Get all students with their payment status
    students = Student.objects.filter(status='ACTIVE').select_related('user', 'current_level', 'stream', 'finance')
    
    # Apply filters to students with dependency logic
    if stream_filter:
        # If stream is selected, filter by stream (class); shift is implied by the stream
        students = students.filter(stream_id=stream_filter)
    elif level_filter:
        # If only level is selected, filter by level
        students = students.filter(current_level_id=level_filter)
    
    # Shift applies only when narrowing by level (not when a specific class/stream is chosen)
    if shift_filter and not stream_filter:
        students = students.filter(shift=shift_filter)
    
    # Filter by payment status for the selected month/year
    student_data = []
    total_students = 0
    paid_students = 0
    unpaid_students = 0
    free_students = 0
    
    for student in students:
        # Check if student has paid for the selected month
        has_paid = Payment.objects.filter(
            student=student,
            payment_month=month_filter,
            payment_year=year_filter
        ).exists()
        
        # Check if student is free
        is_free = False
        if hasattr(student, 'finance') and student.finance.is_free_student:
            is_free = True
        
        # Apply status filter
        if status_filter:
            if status_filter == 'paid' and not has_paid:
                continue
            elif status_filter == 'unpaid' and has_paid:
                continue
            elif status_filter == 'free' and not is_free:
                continue
        
        total_students += 1
        if is_free:
            free_students += 1
        elif has_paid:
            paid_students += 1
        else:
            unpaid_students += 1
        
        student_data.append({
            'student': student,
            'paid': has_paid,
            'free': is_free,
            'balance': student.finance.outstanding_balance if hasattr(student, 'finance') else 0
        })
    
    # Shift choices
    shifts = Student.SHIFT_CHOICES
    
    # Month and year options
    months = [(i, date(2024, i, 1).strftime('%B')) for i in range(1, 13)]
    years = [2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030]
    current_year = timezone.now().year
    
    # Prepare data for JavaScript dependent dropdowns
    streams_by_level = {}
    for level in levels_all:
        streams_by_level[str(level.id)] = [
            {'id': stream.id, 'name': stream.name, 'shift': stream.shift, 'level_name': level.name}
            for stream in Stream.objects.filter(level=level)
        ]
    
    levels_by_shift = {}
    streams_by_shift_map = {}
    for shift_value, shift_label in shifts:
        levels_with_shift = []
        for level in levels_all:
            if Stream.objects.filter(level=level, shift=shift_value).exists():
                levels_with_shift.append({'id': level.id, 'name': level.name})
        levels_by_shift[shift_value] = levels_with_shift
        streams_by_shift_map[shift_value] = [
            {'id': s.id, 'name': s.name, 'level_id': s.level_id, 'level_name': s.level.name}
            for s in Stream.objects.filter(shift=shift_value).select_related('level')
        ]
    
    context = {
        'student_data': student_data,
        'total_students': total_students,
        'paid_students': paid_students,
        'unpaid_students': unpaid_students,
        'free_students': free_students,
        'levels': levels_for_dropdown,
        'streams': streams,
        'shifts': shifts,
        'months': months,
        'years': years,
        'current_year': current_year,
        'selected_level': level_filter,
        'selected_stream': stream_filter,
        'selected_shift': shift_filter,
        'selected_month': month_filter,
        'selected_year': year_filter,
        'selected_status': status_filter,
        'streams_by_level': json.dumps(streams_by_level),
        'levels_by_shift': json.dumps(levels_by_shift),
        'streams_by_shift_json': json.dumps(streams_by_shift_map),
        'all_levels_json': json.dumps([{'id': l.id, 'name': l.name} for l in levels_all]),
    }
    
    return render(request, 'core/finance/monthly_class_report.html', context)

@user_passes_test(is_finance)
def monthly_class_report_printable(request):
    """Generate printable version of monthly class report (same filters as the on-screen report)."""
    level_filter = request.GET.get('level', '')
    stream_filter = request.GET.get('stream', '')
    shift_filter = request.GET.get('shift', '')
    month_filter = request.GET.get('month', '')
    year_filter = request.GET.get('year', '')
    status_filter = request.GET.get('status', '')
    
    if not month_filter:
        month_filter = timezone.now().month
    if not year_filter:
        year_filter = timezone.now().year
    try:
        month_filter = int(month_filter)
    except (TypeError, ValueError):
        month_filter = timezone.now().month
    try:
        year_filter = int(year_filter)
    except (TypeError, ValueError):
        year_filter = timezone.now().year
    
    students = Student.objects.filter(status='ACTIVE').select_related('user', 'current_level', 'stream', 'finance')
    
    if stream_filter:
        students = students.filter(stream_id=stream_filter)
    elif level_filter:
        students = students.filter(current_level_id=level_filter)
    
    if shift_filter and not stream_filter:
        students = students.filter(shift=shift_filter)
    
    student_data = []
    
    for student in students:
        has_paid = Payment.objects.filter(
            student=student,
            payment_month=month_filter,
            payment_year=year_filter
        ).exists()
        
        is_free = False
        if hasattr(student, 'finance') and student.finance.is_free_student:
            is_free = True
        
        if status_filter:
            if status_filter == 'paid' and not has_paid:
                continue
            elif status_filter == 'unpaid' and has_paid:
                continue
            elif status_filter == 'free' and not is_free:
                continue
        
        status = 'FREE' if is_free else ('PAID' if has_paid else 'UNPAID')
        
        student_data.append({
            'student': student,
            'paid': has_paid,
            'free': is_free,
            'status': status,
            'balance': student.finance.outstanding_balance if hasattr(student, 'finance') else 0
        })
    
    total_students = len(student_data)
    paid_students = sum(1 for r in student_data if not r['free'] and r['paid'])
    unpaid_students = sum(1 for r in student_data if not r['free'] and not r['paid'])
    free_students = sum(1 for r in student_data if r['free'])
    
    month_name = date(year_filter, month_filter, 1).strftime('%B')
    shift_labels = dict(Student.SHIFT_CHOICES)
    level_obj = Level.objects.filter(pk=level_filter).first() if level_filter else None
    stream_obj = Stream.objects.select_related('level').filter(pk=stream_filter).first() if stream_filter else None
    
    context = {
        'student_data': student_data,
        'total_students': total_students,
        'paid_students': paid_students,
        'unpaid_students': unpaid_students,
        'free_students': free_students,
        'month_filter': month_filter,
        'year_filter': year_filter,
        'month_name': month_name,
        'school_config': SchoolConfig.objects.first(),
        'filter_shift': shift_labels.get(shift_filter, '') if shift_filter else '',
        'filter_level': level_obj.name if level_obj else '',
        'filter_stream': (
            f'{stream_obj.level.name} — {stream_obj.name}' if stream_obj else ''
        ),
        'filter_status': status_filter,
        'generated_at': timezone.now(),
    }
    
    return render(request, 'core/finance/monthly_class_report_printable.html', context)

@user_passes_test(is_finance)
def monthly_class_report_pdf(request):
    """Generate PDF export of monthly class report (same filters as the on-screen report)."""
    level_filter = request.GET.get('level', '')
    stream_filter = request.GET.get('stream', '')
    shift_filter = request.GET.get('shift', '')
    month_filter = request.GET.get('month', '')
    year_filter = request.GET.get('year', '')
    status_filter = request.GET.get('status', '')
    
    if not month_filter:
        month_filter = timezone.now().month
    if not year_filter:
        year_filter = timezone.now().year
    try:
        month_filter = int(month_filter)
    except (TypeError, ValueError):
        month_filter = timezone.now().month
    try:
        year_filter = int(year_filter)
    except (TypeError, ValueError):
        year_filter = timezone.now().year
    
    students = Student.objects.filter(status='ACTIVE').select_related('user', 'current_level', 'stream', 'finance')
    
    if stream_filter:
        students = students.filter(stream_id=stream_filter)
    elif level_filter:
        students = students.filter(current_level_id=level_filter)
    
    if shift_filter and not stream_filter:
        students = students.filter(shift=shift_filter)
    
    student_data = []
    
    for student in students:
        has_paid = Payment.objects.filter(
            student=student,
            payment_month=month_filter,
            payment_year=year_filter
        ).exists()
        
        is_free = False
        if hasattr(student, 'finance') and student.finance.is_free_student:
            is_free = True
        
        if status_filter:
            if status_filter == 'paid' and not has_paid:
                continue
            elif status_filter == 'unpaid' and has_paid:
                continue
            elif status_filter == 'free' and not is_free:
                continue
        
        status = 'FREE' if is_free else ('PAID' if has_paid else 'UNPAID')
        
        student_data.append({
            'student': student,
            'paid': has_paid,
            'free': is_free,
            'status': status,
            'balance': student.finance.outstanding_balance if hasattr(student, 'finance') else 0
        })
    
    total_students = len(student_data)
    paid_students = sum(1 for r in student_data if not r['free'] and r['paid'])
    unpaid_students = sum(1 for r in student_data if not r['free'] and not r['paid'])
    free_students = sum(1 for r in student_data if r['free'])
    
    month_name = date(year_filter, month_filter, 1).strftime('%B')
    shift_labels = dict(Student.SHIFT_CHOICES)
    level_obj = Level.objects.filter(pk=level_filter).first() if level_filter else None
    stream_obj = Stream.objects.select_related('level').filter(pk=stream_filter).first() if stream_filter else None
    
    context = {
        'request': request,
        'student_data': student_data,
        'total_students': total_students,
        'paid_students': paid_students,
        'unpaid_students': unpaid_students,
        'free_students': free_students,
        'month_filter': month_filter,
        'year_filter': year_filter,
        'month_name': month_name,
        'school_config': SchoolConfig.objects.first(),
        'filter_shift': shift_labels.get(shift_filter, '') if shift_filter else '',
        'filter_level': level_obj.name if level_obj else '',
        'filter_stream': (
            f'{stream_obj.level.name} — {stream_obj.name}' if stream_obj else ''
        ),
        'filter_status': status_filter,
        'generated_at': timezone.now(),
    }
    
    response = render_to_pdf('core/finance/monthly_class_report_pdf.html', context)
    if response is None:
        messages.error(request, _('Could not generate PDF. Please try again.'))
        return redirect('monthly_class_report')
    response['Content-Disposition'] = (
        f'inline; filename="monthly_class_report_{year_filter}_{month_filter}.pdf"'
    )
    return response

@user_passes_test(is_finance)
def student_fee_dashboard(request):
    """Student dashboard to view their fee payments"""
    if not hasattr(request.user, 'student_profile'):
        messages.error(request, _("You don't have a student profile."))
        return redirect('dashboard_redirect')
    
    student = request.user.student_profile
    payments = student.payments.select_related('fee_structure', 'processed_by').order_by('-payment_date')
    invoices = student.fee_invoices.select_related('academic_year').order_by('-issue_date')
    waivers = student.fee_waivers.select_related('fee_structure', 'approved_by').filter(is_active=True)
    
    # Calculate statistics
    total_paid = sum(p.amount for p in payments)
    current_year = AcademicYear.objects.filter(is_current=True).first()
    
    context = {
        'student': student,
        'payments': payments,
        'invoices': invoices,
        'waivers': waivers,
        'total_paid': total_paid,
        'current_year': current_year,
        'finance': student.finance if hasattr(student, 'finance') else None,
    }
    
    return render(request, 'core/finance/student_fee_dashboard.html', context)

@user_passes_test(is_finance)
def fee_setup_guide(request):
    """Display guide for setting up fees and free students"""
    return render(request, 'core/finance/fee_setup_guide.html')

@user_passes_test(is_finance)
def free_students_list(request):
    """List all free students"""
    free_students = Finance.objects.filter(is_free_student=True).select_related('student', 'student__user', 'student__current_level')
    
    # Calculate statistics
    total_students = Student.objects.filter(status='ACTIVE').count()
    free_count = free_students.count()
    percentage_free = (free_count / total_students * 100) if total_students > 0 else 0
    
    # Calculate total savings
    total_savings = sum(fs.total_fees_required for fs in free_students)
    
    # Group by waiver types
    waiver_types_breakdown = {}
    for fs in free_students:
        waivers = fs.student.fee_waivers.filter(is_active=True)
        for waiver in waivers:
            waiver_type = waiver.get_waiver_type_display()
            waiver_types_breakdown[waiver_type] = waiver_types_breakdown.get(waiver_type, 0) + 1
    
    # Calculate percentages for waiver types
    waiver_percentages = {}
    for waiver_type, count in waiver_types_breakdown.items():
        percentage = (count / free_count * 100) if free_count > 0 else 0
        waiver_percentages[waiver_type] = {
            'count': count,
            'percentage': percentage
        }
    
    context = {
        'free_students': free_students,
        'total_savings': total_savings,
        'percentage_free': percentage_free,
        'waiver_types_breakdown': waiver_types_breakdown,
        'waiver_percentages': waiver_percentages,
    }
    
    return render(request, 'core/finance/free_students_list.html', context)

@user_passes_test(is_finance)
def monthly_fee_setup(request):
    """Setup monthly fee structures for all students"""
    if request.method == 'POST':
        form = MonthlyFeeSetupForm(request.POST)
        action = request.POST.get('action')
        
        if form.is_valid():
            academic_year = form.cleaned_data['academic_year']
            tuition_fee = form.cleaned_data['monthly_tuition_fee']
            bus_fee = form.cleaned_data['monthly_bus_fee']
            
            if action == 'preview':
                # Show preview of changes without applying
                levels = Level.objects.all()
                students_count = Student.objects.filter(status='ACTIVE', current_level__isnull=False).count()
                
                context = {
                    'form': form,
                    'preview_mode': True,
                    'academic_year': academic_year,
                    'tuition_fee': tuition_fee,
                    'bus_fee': bus_fee,
                    'levels_count': levels.count(),
                    'students_count': students_count,
                }
                return render(request, 'core/finance/monthly_fee_setup.html', context)
            
            elif action == 'setup':
                # Apply the changes
                from django.db import transaction
                
                with transaction.atomic():
                    levels = Level.objects.all()
                    created_structures = []
                    updated_students = []
                    
                    for level in levels:
                        # Create tuition fee structure
                        tuition_structure, created = FeeStructure.objects.get_or_create(
                            name=f'Monthly Tuition - {level.name}',
                            fee_type='MONTHLY',
                            level=level,
                            academic_year=academic_year,
                            defaults={
                                'amount': tuition_fee,
                                'description': f'Monthly tuition fee for {level.name} students',
                                'is_mandatory': True
                            }
                        )
                        if created:
                            created_structures.append(tuition_structure)
                        
                        # Create bus fee structure
                        bus_structure, created = FeeStructure.objects.get_or_create(
                            name=f'Monthly Bus - {level.name}',
                            fee_type='BUS',
                            level=level,
                            academic_year=academic_year,
                            defaults={
                                'amount': bus_fee,
                                'description': f'Monthly bus fee for {level.name} students',
                                'is_mandatory': False
                            }
                        )
                        if created:
                            created_structures.append(bus_structure)
                    
                    # Update student finance records
                    students = Student.objects.filter(status='ACTIVE', current_level__isnull=False)
                    
                    for student in students:
                        finance, created = Finance.objects.get_or_create(
                            student=student,
                            defaults={
                                'monthly_tuition_fee': tuition_fee,
                                'monthly_bus_fee': bus_fee,
                            }
                        )
                        
                        # Update fee amounts
                        finance.monthly_tuition_fee = tuition_fee
                        finance.monthly_bus_fee = bus_fee
                        
                        # Set fee category based on student's bus preference
                        if student.bus_preference == 'NONE':
                            finance.fee_category = 'TUITION_ONLY'
                        elif student.bus_preference == 'MONTHLY':
                            finance.fee_category = 'FULL'
                        elif student.bus_preference == 'ONE_WAY':
                            finance.fee_category = 'TUITION_ONLY'  # One way handled separately
                        else:
                            finance.fee_category = 'FULL'  # Default
                        
                        finance.save()
                        updated_students.append(student)
                
                messages.success(request, f'Successfully setup monthly fees for {len(updated_students)} students across {len(levels)} levels.')
                return redirect('monthly_fee_setup')
    
    else:
        form = MonthlyFeeSetupForm()
    
    # Get current fee structures for the active academic year
    current_year = AcademicYear.objects.filter(is_active=True).first()
    fee_structures = []
    if current_year:
        fee_structures = FeeStructure.objects.filter(
            academic_year=current_year,
            fee_type__in=['MONTHLY', 'BUS']
        ).order_by('level', 'fee_type')
    
    # Get student fee categories summary
    student_summary = {}
    if current_year:
        students = Student.objects.filter(status='ACTIVE', current_level__isnull=False)
        for student in students:
            if hasattr(student, 'finance') and student.finance:
                category = student.finance.get_fee_category_display()
                student_summary[category] = student_summary.get(category, 0) + 1
    
    context = {
        'form': form,
        'fee_structures': fee_structures,
        'student_summary': student_summary,
    }
    
    return render(request, 'core/finance/monthly_fee_setup.html', context)

@user_passes_test(is_finance)
def monthly_dashboard(request):
    """Monthly finance dashboard with fee tracking"""
    current_year = AcademicYear.objects.filter(is_active=True).first()
    
    # Get summary statistics
    total_students = Student.objects.filter(status='ACTIVE', current_level__isnull=False).count()
    
    # Get payments this month
    today = timezone.now().date()
    current_month_start = today.replace(day=1)
    paid_this_month = Payment.objects.filter(
        payment_date__gte=current_month_start,
        payment_date__lte=today
    ).count()
    
    pending_payments = total_students - paid_this_month
    
    # Calculate monthly revenue
    monthly_revenue = Payment.objects.filter(
        payment_date__gte=current_month_start,
        payment_date__lte=today
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    # Get fee categories distribution
    fee_categories = {}
    students = Student.objects.filter(status='ACTIVE', current_level__isnull=False)
    
    for student in students:
        if hasattr(student, 'finance') and student.finance:
            category = student.finance.get_fee_category_display()
            monthly_fee = student.finance.calculate_monthly_fee()
            
            if category not in fee_categories:
                fee_categories[category] = {'count': 0, 'total': 0}
            
            fee_categories[category]['count'] += 1
            fee_categories[category]['total'] += monthly_fee
    
    # Get recent payments
    recent_payments = Payment.objects.select_related('student', 'student__user', 'processed_by').order_by('-payment_date')[:10]
    
    summary = {
        'total_students': total_students,
        'paid_this_month': paid_this_month,
        'pending_payments': pending_payments,
        'monthly_revenue': monthly_revenue,
    }
    
    context = {
        'summary': summary,
        'fee_categories': fee_categories,
        'recent_payments': recent_payments,
    }
    
    return render(request, 'core/finance/monthly_dashboard.html', context)


@user_passes_test(is_finance)
def enhanced_payment(request):
    """Enhanced payment recording with student ID lookup and SLSH calculation"""
    if request.method == 'POST':
        form = NewEnhancedPaymentForm(request.POST)
        if form.is_valid():
            payment_month = form.cleaned_data.get('payment_month')
            payment_year = form.cleaned_data.get('payment_year')
            
            # Set processed by
            form.instance.processed_by = request.user
            
            # Set academic year based on payment month/year
            academic_year = get_academic_year_for_date(payment_year, payment_month)
            if academic_year:
                form.instance.academic_year = academic_year
            
            # Save payment
            payment = form.save()
            
            messages.success(request, _('Payment recorded successfully'))
            return redirect('payment_receipt', payment_id=payment.id)
    else:
        form = NewEnhancedPaymentForm()
    
    # Get current exchange rate for display
    current_rate = ExchangeRate.get_current_rate()
    
    # Calculate unpaid months for display (if student is selected)
    unpaid_months = []
    
    # For now, we'll rely on JavaScript to populate unpaid months via API
    # The main page load doesn't have student_id yet
    
    context = {
        'form': form,
        'current_rate': current_rate,
        'unpaid_months': unpaid_months,
    }
    return render(request, 'core/finance/enhanced_payment.html', context)


@user_passes_test(is_finance)
def student_lookup_api(request, student_id):
    """API endpoint for student lookup"""
    try:
        student = Student.objects.get(
            Q(admission_number__iexact=student_id) | 
            Q(user__username__iexact=student_id)
        )
        
        # Get student finance info
        finance = student.finance
        monthly_breakdown = finance.get_monthly_fee_breakdown()
        
        # Get payment history for current year
        current_year = timezone.now().year
        current_month = timezone.now().month
        payments = Payment.objects.filter(
            student=student,
            payment_year=current_year
        ).order_by('-payment_date')[:5]
        
        payment_history = []
        for payment in payments:
            payment_history.append({
                'month': payment.payment_month,
                'year': payment.payment_year,
                'amount': f"${payment.amount:.2f}",
                'date': payment.payment_date.strftime('%Y-%m-%d')
            })
        
        # Calculate unpaid months directly from MonthlyPaymentObligation
        unpaid_months = []
        current_academic_year = AcademicYear.objects.filter(is_active=True).first()
        
        if current_academic_year:
            # We already have all the obligations correctly adjusted in the DB by Finance.adjust_obligations_for_status_change()
            # So we simply fetch the unpaid ones for the current academic year.
            unpaid_obligations = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=current_academic_year,
                is_paid=False
            ).order_by('year', 'month')
            
            for obligation in unpaid_obligations:
                unpaid_months.append({
                    'month': obligation.month,
                    'name': obligation.get_month_display(),
                    'year': obligation.year,
                    'amount_required': float(obligation.amount_required),
                    'amount_paid': float(obligation.amount_paid),
                    'outstanding_amount': float(obligation.outstanding_amount),
                    'due_date': obligation.due_date.strftime('%Y-%m-%d') if obligation.due_date else f"{obligation.year}-{obligation.month:02d}-05",
                    'is_overdue': obligation.is_overdue
                })
        
        # Calculate current month outstanding balance
        current_month_outstanding = 0.00
        current_date = timezone.now().date()
        
        # Find current month's obligation
        current_obligation = MonthlyPaymentObligation.objects.filter(
            student=student,
            month=current_date.month,
            year=current_date.year,
            academic_year__is_active=True
        ).first()
        
        if current_obligation and not finance.is_free_student:
            current_month_outstanding = current_obligation.amount_required - current_obligation.amount_paid
        
        # Find prepaid future months
        prepaid_future_months = []
        if current_academic_year:
            future_paid_obligations = MonthlyPaymentObligation.objects.filter(
                student=student,
                academic_year=current_academic_year,
                is_paid=True
            ).filter(
                Q(year__gt=current_date.year) |
                Q(year=current_date.year, month__gt=current_date.month)
            ).order_by('year', 'month')
            
            for obligation in future_paid_obligations:
                if obligation.amount_paid > 0:
                    prepaid_future_months.append({
                        'month': obligation.month,
                        'name': obligation.get_month_display(),
                        'year': obligation.year,
                        'amount_paid': float(obligation.amount_paid)
                    })
                    
        data = {
            'student_id': student.id,
            'name': student.user.get_full_name(),
            'admission_number': student.admission_number,
            'class': f"{student.current_level.name} {student.stream.name if student.stream else 'No Stream'}",
            'balance': f"${student.total_balance:.2f}",
            'tuition_fee': f"${monthly_breakdown['tuition_fee']:.2f}",
            'bus_fee': f"${monthly_breakdown['bus_fee']:.2f}",
            'total_monthly': f"${monthly_breakdown['total']:.2f}",
            'current_month_balance': f"${current_month_outstanding:.2f}",
            'payment_history': payment_history,
            'unpaid_months': unpaid_months,
            'prepaid_future_months': prepaid_future_months
        }
        
        return JsonResponse(data)
        
    except Student.DoesNotExist:
        return JsonResponse({'error': _('Student not found')}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@user_passes_test(is_finance)
def payment_history(request):
    """View all payment history with receipt reprint capability"""
    payments = Payment.objects.all().order_by('-payment_date', '-created_at')
    
    context = {
        'payments': payments,
        'title': _('Payment History')
    }
    return render(request, 'core/finance/payment_history.html', context)


@user_passes_test(is_finance)
def payment_edit(request, payment_id):
    """Edit an existing payment"""
    payment = get_object_or_404(Payment, id=payment_id)
    
    if request.method == 'POST':
        form = NewEnhancedPaymentForm(request.POST, instance=payment)
        if form.is_valid():
            try:
                # Set processed by
                form.instance.processed_by = request.user
                
                # Update academic year based on payment month/year
                payment_month = form.cleaned_data.get('payment_month')
                payment_year = form.cleaned_data.get('payment_year')
                academic_year = get_academic_year_for_date(payment_year, payment_month)
                if academic_year:
                    form.instance.academic_year = academic_year
                
                # Save payment
                payment = form.save()
                
                messages.success(request, _('Payment updated successfully!'))
                return redirect('payment_receipt', payment_id=payment.id)
            except Exception as e:
                messages.error(request, _('Failed to update payment: %(error)s') % {'error': str(e)})
        else:
            # Form validation errors
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field}: {error}")
            messages.error(request, _('Please correct the following errors: %(errors)s') % {'errors': ', '.join(error_messages)})
    else:
        # Pre-fill form with existing payment data
        form = NewEnhancedPaymentForm(instance=payment)
        # Set initial values for month and year fields
        form.fields['payment_month'].initial = payment.payment_month
        form.fields['payment_year'].initial = payment.payment_year
    
    context = {
        'form': form,
        'payment': payment,
        'title': _('Edit Payment'),
        'edit_mode': True
    }
    return render(request, 'core/finance/payment_edit.html', context)


def get_academic_year_for_date(year, month):
    """Helper function to get academic year for a given month/year"""
    try:
        # Assuming academic year starts in September
        if month >= 9:
            start_year = year
        else:
            start_year = year - 1
        
        return AcademicYear.objects.filter(
            start_year=start_year,
            is_active=True
        ).first()
    except:
        return None


@user_passes_test(is_finance)
def exchange_rate_list(request):
    """List all exchange rates"""
    rates = ExchangeRate.objects.all().order_by('-effective_date')
    return render(request, 'core/finance/exchange_rate_list.html', {'rates': rates})


@user_passes_test(is_finance)
def exchange_rate_create(request):
    """Create a new exchange rate"""
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST)
        if form.is_valid():
            form.instance.created_by = request.user
            form.save()
            messages.success(request, _('Exchange rate created successfully'))
            return redirect('exchange_rate_list')
    else:
        form = ExchangeRateForm()
    
    return render(request, 'core/finance/exchange_rate_form.html', {'form': form})


@user_passes_test(is_finance)
def exchange_rate_edit(request, rate_id):
    """Edit an exchange rate"""
    rate = get_object_or_404(ExchangeRate, id=rate_id)
    
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST, instance=rate)
        if form.is_valid():
            form.save()
            messages.success(request, _('Exchange rate updated successfully'))
            return redirect('exchange_rate_list')
    else:
        form = ExchangeRateForm(instance=rate)
    
    return render(request, 'core/finance/exchange_rate_form.html', {'form': form, 'rate': rate})


@user_passes_test(is_finance)
def exchange_rate_api(request):
    """API endpoint to get current exchange rate"""
    rate = ExchangeRate.get_current_rate()
    if rate:
        return JsonResponse({
            'rate': float(rate.usd_to_slsh),
            'effective_date': rate.effective_date.strftime('%Y-%m-%d')
        })
    else:
        return JsonResponse({'error': 'No exchange rate found'}, status=404)
