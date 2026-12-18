from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.db.models import Q, Count, Sum
from django.http import JsonResponse, HttpResponse
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import timedelta

from .models import Vehicle, Route, StudentTransportation, Student, User
from django import forms


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ['name', 'vehicle_type', 'license_plate', 'capacity', 
                 'status', 'driver_name', 'driver_phone', 'driver_salary']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'vehicle_type': forms.Select(attrs={'class': 'form-control'}),
            'license_plate': forms.TextInput(attrs={'class': 'form-control'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'driver_name': forms.TextInput(attrs={'class': 'form-control'}),
            'driver_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'driver_salary': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


class RouteForm(forms.ModelForm):
    class Meta:
        model = Route
        fields = ['name', 'vehicle', 'start_location', 'end_location',
                 'major_stops', 'shift', 'morning_departure_time', 
                 'afternoon_departure_time', 'is_active']
        widgets = {
            'major_stops': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'morning_departure_time': forms.TimeInput(attrs={'class': 'form-control'}),
            'afternoon_departure_time': forms.TimeInput(attrs={'class': 'form-control'}),
        }


class StudentTransportationForm(forms.ModelForm):
    class Meta:
        model = StudentTransportation
        fields = ['student', 'route', 'service_type', 'pickup_location', 'dropoff_location',
                 'is_active', 'start_date', 'parent_contact_for_transport']
        widgets = {
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }


@login_required
def transportation_dashboard(request):
    """Main transportation dashboard"""
    if not request.user.role in ['ADMIN', 'REGISTRAR']:
        messages.error(request, _("You don't have permission to access transportation management"))
        return redirect('dashboard_redirect')
    
    # Calculate total monthly transportation cost
    total_monthly_cost = Vehicle.objects.filter(status='ACTIVE').aggregate(
        total=Sum('driver_salary')
    )['total'] or 0
    
    context = {
        'total_vehicles': Vehicle.objects.count(),
        'active_vehicles': Vehicle.objects.filter(status='ACTIVE').count(),
        'total_routes': Route.objects.filter(is_active=True).count(),
        'total_students_transport': StudentTransportation.objects.filter(is_active=True).count(),
        'total_monthly_cost': total_monthly_cost,
        'recent_vehicles': Vehicle.objects.order_by('-created_at')[:5],
        'recent_routes': Route.objects.order_by('-created_at')[:5],
    }
    
    return render(request, 'core/transportation/dashboard.html', context)


# Vehicle Management Views
class VehicleListView(LoginRequiredMixin, ListView):
    model = Vehicle
    template_name = 'core/transportation/vehicle_list.html'
    context_object_name = 'vehicles'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Vehicle.objects.all()
        search = self.request.GET.get('search')
        status_filter = self.request.GET.get('status')
        vehicle_type_filter = self.request.GET.get('vehicle_type')
        
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(license_plate__icontains=search) |
                Q(make__icontains=search) |
                Q(model__icontains=search)
            )
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        if vehicle_type_filter:
            queryset = queryset.filter(vehicle_type=vehicle_type_filter)
        
        return queryset.order_by('name')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['status_choices'] = Vehicle.STATUS_CHOICES
        context['vehicle_type_choices'] = Vehicle.VEHICLE_TYPES
        return context


class VehicleCreateView(LoginRequiredMixin, CreateView):
    model = Vehicle
    form_class = VehicleForm
    template_name = 'core/transportation/vehicle_form.html'
    success_url = reverse_lazy('vehicle_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to create vehicles"))
            return redirect('vehicle_list')
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.success(self.request, _('Vehicle created successfully'))
        return super().form_valid(form)


class VehicleUpdateView(LoginRequiredMixin, UpdateView):
    model = Vehicle
    form_class = VehicleForm
    template_name = 'core/transportation/vehicle_form.html'
    success_url = reverse_lazy('vehicle_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to edit vehicles"))
            return redirect('vehicle_list')
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.success(self.request, _('Vehicle updated successfully'))
        return super().form_valid(form)


class VehicleDeleteView(LoginRequiredMixin, DeleteView):
    model = Vehicle
    template_name = 'core/transportation/vehicle_confirm_delete.html'
    success_url = reverse_lazy('vehicle_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role == 'ADMIN':
            messages.error(request, _("Only admins can delete vehicles"))
            return redirect('vehicle_list')
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, _('Vehicle deleted successfully'))
        return super().delete(request, *args, **kwargs)




# Route Management Views
class RouteListView(LoginRequiredMixin, ListView):
    model = Route
    template_name = 'core/transportation/route_list.html'
    context_object_name = 'routes'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Route.objects.select_related('vehicle').all()
        search = self.request.GET.get('search')
        active_filter = self.request.GET.get('is_active')
        
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(start_location__icontains=search) |
                Q(end_location__icontains=search)
            )
        
        if active_filter:
            queryset = queryset.filter(is_active=active_filter == 'true')
        
        return queryset.order_by('name')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['shift_choices'] = Route.SHIFT_CHOICES
        return context


class RouteCreateView(LoginRequiredMixin, CreateView):
    model = Route
    form_class = RouteForm
    template_name = 'core/transportation/route_form.html'
    success_url = reverse_lazy('route_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to create routes"))
            return redirect('route_list')
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.success(self.request, _('Route created successfully'))
        return super().form_valid(form)


class RouteUpdateView(LoginRequiredMixin, UpdateView):
    model = Route
    form_class = RouteForm
    template_name = 'core/transportation/route_form.html'
    success_url = reverse_lazy('route_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to edit routes"))
            return redirect('route_list')
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.success(self.request, _('Route updated successfully'))
        return super().form_valid(form)


class RouteDeleteView(LoginRequiredMixin, DeleteView):
    model = Route
    template_name = 'core/transportation/route_confirm_delete.html'
    success_url = reverse_lazy('route_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role == 'ADMIN':
            messages.error(request, _("Only admins can delete routes"))
            return redirect('route_list')
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, _('Route deleted successfully'))
        return super().delete(request, *args, **kwargs)


# Student Transportation Views
class StudentTransportationListView(LoginRequiredMixin, ListView):
    model = StudentTransportation
    template_name = 'core/transportation/student_transportation_list.html'
    context_object_name = 'transportations'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = StudentTransportation.objects.select_related(
            'student__user', 'route', 'route__vehicle'
        ).all()
        search = self.request.GET.get('search')
        route_filter = self.request.GET.get('route')
        active_filter = self.request.GET.get('is_active')
        
        if search:
            queryset = queryset.filter(
                Q(student__user__first_name__icontains=search) |
                Q(student__user__last_name__icontains=search) |
                Q(student__admission_number__icontains=search) |
                Q(pickup_location__icontains=search) |
                Q(dropoff_location__icontains=search)
            )
        
        if route_filter:
            queryset = queryset.filter(route_id=route_filter)
        
        if active_filter:
            queryset = queryset.filter(is_active=active_filter == 'true')
        
        return queryset.order_by('route__name', 'student__user__last_name')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['routes'] = Route.objects.filter(is_active=True)
        context['service_choices'] = StudentTransportation.SERVICE_CHOICES
        return context


class StudentTransportationCreateView(LoginRequiredMixin, CreateView):
    model = StudentTransportation
    form_class = StudentTransportationForm
    template_name = 'core/transportation/student_transportation_form.html'
    success_url = reverse_lazy('student_transportation_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to create student transportation assignments"))
            return redirect('student_transportation_list')
        return super().dispatch(request, *args, **kwargs)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['routes'] = Route.objects.filter(is_active=True)
        context['students'] = Student.objects.filter(status='ACTIVE')
        return context
    
    def form_valid(self, form):
        try:
            messages.success(self.request, _('Student transportation assignment created successfully'))
            return super().form_valid(form)
        except ValidationError as e:
            form.add_error(None, e)
            return self.form_invalid(form)


class StudentTransportationUpdateView(LoginRequiredMixin, UpdateView):
    model = StudentTransportation
    form_class = StudentTransportationForm
    template_name = 'core/transportation/student_transportation_form.html'
    success_url = reverse_lazy('student_transportation_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role in ['ADMIN', 'REGISTRAR']:
            messages.error(request, _("You don't have permission to edit student transportation assignments"))
            return redirect('student_transportation_list')
        return super().dispatch(request, *args, **kwargs)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['routes'] = Route.objects.filter(is_active=True)
        context['students'] = Student.objects.filter(status='ACTIVE')
        return context
    
    def form_valid(self, form):
        try:
            messages.success(self.request, _('Student transportation assignment updated successfully'))
            return super().form_valid(form)
        except ValidationError as e:
            form.add_error(None, e)
            return self.form_invalid(form)


class StudentTransportationDeleteView(LoginRequiredMixin, DeleteView):
    model = StudentTransportation
    template_name = 'core/transportation/student_transportation_confirm_delete.html'
    success_url = reverse_lazy('student_transportation_list')
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.role == 'ADMIN':
            messages.error(request, _("Only admins can delete student transportation assignments"))
            return redirect('student_transportation_list')
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, _('Student transportation assignment deleted successfully'))
        return super().delete(request, *args, **kwargs)


# API Views
@login_required
def get_route_capacity(request, route_id):
    """API endpoint to get route capacity information"""
    route = get_object_or_404(Route, id=route_id)
    data = {
        'capacity': route.vehicle.capacity,
        'current_students': route.current_students_count,
        'available_seats': route.available_seats,
        'is_full': route.is_full,
    }
    return JsonResponse(data)


@login_required
def get_vehicle_details(request, vehicle_id):
    """API endpoint to get vehicle details"""
    vehicle = get_object_or_404(Vehicle, id=vehicle_id)
    data = {
        'name': vehicle.name,
        'type': vehicle.get_vehicle_type_display(),
        'capacity': vehicle.capacity,
        'license_plate': vehicle.license_plate,
        'make': vehicle.make,
        'model': vehicle.model,
        'year': vehicle.year,
        'status': vehicle.get_status_display(),
        'current_students': vehicle.current_students_count,
        'available_seats': vehicle.available_seats,
        'is_full': vehicle.is_full,
        'maintenance_due': vehicle.maintenance_due,
    }
    return JsonResponse(data)


# Reports and Analytics
@login_required
def transportation_reports(request):
    """Transportation reports and analytics"""
    if not request.user.role in ['ADMIN', 'REGISTRAR']:
        messages.error(request, _("You don't have permission to access transportation reports"))
        return redirect('dashboard_redirect')
    
    # Get statistics
    total_students = Student.objects.filter(status='ACTIVE').count()
    students_with_transport = StudentTransportation.objects.filter(is_active=True).count()
    transport_coverage = (students_with_transport / total_students * 100) if total_students > 0 else 0
    
    # Route utilization
    routes = Route.objects.filter(is_active=True).select_related('vehicle')
    route_utilization = []
    for route in routes:
        utilization = (route.current_students_count / route.vehicle.capacity * 100) if route.vehicle.capacity > 0 else 0
        route_utilization.append({
            'route': route,
            'utilization': utilization,
            'status': 'Good' if utilization < 80 else 'High' if utilization < 95 else 'Full'
        })
    
    # Monthly transportation costs
    total_monthly_cost = Vehicle.objects.filter(status='ACTIVE').aggregate(
        total=Sum('driver_salary')
    )['total'] or 0
    
    # Calculate annual cost
    annual_cost = total_monthly_cost * 12
    
    # Calculate cost per student
    cost_per_student = total_monthly_cost / students_with_transport if students_with_transport > 0 else 0
    
    context = {
        'total_students': total_students,
        'students_with_transport': students_with_transport,
        'transport_coverage': transport_coverage,
        'route_utilization': route_utilization,
        'vehicles_by_type': Vehicle.objects.values('vehicle_type').annotate(count=Count('id')),
        'total_monthly_cost': total_monthly_cost,
        'annual_cost': annual_cost,
        'cost_per_student': cost_per_student,
    }
    
    return render(request, 'core/transportation/reports.html', context)
