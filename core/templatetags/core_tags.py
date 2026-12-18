import json
from django import template

register = template.Library()

@register.filter
def get_ids_json(queryset):
    """Converts a queryset of objects with an 'id' attribute to a JSON list of IDs."""
    if not queryset:
        return "[]"
    ids = [obj.id for obj in queryset]
    return json.dumps(ids)

@register.filter
def dict_get(dictionary, key):
    """Safely gets a value from a dictionary in the template."""
    if not dictionary:
        return None
    return dictionary.get(key)
