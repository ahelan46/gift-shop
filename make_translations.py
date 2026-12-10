import os
import polib

# Ensure directory exists
ta_dir = os.path.join('locale', 'ta', 'LC_MESSAGES')
os.makedirs(ta_dir, exist_ok=True)

# Create PO file
po = polib.POFile()
po.metadata = {
    'Project-Id-Version': '1.0',
    'Report-Msgid-Bugs-To': 'you@example.com',
    'POT-Creation-Date': '2023-01-01 00:00+0000',
    'PO-Revision-Date': '2023-01-01 00:00+0000',
    'Last-Translator': 'you <you@example.com>',
    'Language-Team': 'Tamil <yourteam@example.com>',
    'MIME-Version': '1.0',
    'Content-Type': 'text/plain; charset=utf-8',
    'Content-Transfer-Encoding': '8bit',
    'Language': 'ta',
}

translations = {
    "Deliver to": "இங்கு வழங்குக",
    "Select location": "இடத்தை தேர்வு செய்",
    "Returns": "திரும்பியவை",
    "& Orders": "& ஆர்டர்கள்",
    "Cart": "கூடை",
    "All": "அனைத்தும்",
    "Home": "முகப்பு",
    "Shop All": "அனைத்தையும் வாங்கு",
    "Build A Box": "பெட்டியை உருவாக்கு",
    "Bestsellers": "சிறப்பாக விற்பனையானவை",
    "Customer Service": "வாடிக்கையாளர் சேவை",
    "Wishlist": "விருப்பப்பட்டியல்",
    "Smarter insights": "சிறந்த புரிதல்கள்",
    "for better gifting": "சிறந்த பரிசளிப்பிற்கு",
    "Listen to your loved ones": "உங்கள் அன்பானவர்களிடம் கேளுங்கள்",
    "Min. 50% off": "குறைந்தபட்சம் 50% தள்ளுபடி",
    "Shop now": "இப்போதே வாங்கு",
    "All-new Custom Boxes": "புதிய தனிப்பயனாக்கப்பட்ட பெட்டிகள்",
    "Start building your perfect gift here": "உங்கள் சரியான பரிசை இங்கே உருவாக்கத் தொடங்குங்கள்",
    "Trending Now": "தற்போதைய போக்குகள்",
    "See more": "மேலும் காண்க"
}

for en, ta in translations.items():
    entry = polib.POEntry(
        msgid=en,
        msgstr=ta,
    )
    po.append(entry)

po_path = os.path.join(ta_dir, 'django.po')
mo_path = os.path.join(ta_dir, 'django.mo')

po.save(po_path)
po.save_as_mofile(mo_path)

print(f"Generated {po_path} and {mo_path}")
