import os
import re

template_dir = r"d:\Desktop\back\gift (2)\gift\customer\templates\customer"

for filename in os.listdir(template_dir):
    if not filename.endswith('.html'): continue
    filepath = os.path.join(template_dir, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content

    # Fix placeholder="{% trans \"text\" %}" to placeholder="{% trans 'text' %}"
    content = re.sub(r'placeholder="\{%\s*trans\s*\\"(.*?)\\"\s*%\}"', r'''placeholder="{% trans '\1' %}"''', content)
    
    # Also fix title="{% trans \"text\" %}" if any
    content = re.sub(r'title="\{%\s*trans\s*\\"(.*?)\\"\s*%\}"', r'''title="{% trans '\1' %}"''', content)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Fixed {filename}")
