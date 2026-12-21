from datetime import date, datetime, timedelta
import json
import uuid
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt

from customer.models import (
    CartBoxItem, CartItem, Category, Coupon, FAQ, FooterSettings,
    GiftReminder, HeroSlide, Item, Notification, Order, OrderItem,
    Product, ProductReview, StoreReview, SubProduct, Wishlist,
)
from customer.razorpay_utils import (
    RazorpayError,
    create_razorpay_order as rzp_create_order,
    is_razorpay_configured,
    verify_razorpay_signature,
)
from customer.views import (
    _build_available_items_list,
    _compute_checkout_pricing,
    _finalize_order_from_cart,
    _get_cart_reserved,
    _parse_checkout_payload,
    _serialize_box_item,
    _serialize_box_product,
    _validate_cart_for_checkout,
)
from .helpers import (
    api_error,
    api_login_required,
    get_api_cart,
    get_cart_count_for_request,
    get_guest_cart_id,
    merge_guest_cart_into_user,
    parse_json_body,
)
from .models import ApiAuthToken, PendingRazorpayCheckout
from .serializers import (
    serialize_cart_item,
    serialize_category,
    serialize_footer,
    serialize_hero_slide,
    serialize_order,
    serialize_product,
    serialize_review,
    serialize_subproduct,
    serialize_user,
)


def health_api(request):
    return JsonResponse({
        'ok': True,
        'service': 'kavs-gift-studio-backend',
        'backend_only': not getattr(settings, 'SERVE_LEGACY_FRONTEND', False),
        'frontend_url': getattr(settings, 'FRONTEND_URL', ''),
        'razorpay_configured': is_razorpay_configured(),
    })


def bootstrap_api(request):
    footer = FooterSettings.get_solo()
    categories = Category.objects.all()
    return JsonResponse({
        'success': True,
        'user': serialize_user(request.user),
        'cart_count': get_cart_count_for_request(request),
        'categories': [serialize_category(c) for c in categories],
        'footer': serialize_footer(footer),
        'razorpay_configured': is_razorpay_configured(),
    })


# ── Auth & Profile ────────────────────────────────────────────────────────────
@csrf_exempt
def auth_login_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    username = str(data.get('username') or '').strip()
    password = str(data.get('password') or '')
    user = authenticate(username=username, password=password)
    if not user and '@' in username:
        candidate = User.objects.filter(email__iexact=username).first()
        if candidate:
            user = authenticate(username=candidate.username, password=password)
    if not user:
        return api_error('Invalid username or password.', status=401)
    if not user.is_active:
        return api_error('Account is disabled.', status=403)

    login(request, user)
    merge_guest_cart_into_user(request, user)
    token_obj = ApiAuthToken.issue_for_user(user)
    return JsonResponse({
        'success': True,
        'token': token_obj.key,
        'user': serialize_user(user),
        'cart_count': get_cart_count_for_request(request),
    })


@csrf_exempt
def auth_register_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    username = str(data.get('username') or '').strip()
    email = str(data.get('email') or '').strip()
    password = str(data.get('password') or '')
    first_name = str(data.get('first_name') or '').strip()
    last_name = str(data.get('last_name') or '').strip()
    phone = str(data.get('phone') or '').strip()
    address = str(data.get('address') or '').strip()

    if not username or not password:
        return api_error('Username and password are required.')
    if User.objects.filter(username=username).exists():
        return api_error('Username already taken.')
    if email and User.objects.filter(email__iexact=email).exists():
        return api_error('Email already registered.')

    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    profile = user.profile
    if phone:
        profile.phone = phone
    if address:
        profile.address = address
    profile.save()

    login(request, user)
    merge_guest_cart_into_user(request, user)
    token_obj = ApiAuthToken.issue_for_user(user)
    return JsonResponse({
        'success': True,
        'token': token_obj.key,
        'user': serialize_user(user),
        'cart_count': get_cart_count_for_request(request),
    }, status=201)


@csrf_exempt
def auth_logout_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    token_obj = getattr(request, '_api_token', None)
    if token_obj:
        token_obj.delete()
    if request.user.is_authenticated:
        logout(request)
    return JsonResponse({'success': True})


def auth_me_api(request):
    return JsonResponse({
        'success': True,
        'user': serialize_user(request.user),
        'cart_count': get_cart_count_for_request(request),
    })


@csrf_exempt
@api_login_required
def auth_profile_api(request):
    if request.method == 'GET':
        orders = Order.objects.filter(user=request.user).order_by('-created_at')
        return JsonResponse({
            'success': True,
            'user': serialize_user(request.user),
            'orders': [serialize_order(o) for o in orders[:10]],
        })
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)

    data = parse_json_body(request)
    user = request.user
    user.first_name = str(data.get('first_name', user.first_name) or '').strip()
    user.last_name = str(data.get('last_name', user.last_name) or '').strip()
    user.email = str(data.get('email', user.email) or '').strip()
    user.save()

    profile = user.profile
    profile.phone = str(data.get('phone', profile.phone or '') or '').strip()
    profile.address = str(data.get('address', profile.address or '') or '').strip()
    if 'profile_pic' in request.FILES:
        profile.profile_pic = request.FILES['profile_pic']
    profile.save()

    return JsonResponse({'success': True, 'user': serialize_user(user)})


# ── Storefront Catalog ────────────────────────────────────────────────────────
def home_api(request):
    categories = Category.objects.all().order_by('-id')
    trending = Product.objects.filter(is_trending=True, is_available=True).select_related('category').order_by('-created_at', '-id')
    new_arrivals = Product.objects.filter(is_new_arrival=True, is_available=True).select_related('category').order_by('-created_at', '-id')
    best_sellers = Product.objects.filter(is_best_seller=True, is_available=True).select_related('category').order_by('-created_at', '-id')
    personalized = Product.objects.filter(is_personalized=True, is_available=True).select_related('category').order_by('-created_at', '-id')
    offers = Product.objects.filter(discount_price__isnull=False, is_available=True).select_related('category').order_by('-created_at', '-id')[:6]
    testimonials = ProductReview.objects.select_related('product', 'user', 'store_review').order_by('-created_at')[:4]
    hero_slides = HeroSlide.objects.filter(is_active=True)

    return JsonResponse({
        'success': True,
        'hero_slides': [serialize_hero_slide(s) for s in hero_slides],
        'categories': [serialize_category(c) for c in categories],
        'trending_products': [serialize_product(p) for p in trending],
        'new_arrivals': [serialize_product(p) for p in new_arrivals],
        'best_sellers': [serialize_product(p) for p in best_sellers],
        'personalized_collection': [serialize_product(p) for p in personalized],
        'offer_products': [serialize_product(p) for p in offers],
        'testimonials': [serialize_review(r) for r in testimonials],
        'footer': serialize_footer(FooterSettings.get_solo()),
    })


def shop_api(request):
    products = Product.objects.filter(is_available=True).select_related('category')
    category_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()
    occasion = request.GET.get('occasion', '').strip()
    color = request.GET.get('color', '').strip()
    customizable = request.GET.get('customizable', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()

    selected_category = None
    if category_slug:
        selected_category = Category.objects.filter(slug=category_slug).first()
        if selected_category:
            products = products.filter(category=selected_category)

    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(description__icontains=query) | Q(occasion__icontains=query)
        )
    if occasion:
        products = products.filter(occasion__iexact=occasion)
    if color:
        products = products.filter(color__iexact=color)
    if customizable == 'yes':
        products = products.filter(is_customizable=True)
    if request.GET.get('bestseller', '').strip() == 'true':
        products = products.filter(is_best_seller=True)

    if sort_by == 'price_low':
        products = products.order_by('price')
    elif sort_by == 'price_high':
        products = products.order_by('-price')
    elif sort_by == 'rating':
        products = products.order_by('-rating')
    else:
        products = products.order_by('-created_at')

    return JsonResponse({
        'success': True,
        'products': [serialize_product(p) for p in products],
        'categories': [serialize_category(c) for c in Category.objects.all()],
        'selected_category': serialize_category(selected_category) if selected_category else None,
    })


def categories_api(request):
    cats = Category.objects.annotate(product_count=Count('products')).order_by('name')
    return JsonResponse({
        'success': True,
        'categories': [serialize_category(c, include_count=True) for c in cats],
    })


def product_detail_api(request, slug):
    product = get_object_or_404(Product.objects.select_related('category'), slug=slug)
    reviews = product.reviews.filter(store_review__is_approved=True).select_related('user', 'store_review').order_by('-created_at')
    similar = Product.objects.filter(category=product.category, is_available=True).exclude(id=product.id).select_related('category')[:4]
    sub_products = product.sub_products.all()
    available_items = _build_available_items_list()

    # Serialize Decimal -> float for JSON
    serialized_available = [
        {
            'token': entry['token'],
            'entry_type': entry['entry_type'],
            'id': entry['id'],
            'name': entry['name'],
            'category_name': entry['category_name'],
            'parent_product_name': entry['parent_product_name'],
            'price': float(entry['price']),
            'stock': entry['stock'],
            'image_url': entry['image_url'],
        }
        for entry in available_items
    ]

    in_wishlist = False
    if request.user.is_authenticated and hasattr(request.user, 'wishlist'):
        in_wishlist = request.user.wishlist.products.filter(id=product.id).exists()

    return JsonResponse({
        'success': True,
        'product': serialize_product(product, include_subproducts=True),
        'sub_products': [serialize_subproduct(sp) for sp in sub_products],
        'available_items': serialized_available,
        'reviews': [serialize_review(r) for r in reviews],
        'similar_products': [serialize_product(p) for p in similar],
        'in_wishlist': in_wishlist,
        'est_delivery': (date.today() + timedelta(days=4)).isoformat(),
    })


# ── Build Your Own Box ────────────────────────────────────────────────────────
def box_builder_api(request):
    category_slug = request.GET.get('category', '').strip()
    categories = list(Category.objects.all())
    products_qs = (
        Product.objects.filter(is_available=True)
        .select_related('category')
        .prefetch_related('sub_products', 'allowed_items')
        .order_by('category__name', 'name')
    )
    if category_slug:
        products_qs = products_qs.filter(category__slug=category_slug)

    all_items = list(Item.objects.select_related('category').order_by('-created_at', 'name'))
    return JsonResponse({
        'success': True,
        'categories': [serialize_category(c) for c in categories],
        'products': [_serialize_box_product(p) for p in products_qs],
        'all_items': [_serialize_box_item(it) for it in all_items],
    })


@csrf_exempt
def box_builder_add_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    from customer.views import add_custom_box_to_cart

    # Temporarily bind X-Guest-Cart-Id to session if guest so add_custom_box_to_cart uses same Cart
    if not request.user.is_authenticated:
        guest_id = get_guest_cart_id(request)
        if request.session.session_key != guest_id:
            from customer.models import Cart
            Cart.objects.get_or_create(session_id=guest_id)
    # Delegate directly using internal AJAX path when Content-Type is JSON
    data = parse_json_body(request)
    raw_items = data.get('items') or []
    box_title = str(data.get('box_title', '') or '').strip()[:100]
    gift_message = str(data.get('gift_message', '') or '').strip()[:500]
    category_slug = str(data.get('category_slug', '') or '').strip()
    raw_parent = data.get('parent_product_id')
    parent_product_id = int(raw_parent) if str(raw_parent or '').isdigit() else None

    if not isinstance(raw_items, list):
        return api_error('Invalid box items list.')

    merged_prod_qty = {}
    merged_sp_qty = {}
    merged_item_qty = {}
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        try:
            qty = int(entry.get('quantity', 0))
        except (TypeError, ValueError):
            return api_error('Invalid quantity specified.')
        if qty <= 0:
            continue
        if entry.get('subproduct_id') is not None and str(entry.get('subproduct_id')).strip() != '':
            sp_id = int(entry['subproduct_id'])
            merged_sp_qty[sp_id] = merged_sp_qty.get(sp_id, 0) + qty
        elif entry.get('item_id') is not None and str(entry.get('item_id')).strip() != '':
            it_id = int(entry['item_id'])
            merged_item_qty[it_id] = merged_item_qty.get(it_id, 0) + qty
        elif entry.get('product_id') is not None and str(entry.get('product_id')).strip() != '':
            pid = int(entry['product_id'])
            merged_prod_qty[pid] = merged_prod_qty.get(pid, 0) + qty

    if not merged_prod_qty and not merged_sp_qty and not merged_item_qty:
        return api_error('Please select at least one item for your custom box.')

    selected_parent_product = None
    if parent_product_id:
        selected_parent_product = (
            Product.objects.select_related('category')
            .prefetch_related('allowed_items')
            .filter(pk=parent_product_id)
            .first()
        )
        if not selected_parent_product or not selected_parent_product.is_available:
            return api_error('The selected product is unavailable.')

    cart = get_api_cart(request)
    prod_reserved, sp_reserved, item_reserved = _get_cart_reserved(cart)

    resolved_prods = {}
    if merged_prod_qty:
        prods_by_id = Product.objects.select_related('category').in_bulk(list(merged_prod_qty.keys()))
        if len(prods_by_id) != len(merged_prod_qty):
            return api_error('One or more selected products could not be found.')
        for pid, qty in merged_prod_qty.items():
            prod = prods_by_id[pid]
            if not prod.is_available:
                return api_error(f'"{prod.name}" is currently unavailable.')
            available = max(0, prod.stock - prod_reserved.get(pid, 0))
            if qty > available:
                return api_error(f'Only {available} unit(s) of "{prod.name}" left in stock.')
            resolved_prods[pid] = prod

    resolved_sps = {}
    if merged_sp_qty:
        sps_by_id = SubProduct.objects.select_related('product', 'product__category').in_bulk(list(merged_sp_qty.keys()))
        if len(sps_by_id) != len(merged_sp_qty):
            return api_error('One or more selected sub-products could not be found.')
        for sp_id, qty in merged_sp_qty.items():
            sp = sps_by_id[sp_id]
            if selected_parent_product and sp.product_id != selected_parent_product.id:
                return api_error(f'"{sp.name}" does not belong to "{selected_parent_product.name}".')
            available = max(0, sp.stock - sp_reserved.get(sp_id, 0))
            if qty > available:
                return api_error(f'Only {available} unit(s) of "{sp.name}" left in stock.')
            resolved_sps[sp_id] = sp

    resolved_items = {}
    if merged_item_qty:
        items_by_id = Item.objects.select_related('category').in_bulk(list(merged_item_qty.keys()))
        if len(items_by_id) != len(merged_item_qty):
            return api_error('One or more selected items could not be found.')
        allowed_item_ids = set()
        if selected_parent_product:
            allowed_item_ids = set(selected_parent_product.allowed_items.values_list('id', flat=True))
        for iid, qty in merged_item_qty.items():
            it = items_by_id[iid]
            if selected_parent_product and allowed_item_ids and iid not in allowed_item_ids:
                return api_error(f'"{it.name}" is not enabled for "{selected_parent_product.name}".')
            available = max(0, it.stock - item_reserved.get(iid, 0))
            if qty > available:
                return api_error(f'Only {available} unit(s) of "{it.name}" left in stock.')
            resolved_items[iid] = it

    if selected_parent_product and selected_parent_product.item_limit > 0:
        total_selected_qty = sum(merged_sp_qty.values()) + sum(merged_item_qty.values()) + sum(merged_prod_qty.values())
        if total_selected_qty > selected_parent_product.item_limit:
            return api_error(
                f'"{selected_parent_product.name}" allows at most {selected_parent_product.item_limit} item(s). You selected {total_selected_qty}.'
            )

    box_category = None
    if category_slug:
        box_category = Category.objects.filter(slug=category_slug).first()
    if not box_category and selected_parent_product:
        box_category = selected_parent_product.category
    if not box_title:
        if selected_parent_product:
            box_title = f'Custom {selected_parent_product.name}'
        elif box_category:
            box_title = f'Custom {box_category.name} Box'
        else:
            box_title = 'Custom Gift Box'

    with transaction.atomic():
        cart_item = CartItem.objects.create(
            cart=cart,
            product=selected_parent_product,
            category=box_category,
            is_custom_box=True,
            quantity=1,
            custom_name=box_title,
            custom_message=gift_message,
        )
        rows = [
            CartBoxItem(cart_item=cart_item, subproduct=resolved_sps[sp_id], quantity=qty)
            for sp_id, qty in merged_sp_qty.items()
        ] + [
            CartBoxItem(cart_item=cart_item, item=resolved_items[iid], quantity=qty)
            for iid, qty in merged_item_qty.items()
        ] + [
            CartBoxItem(cart_item=cart_item, product=resolved_prods[pid], quantity=qty)
            for pid, qty in merged_prod_qty.items()
        ]
        CartBoxItem.objects.bulk_create(rows)

    return JsonResponse({
        'success': True,
        'cart_item_id': cart_item.id,
        'cart_count': get_cart_count_for_request(request),
    })


# ── Wishlist ──────────────────────────────────────────────────────────────────
@api_login_required
def wishlist_api(request):
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    products = wishlist.products.select_related('category').all()
    return JsonResponse({
        'success': True,
        'products': [serialize_product(p) for p in products],
    })


@csrf_exempt
@api_login_required
def wishlist_toggle_api(request, product_id):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    product = get_object_or_404(Product, id=product_id)
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    if product in wishlist.products.all():
        wishlist.products.remove(product)
        in_wishlist = False
    else:
        wishlist.products.add(product)
        in_wishlist = True
    return JsonResponse({'success': True, 'in_wishlist': in_wishlist})


# ── Cart ──────────────────────────────────────────────────────────────────────
def cart_api(request):
    cart = get_api_cart(request)
    items = list(
        cart.items.all()
        .select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct', 'box_items__item', 'addons', 'addon_subproducts')
    )
    subtotal = sum(float(item.total_item_price) for item in items)
    shipping = 0.0 if subtotal > 500 or subtotal == 0 else 80.0
    return JsonResponse({
        'success': True,
        'items': [serialize_cart_item(ci) for ci in items],
        'cart_count': sum(ci.quantity for ci in items),
        'subtotal': round(subtotal, 2),
        'shipping': round(shipping, 2),
        'total': round(subtotal + shipping, 2),
        'potential_points': int(subtotal // 10),
    })


@csrf_exempt
def cart_add_api(request, product_id):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    product = get_object_or_404(Product, id=product_id)
    cart = get_api_cart(request)
    data = parse_json_body(request)

    try:
        qty = max(1, int(data.get('quantity', 1)))
    except (TypeError, ValueError):
        qty = 1

    custom_name = str(data.get('custom_name', '') or '').strip()
    custom_message = str(data.get('custom_message', '') or data.get('box_note', '') or '').strip()
    custom_font = str(data.get('custom_font', '') or '').strip()
    custom_color = str(data.get('custom_color', '') or '').strip()
    variant = str(data.get('variant', '') or '').strip()
    custom_image = request.FILES.get('custom_image', None)

    raw_addons = data.get('addons', [])
    if not isinstance(raw_addons, list):
        raw_addons = request.POST.getlist('addons')
    addon_item_ids = []
    addon_sp_ids = []
    for raw_val in raw_addons:
        token = str(raw_val or '').strip()
        if token.startswith('sp-') and token[3:].isdigit():
            addon_sp_ids.append(int(token[3:]))
        elif token.startswith('item-') and token[5:].isdigit():
            addon_item_ids.append(int(token[5:]))
        elif token.isdigit():
            addon_item_ids.append(int(token))

    subproduct_id = data.get('subproduct_id')
    subproduct = get_object_or_404(SubProduct, id=subproduct_id) if subproduct_id else None

    citem = None
    if not (custom_name or custom_message or custom_image or addon_item_ids or addon_sp_ids):
        citem = cart.items.filter(
            product=product,
            subproduct=subproduct,
            custom_name='',
            custom_message='',
            addons__isnull=True,
            addon_subproducts__isnull=True,
        ).first()

    if citem:
        citem.quantity += qty
        citem.save()
    else:
        citem = CartItem.objects.create(
            cart=cart,
            product=product,
            subproduct=subproduct,
            quantity=qty,
            custom_name=custom_name,
            custom_message=custom_message,
            custom_font=custom_font,
            custom_color=custom_color,
            variant=variant,
            custom_image=custom_image,
        )
        if addon_item_ids:
            citem.addons.set(Item.objects.filter(id__in=addon_item_ids))
        if addon_sp_ids:
            citem.addon_subproducts.set(SubProduct.objects.filter(id__in=addon_sp_ids))

    removed_sub_ids = data.get('removed_subproduct_ids') or []
    if isinstance(removed_sub_ids, list):
        for raw_sp_id in removed_sub_ids:
            if str(raw_sp_id).isdigit():
                sp = SubProduct.objects.filter(id=int(raw_sp_id)).first()
                if sp:
                    existing = cart.items.filter(
                        product=product, subproduct=sp, custom_name='', custom_message='', addons__isnull=True
                    ).first()
                    if existing:
                        existing.quantity = 0
                        existing.save()
                    else:
                        CartItem.objects.create(cart=cart, product=product, subproduct=sp, quantity=0)

    return JsonResponse({
        'success': True,
        'cart_count': get_cart_count_for_request(request),
        'item': serialize_cart_item(citem),
    })


@csrf_exempt
def cart_update_api(request, item_id):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    cart = get_api_cart(request)
    item = get_object_or_404(CartItem, id=item_id, cart=cart)
    data = parse_json_body(request)
    try:
        qty = int(data.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1

    if qty > 0:
        if item.is_custom_box:
            prod_reserved, sp_reserved, item_reserved = _get_cart_reserved(cart, exclude_item_id=item.id)
            for bi in item.box_items.select_related('product', 'subproduct__product', 'item'):
                if bi.subproduct_id:
                    sp = bi.subproduct
                    needed = (bi.quantity * qty) + sp_reserved.get(bi.subproduct_id, 0)
                    if needed > sp.stock:
                        return api_error(f'Only {sp.stock} unit(s) of "{sp.name}" available.')
                elif bi.item_id:
                    it = bi.item
                    needed = (bi.quantity * qty) + item_reserved.get(bi.item_id, 0)
                    if needed > it.stock:
                        return api_error(f'Only {it.stock} unit(s) of "{it.name}" available.')
                elif bi.product_id:
                    prod = bi.product
                    needed = (bi.quantity * qty) + prod_reserved.get(bi.product_id, 0)
                    if not prod.is_available or needed > prod.stock:
                        return api_error(f'Only {prod.stock} unit(s) of "{prod.name}" available.')
        elif item.subproduct:
            if qty > item.subproduct.stock:
                return api_error(f'Only {item.subproduct.stock} unit(s) of "{item.subproduct.name}" available.')
        elif item.product and qty > item.product.stock:
            return api_error(f'Only {item.product.stock} unit(s) of "{item.product.name}" available.')
        item.quantity = qty
        item.save()
    else:
        item.delete()

    return cart_api(request)


@csrf_exempt
def cart_remove_api(request, item_id):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    cart = get_api_cart(request)
    item = get_object_or_404(CartItem, id=item_id, cart=cart)
    item.delete()
    return cart_api(request)


# ── Coupon, Checkout & Razorpay ───────────────────────────────────────────────
@csrf_exempt
def coupon_apply_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    code = str(data.get('code') or '').strip()
    coupon = Coupon.objects.filter(code__iexact=code).first()
    if not coupon:
        return api_error('Invalid coupon code.')
    if not coupon.is_valid:
        return api_error('This coupon is expired or has reached its usage limit.')
    return JsonResponse({
        'success': True,
        'discount_percent': coupon.discount_percent,
        'message': f'Coupon applied! {coupon.discount_percent}% off',
    })


def checkout_summary_api(request):
    cart = get_api_cart(request)
    items = list(
        cart.items.all()
        .select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct', 'box_items__item', 'addons', 'addon_subproducts')
    )
    subtotal = sum(float(item.total_item_price) for item in items)
    shipping = 0.0 if subtotal > 500 or subtotal == 0 else 80.0
    available_points = 0
    max_redeemable = 0
    if request.user.is_authenticated:
        available_points = request.user.profile.reward_points
        max_points_needed = int((subtotal * 10) / 5)
        max_redeemable = min(available_points, max_points_needed)

    return JsonResponse({
        'success': True,
        'items': [serialize_cart_item(ci) for ci in items],
        'subtotal': round(subtotal, 2),
        'shipping': round(shipping, 2),
        'total': round(subtotal + shipping, 2),
        'available_points': available_points,
        'max_redeemable': max_redeemable,
        'points_discount_val': round((max_redeemable / 10.0) * 5.0, 2),
        'razorpay_configured': is_razorpay_configured(),
        'razorpay_key_id': getattr(settings, 'RAZORPAY_KEY_ID', ''),
        'razorpay_currency': getattr(settings, 'RAZORPAY_CURRENCY', 'INR') or 'INR',
    })


@csrf_exempt
def checkout_cod_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    payload = _parse_checkout_payload(request, data=data)
    if not payload['full_name'] or not payload['phone'] or not payload['address']:
        return api_error('Please fill in your full name, phone number, and delivery address.')
    if payload['payment_method'] == 'Razorpay':
        return api_error('Please complete Razorpay payment verification before placing the order.')

    cart = get_api_cart(request)
    order, err_msg, _ = _finalize_order_from_cart(request, cart, payload)
    if err_msg:
        return api_error(err_msg)
    return JsonResponse({
        'success': True,
        'order': serialize_order(order, include_items=True),
        'cart_count': 0,
    })


@csrf_exempt
def checkout_razorpay_create_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    payload = _parse_checkout_payload(request, data=data)
    if not payload['full_name'] or not payload['phone'] or not payload['address']:
        return api_error('Please fill in your full name, phone number, and delivery address.')

    cart = get_api_cart(request)
    fresh_items = list(
        cart.items.select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct__product', 'box_items__item', 'addons', 'addon_subproducts')
    )
    if not fresh_items:
        return api_error('Your cart is empty.')

    _, err_msg = _validate_cart_for_checkout(fresh_items, lock_for_update=False)
    if err_msg:
        return api_error(err_msg)

    pricing = _compute_checkout_pricing(
        request,
        fresh_items,
        payload['redeem_points'],
        payload['applied_coupon_code'],
        gift_wrap=payload['gift_wrap'],
    )
    amount_paise = int(round(pricing['final_total'] * 100))
    if amount_paise < 100:
        return api_error(
            'Payable total must be at least ₹1.00 for Razorpay. Use Cash on Delivery for zero-total orders.'
        )

    receipt = f"kavs_{cart.id}_{uuid.uuid4().hex[:10]}"
    try:
        rzp_order = rzp_create_order(
            amount_paise=amount_paise,
            receipt=receipt,
            notes={'customer_name': payload['full_name'], 'phone': payload['phone'], 'cart_id': cart.id},
        )
    except RazorpayError as exc:
        return api_error(str(exc))

    pending_data = {
        'razorpay_order_id': rzp_order['id'],
        'amount_paise': amount_paise,
        'full_name': payload['full_name'],
        'phone': payload['phone'],
        'address': payload['address'],
        'delivery_date': payload['delivery_date'],
        'gift_wrap': payload['gift_wrap'],
        'gift_message': payload['gift_message'],
        'payment_method': 'Razorpay',
        'redeem_points': pricing['redeem_points'],
        'applied_coupon_code': payload['applied_coupon_code'],
    }
    PendingRazorpayCheckout.objects.create(
        razorpay_order_id=rzp_order['id'],
        user=request.user if request.user.is_authenticated else None,
        guest_session_id='' if request.user.is_authenticated else (cart.session_id or ''),
        amount_paise=amount_paise,
        payload_json=json.dumps(pending_data),
    )

    return JsonResponse({
        'success': True,
        'key_id': getattr(settings, 'RAZORPAY_KEY_ID', ''),
        'razorpay_order_id': rzp_order['id'],
        'amount': rzp_order.get('amount', amount_paise),
        'currency': rzp_order.get('currency', getattr(settings, 'RAZORPAY_CURRENCY', 'INR') or 'INR'),
        'name': 'Kavs Gift Studio',
        'description': 'Handpicked & Custom Gift Order',
        'prefill': {
            'name': payload['full_name'],
            'contact': payload['phone'],
            'email': request.user.email if request.user.is_authenticated else '',
        },
    })


@csrf_exempt
def checkout_razorpay_verify_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    razorpay_order_id = str(data.get('razorpay_order_id') or '').strip()
    razorpay_payment_id = str(data.get('razorpay_payment_id') or '').strip()
    razorpay_signature = str(data.get('razorpay_signature') or '').strip()

    if not razorpay_order_id or not razorpay_payment_id or not razorpay_signature:
        return api_error('Incomplete Razorpay payment details.')

    existing_order = Order.objects.filter(razorpay_order_id=razorpay_order_id).first()
    if existing_order:
        return JsonResponse({'success': True, 'order': serialize_order(existing_order, include_items=True)})

    pending_rec = PendingRazorpayCheckout.objects.filter(razorpay_order_id=razorpay_order_id).first()
    if not pending_rec:
        return api_error('Payment session expired or did not match this order.')

    if not verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
        return api_error('Razorpay payment signature verification failed.')

    pending = json.loads(pending_rec.payload_json)
    parsed_delivery_date = None
    if pending.get('delivery_date'):
        try:
            parsed_delivery_date = datetime.strptime(pending['delivery_date'], '%Y-%m-%d').date()
        except ValueError:
            parsed_delivery_date = None

    payload = {
        'full_name': pending.get('full_name', ''),
        'phone': pending.get('phone', ''),
        'address': pending.get('address', ''),
        'delivery_date': pending.get('delivery_date', ''),
        'parsed_delivery_date': parsed_delivery_date,
        'gift_wrap': bool(pending.get('gift_wrap', False)),
        'gift_message': pending.get('gift_message', ''),
        'payment_method': 'Razorpay',
        'redeem_points': pending.get('redeem_points', 0),
        'applied_coupon_code': pending.get('applied_coupon_code', ''),
    }

    cart = get_api_cart(request)
    order, err_msg, _ = _finalize_order_from_cart(
        request,
        cart,
        payload,
        razorpay_data={
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature,
        },
    )
    if err_msg:
        return api_error(f"{err_msg} (Razorpay Payment ID: {razorpay_payment_id})")

    pending_rec.delete()
    return JsonResponse({
        'success': True,
        'order': serialize_order(order, include_items=True),
        'cart_count': 0,
    })


# ── Orders, Notifications, Reminders, Finder, FAQ ─────────────────────────────
@api_login_required
def my_orders_api(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items__box_items').order_by('-created_at')
    return JsonResponse({
        'success': True,
        'orders': [serialize_order(o, include_items=True) for o in orders],
    })


def order_tracking_api(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    stages = [
        'Order Confirmed',
        'Customization Started',
        'Printing',
        'Packing',
        'Shipped',
        'Out for Delivery',
        'Delivered',
    ]
    current_idx = stages.index(order.status) if order.status in stages else 0
    timeline = [
        {'name': s, 'completed': idx <= current_idx, 'current': idx == current_idx}
        for idx, s in enumerate(stages)
    ]
    return JsonResponse({
        'success': True,
        'order': serialize_order(order, include_items=True),
        'timeline': timeline,
    })


@csrf_exempt
@api_login_required
def cancel_order_api(request, order_id):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if order.status != 'Order Confirmed':
        return api_error('Order cannot be cancelled at its current stage.')

    with transaction.atomic():
        for oitem in order.items.prefetch_related('box_items__product', 'box_items__subproduct', 'box_items__item').all():
            if oitem.is_custom_box:
                for bi in oitem.box_items.all():
                    restore_qty = bi.quantity * oitem.quantity
                    if bi.subproduct:
                        bi.subproduct.stock += restore_qty
                        bi.subproduct.save()
                    elif bi.item_id:
                        Item.objects.filter(pk=bi.item_id).update(stock=F('stock') + restore_qty)
                    elif bi.product_id:
                        Product.objects.filter(pk=bi.product_id).update(stock=F('stock') + restore_qty)
            elif oitem.subproduct:
                oitem.subproduct.stock += oitem.quantity
                oitem.subproduct.save()
            elif oitem.product_id:
                Product.objects.filter(pk=oitem.product_id).update(stock=F('stock') + oitem.quantity)

        if order.points_redeemed > 0:
            profile = request.user.profile
            profile.reward_points += order.points_redeemed
            profile.save()

        order.delete()
    return JsonResponse({'success': True, 'message': 'Order cancelled and stock restored.'})


@csrf_exempt
@api_login_required
def submit_feedback_api(request, item_id):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    order_item = get_object_or_404(OrderItem, id=item_id, order__user=request.user)
    if order_item.order.status != 'Delivered' or not order_item.product:
        return api_error('Feedback can only be submitted after delivery.')
    data = parse_json_body(request)
    try:
        rating = max(1, min(5, int(data.get('rating', 5))))
    except (TypeError, ValueError):
        rating = 5
    comment = str(data.get('comment') or '').strip()
    if not comment:
        return api_error('Comment is required.')
    rev = ProductReview.objects.create(
        product=order_item.product,
        user=request.user,
        rating=rating,
        comment=comment,
    )
    StoreReview.objects.create(product_review=rev, is_approved=False)
    return JsonResponse({'success': True, 'review': serialize_review(rev)})


@api_login_required
def notifications_api(request):
    notifs = Notification.objects.filter(user=request.user).order_by('-created_at')
    return JsonResponse({
        'success': True,
        'notifications': [
            {
                'id': n.id,
                'title': n.title,
                'message': n.message,
                'is_read': n.is_read,
                'created_at': n.created_at.isoformat(),
            }
            for n in notifs
        ],
    })


@csrf_exempt
@api_login_required
def notifications_read_all_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})


@csrf_exempt
@api_login_required
def reminders_api(request):
    if request.method == 'GET':
        rems = GiftReminder.objects.filter(user=request.user).order_by('date')
        return JsonResponse({
            'success': True,
            'reminders': [
                {
                    'id': r.id,
                    'name': r.name,
                    'relationship': r.relationship,
                    'occasion': r.occasion,
                    'date': r.date.isoformat(),
                }
                for r in rems
            ],
        })
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    name = str(data.get('name') or '').strip()
    relationship = str(data.get('relationship') or '').strip()
    occasion = str(data.get('occasion') or '').strip()
    date_str = str(data.get('date') or '').strip()
    if not name or not date_str:
        return api_error('Name and date are required.')
    try:
        parsed_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return api_error('Invalid date format. Use YYYY-MM-DD.')
    rem = GiftReminder.objects.create(
        user=request.user,
        name=name,
        relationship=relationship or 'Friend',
        occasion=occasion or 'Birthday',
        date=parsed_date,
    )
    return JsonResponse({
        'success': True,
        'reminder': {
            'id': rem.id,
            'name': rem.name,
            'relationship': rem.relationship,
            'occasion': rem.occasion,
            'date': rem.date.isoformat(),
        },
    }, status=201)


@csrf_exempt
@api_login_required
def reminder_delete_api(request, reminder_id):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    rem = get_object_or_404(GiftReminder, id=reminder_id, user=request.user)
    rem.delete()
    return JsonResponse({'success': True})


@csrf_exempt
def ai_gift_finder_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    occasion = str(data.get('occasion') or '').strip()
    budget = str(data.get('budget') or '').strip()
    recipient = str(data.get('recipient') or '').strip()

    products = Product.objects.filter(is_available=True).select_related('category')
    if occasion:
        matched = products.filter(Q(occasion__icontains=occasion) | Q(description__icontains=occasion))
        if matched.exists():
            products = matched
    if budget == 'under_500':
        products = products.filter(price__lte=500)
    elif budget == '500_1000':
        products = products.filter(price__gte=500, price__lte=1000)
    elif budget == 'above_1000':
        products = products.filter(price__gte=1000)

    return JsonResponse({
        'success': True,
        'recipient': recipient,
        'recommendations': [serialize_product(p) for p in products.order_by('-rating', '-created_at')[:8]],
    })


def faqs_api(request):
    faqs = FAQ.objects.all()
    return JsonResponse({
        'success': True,
        'faqs': [{'id': f.id, 'question': f.question, 'answer': f.answer} for f in faqs],
        'footer': serialize_footer(FooterSettings.get_solo()),
    })


@csrf_exempt
def contact_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    name = str(data.get('name') or '').strip()
    email = str(data.get('email') or '').strip()
    message = str(data.get('message') or '').strip()
    if not name or not email or not message:
        return api_error('Please provide your name, email, and message.')
    return JsonResponse({
        'success': True,
        'message': 'Thank you for contacting Kavs Gift Studio! Our team will respond shortly.',
    })
