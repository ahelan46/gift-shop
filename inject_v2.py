import os
import re

template_dir = r"d:\Desktop\back\gift (2)\gift\customer\templates\customer"

extracted_strings = set()

for filename in os.listdir(template_dir):
    if not filename.endswith('.html'): continue
    filepath = os.path.join(template_dir, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content

    # Temporarily hide script and style tags so we don't translate JS/CSS
    hidden_blocks = []
    def hide_block(match):
        hidden_blocks.append(match.group(0))
        return f"__HIDDEN_BLOCK_{len(hidden_blocks)-1}__"

    content = re.sub(r'<script.*?>.*?</script>', hide_block, content, flags=re.DOTALL | re.IGNORECASE)
    content = re.sub(r'<style.*?>.*?</style>', hide_block, content, flags=re.DOTALL | re.IGNORECASE)

    # 1. Match placeholders: placeholder="text"
    def placeholder_replacer(match):
        full = match.group(0)
        text = match.group(1).strip()
        if '{% trans' in text or '{{' in text or '{%' in text or len(text) < 2:
            return full
        escaped_text = text.replace('"', '\\"')
        extracted_strings.add(text)
        return f'placeholder="{{% trans \\"{escaped_text}\\" %}}"'

    content = re.sub(r'placeholder=["\'](.*?)["\']', placeholder_replacer, content)

    # 2. Match text between tags: > text <
    def text_replacer(match):
        prefix = match.group(1)
        text = match.group(2).strip()
        suffix = match.group(3)
        
        # Skip if already translated or is a template variable
        if '{% trans' in text or '{{' in text or '{%' in text:
            return match.group(0)
        
        # Skip if too short or mostly symbols
        if len(text) < 2 or not re.search(r'[A-Za-z]', text):
            return match.group(0)
            
        clean_text = re.sub(r'\s+', ' ', text)
        escaped_text = clean_text.replace('"', '\\"')
        extracted_strings.add(clean_text)
        
        return f'{prefix}{{% trans "{escaped_text}" %}}{suffix}'

    # The regex looks for > then optional whitespace, then the text (no < or {), then optional whitespace, then <
    # We must use lookahead/lookbehind or just capture the brackets to not consume them for adjacent matches.
    content = re.sub(r'(>)([^<\{]*?[A-Za-z][^<\{]*?)(<)', text_replacer, content)
    # Run twice for overlapping >...< >...< cases if any (regex consumes < so next > is skipped unless lookahead is used)
    content = re.sub(r'(>)([^<\{]*?[A-Za-z][^<\{]*?)(<)', text_replacer, content)

    # Restore hidden blocks
    for i, block in enumerate(hidden_blocks):
        content = content.replace(f"__HIDDEN_BLOCK_{i}__", block)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filename}")

print(f"Extracted {len(extracted_strings)} new strings.")
