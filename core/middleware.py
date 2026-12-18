from django.utils import translation
from django.shortcuts import redirect
from django.urls import reverse
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.db import OperationalError


class DatabaseOfflineMiddleware:
    """
    Catches database connection errors (e.g. MySQL not running) and returns
    a friendly 503 page instead of the raw Django OperationalError traceback.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
            return response
        except OperationalError as e:
            error_code = getattr(e, 'args', [None])[0]
            # 2002 = Can't connect to server, 2003 = Can't connect to MySQL server
            if error_code in (2002, 2003):
                html = render_to_string('core/db_offline.html')
                return HttpResponse(html, status=503)
            raise


class LanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            language = getattr(request.user, 'preferred_language', 'en')
            translation.activate(language)
            request.LANGUAGE_CODE = translation.get_language()

        response = self.get_response(request)
        return response


class PasswordChangeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and getattr(request.user, 'force_password_change', False):
            # Allow access to password change, logout, and static files
            allowed_paths = [reverse('password_change'), reverse('logout')]
            if request.path not in allowed_paths and not request.path.startswith('/static/'):
                return redirect('password_change')

        response = self.get_response(request)
        return response
