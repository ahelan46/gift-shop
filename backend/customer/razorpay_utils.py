import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request
from django.conf import settings


RAZORPAY_ORDERS_ENDPOINT = "https://api.razorpay.com/v1/orders"


class RazorpayError(Exception):
    """Raised when Razorpay configuration or API requests fail."""


def get_razorpay_credentials():
    """Return (key_id, key_secret) from Django settings or raise RazorpayError."""
    key_id = str(getattr(settings, 'RAZORPAY_KEY_ID', '') or '').strip()
    key_secret = str(getattr(settings, 'RAZORPAY_KEY_SECRET', '') or '').strip()
    if not key_id or not key_secret:
        raise RazorpayError(
            "Razorpay API keys are not configured yet. Set RAZORPAY_KEY_ID and "
            "RAZORPAY_KEY_SECRET in gf/settings.py or environment variables."
        )
    return key_id, key_secret


def is_razorpay_configured():
    """Return True if both RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are present."""
    key_id = str(getattr(settings, 'RAZORPAY_KEY_ID', '') or '').strip()
    key_secret = str(getattr(settings, 'RAZORPAY_KEY_SECRET', '') or '').strip()
    return bool(key_id and key_secret)


def create_razorpay_order(amount_paise, receipt, currency=None, notes=None, timeout=15):
    """Create a Razorpay order via the Orders REST API and return the response JSON."""
    key_id, key_secret = get_razorpay_credentials()
    amount_int = int(amount_paise)
    if amount_int < 100:
        raise RazorpayError("Razorpay requires a minimum payable amount of ₹1.00.")

    currency_code = str(currency or getattr(settings, 'RAZORPAY_CURRENCY', 'INR') or 'INR').strip().upper()
    payload = {
        "amount": amount_int,
        "currency": currency_code,
        "receipt": str(receipt)[:40],
        "payment_capture": 1,
    }
    if notes and isinstance(notes, dict):
        payload["notes"] = {str(k): str(v)[:250] for k, v in notes.items()}

    auth_raw = f"{key_id}:{key_secret}".encode('utf-8')
    auth_header = "Basic " + base64.b64encode(auth_raw).decode('ascii')
    req = urllib.request.Request(
        RAZORPAY_ORDERS_ENDPOINT,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            "Content-Type": "application/json",
            "Authorization": auth_header,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8')
            data = json.loads(body)
    except urllib.error.HTTPError as exc:
        err_msg = "Failed to initialize Razorpay payment."
        try:
            err_body = json.loads(exc.read().decode('utf-8'))
            err_desc = err_body.get('error', {}).get('description')
            if err_desc:
                err_msg = f"Razorpay error: {err_desc}"
        except Exception:
            pass
        raise RazorpayError(err_msg) from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RazorpayError("Unable to reach Razorpay servers right now. Please try again.") from exc

    if not isinstance(data, dict) or not data.get('id'):
        raise RazorpayError("Unexpected response from Razorpay order API.")
    return data


def verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify Razorpay Checkout payment signature using HMAC-SHA256."""
    if not razorpay_order_id or not razorpay_payment_id or not razorpay_signature:
        return False
    try:
        _, key_secret = get_razorpay_credentials()
    except RazorpayError:
        return False

    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode('utf-8')
    expected = hmac.new(
        key_secret.encode('utf-8'),
        message,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, str(razorpay_signature).strip())
