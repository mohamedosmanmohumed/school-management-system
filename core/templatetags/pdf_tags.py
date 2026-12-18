import os
from django import template
import arabic_reshaper
from bidi.algorithm import get_display

register = template.Library()

@register.filter
def ar_reshape(text):
    if not text:
        return ""
    # Reshape the text to connect Arabic characters
    reshaped_text = arabic_reshaper.reshape(str(text))
    # Apply BiDi algorithm to render right-to-left correctly in PDF engines
    bidi_text = get_display(reshaped_text)
    return bidi_text
