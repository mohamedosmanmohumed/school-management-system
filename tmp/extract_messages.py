import os
import re
import polib

def extract_strings():
    strings = set()
    # Python files _("text")
    py_pattern = re.compile(r'_\(\s*(?:f?["\'])(.*?)(?:["\'])\s*\)')
    # HTML files {% trans "text" %}
    html_pattern = re.compile(r'{%\s*trans\s*["\'](.*?)["\']\s*%}')

    for root, dirs, files in os.walk('core'):
        for file in files:
            if file.endswith('.py') or file.endswith('.html'):
                path = os.path.join(root, file)
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for match in py_pattern.findall(content):
                    if match.strip():
                        strings.add(match)
                for match in html_pattern.findall(content):
                    if match.strip():
                        strings.add(match)
                        
    return strings

def update_po_file(po_path, strings):
    po = polib.pofile(po_path)
    existing_entries = list(po)
    
    # Remove entries that are no longer in our extracted strings
    # But keep those that might have been there before but aren't in 'core' (e.g. settings?)
    # or just trust the new extraction fully.
    
    po.clear() # We will rebuild it to order it properly and remove orphans
    
    for s in sorted(list(strings)):
        # Find if it existed
        old_entry = next((e for e in existing_entries if e.msgid == s), None)
        if old_entry:
            po.append(old_entry)
        else:
            entry = polib.POEntry(
                msgid=s,
                msgstr='',
            )
            po.append(entry)
            
    po.save()
    print(f"Updated {po_path}: Now has {len(po)} strings.")

if __name__ == '__main__':
    strings = extract_strings()
    print(f"Found {len(strings)} unique translatable strings in total.")
    update_po_file('locale/ar/LC_MESSAGES/django.po', strings)
    update_po_file('locale/so/LC_MESSAGES/django.po', strings)
