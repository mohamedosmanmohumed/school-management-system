import polib
from deep_translator import GoogleTranslator
import time

def translate_po(po_path, target_lang):
    print(f"Starting auto-translation for {target_lang}...")
    po = polib.pofile(po_path)
    translator = GoogleTranslator(source='en', target=target_lang)
    
    translated_count = 0
    for entry in po:
        if not entry.msgstr and entry.msgid.strip():
            try:
                # Handle placeholders loosely, deep-translator often preserves them
                res = translator.translate(entry.msgid)
                if res:
                    entry.msgstr = res
                    translated_count += 1
                    if translated_count % 50 == 0:
                        print(f"[{target_lang}] Translated {translated_count} strings...")
                time.sleep(0.2)  # be nice to the free API
            except Exception as e:
                print(f"Error on '{entry.msgid}': {e}")
                
    po.save()
    print(f"Finished {target_lang}. Translated {translated_count} empty strings.")

if __name__ == '__main__':
    translate_po('locale/ar/LC_MESSAGES/django.po', 'ar')
    translate_po('locale/so/LC_MESSAGES/django.po', 'so')
