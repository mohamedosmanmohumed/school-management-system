from .models import SchoolConfig

def school_settings(request):
    """
    Returns global school configuration for all templates.
    """
    return {
        'school_config': SchoolConfig.objects.first()
    }
