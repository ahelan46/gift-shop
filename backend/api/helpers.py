import json
from functools import wraps
from django.http import JsonResponse

from customer.models import Cart, CartBoxItem, CartItem


def parse_json_body(request):
    """Parse JSON request body into a dict, or return request.POST for form/multipart."""
    content_type = (request.content_type or '').lower()
    if 'application/json' in content_type:
        try:
            raw = request.body.decode('utf-8') or '{}'
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST


def api_error(message, status=400, **extra):
    payload = {'success': False, 'message': message}
    payload.update(extra)
    return JsonResponse(payload, status=status)


def api_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return api_error('Authentication required.', status=401)
        return view_func(request, *args, **kwargs)
    return _wrapped


def api_staff_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return api_error('Manager authentication required.', status=401)
        if not request.user.is_staff:
            return api_error('Manager staff permission required.', status=403)
        return view_func(request, *args, **kwargs)
    return _wrapped


def get_guest_cart_id(request):
    guest_id = (request.headers.get('X-Guest-Cart-Id') or '').strip()
    if guest_id:
        return guest_id[:100]
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def get_api_cart(request):
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return cart
    guest_id = get_guest_cart_id(request)
    cart, _ = Cart.objects.get_or_create(session_id=guest_id)
    return cart


def merge_guest_cart_into_user(request, user):
    """Merge any items in the guest header/session cart into user's Cart upon login."""
    guest_id = (request.headers.get('X-Guest-Cart-Id') or '').strip() or request.session.session_key
    if not guest_id:
        return
    guest_cart = Cart.objects.filter(session_id=guest_id, user__isnull=True).first()
    if not guest_cart:
        return
    user_cart, _ = Cart.objects.get_or_create(user=user)
    if guest_cart.id == user_cart.id:
        return
    for gitem in guest_cart.items.prefetch_related('addons', 'addon_subproducts', 'box_items').all():
        addons = list(gitem.addons.all())
        addon_sps = list(gitem.addon_subproducts.all())
        box_items = list(gitem.box_items.all())
        gitem.pk = None
        gitem.cart = user_cart
        gitem.save()
        if addons:
            gitem.addons.set(addons)
        if addon_sps:
            gitem.addon_subproducts.set(addon_sps)
        if box_items:
            CartBoxItem.objects.bulk_create([
                CartBoxItem(
                    cart_item=gitem,
                    product=bi.product,
                    subproduct=bi.subproduct,
                    item=bi.item,
                    quantity=bi.quantity,
                )
                for bi in box_items
            ])
    guest_cart.delete()


def get_cart_count_for_request(request):
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
    else:
        guest_id = (request.headers.get('X-Guest-Cart-Id') or '').strip() or request.session.session_key
        cart = Cart.objects.filter(session_id=guest_id).first() if guest_id else None
    if not cart:
        return 0
    return sum(ci.quantity for ci in cart.items.all())
