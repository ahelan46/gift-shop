import re
import os
import json

template_dir = r"d:\Desktop\back\gift (2)\gift\customer\templates\customer"

tags = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'span', 'a', 'button', 'label', 'th', 'td', 'li', 'strong', 'b', 'i', 'u', 'em', 'div']

extracted_strings = set()

for filename in os.listdir(template_dir):
    if not filename.endswith('.html'): continue
    filepath = os.path.join(template_dir, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    
    if '{% load i18n %}' not in content:
        if '{% load static %}' in content:
            content = content.replace('{% load static %}', '{% load static i18n %}')
        elif '{% extends' in content:
            content = re.sub(r'({% extends [^}]+%})', r'\1\n{% load i18n %}', content)
        else:
            content = '{% load i18n %}\n' + content

    for tag in tags:
        pattern = re.compile(r'(<\s*' + tag + r'[^>]*>)\s*([A-Za-z][^<\{]*?[A-Za-z0-9\.!?\'"&;\)])\s*(</\s*' + tag + r'\s*>)', re.IGNORECASE)
        
        def replacer(match):
            opening = match.group(1)
            text = match.group(2).strip()
            closing = match.group(3)
            if '{% trans' in text or '{{' in text or '{%' in text:
                return match.group(0)
            if len(text) < 2:
                return match.group(0)
            
            clean_text = re.sub(r'\s+', ' ', text)
            
            # escape quotes
            escaped_text = clean_text.replace('"', '\\"')
            
            extracted_strings.add(clean_text)
            return f'{opening}{{% trans "{escaped_text}" %}}{closing}'

        content = pattern.sub(replacer, content)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

print(f"Extracted {len(extracted_strings)} strings.")
with open(r'd:\Desktop\back\gift (2)\gift\extracted_strings.json', 'w', encoding='utf-8') as f:
    json.dump(list(extracted_strings), f, indent=4)
