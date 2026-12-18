import os
import re

for filename in os.listdir('core'):
    if filename.startswith('views_') and filename.endswith('.py'):
        filepath = os.path.join('core', filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        modified = False
        has_import = any('from django.utils.translation import gettext as _' in line for line in lines)
        if not has_import:
            # Find the best place to insert (after imports)
            lines.insert(0, "from django.utils.translation import gettext as _\n")
            modified = True
            
        new_lines = []
        for line in lines:
            # Match messages.TAG(request, TEXT)
            match = re.search(r'^(.*?messages\.(?:success|error|warning|info)\s*\(\s*request\s*,\s*)(.+?)(\s*\)\s*)$', line)
            if match:
                prefix = match.group(1)
                text_part = match.group(2)
                suffix = match.group(3)
                
                # Check if it's already wrapped
                if not text_part.startswith('_('):
                    new_line = f"{prefix}_({text_part}){suffix}\n"
                    new_lines.append(new_line)
                    modified = True
                    continue
            new_lines.append(line)
            
        if modified:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.writelines(new_lines)
            print(f"Updated {filename}")
