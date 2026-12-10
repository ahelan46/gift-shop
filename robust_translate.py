import os
import re
import polib
from deep_translator import GoogleTranslator
import time

def uprint(*args, **kwargs):
    print(*args, **kwargs)
    import sys
    sys.stdout.flush()

template_dir = r"d:\Desktop\back\gift (2)\gift\customer\templates\customer"

# 1. Extract all strings from all templates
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

langs = ['hi', 'te', 'mr', 'bn', 'gu', 'kn', 'ml', 'pa', 'ur', 'ta']

def batch_translate(strings, lang):
    translator = GoogleTranslator(source='en', target=lang)
    # google translate limit is 5000 chars. We will batch 20 strings at a time.
    results = {}
    batch = []
    
    for s in strings:
        batch.append(s)
        if len(batch) >= 20:
            # translate batch
            text = " ||| ".join(batch)
            try:
                res = translator.translate(text)
                res_parts = res.split("|||")
                for i, orig in enumerate(batch):
                    if i < len(res_parts):
                        results[orig] = res_parts[i].strip()
                    else:
                        results[orig] = orig # fallback
            except Exception as e:
                uprint(f"Batch failed: {e}")
                for orig in batch:
                    results[orig] = orig
            batch = []
            time.sleep(2)
            
    if batch:
        text = " ||| ".join(batch)
        try:
            res = translator.translate(text)
            res_parts = res.split("|||")
            for i, orig in enumerate(batch):
                if i < len(res_parts):
                    results[orig] = res_parts[i].strip()
                else:
                    results[orig] = orig # fallback
        except Exception as e:
            uprint(f"Batch failed: {e}")
            for orig in batch:
                results[orig] = orig

    return results

for lang_code in langs:
    uprint(f"\n--- Processing {lang_code} ---")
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
    
    # find missing translations
    missing = []
    for s in extracted:
        entry = po.find(s)
        if not entry or entry.msgid == entry.msgstr or entry.msgstr == "":
            missing.append(s)
            
    uprint(f"Found {len(missing)} missing translations for {lang_code}")
    
    if missing:
        translations = batch_translate(missing, lang_code)
        
        for s in missing:
            translated = translations.get(s, s)
            entry = po.find(s)
            if entry:
                entry.msgstr = translated
            else:
                po.append(polib.POEntry(msgid=s, msgstr=translated))
                
        po.save(po_path)
        po.save_as_mofile(po_path.replace('.po', '.mo'))
        uprint(f"Saved {lang_code}")
    else:
        uprint(f"{lang_code} is already up to date")
