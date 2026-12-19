import polib
import os

po_path = r'd:\Desktop\back\gift (2)\gift\locale\ta\LC_MESSAGES\django.po'
mo_path = r'd:\Desktop\back\gift (2)\gift\locale\ta\LC_MESSAGES\django.mo'

po = polib.pofile(po_path)

hardcoded_translations = {
    "Shipping Details": "வழங்கல் விவரங்கள்",
    "Full Name": "முழு பெயர்",
    "Phone Number": "தொலைபேசி எண்",
    "Delivery Address": "விநியோக முகவரி",
    "Requested Delivery Date": "கோரப்பட்ட விநியோக தேதி",
    "Optional. Leave blank for standard dispatch.": "விருப்பத்திற்குரியது. சாதாரண அனுப்புதலுக்கு காலியாக விடவும்.",
    "Premium Gift Wrap (+₹50)": "பிரீமியம் பரிசு உறை (+₹50)",
    "Gift Message Card": "பரிசு செய்தி அட்டை",
    "Write a short lovely message to print on the card...": "அட்டையில் அச்சிட ஒரு சிறிய செய்தியை எழுதவும்...",
    "Redeem Loyalty Points": "விசுவாசப் புள்ளிகளை மீட்டெடுங்கள்",
    "You have": "உங்களிடம்",
    "reward points available.": "வெகுமதி புள்ளிகள் உள்ளன.",
    "Rate: 10 points = ₹5 discount. You can redeem up to": "விகிதம்: 10 புள்ளிகள் = ₹5 தள்ளுபடி. நீங்கள் அதிகபட்சமாக மீட்கலாம்",
    "points": "புள்ளிகள்",
    "discount": "தள்ளுபடி",
    "Points to Redeem:": "மீட்டெடுக்க வேண்டிய புள்ளிகள்:",
    "Payment Method": "கட்டண முறை",
    "PLACE SECURE ORDER": "பாதுகாப்பான ஆர்டரை வைக்கவும்",
    "Items Summary": "பொருட்களின் சுருக்கம்",
    "Have a coupon code?": "கூப்பன் குறியீடு உள்ளதா?",
    "APPLY": "விண்ணப்பிக்கவும்",
    "Subtotal:": "உபமொத்தம்:",
    "Shipping:": "கப்பல் போக்குவரத்து:",
    "Total Pay:": "மொத்த கட்டணம்:",
    "FREE": "இலவசம்",
    "Qty:": "அளவு:",
}

changes = 0
for entry in po:
    if entry.msgid in hardcoded_translations:
        entry.msgstr = hardcoded_translations[entry.msgid]
        changes += 1

# If missing from PO entirely, add them
existing_ids = [e.msgid for e in po]
for en, ta in hardcoded_translations.items():
    if en not in existing_ids:
        po.append(polib.POEntry(msgid=en, msgstr=ta))
        changes += 1

po.save(po_path)
po.save_as_mofile(mo_path)

print(f"Patched {changes} translations in Tamil PO.")
