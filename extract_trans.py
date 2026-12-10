import os
import re
import polib
from deep_translator import GoogleTranslator
import time
import sys

def uprint(*args, **kwargs):
    print(*args, **kwargs)
    sys.stdout.flush()

template_dir = r"d:\Desktop\back\gift (2)\gift\customer\templates\customer"

# 1. Extract all strings from all templates wrapped in {% trans "..." %} or {% trans '...' %}
extracted = set()
pattern = re.compile(r'{%\s*trans\s+["\'](.*?)["\']\s*%}')

for filename in os.listdir(template_dir):
    if not filename.endswith('.html'): continue
    filepath = os.path.join(template_dir, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        matches = pattern.findall(content)
        for m in matches:
            extracted.add(m)

uprint(f"Total strings extracted directly from tags: {len(extracted)}")

langs = ['hi', 'te', 'mr', 'bn', 'gu', 'kn', 'ml', 'pa', 'ur', 'ta']

for lang_code in langs:
    uprint(f"\n--- Translating for {lang_code} ---")
    translator = GoogleTranslator(source='en', target=lang_code)
    
    lang_dir = os.path.join('locale', lang_code, 'LC_MESSAGES')
    os.makedirs(lang_dir, exist_ok=True)
    
    po_path = os.path.join(lang_dir, 'django.po')
    if os.path.exists(po_path):
        po = polib.pofile(po_path)
    else:
        po = polib.POFile()
        po.metadata = {
            'Project-Id-Version': '1.0',
            'Language': lang_code,
            'MIME-Version': '1.0',
            'Content-Type': 'text/plain; charset=utf-8',
            'Content-Transfer-Encoding': '8bit',
        }
    
    existing_ids = [entry.msgid for entry in po]
    
    count = 0
    total = len(extracted)
    
    for s in extracted:
        count += 1
        if s in existing_ids:
            continue
            
        try:
            translated = translator.translate(s)
            if not translated: translated = s
            entry = polib.POEntry(
                msgid=s,
                msgstr=translated,
            )
            po.append(entry)
            time.sleep(0.1) # prevent rate limit
        except Exception as e:
            uprint(f"[{count}/{total}] Failed: '{s[:15]}...': {e}")
            entry = polib.POEntry(msgid=s, msgstr=s)
            po.append(entry)
            
    mo_path = os.path.join(lang_dir, 'django.mo')
    po.save(po_path)
    po.save_as_mofile(mo_path)
    uprint(f"Finished {lang_code} and saved .mo file!")
