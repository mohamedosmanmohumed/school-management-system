from django.utils.translation import gettext as _
import secrets
import string
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test, login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib import messages
from .models import User, Student, Finance, SchoolConfig, TransferRecord
from .forms import UserCreationForm, UserEditForm, SchoolConfigForm, StudentAdmissionWizardForm

def is_admin(user):
    return user.is_authenticated and user.role in ('ADMIN', 'DEVELOPER')

def is_admin_or_developer(user):
    return user.is_authenticated and user.role in ('ADMIN', 'DEVELOPER')

@user_passes_test(is_admin)
def user_list(request):
    # Exclude DEVELOPER accounts — they are invisible to the admin
    users = User.objects.exclude(role='DEVELOPER')
    role_filter = request.GET.get('role')
    if role_filter:
        users = users.filter(role=role_filter)
    return render(request, 'core/admin/user_list.html', {'users': users})

@user_passes_test(is_admin)
def user_create(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _("User created successfully."))

            return redirect('user_list')
    else:
        form = UserCreationForm()
    return render(request, 'core/admin/user_form.html', {'form': form, 'title': 'Create User'})

@user_passes_test(is_admin)
def user_edit(request, user_id):
    user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, _("User updated successfully."))

            return redirect('user_list')
    else:
        form = UserEditForm(instance=user)
    return render(request, 'core/admin/user_form.html', {'form': form, 'title': 'Edit User'})

@user_passes_test(is_admin)
def user_toggle_status(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_active = not user.is_active
    user.save()
    status = "activated" if user.is_active else "deactivated"
    messages.success(request, _(f"User {user.username} has been {status}."))

    return redirect('user_list')

@user_passes_test(is_admin)
def generate_temp_password(request, user_id):
    user = get_object_or_404(User, id=user_id)
    alphabet = string.ascii_letters + string.digits
    temp_password = ''.join(secrets.choice(alphabet) for i in range(12))
    user.set_password(temp_password)
    user.force_password_change = True
    user.save()
    # In a real app, this would be emailed. For this task, we display it once.
    messages.success(request, _(f"Temporary password for {user.username}: {temp_password}. Force change enabled."))

    return redirect('user_list')

@user_passes_test(is_admin_or_developer)
def school_config(request):
    config = SchoolConfig.objects.first()
    if request.method == 'POST':
        form = SchoolConfigForm(request.POST, request.FILES, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, _("School configuration updated successfully."))

            return redirect('school_config')
    else:
        form = SchoolConfigForm(instance=config)
    return render(request, 'core/admin/school_config.html', {'form': form, 'config': config})

@user_passes_test(is_admin)
def admin_dashboard(request):
    config = SchoolConfig.objects.first()
    context = {
        'config': config,
        'total_users': User.objects.count(),
        'total_students': Student.objects.count(),
        'recent_transfers': TransferRecord.objects.all().order_by('-date')[:5],
    }
    return render(request, 'core/admin/dashboard.html', context)

@user_passes_test(is_admin)
def student_admission(request):
    if request.method == 'POST':
        form = StudentAdmissionWizardForm(request.POST, request.FILES)
        if form.is_valid():
            # Create User
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                password=form.cleaned_data['password'],
                role='STUDENT'
            )
            
            # Create Student
            student = Student.objects.create(
                user=user,
                admission_number=form.cleaned_data['admission_number'],
                current_level=form.cleaned_data['current_level'],
                previous_school=form.cleaned_data['previous_school'],
                transfer_letter=form.cleaned_data.get('transfer_letter'),
                class_8_certificate=form.cleaned_data.get('class_8_certificate')
            )
            
            # Initialize Finance
            Finance.objects.create(student=student, balance_usd=0.00)
            
            messages.success(request, _(f"Student {user.get_full_name()} admitted successfully."))

            return redirect('admin_dashboard')
    else:
        form = StudentAdmissionWizardForm()
    return render(request, 'core/admin/student_admission.html', {'form': form})

@user_passes_test(is_admin)
def transfer_hub(request):
    students = Student.objects.all()
    config = SchoolConfig.objects.first()
    return render(request, 'core/admin/transfer_hub.html', {
        'students': students,
        'config': config
    })

@user_passes_test(is_admin)
def initiate_transfer_out(request, student_id):
    # ... (same as before)
    return redirect('transfer_hub')

def password_change(request):
    if request.method == 'POST':
        form = SetPasswordForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            user.force_password_change = False
            user.save()
            messages.success(request, _("Your password has been updated successfully. You can now access your dashboard."))

            return redirect('dashboard_redirect')
    else:
        form = SetPasswordForm(request.user)
    return render(request, 'core/registration/password_change.html', {'form': form})

@login_required
def dashboard_redirect(request):
    if not request.user.is_authenticated:
        return redirect('login')
    
    # Force password change check
    if request.user.force_password_change:
        messages.info(request, _("Please change your temporary password before proceeding."))

        return redirect('password_change')
    
    role = request.user.role
    if role == 'ADMIN':
        return redirect('admin_dashboard')
    
    if role == 'DEVELOPER':
        return redirect('developer_dashboard')
    
    if role == 'REGISTRAR':
        return redirect('registrar_dashboard')
    
    if role == 'TEACHER':
        return redirect('teacher_dashboard')
    
    if role == 'FINANCE':
        return redirect('finance_dashboard')
    
    if role == 'STUDENT':
        return redirect('student_dashboard')
    
    # Check for graduated students (if profile exists)
    if hasattr(request.user, 'student_profile'):
        if request.user.student_profile.status == 'GRADUATED':
            return redirect('graduation_farewell')
    
    # Generic dashboard for other roles
    return render(request, 'core/dashboard_coming_soon.html', {'role': request.user.get_role_display()})

@login_required
def set_language(request):
    if request.method == 'POST':
        lang = request.POST.get('language')
        if lang in ['en', 'so', 'ar']:
            request.user.preferred_language = lang
            request.user.save()
            messages.success(request, _(f"Language successfully changed."))

    return redirect(request.META.get('HTTP_REFERER', 'dashboard_redirect'))
