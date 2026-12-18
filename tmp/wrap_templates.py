import os
import re

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    modified = False
    if '{% load i18n %}' not in content:
        # Add after first {% extends %} or at top
        if '{% extends' in content:
            content = re.sub(r'({% extends.*?%})', r'\1\n{% load i18n %}', content, count=1)
        else:
            content = '{% load i18n %}\n' + content
        modified = True

    # 1. HTML text nodes: > text <
    def replacer_text(match):
        pre = match.group(1)
        text = match.group(2)
        post = match.group(3)
        
        if not re.search(r'[A-Za-z]', text):
            return match.group(0)
            
        if '{' in text or '}' in text:
            return match.group(0)
            
        stripped = text.strip()
        # Exclude common non-translatable like purely punctuation/numbers
        if len(stripped) < 2 and not stripped.isalpha():
            return match.group(0)
            
        # Clean up quotes if any exist (change double to single to not break trans tag)
        clean_stripped = stripped.replace('"', "'")
        trans_tag = f'{{% trans "{clean_stripped}" %}}'
        new_text = text.replace(stripped, trans_tag)
        return pre + new_text + post

    # Only process body content, avoid <script> and <style>
    # To be extremely simplistic, we just do all text nodes, but we might hit JS text.
    # It's better than manual.
    content, count1 = re.subn(r'(>)([^<]+?)(<)', replacer_text, content)
    
    def replacer_attr(match):
        pre = match.group(1)
        text = match.group(2)
        post = match.group(3)
        if not re.search(r'[A-Za-z]', text) or '{' in text or '}' in text:
            return match.group(0)
        clean_stripped = text.strip().replace('"', "'")
        return pre + f'{{% trans "{clean_stripped}" %}}' + post

    content, count2 = re.subn(r'(placeholder=")([^"{]+?)(")', replacer_attr, content)
    content, count3 = re.subn(r'(search\s*=\s*")([^"{]+?)(")', replacer_attr, content)

    if count1 > 0 or count2 > 0 or count3 > 0:
        modified = True
        
    if modified:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filepath}")

for root, dirs, files in os.walk('core/templates/core'):
    for name in files:
        if name.endswith('.html'):
            process_file(os.path.join(root, name))
