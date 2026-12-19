from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse

from django.http import JsonResponse, HttpResponseRedirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F, Q
from datetime import datetime, date, timedelta
import json
import random
import uuid

from .models import (
    Category, Product, ProductReview, UserProfile, 
    Wishlist, Cart, CartItem, CartBoxItem, Order, OrderItem, OrderBoxItem,
    GiftReminder, FAQ, Notification, Item, SubProduct, Coupon, HeroSlide
)
from .razorpay_utils import (
    RazorpayError,
    create_razorpay_order as rzp_create_order,
    is_razorpay_configured,
    verify_razorpay_signature,
)

# Helper to get cart
def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        session_id = request.session.session_key
        cart, _ = Cart.objects.get_or_create(session_id=session_id)
    return cart

# Auto login helper for testing
def auto_login_jeeva(request):
    user = User.objects.filter(username='jeeva').first()
    if user:
        login(request, user)
        messages.success(request, f"Logged in automatically as {user.username}!")
    else:
        messages.error(request, "Test user 'jeeva' not found. Please run seed_data first.")
    return redirect('customer:home')

# 1. Home View
def home_view(request):
    categories = Category.objects.all()
    trending_products = Product.objects.filter(is_trending=True, is_available=True)
    new_arrivals = Product.objects.filter(is_new_arrival=True, is_available=True)
    best_sellers = Product.objects.filter(is_best_seller=True, is_available=True)
    personalized_collection = Product.objects.filter(is_personalized=True, is_available=True)
    
    # Mock reviews for home testimonial section
    testimonials = ProductReview.objects.select_related('product', 'user').order_by('-created_at')[:4]
    
    # Products with active discounts for the Hero Carousel
    offer_products = Product.objects.filter(discount_price__isnull=False, is_available=True)[:5]
    hero_slides = HeroSlide.objects.filter(is_active=True)
    
    context = {
        'categories': categories,
        'trending_products': trending_products,
        'new_arrivals': new_arrivals,
        'best_sellers': best_sellers,
        'personalized_collection': personalized_collection,
        'testimonials': testimonials,
        'offer_products': offer_products,
        'hero_slides': hero_slides,
    }
    return render(request, 'customer/home.html', context)

# 2. Shop View
def shop_view(request):
    query = request.GET.get('q', '')
    category_slug = request.GET.get('category', '')
    occasion = request.GET.get('occasion', '')
    color = request.GET.get('color', '')
    customizable = request.GET.get('customizable', '')
    sort_by = request.GET.get('sort_by', 'newest')
    
    products = Product.objects.filter(is_available=True)
    
    # Filter by search query
    if query:
        products = products.filter(
            Q(name__icontains=query) | 
            Q(description__icontains=query) | 
            Q(category__name__icontains=query)
        )
    
    # Filter by category
    if category_slug == 'custom':
        products = products.filter(is_customizable=True)
    elif category_slug == 'bouquets':
        products = products.filter(
            Q(category__name__icontains='bouquet') |
            Q(category__name__icontains='booky') |
            Q(name__icontains='bouquet') |
            Q(name__icontains='booky')
        )
    elif category_slug:
        products = products.filter(category__slug=category_slug)

    # Filter by bestseller
    if request.GET.get('bestseller') == 'true':
        products = products.filter(is_best_seller=True)
        
    # Filter by occasion
    if occasion:
        products = products.filter(occasion__iexact=occasion)
        
    # Filter by color
    if color:
        products = products.filter(color__iexact=color)
        
    # Filter by customizability
    if customizable == 'yes':
        products = products.filter(is_customizable=True)
    elif customizable == 'no':
        products = products.filter(is_customizable=False)

    # Sort
    if sort_by == 'price-low-to-high':
        products = products.order_by('price')
    elif sort_by == 'price-high-to-low':
        products = products.order_by('-price')
    elif sort_by == 'rating':
        products = products.order_by('-rating')
    else: # newest
        products = products.order_by('-created_at')

    categories = Category.objects.all()
    occasions = Product.objects.exclude(occasion__isnull=True).exclude(occasion='').values_list('occasion', flat=True).distinct()
    colors = Product.objects.exclude(color__isnull=True).exclude(color='').values_list('color', flat=True).distinct()

    # User wishlist ids for heart icon state
    user_wishlist_ids = []
    if request.user.is_authenticated:
        if hasattr(request.user, 'wishlist'):
            user_wishlist_ids = request.user.wishlist.products.values_list('id', flat=True)

    items = Item.objects.all()
    sub_products = SubProduct.objects.select_related('product').all()

    context = {
        'products': products,
        'categories': categories,
        'items': items,
        'sub_products': sub_products,
        'query': query,
        'selected_category': category_slug,
        'selected_occasion': occasion,
        'selected_color': color,
        'selected_customizable': customizable,
        'selected_sort': sort_by,
        'user_wishlist_ids': user_wishlist_ids,
        'occasions': occasions,
        'colors': colors,
    }
    return render(request, 'customer/shop.html', context)

def _build_available_items_list():
    """Return combined in-stock Items and SubProducts displayed as add-on/replacement choices."""
    items_qs = Item.objects.filter(stock__gt=0).select_related('category').order_by('-created_at', '-id')
    subproducts_qs = SubProduct.objects.filter(stock__gt=0).select_related('product', 'product__category').order_by('-created_at', '-id')

    available_items = []
    for it in items_qs:
        available_items.append({
            'token': f'item-{it.id}',
            'entry_type': 'item',
            'id': it.id,
            'name': it.name,
            'category_name': it.category.name if it.category else 'Extra',
            'parent_product_name': '',
            'price': it.cost_price,
            'stock': it.stock,
            'image_url': it.image.url if it.image else '',
            'created_at': it.created_at,
        })
    for sp in subproducts_qs:
        cat_name = (
            sp.product.category.name
            if sp.product and sp.product.category
            else (sp.product.name if sp.product else 'Sub Product')
        )
        available_items.append({
            'token': f'sp-{sp.id}',
            'entry_type': 'subproduct',
            'id': sp.id,
            'name': sp.name,
            'category_name': cat_name,
            'parent_product_name': sp.product.name if sp.product else '',
            'price': sp.final_price,
            'stock': sp.stock,
            'image_url': sp.image.url if sp.image else '',
            'created_at': sp.created_at,
        })
    available_items.sort(
        key=lambda entry: (entry['created_at'], 1 if entry['entry_type'] == 'item' else 0, entry['id']),
        reverse=True,
    )
    return available_items


# 3. Product Details View
def product_details_view(request, slug):
    product = get_object_or_404(Product, slug=slug)
    
    reviews = product.reviews.filter(store_review__is_approved=True).order_by('-created_at')
    
    # Find similar products (in same category, excluding self)
    similar_products = Product.objects.filter(category=product.category).exclude(id=product.id)[:4]
    
    # Calculate estimated delivery date
    est_delivery = date.today() + timedelta(days=4)
    
    in_wishlist = False
    if request.user.is_authenticated:
        if hasattr(request.user, 'wishlist'):
            in_wishlist = request.user.wishlist.products.filter(id=product.id).exists()
            
    sub_products = product.sub_products.all()
    available_items = _build_available_items_list()

    context = {
        'product': product,
        'reviews': reviews,
        'similar_products': similar_products,
        'est_delivery': est_delivery,
        'in_wishlist': in_wishlist,
        'sub_products': sub_products,
        'available_items': available_items,
    }
    return render(request, 'customer/product_details.html', context)

def subproducts_list_view(request, slug):
    return redirect('customer:product_details', slug=slug)

# 4. Categories View
def categories_view(request):
    categories = Category.objects.all()
    return render(request, 'customer/categories.html', {'categories': categories})

# 5. Gift Customization View
def customize_gift_view(request, slug):
    product = get_object_or_404(Product, slug=slug)
    if not product.is_customizable:
        messages.warning(request, "This product is not customizable.")
        return redirect('customer:product_details', slug=product.slug)
        
    sub_products = product.sub_products.all()
    items = Item.objects.all()
    return render(request, 'customer/customizer.html', {'product': product, 'sub_products': sub_products, 'items': items})

def _get_cart_reserved(cart, exclude_item_id=None):
    """Return (product_reserved, subproduct_reserved, item_reserved) dicts across cart items."""
    prod_reserved = {}
    sp_reserved = {}
    item_reserved = {}
    qs = cart.items.select_related('product', 'subproduct').prefetch_related('box_items')
    if exclude_item_id is not None:
        qs = qs.exclude(id=exclude_item_id)
    for ci in qs:
        if ci.is_custom_box:
            for bi in ci.box_items.all():
                if bi.subproduct_id:
                    sp_reserved[bi.subproduct_id] = sp_reserved.get(bi.subproduct_id, 0) + (bi.quantity * ci.quantity)
                elif bi.item_id:
                    item_reserved[bi.item_id] = item_reserved.get(bi.item_id, 0) + (bi.quantity * ci.quantity)
                elif bi.product_id:
                    prod_reserved[bi.product_id] = prod_reserved.get(bi.product_id, 0) + (bi.quantity * ci.quantity)
        elif ci.subproduct_id and ci.quantity > 0:
            sp_reserved[ci.subproduct_id] = sp_reserved.get(ci.subproduct_id, 0) + ci.quantity
        elif ci.product_id and not ci.subproduct_id and ci.quantity > 0:
            prod_reserved[ci.product_id] = prod_reserved.get(ci.product_id, 0) + ci.quantity
    return prod_reserved, sp_reserved, item_reserved


def _serialize_box_item(item):
    return {
        'id': item.id,
        'name': item.name,
        'category_id': item.category_id,
        'category_name': item.category.name if item.category else 'General',
        'description': item.description or '',
        'price': str(item.cost_price),
        'final_price': str(item.cost_price),
        'stock': item.stock,
        'image_url': item.image.url if item.image else '',
    }


def _serialize_box_product(product):
    sub_products = [
        {
            'id': sp.id,
            'product_id': product.id,
            'product_name': product.name,
            'name': sp.name,
            'description': sp.description or '',
            'extra_features': sp.extra_features or '',
            'price': str(sp.price),
            'discount_price': str(sp.discount_price) if sp.discount_price is not None else '',
            'final_price': str(sp.final_price),
            'stock': sp.stock,
            'image_url': sp.image.url if sp.image else '',
        }
        for sp in product.sub_products.all()
    ]
    allowed_ids = [it.id for it in product.allowed_items.all()]
    return {
        'id': product.id,
        'name': product.name,
        'slug': product.slug,
        'category_id': product.category_id,
        'category_name': product.category.name if product.category else '',
        'description': product.description or '',
        'price': str(product.price),
        'discount_price': str(product.discount_price) if product.discount_price is not None else '',
        'final_price': str(product.final_price),
        'stock': product.stock,
        'is_available': product.is_available,
        'item_limit': product.item_limit,
        'allowed_item_ids': allowed_ids,
        'image_url': product.image_1.url if product.image_1 else '',
        'sub_product_count': len(sub_products),
        'sub_products': sub_products,
    }


# 5b. Build Your Own Box View
def build_your_own_box_view(request):
    categories = list(Category.objects.order_by('id'))
    available_products = list(
        Product.objects.filter(is_available=True)
        .select_related('category')
        .prefetch_related('sub_products', 'allowed_items')
        .order_by('-created_at', 'name')
    )
    all_items = list(
        Item.objects.select_related('category').order_by('-created_at', 'name')
    )

    counts_by_cat = {}
    for prod in available_products:
        counts_by_cat[prod.category_id] = counts_by_cat.get(prod.category_id, 0) + 1

    category_cards = [
        {
            'id': cat.id,
            'name': cat.name,
            'slug': cat.slug,
            'image_url': cat.image.url if cat.image else '',
            'icon': cat.icon or '🎁',
            'product_count': counts_by_cat.get(cat.id, 0),
        }
        for cat in categories
    ]

    requested_slug = request.GET.get('category', '').strip()
    active_category = None
    if requested_slug:
        active_category = next((c for c in categories if c.slug == requested_slug), None)
    if active_category is None and categories:
        active_category = next((c for c in categories if counts_by_cat.get(c.id, 0) > 0), categories[0])

    products_payload = [_serialize_box_product(p) for p in available_products]
    items_payload = [_serialize_box_item(it) for it in all_items]

    context = {
        'categories': category_cards,
        'active_category_slug': active_category.slug if active_category else '',
        'active_category_id': active_category.id if active_category else None,
        'active_category_name': active_category.name if active_category else '',
        'products_json': json.dumps(products_payload),
        'items_json': json.dumps(items_payload),
        'categories_json': json.dumps(category_cards),
    }
    return render(request, 'customer/build_box.html', context)


def api_box_category_products(request):
    """JSON endpoint returning available products (with inner subproducts & item limits) and all items."""
    category_slug = request.GET.get('category', '').strip()
    qs = (
        Product.objects.filter(is_available=True)
        .select_related('category')
        .prefetch_related('sub_products', 'allowed_items')
        .order_by('-created_at', 'name')
    )
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    all_items = Item.objects.select_related('category').order_by('-created_at', 'name')
    return JsonResponse({
        'products': [_serialize_box_product(p) for p in qs],
        'all_items': [_serialize_box_item(it) for it in all_items],
    })


def add_custom_box_to_cart(request):
    """Validate selected box items (subproducts, items, or standalone products), enforce item_limit & stock, and add to Cart."""
    if request.method != 'POST':
        return redirect('customer:build_your_own_box')

    is_ajax = (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
        or 'application/json' in (request.content_type or '')
    )

    def error_response(msg, status=400):
        if is_ajax:
            return JsonResponse({'success': False, 'message': msg}, status=status)
        messages.error(request, msg)
        return redirect('customer:build_your_own_box')

    raw_items = []
    box_title = ''
    gift_message = ''
    category_slug = ''
    parent_product_id = None
    buy_now = False

    if 'application/json' in (request.content_type or ''):
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            return error_response('Invalid box payload.')
        raw_items = payload.get('items') or []
        box_title = str(payload.get('box_title', '') or '').strip()[:100]
        gift_message = str(payload.get('gift_message', '') or '').strip()[:500]
        category_slug = str(payload.get('category_slug', '') or '').strip()
        raw_parent = payload.get('parent_product_id')
        parent_product_id = int(raw_parent) if str(raw_parent or '').isdigit() else None
        buy_now = str(payload.get('buy_now', '')) in ('1', 'true', 'True')
    else:
        items_json = request.POST.get('items_json', '').strip()
        if items_json:
            try:
                raw_items = json.loads(items_json)
            except ValueError:
                return error_response('Invalid box items format.')
        else:
            for key, val in request.POST.items():
                if key.startswith('qty_'):
                    pid_str = key[4:]
                    if pid_str.isdigit():
                        raw_items.append({'product_id': int(pid_str), 'quantity': val})
                elif key.startswith('sp_qty_'):
                    sp_str = key[7:]
                    if sp_str.isdigit():
                        raw_items.append({'subproduct_id': int(sp_str), 'quantity': val})
                elif key.startswith('item_qty_'):
                    it_str = key[9:]
                    if it_str.isdigit():
                        raw_items.append({'item_id': int(it_str), 'quantity': val})
        box_title = request.POST.get('box_title', '').strip()[:100]
        gift_message = request.POST.get('gift_message', '').strip()[:500]
        category_slug = request.POST.get('category_slug', '').strip()
        raw_parent = request.POST.get('parent_product_id', '').strip()
        parent_product_id = int(raw_parent) if raw_parent.isdigit() else None
        buy_now = request.POST.get('buy_now') == '1'

    if not isinstance(raw_items, list):
        return error_response('Invalid box items list.')

    merged_prod_qty = {}
    merged_sp_qty = {}
    merged_item_qty = {}
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        try:
            qty = int(entry.get('quantity', 0))
        except (TypeError, ValueError):
            return error_response('Invalid quantity specified.')
        if qty <= 0:
            continue

        sp_id_raw = entry.get('subproduct_id')
        item_id_raw = entry.get('item_id')
        pid_raw = entry.get('product_id')
        if sp_id_raw is not None and str(sp_id_raw).strip() != '':
            try:
                sp_id = int(sp_id_raw)
            except (TypeError, ValueError):
                return error_response('Invalid sub-product specified.')
            merged_sp_qty[sp_id] = merged_sp_qty.get(sp_id, 0) + qty
        elif item_id_raw is not None and str(item_id_raw).strip() != '':
            try:
                it_id = int(item_id_raw)
            except (TypeError, ValueError):
                return error_response('Invalid item specified.')
            merged_item_qty[it_id] = merged_item_qty.get(it_id, 0) + qty
        elif pid_raw is not None and str(pid_raw).strip() != '':
            try:
                pid = int(pid_raw)
            except (TypeError, ValueError):
                return error_response('Invalid product specified.')
            merged_prod_qty[pid] = merged_prod_qty.get(pid, 0) + qty
        else:
            return error_response('Invalid item entry specified.')

    if not merged_prod_qty and not merged_sp_qty and not merged_item_qty:
        return error_response('Please select at least one item for your custom box.')

    selected_parent_product = None
    if parent_product_id:
        selected_parent_product = (
            Product.objects.select_related('category')
            .prefetch_related('allowed_items')
            .filter(pk=parent_product_id)
            .first()
        )
        if not selected_parent_product or not selected_parent_product.is_available:
            return error_response('The selected product is unavailable.')

    cart = get_or_create_cart(request)
    prod_reserved, sp_reserved, item_reserved = _get_cart_reserved(cart)

    validated_rows = []  # list of (product, subproduct_or_None, item_or_None, qty)
    backend_total = 0
    total_units_selected = 0
    item_categories = set()
    parent_products = set()

    if merged_sp_qty:
        subproducts_by_id = SubProduct.objects.select_related('product__category').in_bulk(list(merged_sp_qty.keys()))
        if len(subproducts_by_id) != len(merged_sp_qty):
            return error_response('One or more selected product items could not be found.')
        for sp_id, qty in merged_sp_qty.items():
            sp = subproducts_by_id[sp_id]
            if not sp.product.is_available:
                return error_response(f'"{sp.product.name}" is currently unavailable.')
            if parent_product_id and sp.product_id != parent_product_id:
                return error_response(f'"{sp.name}" does not belong inside the selected product.')
            already_in_cart = sp_reserved.get(sp_id, 0)
            if sp.stock <= 0 or (already_in_cart + qty) > sp.stock:
                available_left = max(0, sp.stock - already_in_cart)
                return error_response(
                    f'Only {available_left} more unit(s) of "{sp.name}" available in stock.'
                )
            validated_rows.append((sp.product, sp, None, qty))
            backend_total += sp.final_price * qty
            total_units_selected += qty
            parent_products.add(sp.product)
            if sp.product.category:
                item_categories.add(sp.product.category)

    if merged_item_qty:
        items_by_id = Item.objects.select_related('category').in_bulk(list(merged_item_qty.keys()))
        if len(items_by_id) != len(merged_item_qty):
            return error_response('One or more selected items could not be found.')
        allowed_set = None
        if selected_parent_product:
            allowed_qs = selected_parent_product.allowed_items.values_list('id', flat=True)
            allowed_ids = set(allowed_qs)
            if allowed_ids:
                allowed_set = allowed_ids
        for it_id, qty in merged_item_qty.items():
            it = items_by_id[it_id]
            if allowed_set is not None and it_id not in allowed_set:
                return error_response(f'"{it.name}" is not allowed inside "{selected_parent_product.name}".')
            already_in_cart = item_reserved.get(it_id, 0)
            if it.stock <= 0 or (already_in_cart + qty) > it.stock:
                available_left = max(0, it.stock - already_in_cart)
                return error_response(
                    f'Only {available_left} more unit(s) of "{it.name}" available in stock.'
                )
            validated_rows.append((selected_parent_product, None, it, qty))
            backend_total += it.cost_price * qty
            total_units_selected += qty
            if it.category:
                item_categories.add(it.category)

    if merged_prod_qty:
        products_by_id = Product.objects.select_related('category').in_bulk(list(merged_prod_qty.keys()))
        if len(products_by_id) != len(merged_prod_qty):
            return error_response('One or more selected products could not be found.')
        for pid, qty in merged_prod_qty.items():
            prod = products_by_id[pid]
            if not prod.is_available:
                return error_response(f'"{prod.name}" is currently unavailable.')
            already_in_cart = prod_reserved.get(pid, 0)
            if prod.stock <= 0 or (already_in_cart + qty) > prod.stock:
                available_left = max(0, prod.stock - already_in_cart)
                return error_response(
                    f'Only {available_left} more unit(s) of "{prod.name}" available in stock.'
                )
            validated_rows.append((prod, None, None, qty))
            backend_total += prod.final_price * qty
            total_units_selected += qty
            if prod.category:
                item_categories.add(prod.category)

    if selected_parent_product is None and len(parent_products) == 1 and not merged_prod_qty:
        selected_parent_product = next(iter(parent_products))

    if selected_parent_product and selected_parent_product.item_limit > 0:
        if total_units_selected > selected_parent_product.item_limit:
            return error_response(
                f'"{selected_parent_product.name}" allows at most {selected_parent_product.item_limit} item(s). You selected {total_units_selected}.'
            )

    selected_category = None
    if category_slug:
        selected_category = Category.objects.filter(slug=category_slug).first()
    if selected_category is None and selected_parent_product and selected_parent_product.category:
        selected_category = selected_parent_product.category
    if selected_category is None and len(item_categories) == 1:
        selected_category = next(iter(item_categories))

    if not box_title:
        if selected_parent_product:
            box_title = f"Custom {selected_parent_product.name}"
        elif selected_category:
            box_title = f"Custom {selected_category.name} Box"
        else:
            box_title = "Custom Gift Box"

    with transaction.atomic():
        cart_item = CartItem.objects.create(
            cart=cart,
            product=selected_parent_product,
            category=selected_category,
            is_custom_box=True,
            quantity=1,
            custom_name=box_title,
            custom_message=gift_message,
        )
        CartBoxItem.objects.bulk_create([
            CartBoxItem(cart_item=cart_item, product=prod, subproduct=sp, item=it, quantity=qty)
            for prod, sp, it, qty in validated_rows
        ])

    target_url = reverse('customer:checkout') if buy_now else reverse('customer:cart')
    if is_ajax:
        return JsonResponse({
            'success': True,
            'message': f'Added "{box_title}" (₹{backend_total}) to your cart!',
            'total_price': str(backend_total),
            'redirect_url': target_url,
        })

    messages.success(request, f'Added "{box_title}" (₹{backend_total}) to your cart!')
    return redirect(target_url)


# 6. Wishlist View
@login_required(login_url='customer:login')
def wishlist_view(request):
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    return render(request, 'customer/wishlist.html', {'wishlist': wishlist})

@login_required(login_url='customer:login')
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    
    if wishlist.products.filter(id=product.id).exists():
        wishlist.products.remove(product)
        in_wishlist = False
        messages.info(request, f"Removed {product.name} from Wishlist.")
    else:
        wishlist.products.add(product)
        in_wishlist = True
        messages.success(request, f"Added {product.name} to Wishlist.")
        
    # Support AJAX toggle
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'in_wishlist': in_wishlist, 'message': 'Success'})
        
    return HttpResponseRedirect(request.META.get('HTTP_REFERER', '/'))

# 7. Cart View
def cart_view(request):
    cart = get_or_create_cart(request)
    items = (
        cart.items.all()
        .select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct', 'box_items__item', 'addons', 'addon_subproducts')
    )
    
    subtotal = sum(item.total_item_price for item in items)
    shipping = 0.00 if subtotal > 500 or subtotal == 0 else 80.00
    
    # Calculate potential loyalty points earnable (₹100 = 10 Points)
    potential_points = int(subtotal // 10)
    
    context = {
        'cart': cart,
        'items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': float(subtotal) + float(shipping),
        'potential_points': potential_points,
    }
    return render(request, 'customer/cart.html', context)

# Add to Cart
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method != 'POST':
        return redirect('customer:product_details', slug=product.slug)
    cart = get_or_create_cart(request)

    try:
        qty = max(1, int(request.POST.get('quantity', 1)))
    except (TypeError, ValueError):
        qty = 1
    
    # Customization data
    custom_name = request.POST.get('custom_name', '')
    custom_message = request.POST.get('custom_message', '') or request.POST.get('box_note', '')
    custom_font = request.POST.get('custom_font', '')
    custom_color = request.POST.get('custom_color', '')
    variant = request.POST.get('variant', '')
    custom_image = request.FILES.get('custom_image', None)
    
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

    subproduct_id = request.POST.get('subproduct_id')
    subproduct = None
    if subproduct_id:
        subproduct = get_object_or_404(SubProduct, id=subproduct_id)

    # If the exact same customization exists (and no addons), update quantity, else create new
    item = None
    if not (custom_name or custom_message or custom_image or addon_item_ids or addon_sp_ids):
        # Standard add
        item = cart.items.filter(
            product=product,
            subproduct=subproduct,
            custom_name='',
            custom_message='',
            addons__isnull=True,
            addon_subproducts__isnull=True,
        ).first()

    if item:
        item.quantity += qty
        item.save()
    else:
        item = CartItem.objects.create(
            cart=cart,
            product=product,
            subproduct=subproduct,
            quantity=qty,
            custom_name=custom_name,
            custom_message=custom_message,
            custom_font=custom_font,
            custom_color=custom_color,
            variant=variant,
            custom_image=custom_image
        )
        if addon_item_ids:
            addons = Item.objects.filter(id__in=addon_item_ids)
            item.addons.set(addons)
        if addon_sp_ids:
            addon_sps = SubProduct.objects.filter(id__in=addon_sp_ids)
            item.addon_subproducts.set(addon_sps)
            
    # Process multiple subproduct quantities from customizer
    for key, value in request.POST.items():
        if key.startswith('subproduct_qty_'):
            try:
                sp_id = int(key.replace('subproduct_qty_', ''))
                sp_qty = int(value)
                if sp_qty >= 0:
                    sp = SubProduct.objects.filter(id=sp_id).first()
                    if sp:
                        sp_item = cart.items.filter(product=product, subproduct=sp, custom_name='', custom_message='', addons__isnull=True).first()
                        if sp_qty == 0:
                            if sp_item:
                                sp_item.quantity = 0
                                sp_item.save()
                            else:
                                CartItem.objects.create(
                                    cart=cart,
                                    product=product,
                                    subproduct=sp,
                                    quantity=0,
                                )
                        elif sp_item:
                            sp_item.quantity += sp_qty
                            sp_item.save()
                        else:
                            CartItem.objects.create(
                                cart=cart,
                                product=product,
                                subproduct=sp,
                                quantity=sp_qty,
                            )
            except ValueError:
                pass
    
    if request.POST.get('buy_now') == '1':
        return redirect('customer:checkout')

    messages.success(request, f"Added {qty} x {product.name} to Cart.")
    return redirect('customer:cart')

# Update Cart Quantity
def update_cart_quantity(request, item_id):
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, id=item_id, cart=cart)
    try:
        qty = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1

    if qty > 0:
        if item.is_custom_box:
            prod_reserved, sp_reserved, item_reserved = _get_cart_reserved(cart, exclude_item_id=item.id)
            for bi in item.box_items.select_related('product', 'subproduct__product', 'item'):
                if bi.subproduct_id:
                    sp = bi.subproduct
                    if not sp.product.is_available:
                        messages.error(request, f'"{sp.product.name}" is currently unavailable.')
                        return redirect('customer:cart')
                    needed = (bi.quantity * qty) + sp_reserved.get(bi.subproduct_id, 0)
                    if needed > sp.stock:
                        messages.error(
                            request,
                            f'Not enough stock for "{sp.name}" (available: {sp.stock}).'
                        )
                        return redirect('customer:cart')
                elif bi.item_id:
                    it = bi.item
                    needed = (bi.quantity * qty) + item_reserved.get(bi.item_id, 0)
                    if needed > it.stock:
                        messages.error(
                            request,
                            f'Not enough stock for "{it.name}" (available: {it.stock}).'
                        )
                        return redirect('customer:cart')
                elif bi.product_id:
                    if not bi.product.is_available:
                        messages.error(request, f'"{bi.product.name}" is currently unavailable.')
                        return redirect('customer:cart')
                    needed = (bi.quantity * qty) + prod_reserved.get(bi.product_id, 0)
                    if needed > bi.product.stock:
                        messages.error(
                            request,
                            f'Not enough stock for "{bi.product.name}" (available: {bi.product.stock}).'
                        )
                        return redirect('customer:cart')
        elif item.subproduct:
            if qty > item.subproduct.stock:
                messages.error(request, f'Only {item.subproduct.stock} unit(s) of "{item.subproduct.name}" available.')
                return redirect('customer:cart')
        elif item.product:
            prod_reserved, _, _ = _get_cart_reserved(cart, exclude_item_id=item.id)
            needed = qty + prod_reserved.get(item.product_id, 0)
            if not item.product.is_available or needed > item.product.stock:
                messages.error(request, f'Only {item.product.stock} unit(s) of "{item.product.name}" available.')
                return redirect('customer:cart')

        item.quantity = qty
        item.save()
        messages.success(request, "Cart updated.")
    else:
        item.delete()
        messages.success(request, "Item removed from cart.")
    return redirect('customer:cart')

# Remove from Cart
def remove_from_cart(request, item_id):
    cart = get_or_create_cart(request)
    item = get_object_or_404(CartItem, id=item_id, cart=cart)
    name = item.display_name
    item.delete()
    messages.info(request, f"Removed {name} from Cart.")
    return redirect('customer:cart')

# 8. Checkout Helpers & Views
def _parse_checkout_payload(request, data=None):
    src = data if data is not None else request.POST
    full_name = str(src.get('full_name') or '').strip()
    phone = str(src.get('phone') or '').strip()
    address = str(src.get('address') or '').strip()
    delivery_date = str(src.get('delivery_date') or '').strip()
    if data is not None:
        gift_wrap = bool(src.get('gift_wrap'))
    else:
        gift_wrap = 'gift_wrap' in src
    gift_message = str(src.get('gift_message') or '').strip()
    payment_method = str(src.get('payment_method') or 'UPI').strip()
    try:
        redeem_points = max(0, int(src.get('redeem_points', 0) or 0))
    except (TypeError, ValueError):
        redeem_points = 0
    applied_coupon_code = str(src.get('applied_coupon') or '').strip()

    parsed_delivery_date = None
    if delivery_date:
        try:
            parsed_delivery_date = datetime.strptime(delivery_date, '%Y-%m-%d').date()
        except ValueError:
            parsed_delivery_date = None

    return {
        'full_name': full_name,
        'phone': phone,
        'address': address,
        'delivery_date': delivery_date,
        'parsed_delivery_date': parsed_delivery_date,
        'gift_wrap': gift_wrap,
        'gift_message': gift_message,
        'payment_method': payment_method,
        'redeem_points': redeem_points,
        'applied_coupon_code': applied_coupon_code,
    }


def _validate_cart_for_checkout(fresh_items, lock_for_update=False):
    product_needed = {}
    subproduct_needed = {}
    item_needed = {}
    for citem in fresh_items:
        if citem.is_custom_box:
            box_items = list(citem.box_items.all())
            if not box_items:
                return None, f'"{citem.display_name}" has no products selected.'
            for bi in box_items:
                if bi.subproduct_id:
                    subproduct_needed[bi.subproduct_id] = subproduct_needed.get(bi.subproduct_id, 0) + (bi.quantity * citem.quantity)
                elif bi.item_id:
                    item_needed[bi.item_id] = item_needed.get(bi.item_id, 0) + (bi.quantity * citem.quantity)
                elif bi.product_id:
                    product_needed[bi.product_id] = product_needed.get(bi.product_id, 0) + (bi.quantity * citem.quantity)
        elif citem.subproduct_id:
            if citem.quantity > 0:
                subproduct_needed[citem.subproduct_id] = subproduct_needed.get(citem.subproduct_id, 0) + citem.quantity
        elif citem.product_id and citem.quantity > 0:
            product_needed[citem.product_id] = product_needed.get(citem.product_id, 0) + citem.quantity

    locked_products = {}
    if product_needed:
        qs = Product.objects.select_for_update() if lock_for_update else Product.objects
        locked_products = qs.in_bulk(list(product_needed.keys()))
        for pid, needed_qty in product_needed.items():
            prod = locked_products.get(pid)
            if not prod or not prod.is_available:
                name = prod.name if prod else 'Selected product'
                return None, f'"{name}" is no longer available.'
            if prod.stock < needed_qty:
                return None, f'Insufficient stock for "{prod.name}" (requested: {needed_qty}, available: {prod.stock}).'

    locked_subproducts = {}
    if subproduct_needed:
        qs = SubProduct.objects.select_for_update() if lock_for_update else SubProduct.objects
        locked_subproducts = qs.in_bulk(list(subproduct_needed.keys()))
        for sp_id, needed_qty in subproduct_needed.items():
            sp = locked_subproducts.get(sp_id)
            if not sp or sp.stock < needed_qty:
                name = sp.name if sp else 'Selected option'
                avail = sp.stock if sp else 0
                return None, f'Insufficient stock for "{name}" (requested: {needed_qty}, available: {avail}).'

    locked_items = {}
    if item_needed:
        qs = Item.objects.select_for_update() if lock_for_update else Item.objects
        locked_items = qs.in_bulk(list(item_needed.keys()))
        for iid, needed_qty in item_needed.items():
            it = locked_items.get(iid)
            if not it or it.stock < needed_qty:
                name = it.name if it else 'Selected item'
                avail = it.stock if it else 0
                return None, f'Insufficient stock for "{name}" (requested: {needed_qty}, available: {avail}).'

    return {
        'product_needed': product_needed,
        'subproduct_needed': subproduct_needed,
        'item_needed': item_needed,
        'locked_products': locked_products,
        'locked_subproducts': locked_subproducts,
        'locked_items': locked_items,
    }, None


def _compute_checkout_pricing(request, fresh_items, redeem_points, applied_coupon_code, gift_wrap=False):
    subtotal = sum(item.total_item_price for item in fresh_items)
    shipping = 0.00 if subtotal > 500 else 80.00
    gift_wrap_cost = 50.00 if gift_wrap else 0.00

    available_points = 0
    if request.user.is_authenticated:
        available_points = request.user.profile.reward_points

    max_points_needed = int((subtotal * 10) / 5)
    effective_points = min(max(0, int(redeem_points or 0)), available_points, max_points_needed)
    points_discount = (effective_points / 10.0) * 5.0

    coupon = None
    coupon_discount_val = 0.0
    if applied_coupon_code:
        candidate = Coupon.objects.filter(code__iexact=applied_coupon_code).first()
        if candidate and candidate.is_valid:
            coupon = candidate
            coupon_discount_val = (float(subtotal) * coupon.discount_percent) / 100.0

    final_total = float(subtotal) + float(shipping) + float(gift_wrap_cost) - float(points_discount) - coupon_discount_val
    if final_total < 0:
        final_total = 0.0

    return {
        'subtotal': subtotal,
        'shipping': shipping,
        'gift_wrap_cost': gift_wrap_cost,
        'redeem_points': effective_points,
        'points_discount': points_discount,
        'coupon': coupon,
        'coupon_discount_val': coupon_discount_val,
        'final_total': round(final_total, 2),
    }


def _finalize_order_from_cart(request, cart, payload, razorpay_data=None):
    with transaction.atomic():
        fresh_items = list(
            cart.items.select_related('product', 'subproduct', 'category')
            .prefetch_related(
                'box_items__product', 'box_items__subproduct__product', 'box_items__item',
                'addons', 'addon_subproducts',
            )
        )
        if not fresh_items:
            return None, "Your cart is empty.", True

        stock_ctx, err_msg = _validate_cart_for_checkout(fresh_items, lock_for_update=True)
        if err_msg:
            return None, err_msg, False

        pricing = _compute_checkout_pricing(
            request,
            fresh_items,
            payload['redeem_points'],
            payload['applied_coupon_code'],
            gift_wrap=payload['gift_wrap'],
        )
        if pricing['coupon']:
            pricing['coupon'].used_count += 1
            pricing['coupon'].save()

        # Deduct stock
        for pid, needed_qty in stock_ctx['product_needed'].items():
            Product.objects.filter(pk=pid).update(stock=F('stock') - needed_qty)
        for sp_id, needed_qty in stock_ctx['subproduct_needed'].items():
            sp = stock_ctx['locked_subproducts'][sp_id]
            sp.stock -= needed_qty
            sp.save()
        for iid, needed_qty in stock_ctx['item_needed'].items():
            Item.objects.filter(pk=iid).update(stock=F('stock') - needed_qty)

        payment_method = payload['payment_method']
        is_razorpay = razorpay_data is not None
        payment_status = 'Completed' if (is_razorpay or payment_method != 'Cash on Delivery') else 'Pending'

        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            session_id=None if request.user.is_authenticated else cart.session_id,
            full_name=payload['full_name'],
            phone=payload['phone'],
            address=payload['address'],
            delivery_date=payload['parsed_delivery_date'],
            gift_wrap=payload['gift_wrap'],
            gift_message=payload['gift_message'],
            payment_method='Razorpay' if is_razorpay else payment_method,
            payment_status=payment_status,
            razorpay_order_id=razorpay_data.get('razorpay_order_id') if is_razorpay else None,
            razorpay_payment_id=razorpay_data.get('razorpay_payment_id') if is_razorpay else None,
            razorpay_signature=razorpay_data.get('razorpay_signature') if is_razorpay else None,
            status='Order Confirmed',
            estimated_delivery=date.today() + timedelta(days=4),
            tracking_number=f'KAVSGIFT{random.randint(10000, 99999)}',
            delivery_partner='Blue Dart',
            total_price=pricing['final_total'],
            points_redeemed=pricing['redeem_points'],
            points_discount=pricing['points_discount'],
        )

        # Move items to OrderItem
        for citem in fresh_items:
            if citem.is_custom_box:
                box_items = list(citem.box_items.select_related('product', 'subproduct', 'item'))
                box_unit_price = sum(bi.line_total for bi in box_items)
                oitem = OrderItem.objects.create(
                    order=order,
                    product=citem.product,
                    subproduct=None,
                    category=citem.category,
                    is_custom_box=True,
                    quantity=citem.quantity,
                    price=box_unit_price,
                    custom_name=citem.custom_name,
                    custom_message=citem.custom_message,
                    custom_font=citem.custom_font,
                    custom_color=citem.custom_color,
                    custom_image=citem.custom_image,
                    variant=citem.variant,
                )
                OrderBoxItem.objects.bulk_create([
                    OrderBoxItem(
                        order_item=oitem,
                        product=bi.product,
                        subproduct=bi.subproduct,
                        item=bi.item,
                        product_name=bi.item_name,
                        unit_price=bi.unit_price,
                        quantity=bi.quantity,
                    )
                    for bi in box_items
                ])
            else:
                addons_unit = (
                    sum(a.cost_price for a in citem.addons.all())
                    + sum(sp.final_price for sp in citem.addon_subproducts.all())
                )
                OrderItem.objects.create(
                    order=order,
                    product=citem.product,
                    subproduct=citem.subproduct,
                    quantity=citem.quantity,
                    price=(citem.product.final_price + addons_unit) if not citem.subproduct else citem.product.final_price,
                    custom_name=citem.custom_name,
                    custom_message=citem.custom_message,
                    custom_font=citem.custom_font,
                    custom_color=citem.custom_color,
                    custom_image=citem.custom_image,
                    variant=citem.variant,
                )

        # Clear Cart
        cart.items.all().delete()

        # Deduct loyalty points and reward new points
        if request.user.is_authenticated:
            profile = request.user.profile
            profile.reward_points -= pricing['redeem_points']
            earned_points = int(pricing['subtotal'] // 10)
            profile.reward_points += earned_points
            profile.save()

            Notification.objects.create(
                user=request.user,
                title="Order Placed Successfully! 🎉",
                message=f"Thank you for your order #{order.id}. You earned {earned_points} reward points!"
            )

    return order, None, False


def checkout_view(request):
    cart = get_or_create_cart(request)
    items = list(
        cart.items.all()
        .select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct', 'box_items__item', 'addons')
    )

    if not items:
        messages.warning(request, "Your cart is empty.")
        return redirect('customer:shop')

    subtotal = sum(item.total_item_price for item in items)
    shipping = 0.00 if subtotal > 500 else 80.00

    available_points = 0
    max_redeemable = 0
    if request.user.is_authenticated:
        profile = request.user.profile
        available_points = profile.reward_points
        max_points_needed = int((subtotal * 10) / 5)
        max_redeemable = min(available_points, max_points_needed)

    if request.method == 'POST':
        payload = _parse_checkout_payload(request)
        if payload['payment_method'] == 'Razorpay':
            messages.error(request, "Please complete your payment through the Razorpay checkout window.")
            return redirect('customer:checkout')

        order, err_msg, is_empty = _finalize_order_from_cart(request, cart, payload)
        if err_msg:
            if is_empty:
                messages.warning(request, err_msg)
                return redirect('customer:shop')
            messages.error(request, err_msg)
            return redirect('customer:cart')

        messages.success(request, "Order placed successfully!")
        return redirect('customer:order_tracking', order_id=order.id)

    context = {
        'items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'available_points': available_points,
        'max_redeemable': max_redeemable,
        'points_discount_val': (max_redeemable / 10.0) * 5.0,
        'total': float(subtotal) + float(shipping),
        'razorpay_key_id': getattr(settings, 'RAZORPAY_KEY_ID', ''),
        'razorpay_configured': is_razorpay_configured(),
        'razorpay_currency': getattr(settings, 'RAZORPAY_CURRENCY', 'INR') or 'INR',
    }
    return render(request, 'customer/checkout.html', context)


def create_razorpay_order(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method.'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'message': 'Invalid request payload.'}, status=400)

    payload = _parse_checkout_payload(request, data=data)
    if not payload['full_name'] or not payload['phone'] or not payload['address']:
        return JsonResponse(
            {'success': False, 'message': 'Please fill in your full name, phone number, and delivery address.'},
            status=400,
        )

    cart = get_or_create_cart(request)
    fresh_items = list(
        cart.items.select_related('product', 'subproduct', 'category')
        .prefetch_related('box_items__product', 'box_items__subproduct__product', 'box_items__item', 'addons')
    )
    if not fresh_items:
        return JsonResponse({'success': False, 'message': 'Your cart is empty.'}, status=400)

    _, err_msg = _validate_cart_for_checkout(fresh_items, lock_for_update=False)
    if err_msg:
        return JsonResponse({'success': False, 'message': err_msg}, status=400)

    pricing = _compute_checkout_pricing(
        request,
        fresh_items,
        payload['redeem_points'],
        payload['applied_coupon_code'],
        gift_wrap=payload['gift_wrap'],
    )
    amount_paise = int(round(pricing['final_total'] * 100))
    if amount_paise < 100:
        return JsonResponse(
            {
                'success': False,
                'message': 'Payable total must be at least ₹1.00 for Razorpay. Use Cash on Delivery for zero-total orders.',
            },
            status=400,
        )

    receipt = f"kavs_{cart.id}_{uuid.uuid4().hex[:10]}"
    try:
        rzp_order = rzp_create_order(
            amount_paise=amount_paise,
            receipt=receipt,
            notes={
                'customer_name': payload['full_name'],
                'phone': payload['phone'],
                'cart_id': cart.id,
            },
        )
    except RazorpayError as exc:
        return JsonResponse({'success': False, 'message': str(exc)}, status=400)

    request.session['pending_razorpay_checkout'] = {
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
    request.session.modified = True

    prefill_email = ''
    if request.user.is_authenticated and request.user.email:
        prefill_email = request.user.email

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
            'email': prefill_email,
        },
    })


def verify_razorpay_payment(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method.'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'message': 'Invalid verification payload.'}, status=400)

    razorpay_order_id = str(data.get('razorpay_order_id') or '').strip()
    razorpay_payment_id = str(data.get('razorpay_payment_id') or '').strip()
    razorpay_signature = str(data.get('razorpay_signature') or '').strip()

    if not razorpay_order_id or not razorpay_payment_id or not razorpay_signature:
        return JsonResponse({'success': False, 'message': 'Incomplete Razorpay payment details.'}, status=400)

    existing_order = Order.objects.filter(razorpay_order_id=razorpay_order_id).first()
    if existing_order:
        return JsonResponse({
            'success': True,
            'order_id': existing_order.id,
            'redirect_url': reverse('customer:order_tracking', args=[existing_order.id]),
        })

    pending = request.session.get('pending_razorpay_checkout')
    if not isinstance(pending, dict) or pending.get('razorpay_order_id') != razorpay_order_id:
        return JsonResponse(
            {'success': False, 'message': 'Payment session expired or did not match this order.'},
            status=400,
        )

    if not verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
        return JsonResponse(
            {'success': False, 'message': 'Razorpay payment signature verification failed.'},
            status=400,
        )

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

    cart = get_or_create_cart(request)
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
        return JsonResponse(
            {
                'success': False,
                'message': f"{err_msg} (Razorpay Payment ID: {razorpay_payment_id})",
            },
            status=400,
        )

    request.session.pop('pending_razorpay_checkout', None)
    request.session.modified = True
    messages.success(request, "Payment verified and order placed successfully!")
    return JsonResponse({
        'success': True,
        'order_id': order.id,
        'redirect_url': reverse('customer:order_tracking', args=[order.id]),
    })

from django.http import JsonResponse
import json

def apply_coupon_api(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            code = data.get('code', '').strip()
            
            coupon = Coupon.objects.filter(code__iexact=code).first()
            if not coupon:
                return JsonResponse({'success': False, 'message': 'Invalid coupon code.'})
                
            if not coupon.is_valid:
                return JsonResponse({'success': False, 'message': 'This coupon is expired or has reached its usage limit.'})
                
            return JsonResponse({
                'success': True,
                'discount_percent': coupon.discount_percent,
                'message': f'Coupon applied! {coupon.discount_percent}% off'
            })
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    return JsonResponse({'success': False, 'message': 'Invalid request method.'})

# 9. Order Tracking View
def order_tracking_view(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    
    # Build timeline stages
    stages = [
        'Order Confirmed',
        'Customization Started',
        'Printing',
        'Packing',
        'Shipped',
        'Out for Delivery',
        'Delivered'
    ]
    
    current_stage_idx = 0
    try:
        current_stage_idx = stages.index(order.status)
    except ValueError:
        pass
        
    timeline = []
    for idx, stage in enumerate(stages):
        timeline.append({
            'name': stage,
            'completed': idx <= current_stage_idx,
            'current': idx == current_stage_idx
        })
        
    context = {
        'order': order,
        'timeline': timeline,
        'items': order.items.all()
    }
    return render(request, 'customer/order_tracking.html', context)

@login_required(login_url='customer:login')
def submit_feedback(request, item_id):
    item = get_object_or_404(OrderItem, id=item_id, order__user=request.user)
    if not item.product:
        messages.info(request, 'Reviews are supported for individual catalog products.')
        return redirect('customer:order_tracking', order_id=item.order.id)
    if request.method == 'POST':
        rating = int(request.POST.get('rating', 5))
        comment = request.POST.get('comment', '')
        
        if not ProductReview.objects.filter(product=item.product, user=request.user).exists():
            review = ProductReview.objects.create(
                product=item.product,
                user=request.user,
                rating=rating,
                comment=comment
            )
            StoreReview.objects.create(product_review=review)
            messages.success(request, 'Thank you! Your feedback has been submitted for moderation.')
        else:
            messages.info(request, 'You have already reviewed this product.')
            
    return redirect('customer:order_tracking', order_id=item.order.id)

# 10. My Orders View
@login_required(login_url='customer:login')
def my_orders_view(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    
    # Active orders (everything except Delivered)
    active_orders = orders.exclude(status='Delivered')
    # Previous orders (Delivered)
    past_orders = orders.filter(status='Delivered')
    
    context = {
        'active_orders': active_orders,
        'past_orders': past_orders,
        'total_orders': orders.count(),
        'reward_points': request.user.profile.reward_points,
    }
    return render(request, 'customer/my_orders.html', context)

# Cancel Order
@login_required(login_url='customer:login')
def cancel_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if order.status == 'Order Confirmed' or order.status == 'Customization Started':
        order.delete() # Or set status = 'Cancelled'
        messages.info(request, f"Order #{order_id} has been cancelled.")
    else:
        messages.error(request, "Order cannot be cancelled as customization/shipping has already started.")
    return redirect('customer:my_orders')

# 11. Profile View
@login_required(login_url='customer:login')
def profile_view(request):
    profile = request.user.profile
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        email = request.POST.get('email', '')
        phone = request.POST.get('phone', '')
        address = request.POST.get('address', '')
        
        # Handle profile picture
        profile_pic = request.FILES.get('profile_pic', None)
        if profile_pic:
            profile.profile_pic = profile_pic
            
        request.user.first_name = first_name
        request.user.last_name = last_name
        request.user.email = email
        request.user.save()
        
        profile.phone = phone
        profile.address = address
        profile.save()
        
        messages.success(request, "Profile updated successfully.")
        return redirect('customer:profile')
        
    # Calculate some dashboard values
    orders = Order.objects.filter(user=request.user)
    total_orders = orders.count()
    wishlist_count = 0
    if hasattr(request.user, 'wishlist'):
        wishlist_count = request.user.wishlist.products.count()
    pending_orders = orders.exclude(status='Delivered').count()
    
    context = {
        'profile': profile,
        'total_orders': total_orders,
        'wishlist_count': wishlist_count,
        'pending_orders': pending_orders,
        'reward_points': profile.reward_points,
    }
    return render(request, 'customer/profile.html', context)

# 12. Notifications View
@login_required(login_url='customer:login')
def notifications_view(request):
    notifications = request.user.notifications.all().order_by('-created_at')
    return render(request, 'customer/notifications.html', {'notifications': notifications})

@login_required(login_url='customer:login')
def mark_all_notifications_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, "All notifications marked as read.")
    return redirect('customer:notifications')

# 13. Contact Us View
def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        message = request.POST.get('message')
        messages.success(request, "Thank you for contacting us! We will reply to your email soon.")
        return redirect('customer:contact')
    return render(request, 'customer/contact.html')

# 14. FAQ View
def faq_view(request):
    faqs = FAQ.objects.all()
    return render(request, 'customer/faq.html', {'faqs': faqs})

# 15. AI Gift Finder View (⭐ Unique Feature)
def ai_gift_finder_view(request):
    recommended_products = None
    occasion = request.GET.get('occasion', '')
    relationship = request.GET.get('relationship', '')
    budget = request.GET.get('budget', '')
    interests = request.GET.get('interests', '')
    
    if occasion or relationship or budget:
        # Recommendation Logic
        query_filter = Q()
        
        # Occasion mapping
        if occasion:
            query_filter &= Q(occasion__iexact=occasion) | Q(description__icontains=occasion)
            
        # Budget filter
        if budget:
            if budget == 'under-500':
                query_filter &= Q(price__lt=500.0)
            elif budget == '500-1000':
                query_filter &= Q(price__gte=500.0, price__lte=1000.0)
            elif budget == '1000-2000':
                query_filter &= Q(price__gte=1000.0, price__lte=2000.0)
            elif budget == 'above-2000':
                query_filter &= Q(price__gt=2000.0)

        # Interests / tags in description
        if interests:
            query_filter &= Q(description__icontains=interests) | Q(name__icontains=interests)
            
        recommended_products = Product.objects.filter(query_filter)[:3]
        
        # Fallback if too restrictive: return best sellers in the budget or category
        if not recommended_products:
            recommended_products = Product.objects.filter(is_best_seller=True)[:3]
            
    context = {
        'recommended_products': recommended_products,
        'occasion': occasion,
        'relationship': relationship,
        'budget': budget,
        'interests': interests,
        'quiz_completed': recommended_products is not None
    }
    return render(request, 'customer/ai_finder.html', context)

# 16. Reminders View (⭐ Gift Reminder)
@login_required(login_url='customer:login')
def reminders_view(request):
    reminders = request.user.reminders.all().order_by('date')
    return render(request, 'customer/reminders.html', {'reminders': reminders})

@login_required(login_url='customer:login')
def add_reminder(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        relationship = request.POST.get('relationship')
        occasion = request.POST.get('occasion')
        date_str = request.POST.get('date')
        
        parsed_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        
        GiftReminder.objects.create(
            user=request.user,
            name=name,
            relationship=relationship,
            occasion=occasion,
            date=parsed_date
        )
        messages.success(request, f"Gift reminder added for {name}!")
    return redirect('customer:reminders')

@login_required(login_url='customer:login')
def delete_reminder(request, reminder_id):
    reminder = get_object_or_404(GiftReminder, id=reminder_id, user=request.user)
    name = reminder.name
    reminder.delete()
    messages.info(request, f"Deleted reminder for {name}.")
    return redirect('customer:reminders')

# Auth Views
def login_view(request):
    if request.method == 'POST':
        uname = request.POST.get('username')
        pword = request.POST.get('password')
        user = authenticate(username=uname, password=pword)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect('customer:home')
        else:
            messages.error(request, "Invalid username or password.")
    return render(request, 'customer/login.html')

def logout_view(request):
    logout(request)
    messages.info(request, "Logged out successfully.")
    return redirect('customer:home')

def register_view(request):
    if request.method == 'POST':
        uname = request.POST.get('username')
        email = request.POST.get('email')
        pword = request.POST.get('password')
        confirm_pword = request.POST.get('confirm_password')
        
        if pword != confirm_pword:
            messages.error(request, "Passwords do not match.")
            return redirect('customer:register')
            
        if User.objects.filter(username=uname).exists():
            messages.error(request, "Username already exists.")
            return redirect('customer:register')
            
        user = User.objects.create_user(username=uname, email=email, password=pword)
        login(request, user)
        messages.success(request, "Registration successful! Welcome to Kavs Gift Studio.")
        return redirect('customer:home')
    return render(request, 'customer/register.html')
