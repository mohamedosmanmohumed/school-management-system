import os
import re

def fix_icons(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Match <span class="material-symbols-outlined">{% trans "icon_name" %}</span>
    # and also <i class="...">{% trans "icon_name" %}</i> if any
    pattern = re.compile(r'(class\s*=\s*["\']material-(?:symbols-outlined|icons)["\']\s*>)\s*{%\s*trans\s*["\'](.*?)["\']\s*%}\s*(</)', re.DOTALL)
    
    new_content, count = pattern.subn(r'\1\2\3', content)
    
    if count > 0:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Fixed {count} icons in {filepath}")

for root, dirs, files in os.walk('core/templates/core'):
    for name in files:
        if name.endswith('.html'):
            fix_icons(os.path.join(root, name))
