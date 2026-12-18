from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.utils.translation import gettext as _
from .models import SchoolConfig, User, AcademicYear, Level, Stream, Subject
from .forms import SchoolConfigForm


def is_developer(user):
    return user.is_authenticated and user.role == 'DEVELOPER'


@user_passes_test(is_developer)
def developer_dashboard(request):
    """
    Developer-only dashboard that provides access to all school
    configuration and settings. Hidden from the admin role entirely.
    """
    config = SchoolConfig.objects.first()
    active_year = AcademicYear.objects.filter(is_active=True).first()

    context = {
        'config': config,
        'active_year': active_year,
        'total_users': User.objects.exclude(role='DEVELOPER').count(),
        'total_levels': Level.objects.count(),
        'total_streams': Stream.objects.count(),
        'total_subjects': Subject.objects.count(),
    }
    return render(request, 'core/developer/dashboard.html', context)
