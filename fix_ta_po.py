import polib
from deep_translator import GoogleTranslator
import time
import os

po_path = r'd:\Desktop\back\gift (2)\gift\locale\ta\LC_MESSAGES\django.po'
mo_path = r'd:\Desktop\back\gift (2)\gift\locale\ta\LC_MESSAGES\django.mo'

po = polib.pofile(po_path)
translator = GoogleTranslator(source='en', target='ta')

changes = 0
for entry in po:
    if entry.msgid == entry.msgstr or entry.msgstr == '':
        try:
            translated = translator.translate(entry.msgid)
            if translated:
                entry.msgstr = translated
                print(f"Translated: '{entry.msgid}' -> '{translated}'")
                changes += 1
            time.sleep(1) # longer delay to avoid rate limit
        except Exception as e:
            print(f"Failed to translate: {entry.msgid} due to {e}")
            time.sleep(2) # even longer delay

if changes > 0:
    po.save(po_path)
    po.save_as_mofile(mo_path)
    print(f"Saved {changes} new translations!")
else:
    print("No changes needed.")
