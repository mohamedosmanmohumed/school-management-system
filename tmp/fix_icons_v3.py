import os
import re

def fix_icons(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Pattern for <span class="...material-symbols-outlined...">icon_name</span>
    # We want to ensure NO {% trans %} around icon_name AND add dir="ltr"
    
    pattern = re.compile(r'(<span[^>]*?class=["\'][^"\']*?material-(?:symbols|icons)[^"\']*?["\'])([^>]*>)\s*({%\s*trans\s*["\'](.*?)["\']\s*%}|(.*?))\s*(</span>)', re.DOTALL)
    
    def replacer(match):
        start = match.group(1)
        attrs = match.group(2)
        trans_content = match.group(4)
        plain_content = match.group(5)
        end = match.group(6)
        
        icon_name = trans_content if trans_content else plain_content
        icon_name = icon_name.strip()
        
        # Add dir="ltr" to the span if not present
        if 'dir=' not in start and 'dir=' not in attrs:
            start = start + ' dir="ltr"'
            
        return f'{start}{attrs}{icon_name}{end}'

    new_content, count = pattern.subn(replacer, content)
    
    if count > 0:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Fixed {count} icons in {filepath}")

for root, dirs, files in os.walk('core/templates/core'):
    for name in files:
        if name.endswith('.html'):
            fix_icons(os.path.join(root, name))
