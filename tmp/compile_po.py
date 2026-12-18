import os
import polib

def compile_all():
    locale_dir = os.path.join('locale')
    for lang in os.listdir(locale_dir):
        po_path = os.path.join(locale_dir, lang, 'LC_MESSAGES', 'django.po')
        mo_path = os.path.join(locale_dir, lang, 'LC_MESSAGES', 'django.mo')
        
        if os.path.exists(po_path):
            print(f"Compiling {po_path} -> {mo_path}")
            po = polib.pofile(po_path)
            po.save_as_mofile(mo_path)

if __name__ == '__main__':
    compile_all()
