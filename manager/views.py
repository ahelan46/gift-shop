from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from urllib.parse import urlencode
from django.core.paginator import Paginator
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.contrib import messages
from django.db.models import Sum, Count, Q
from django.utils import timezone
from datetime import date, timedelta, datetime
from django.utils.text import slugify
import json

from customer.models import (
    Category, Product, SubProduct, Item, Order, OrderItem, CartItem,
    ProductReview, UserProfile, Coupon, CalendarEvent, StoreReview, HeroSlide,
    FooterSettings
)

# ── Auth helpers ──────────────────────────────────────────────────────────────
def is_staff(user):
    return user.is_authenticated and user.is_staff

def staff_required(view_func):
    decorated = user_passes_test(is_staff, login_url='/manager/login/')(view_func)
    return decorated

def manager_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('manager:dashboard')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(username=username, password=password)
        if user and user.is_staff:
            login(request, user)
            return redirect('manager:dashboard')
        messages.error(request, 'Invalid credentials or insufficient permissions.')
    return render(request, 'manager/login.html')

def manager_logout(request):
    logout(request)
    return redirect('manager:login')

# ── Dashboard ─────────────────────────────────────────────────────────────────
@staff_required
def dashboard(request):
    today = date.today()
    this_month_start = today.replace(day=1)

    # KPI cards
    total_revenue = Order.objects.filter(
        payment_status='Completed'
    ).aggregate(total=Sum('total_price'))['total'] or 0

    today_orders = Order.objects.filter(created_at__date=today).count()
    total_products = Product.objects.count()
    total_customers = User.objects.filter(is_staff=False).count()
    pending_orders = Order.objects.filter(status='Order Confirmed').count()
    custom_orders = OrderItem.objects.filter(
        Q(is_custom_box=True) | Q(custom_name__gt='') | Q(custom_image__gt='')
    ).count()

    # Average order value
    avg_order = Order.objects.filter(
        payment_status='Completed'
    ).aggregate(avg=Sum('total_price'))['avg'] or 0
    order_count = Order.objects.filter(payment_status='Completed').count()
    avg_order_value = round(avg_order / order_count, 2) if order_count else 0

    # Today's revenue
    today_revenue = Order.objects.filter(
        payment_status='Completed', created_at__date=today
    ).aggregate(total=Sum('total_price'))['total'] or 0

    # Recent orders (last 10)
    recent_orders = Order.objects.order_by('-created_at').select_related('user')[:10]

    # Custom orders pending design
    custom_order_items = OrderItem.objects.filter(
        Q(is_custom_box=True) | Q(custom_name__gt='') | Q(custom_image__gt='')
    ).select_related('order', 'product', 'category').prefetch_related('box_items').order_by('-order__created_at')[:10]

    # Inventory: low stock (<=5)
    low_stock = Product.objects.filter(stock__lte=5).order_by('stock')[:6]

    # Best-selling products (by total ordered quantity)
    best_sellers = OrderItem.objects.filter(
        product__isnull=False
    ).values(
        'product__id', 'product__name'
    ).annotate(
        total_sold=Sum('quantity'),
        total_revenue=Sum('price')
    ).order_by('-total_sold')[:5]

    # Top customers by spend
    top_customers = Order.objects.filter(
        user__isnull=False, payment_status='Completed'
    ).values(
        'user__id', 'user__username', 'user__email'
    ).annotate(
        order_count=Count('id'),
        total_spent=Sum('total_price')
    ).order_by('-total_spent')[:5]

    # Recent reviews (last 5)
    recent_reviews = ProductReview.objects.select_related(
        'user', 'product'
    ).order_by('-created_at')[:5]

    # Upcoming calendar events
    upcoming_events = CalendarEvent.objects.filter(
        date__gte=today
    ).order_by('date')[:6]

    # Today's notifications (mock stats)
    notifications = [
        {'icon': '📦', 'text': f'{today_orders} new order(s) placed today'},
        {'icon': '⚠️', 'text': f'{low_stock.count()} product(s) have low stock'},
        {'icon': '💰', 'text': f'Today\'s revenue: ₹{today_revenue:,.0f}'},
        {'icon': '👤', 'text': f'{total_customers} total customers registered'},
    ]

    # Business insights (AI-style tips)
    insights = []
    if low_stock.exists():
        insights.append(f"Restock {low_stock.first().name} soon — only {low_stock.first().stock} units left!")
    if custom_orders > 0:
        insights.append(f"{custom_orders} custom orders awaiting design approval.")
    insights.append("Customized Mugs are selling faster this week.")
    insights.append("Weekend sales increased by 25%.")

    context = {
        'total_revenue': total_revenue,
        'today_orders': today_orders,
        'total_products': total_products,
        'total_customers': total_customers,
        'pending_orders': pending_orders,
        'custom_orders_count': custom_orders,
        'avg_order_value': avg_order_value,
        'today_revenue': today_revenue,
        'recent_orders': recent_orders,
        'custom_order_items': custom_order_items,
        'low_stock': low_stock,
        'best_sellers': best_sellers,
        'top_customers': top_customers,
        'recent_reviews': recent_reviews,
        'upcoming_events': upcoming_events,
        'notifications': notifications,
        'insights': insights,
        'repeat_rate': 42,
        'conversion_rate': 5.8,
        'visitors_today': 1285,
        'online_customers': 23,
        'pending_payments': 18000,
        'refund_requests': 2,
    }
    return render(request, 'manager/dashboard.html', context)

# ── AJAX Chart Data ───────────────────────────────────────────────────────────
@staff_required
def api_sales_data(request):
    """Monthly revenue for the current year."""
    year = date.today().year
    monthly = []
    labels = []
    for m in range(1, 13):
        rev = Order.objects.filter(
            created_at__year=year,
            created_at__month=m,
            payment_status='Completed'
        ).aggregate(total=Sum('total_price'))['total'] or 0
        monthly.append(float(rev))
        labels.append(date(year, m, 1).strftime('%b'))
    return JsonResponse({'labels': labels, 'data': monthly})

@staff_required
def api_order_status_data(request):
    """Order distribution by status for donut chart."""
    statuses = ['Order Confirmed', 'Customization Started', 'Shipped', 'Delivered']
    labels = ['Pending', 'Processing', 'Shipped', 'Delivered']
    data = []
    for s in statuses:
        data.append(Order.objects.filter(status=s).count())
    return JsonResponse({'labels': labels, 'data': data})


@staff_required
def api_products_search(request):
    """Return matching products as JSON for live autocomplete suggestions."""
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})

    products = (
        Product.objects.select_related('category')
        .filter(Q(name__icontains=query) | Q(category__name__icontains=query))
        .order_by('-created_at')[:8]
    )
    results = [
        {
            'id': p.id,
            'name': p.name,
            'category': p.category.name if p.category else '',
            'badge': p.category.name if p.category else '',
            'price': str(p.final_price),
            'stock': p.stock,
            'image_url': p.image_1.url if p.image_1 else '',
            'edit_url': reverse('manager:product_edit', args=[p.pk]),
            'url': reverse('manager:product_edit', args=[p.pk]),
        }
        for p in products
    ]
    return JsonResponse({'results': results})


@staff_required
def api_sub_products_search(request):
    """Return matching sub-products as JSON for live autocomplete suggestions."""
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})

    sub_products = (
        SubProduct.objects.select_related('product')
        .filter(Q(name__icontains=query) | Q(product__name__icontains=query))
        .order_by('-created_at')[:8]
    )
    base_url = reverse('manager:sub_products')
    results = [
        {
            'id': sp.id,
            'name': sp.name,
            'badge': sp.product.name,
            'price': str(sp.price),
            'discount_price': str(sp.discount_price) if sp.discount_price is not None else '',
            'stock': sp.stock,
            'product_id': sp.product_id,
            'description': sp.description or '',
            'extra_features': sp.extra_features or '',
            'image_url': sp.image.url if sp.image else '',
            'edit_url': reverse('manager:sub_product_edit', args=[sp.pk]),
            'url': f'{base_url}?{urlencode({"q": sp.name})}',
        }
        for sp in sub_products
    ]
    return JsonResponse({'results': results})


@staff_required
def api_items_search(request):
    """Return matching items and sub-products as JSON for live autocomplete suggestions."""
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})

    items = (
        Item.objects.select_related('category')
        .filter(Q(name__icontains=query) | Q(category__name__icontains=query))
        .order_by('-created_at')[:8]
    )
    sub_products = (
        SubProduct.objects.select_related('product', 'product__category')
        .filter(
            Q(name__icontains=query)
            | Q(product__name__icontains=query)
            | Q(product__category__name__icontains=query)
        )
        .order_by('-created_at')[:8]
    )
    base_url = reverse('manager:items')
    combined = []
    for item in items:
        combined.append((item.created_at, item.id, {
            'id': item.id,
            'entry_type': 'item',
            'name': item.name,
            'badge': item.category.name if item.category else 'Uncategorized',
            'price': str(item.cost_price),
            'stock': item.stock,
            'category_id': item.category_id or '',
            'description': item.description or '',
            'image_url': item.image.url if item.image else '',
            'edit_url': reverse('manager:item_edit', args=[item.pk]),
            'url': f'{base_url}?{urlencode({"q": item.name})}',
        }))
    for sp in sub_products:
        combined.append((sp.created_at, sp.id, {
            'id': sp.id,
            'entry_type': 'subproduct',
            'name': sp.name,
            'badge': f'Sub Product • {sp.product.name}' if sp.product else 'Sub Product',
            'price': str(sp.price),
            'discount_price': str(sp.discount_price) if sp.discount_price is not None else '',
            'stock': sp.stock,
            'product_id': sp.product_id or '',
            'description': sp.description or '',
            'extra_features': sp.extra_features or '',
            'image_url': sp.image.url if sp.image else '',
            'edit_url': reverse('manager:sub_product_edit', args=[sp.pk]),
            'url': f'{base_url}?{urlencode({"q": sp.name})}',
        }))
    combined.sort(key=lambda row: (row[0], row[1]), reverse=True)
    results = [row[2] for row in combined[:8]]
    return JsonResponse({'results': results})

# ── Alphabetical Filter & Pagination Helpers ─────────────────────────────────
ALPHA_FILTER_LETTERS = list('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
MANAGER_PAGE_SIZE = 6


def _apply_alpha_filter(request, qs, field_name='name'):
    """Filter a queryset case-insensitively by starting letter (A-Z), digits (0-9), or ALL."""
    raw_alpha = request.GET.get('alpha', '').strip().upper()
    if raw_alpha == '0-9':
        return qs.filter(**{f'{field_name}__regex': r'^[0-9]'}), '0-9'
    if len(raw_alpha) == 1 and 'A' <= raw_alpha <= 'Z':
        return qs.filter(**{f'{field_name}__istartswith': raw_alpha}), raw_alpha
    return qs, 'ALL'


def _resolve_per_page(request, default=MANAGER_PAGE_SIZE, session_key=None):
    """Resolve and optionally persist the per-page size independently per listing."""
    raw = request.GET.get('per_page', '').strip()
    full_key = f'catalog_per_page_{session_key}' if session_key else None
    if raw.isdigit():
        value = max(1, min(int(raw), 100))
        if full_key:
            request.session[full_key] = value
        return value
    if full_key:
        saved = request.session.get(full_key)
        if isinstance(saved, int) and 1 <= saved <= 100:
            return saved
    return default


def _build_listing_context(
    request, qs, item_key, field_name='name', per_page=MANAGER_PAGE_SIZE, per_page_key=None
):
    """Apply A-Z filter and pagination while preserving existing query parameters."""
    resolved_per_page = _resolve_per_page(
        request, default=per_page, session_key=per_page_key
    )
    filtered_qs, selected_alpha = _apply_alpha_filter(request, qs, field_name=field_name)
    paginator = Paginator(filtered_qs, resolved_per_page)
    page_obj = paginator.get_page(request.GET.get('page'))

    base_params = request.GET.copy()
    base_params.pop('alpha', None)
    base_params.pop('page', None)

    pagination_params = request.GET.copy()
    pagination_params.pop('page', None)

    return {
        item_key: page_obj,
        'page_obj': page_obj,
        'per_page': resolved_per_page,
        'total_count': paginator.count,
        'alpha_letters': ALPHA_FILTER_LETTERS,
        'selected_alpha': selected_alpha,
        'base_query_string': base_params.urlencode(),
        'pagination_query_string': pagination_params.urlencode(),
    }


# ── Products ──────────────────────────────────────────────────────────────────
@staff_required
def products_list(request):
    query = request.GET.get('q', '')
    products = Product.objects.select_related('category').prefetch_related('allowed_items').order_by('-created_at', '-id')
    categories = Category.objects.all()
    all_items = Item.objects.select_related('category').order_by('name')
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(category__name__icontains=query)
        )
    context = _build_listing_context(
        request, products, 'products', field_name='name', per_page_key='products'
    )
    context.update({'query': query, 'categories': categories, 'all_items': all_items})
    return render(request, 'manager/products.html', context)

def _parse_decimal(raw, default=None):
    from decimal import Decimal, InvalidOperation
    val = str(raw or '').strip()
    if not val:
        return default
    try:
        parsed = Decimal(val)
        return parsed if parsed >= 0 else default
    except (InvalidOperation, ValueError):
        return default


def _parse_non_neg_int(raw, default=0):
    val = str(raw or '').strip()
    if not val:
        return default
    try:
        return max(0, int(val))
    except ValueError:
        return default


@staff_required
def product_add(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        category_id = request.POST.get('category')
        description = request.POST.get('description', '')
        price = _parse_decimal(request.POST.get('price'), default=0)
        discount_price = _parse_decimal(request.POST.get('discount_price'), default=None)
        stock = _parse_non_neg_int(request.POST.get('stock'), default=10)
        item_limit = _parse_non_neg_int(request.POST.get('item_limit'), default=0)
        is_available = 'is_available' in request.POST
        is_customizable = 'is_customizable' in request.POST
        is_trending = 'is_trending' in request.POST
        is_best_seller = 'is_best_seller' in request.POST
        is_personalized = 'is_personalized' in request.POST
        occasion = request.POST.get('occasion', '')
        color = request.POST.get('color', '')
        image_1 = request.FILES.get('image_1')
        image_2 = request.FILES.get('image_2')
        image_3 = request.FILES.get('image_3')
        
        category = get_object_or_404(Category, id=category_id)
        
        # Generate unique slug
        base_slug = slugify(name) or 'product'
        slug = base_slug
        import time
        if Product.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{int(time.time())}"
            
        prod = Product.objects.create(
            name=name,
            slug=slug,
            category=category,
            description=description,
            price=price,
            discount_price=discount_price,
            stock=stock,
            item_limit=item_limit,
            is_available=is_available,
            occasion=occasion,
            color=color,
            is_customizable=is_customizable,
            is_trending=is_trending,
            is_best_seller=is_best_seller,
            is_personalized=is_personalized,
            image_1=image_1,
            image_2=image_2,
            image_3=image_3
        )
        allowed_item_ids = [int(i) for i in request.POST.getlist('allowed_items') if str(i).isdigit()]
        if allowed_item_ids:
            prod.allowed_items.set(Item.objects.filter(pk__in=allowed_item_ids))
        messages.success(request, f'Product "{name}" added successfully.')
        return redirect('manager:products')

    all_products = Product.objects.all()
    sub_products = SubProduct.objects.all().order_by('-created_at')
    all_items = Item.objects.all()
    categories = Category.objects.all()

    return render(request, 'manager/product_form.html', {
        'action': 'Add',
        'all_products': all_products,
        'sub_products': sub_products,
        'all_items': all_items,
        'categories': categories
    })

@staff_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    categories = Category.objects.all()
    sub_products = product.sub_products.all()
    if request.method == 'POST':
        product.name = request.POST.get('name', product.name)
        product.description = request.POST.get('description', product.description)
        product.occasion = request.POST.get('occasion', product.occasion)
        product.color = request.POST.get('color', product.color)
        if 'price' in request.POST:
            product.price = _parse_decimal(request.POST.get('price'), default=product.price)
        if 'discount_price' in request.POST:
            product.discount_price = _parse_decimal(request.POST.get('discount_price'), default=None)
        if 'stock' in request.POST:
            product.stock = _parse_non_neg_int(request.POST.get('stock'), default=product.stock)
        if 'item_limit' in request.POST:
            product.item_limit = _parse_non_neg_int(request.POST.get('item_limit'), default=product.item_limit)
        product.is_available = 'is_available' in request.POST
        product.is_customizable = 'is_customizable' in request.POST
        product.is_trending = 'is_trending' in request.POST
        product.is_best_seller = 'is_best_seller' in request.POST
        product.is_personalized = 'is_personalized' in request.POST
        cat_id = request.POST.get('category')
        if cat_id:
            product.category = get_object_or_404(Category, id=cat_id)
        if request.FILES.get('image_1'):
            product.image_1 = request.FILES['image_1']
        if request.FILES.get('image_2'):
            product.image_2 = request.FILES['image_2']
        if request.FILES.get('image_3'):
            product.image_3 = request.FILES['image_3']
        product.save()
        if 'allowed_items_submitted' in request.POST:
            allowed_item_ids = [int(i) for i in request.POST.getlist('allowed_items') if str(i).isdigit()]
            product.allowed_items.set(Item.objects.filter(pk__in=allowed_item_ids))
        messages.success(request, f'Product "{product.name}" updated.')
        return redirect('manager:products')
    
    all_products = Product.objects.all()
    all_items = Item.objects.select_related('category').order_by('name')
    selected_allowed_item_ids = set(product.allowed_items.values_list('id', flat=True))
    return render(request, 'manager/product_form.html', {
        'product': product,
        'categories': categories,
        'action': 'Edit',
        'sub_products': sub_products,
        'all_products': all_products,
        'all_items': all_items,
        'selected_allowed_item_ids': selected_allowed_item_ids,
    })


@staff_required
def product_update_item_limit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        product.item_limit = _parse_non_neg_int(request.POST.get('item_limit'), default=0)
        product.save(update_fields=['item_limit'])
        limit_label = f'{product.item_limit} item(s)' if product.item_limit > 0 else 'Unlimited'
        messages.success(request, f'Item limit for "{product.name}" updated to {limit_label}.')
    return redirect(request.META.get('HTTP_REFERER') or 'manager:products')


@staff_required
def product_toggle_availability(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        product.is_available = not product.is_available
        product.save(update_fields=['is_available'])
        state = 'available' if product.is_available else 'hidden'
        messages.success(request, f'"{product.name}" is now {state}.')
    return redirect(request.META.get('HTTP_REFERER') or 'manager:products')


@staff_required
def products_bulk_assign_category(request):
    if request.method == 'POST':
        raw_ids = request.POST.getlist('ids')
        valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        target_cat_id = request.POST.get('target_category')
        if not valid_ids:
            messages.warning(request, 'No products selected to assign.')
        elif not target_cat_id:
            messages.warning(request, 'Please select a target category.')
        else:
            category = get_object_or_404(Category, pk=target_cat_id)
            updated = Product.objects.filter(pk__in=valid_ids).update(category=category)
            messages.success(request, f'Assigned {updated} product(s) to "{category.name}".')
    return redirect('manager:products')

@staff_required
def add_sub_product(request):
    if request.method == 'POST':
        product_id = request.POST.get('product')
        product = get_object_or_404(Product, pk=product_id)
        name = request.POST.get('name')
        price = request.POST.get('price', 0.00)
        discount_price = request.POST.get('discount_price') or None
        stock = request.POST.get('stock', 10)
        description = request.POST.get('description', '')
        extra_features = request.POST.get('extra_features', '')
        image = request.FILES.get('image')
        
        SubProduct.objects.create(
            product=product,
            name=name,
            price=price,
            discount_price=discount_price,
            stock=stock,
            description=description,
            extra_features=extra_features,
            image=image
        )
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'status': 'success'})
        messages.success(request, f'Sub-product "{name}" added.')
        return redirect(request.META.get('HTTP_REFERER', 'manager:sub_products'))
    return JsonResponse({'status': 'invalid method'}, status=400)

@staff_required
def sub_products_list(request):
    query = request.GET.get('q', '')
    sub_products = SubProduct.objects.select_related('product').order_by('-created_at', '-id')
    if query:
        sub_products = sub_products.filter(
            Q(name__icontains=query) | Q(product__name__icontains=query)
        )
    all_products = Product.objects.all()
    all_items = Item.objects.all()
    context = _build_listing_context(
        request, sub_products, 'sub_products', field_name='name', per_page_key='sub_products'
    )
    context.update({
        'query': query,
        'all_products': all_products,
        'all_items': all_items,
    })
    return render(request, 'manager/sub_products.html', context)

def _safe_manager_redirect(request, default_url_name):
    next_url = (request.POST.get('next') or '').strip()
    if next_url.startswith('/manager/'):
        return redirect(next_url)
    return redirect(default_url_name)


@staff_required
def sub_product_edit(request, pk):
    sp = get_object_or_404(SubProduct, pk=pk)
    if request.method == 'POST':
        product_id = request.POST.get('product')
        if product_id:
            sp.product = get_object_or_404(Product, pk=product_id)
        sp.name = request.POST.get('name', sp.name)
        sp.price = request.POST.get('price', sp.price)
        sp.discount_price = request.POST.get('discount_price') or None
        sp.stock = request.POST.get('stock', sp.stock)
        sp.description = request.POST.get('description', '')
        sp.extra_features = request.POST.get('extra_features', '')
        if 'image' in request.FILES:
            sp.image = request.FILES.get('image')
        sp.save()
        messages.success(request, f'Sub-product "{sp.name}" updated.')
    return _safe_manager_redirect(request, 'manager:sub_products')

@staff_required
def sub_product_delete(request, pk):
    sp = get_object_or_404(SubProduct, pk=pk)
    name = sp.name
    sp.delete()
    messages.success(request, f'Sub-product "{name}" deleted.')
    return _safe_manager_redirect(request, 'manager:sub_products')

@staff_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f'Product "{name}" deleted.')
    return redirect('manager:products')

def _bulk_delete_records(request, model, redirect_url, singular_label, plural_label):
    """Shared POST handler to delete multiple records by primary key."""
    if request.method == 'POST':
        raw_ids = request.POST.getlist('ids')
        valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        if not valid_ids:
            messages.warning(request, f'No {plural_label} selected for deletion.')
        else:
            qs = model.objects.filter(pk__in=valid_ids)
            count = qs.count()
            if count:
                qs.delete()
                label = singular_label if count == 1 else plural_label
                messages.success(request, f'Deleted {count} {label}.')
            else:
                messages.warning(request, f'No matching {plural_label} found.')

    params = {}
    query = request.POST.get('q', '').strip()
    alpha = request.POST.get('alpha', '').strip().upper()
    per_page = request.POST.get('per_page', '').strip()
    if query:
        params['q'] = query
    if alpha and alpha != 'ALL':
        params['alpha'] = alpha
    if per_page.isdigit():
        params['per_page'] = per_page
    target = reverse(redirect_url)
    if params:
        target = f'{target}?{urlencode(params)}'
    return redirect(target)

@staff_required
def products_bulk_delete(request):
    return _bulk_delete_records(request, Product, 'manager:products', 'product', 'products')

@staff_required
def sub_products_bulk_delete(request):
    return _bulk_delete_records(request, SubProduct, 'manager:sub_products', 'sub-product', 'sub-products')

# ── Items ─────────────────────────────────────────────────────────────────────
def _serialize_item_row(item):
    return {
        'id': item.id,
        'entry_type': 'item',
        'bulk_id': str(item.id),
        'name': item.name,
        'category_name': item.category.name if item.category else 'Uncategorized',
        'category_id': item.category_id or '',
        'parent_product_name': '',
        'parent_product_id': '',
        'description': item.description or '',
        'extra_features': '',
        'cost_price': item.cost_price,
        'price': item.cost_price,
        'discount_price': '',
        'stock': item.stock,
        'image_url': item.image.url if item.image else '',
        'edit_url': reverse('manager:item_edit', args=[item.pk]),
        'delete_url': reverse('manager:item_delete', args=[item.pk]),
        'created_at': item.created_at,
    }


def _serialize_subproduct_item_row(sp):
    cat_name = (
        sp.product.category.name
        if sp.product and sp.product.category
        else 'Sub Product'
    )
    return {
        'id': sp.id,
        'entry_type': 'subproduct',
        'bulk_id': f'sp-{sp.id}',
        'name': sp.name,
        'category_name': cat_name,
        'category_id': sp.product.category_id if sp.product and sp.product.category_id else '',
        'parent_product_name': sp.product.name if sp.product else '',
        'parent_product_id': sp.product_id or '',
        'description': sp.description or '',
        'extra_features': sp.extra_features or '',
        'cost_price': sp.final_price,
        'price': sp.price,
        'discount_price': sp.discount_price if sp.discount_price is not None else '',
        'stock': sp.stock,
        'image_url': sp.image.url if sp.image else '',
        'edit_url': reverse('manager:sub_product_edit', args=[sp.pk]),
        'delete_url': reverse('manager:sub_product_delete', args=[sp.pk]),
        'created_at': sp.created_at,
    }


@staff_required
def items_list(request):
    query = request.GET.get('q', '').strip()
    items_qs = Item.objects.select_related('category').order_by('-created_at', '-id')
    subproducts_qs = SubProduct.objects.select_related('product', 'product__category').order_by('-created_at', '-id')
    categories = Category.objects.all()
    all_products = Product.objects.order_by('name')

    if query:
        items_qs = items_qs.filter(
            Q(name__icontains=query) | Q(category__name__icontains=query)
        )
        subproducts_qs = subproducts_qs.filter(
            Q(name__icontains=query)
            | Q(product__name__icontains=query)
            | Q(product__category__name__icontains=query)
        )

    filtered_items, selected_alpha = _apply_alpha_filter(request, items_qs, field_name='name')
    filtered_sps, _ = _apply_alpha_filter(request, subproducts_qs, field_name='name')

    combined_entries = (
        [_serialize_item_row(it) for it in filtered_items]
        + [_serialize_subproduct_item_row(sp) for sp in filtered_sps]
    )
    combined_entries.sort(
        key=lambda row: (row['created_at'], 1 if row['entry_type'] == 'item' else 0, row['id']),
        reverse=True,
    )

    resolved_per_page = _resolve_per_page(
        request, default=MANAGER_PAGE_SIZE, session_key='items'
    )
    paginator = Paginator(combined_entries, resolved_per_page)
    page_obj = paginator.get_page(request.GET.get('page'))

    base_params = request.GET.copy()
    base_params.pop('alpha', None)
    base_params.pop('page', None)

    pagination_params = request.GET.copy()
    pagination_params.pop('page', None)

    context = {
        'items': page_obj,
        'page_obj': page_obj,
        'per_page': resolved_per_page,
        'total_count': paginator.count,
        'alpha_letters': ALPHA_FILTER_LETTERS,
        'selected_alpha': selected_alpha,
        'base_query_string': base_params.urlencode(),
        'pagination_query_string': pagination_params.urlencode(),
        'query': query,
        'categories': categories,
        'all_products': all_products,
    }
    return render(request, 'manager/items.html', context)

@staff_required
def item_add(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        slug = slugify(name)
        category_id = request.POST.get('category')
        description = request.POST.get('description', '')
        cost_price = request.POST.get('cost_price')
        stock = request.POST.get('stock', 0)
        image = request.FILES.get('image')

        try:
            cat = Category.objects.get(id=category_id) if category_id else None
            Item.objects.create(
                name=name, slug=slug, category=cat,
                description=description, cost_price=cost_price,
                stock=stock, image=image
            )
            messages.success(request, f'Item "{name}" added successfully.')
        except Exception as e:
            messages.error(request, f'Error adding item: {e}')
    return redirect('manager:items')

@staff_required
def item_edit(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.method == 'POST':
        item.name = request.POST.get('name', item.name).strip()
        base_slug = slugify(item.name) or f'item-{item.pk}'
        slug = base_slug
        if Item.objects.filter(slug=slug).exclude(pk=item.pk).exists():
            slug = f"{base_slug}-{item.pk}"
        item.slug = slug
        
        category_id = request.POST.get('category')
        if category_id:
            item.category = Category.objects.get(id=category_id)
        else:
            item.category = None
            
        item.description = request.POST.get('description', '')
        item.cost_price = request.POST.get('cost_price')
        item.stock = request.POST.get('stock', 0)
        
        if 'image' in request.FILES:
            item.image = request.FILES.get('image')
            
        try:
            item.save()
            messages.success(request, f'Item "{item.name}" updated successfully.')
        except Exception as e:
            messages.error(request, f'Error updating item: {e}')
    return redirect('manager:items')

@staff_required
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    name = item.name
    item.delete()
    messages.success(request, f'Item "{name}" deleted.')
    return redirect('manager:items')

@staff_required
def items_bulk_delete(request):
    if request.method == 'POST':
        raw_ids = request.POST.getlist('ids')
        item_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        sp_ids = [
            int(str(i)[3:])
            for i in raw_ids
            if str(i).startswith('sp-') and str(i)[3:].isdigit()
        ]
        if not item_ids and not sp_ids:
            messages.warning(request, 'No items selected for deletion.')
        else:
            deleted_count = 0
            if item_ids:
                item_qs = Item.objects.filter(pk__in=item_ids)
                deleted_count += item_qs.count()
                if item_qs.exists():
                    item_qs.delete()
            if sp_ids:
                sp_qs = SubProduct.objects.filter(pk__in=sp_ids)
                deleted_count += sp_qs.count()
                if sp_qs.exists():
                    sp_qs.delete()
            if deleted_count:
                label = 'item' if deleted_count == 1 else 'items'
                messages.success(request, f'Deleted {deleted_count} {label}.')
            else:
                messages.warning(request, 'No matching items found.')

    params = {}
    query = request.POST.get('q', '').strip()
    alpha = request.POST.get('alpha', '').strip().upper()
    per_page = request.POST.get('per_page', '').strip()
    if query:
        params['q'] = query
    if alpha and alpha != 'ALL':
        params['alpha'] = alpha
    if per_page.isdigit():
        params['per_page'] = per_page
    target = reverse('manager:items')
    if params:
        target = f'{target}?{urlencode(params)}'
    return redirect(target)

# ── Categories ────────────────────────────────────────────────────────────────
@staff_required
def categories_list(request):
    categories = Category.objects.annotate(product_count=Count('products')).order_by('-id')
    context = _build_listing_context(
        request, categories, 'categories', field_name='name', per_page_key='categories'
    )
    return render(request, 'manager/categories.html', context)


@staff_required
def api_products_for_category_assign(request):
    products = Product.objects.select_related('category').order_by('name')
    return JsonResponse({
        'products': [
            {
                'id': p.id,
                'name': p.name,
                'category_id': p.category_id,
                'category_name': p.category.name if p.category else '',
                'final_price': str(p.final_price),
                'stock': p.stock,
            }
            for p in products
        ]
    })


@staff_required
def category_assign_products(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        raw_ids = request.POST.getlist('product_ids')
        valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        if valid_ids:
            updated = Product.objects.filter(pk__in=valid_ids).update(category=cat)
            messages.success(request, f'Assigned {updated} product(s) to "{cat.name}".')
        else:
            messages.warning(request, 'No products selected to assign.')
    return redirect('manager:categories')

@staff_required
def category_add(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if not name:
            messages.error(request, 'Category name is required.')
            return redirect('manager:categories')
        base_slug = slugify(name) or 'category'
        slug = base_slug
        if Category.objects.filter(slug=slug).exists():
            import time
            slug = f"{base_slug}-{int(time.time())}"
        image = request.FILES.get('image')
        Category.objects.create(name=name, slug=slug, image=image)
        messages.success(request, f'Category "{name}" added.')
    return redirect('manager:categories')

@staff_required
def category_edit(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if name:
            cat.name = name
            base_slug = slugify(name) or f'category-{cat.pk}'
            slug = base_slug
            if Category.objects.filter(slug=slug).exclude(pk=cat.pk).exists():
                slug = f"{base_slug}-{cat.pk}"
            cat.slug = slug
        if 'image' in request.FILES:
            cat.image = request.FILES.get('image')
        cat.save()
        messages.success(request, f'Category "{cat.name}" updated.')
    return redirect('manager:categories')

@staff_required
def category_delete(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    name = cat.name
    cat.delete()
    messages.success(request, f'Category "{name}" deleted.')
    return redirect('manager:categories')

@staff_required
def categories_bulk_delete(request):
    return _bulk_delete_records(request, Category, 'manager:categories', 'category', 'categories')

# ── Orders ────────────────────────────────────────────────────────────────────
@staff_required
def orders_list(request):
    status_filter = request.GET.get('status', '')
    orders = Order.objects.select_related('user').prefetch_related('items__product', 'items__box_items').order_by('-created_at', '-id')
    if status_filter:
        orders = orders.filter(status=status_filter)
    status_choices = [
        'Order Confirmed', 'Customization Started', 'Printing',
        'Packing', 'Shipped', 'Out for Delivery', 'Delivered'
    ]
    status_slug = slugify(status_filter) if status_filter else 'all'
    context = _build_listing_context(
        request, orders, 'orders', field_name='full_name', per_page_key=f'orders_{status_slug}'
    )
    context.update({
        'status_choices': status_choices,
        'selected_status': status_filter,
    })
    return render(request, 'manager/orders.html', context)

@staff_required
def order_update_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status:
            order.status = new_status
            order.save()
            # Notify customer
            from customer.models import Notification
            if order.user:
                Notification.objects.create(
                    user=order.user,
                    title=f'Order #{order.id} Status Updated',
                    message=f'Your order status has been updated to: {new_status}'
                )
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'status': 'success', 'new_status': new_status})
            messages.success(request, f'Order #{order.id} status updated to {new_status}.')
    return redirect('manager:orders')

# ── Custom Orders ─────────────────────────────────────────────────────────────
@staff_required
def custom_orders(request):
    custom_items = OrderItem.objects.filter(
        Q(is_custom_box=True) | Q(custom_name__gt='') | Q(custom_image__isnull=False)
    ).select_related('order', 'product', 'category', 'order__user').prefetch_related('box_items').order_by('-order__created_at', '-id')

    stage_list = [
        {'label': 'Order Confirmed',       'icon': '⏳', 'bg': '#FEF3C7', 'color': '#92400E'},
        {'label': 'Customization Started', 'icon': '🎨', 'bg': '#F3E5F5', 'color': '#4A148C'},
        {'label': 'Printing',              'icon': '🖨', 'bg': '#DBEAFE', 'color': '#1E40AF'},
        {'label': 'Shipped',               'icon': '📦', 'bg': '#D1FAE5', 'color': '#065F46'},
    ]

    context = _build_listing_context(
        request,
        custom_items,
        'custom_items',
        field_name='order__full_name',
        per_page_key='custom_orders',
    )
    context.update({'stage_list': stage_list})
    return render(request, 'manager/custom_orders.html', context)


@staff_required
def custom_order_update(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        order.status = new_status
        order.save()
        messages.success(request, f'Custom order #{order.id} status → {new_status}')
    return redirect('manager:custom_orders')

# ── Customers ─────────────────────────────────────────────────────────────────
@staff_required
def customers_list(request):
    customers = User.objects.filter(
        is_staff=False
    ).select_related('profile').annotate(
        order_count=Count('orders'),
        total_spent=Sum('orders__total_price')
    ).order_by('-date_joined', '-id')
    context = _build_listing_context(
        request, customers, 'customers', field_name='username', per_page_key='customers'
    )
    return render(request, 'manager/customers.html', context)

@staff_required
def customer_delete(request, pk):
    if request.method == 'POST':
        customer = get_object_or_404(User, pk=pk, is_staff=False)
        username = customer.username
        customer.delete()
        messages.success(request, f'Customer {username} has been removed successfully.')
    return redirect('manager:customers')

# ── Inventory ─────────────────────────────────────────────────────────────────
@staff_required
def inventory(request):
    products, selected_alpha = _apply_alpha_filter(
        request, Product.objects.select_related('category').order_by('stock'), field_name='name'
    )
    sub_products, _ = _apply_alpha_filter(
        request, SubProduct.objects.select_related('product').order_by('stock'), field_name='name'
    )
    items, _ = _apply_alpha_filter(
        request, Item.objects.select_related('category').order_by('stock'), field_name='name'
    )
    LOW_STOCK_THRESHOLD = 5
    base_params = request.GET.copy()
    base_params.pop('alpha', None)
    base_params.pop('page', None)
    return render(request, 'manager/inventory.html', {
        'products': products,
        'sub_products': sub_products,
        'items': items,
        'critical_count': products.filter(stock__lte=2).count(),
        'low_stock_count': products.filter(stock__lte=LOW_STOCK_THRESHOLD).count(),
        'LOW_STOCK_THRESHOLD': LOW_STOCK_THRESHOLD,
        'alpha_letters': ALPHA_FILTER_LETTERS,
        'selected_alpha': selected_alpha,
        'base_query_string': base_params.urlencode(),
    })

@staff_required
def inventory_update_stock(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        new_stock = request.POST.get('stock')
        if new_stock is not None and new_stock != '':
            product.stock = int(new_stock)
            product.save()
            messages.success(request, f'Stock updated: {product.name} → {new_stock} units')
    return redirect('manager:inventory')

@staff_required
def inventory_update_subproduct_stock(request, pk):
    sub_product = get_object_or_404(SubProduct, pk=pk)
    if request.method == 'POST':
        new_stock = request.POST.get('stock')
        if new_stock is not None and new_stock != '':
            sub_product.stock = int(new_stock)
            sub_product.save()
            messages.success(request, f'Stock updated: {sub_product.name} → {new_stock} units')
    return redirect('manager:inventory')

@staff_required
def inventory_update_item_stock(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.method == 'POST':
        new_stock = request.POST.get('stock')
        if new_stock is not None and new_stock != '':
            item.stock = int(new_stock)
            item.save()
            messages.success(request, f'Stock updated: {item.name} → {new_stock} units')
    return redirect('manager:inventory')

# ── Reviews ───────────────────────────────────────────────────────────────────
@staff_required
def reviews_list(request):
    reviews_qs = ProductReview.objects.select_related(
        'user', 'product'
    ).order_by('-created_at', '-id')
    # Ensure StoreReview exists for each
    for rev in reviews_qs:
        StoreReview.objects.get_or_create(product_review=rev)
    reviews = ProductReview.objects.select_related(
        'user', 'product', 'store_review'
    ).order_by('-created_at', '-id')
    context = _build_listing_context(
        request, reviews, 'reviews', field_name='product__name', per_page_key='reviews'
    )
    return render(request, 'manager/reviews.html', context)

@staff_required
def review_approve(request, pk):
    review = get_object_or_404(ProductReview, pk=pk)
    sr, _ = StoreReview.objects.get_or_create(product_review=review)
    sr.is_approved = True
    sr.save()
    messages.success(request, 'Review approved.')
    return redirect('manager:reviews')

@staff_required
def review_delete(request, pk):
    review = get_object_or_404(ProductReview, pk=pk)
    review.delete()
    messages.success(request, 'Review deleted.')
    return redirect('manager:reviews')

@staff_required
def review_reply(request, pk):
    review = get_object_or_404(ProductReview, pk=pk)
    if request.method == 'POST':
        reply = request.POST.get('reply', '')
        sr, _ = StoreReview.objects.get_or_create(product_review=review)
        sr.manager_reply = reply
        sr.replied_at = timezone.now()
        sr.is_approved = True
        sr.save()
        messages.success(request, 'Reply saved.')
    return redirect('manager:reviews')

# ── Coupons ───────────────────────────────────────────────────────────────────
@staff_required
def coupons_list(request):
    coupons = Coupon.objects.order_by('-created_at', '-id')
    context = _build_listing_context(
        request, coupons, 'coupons', field_name='code', per_page_key='coupons'
    )
    return render(request, 'manager/coupons.html', context)

@staff_required
def coupon_add(request):
    if request.method == 'POST':
        code = request.POST.get('code', '').upper()
        discount_percent = int(request.POST.get('discount_percent', 10))
        max_uses = int(request.POST.get('max_uses', 100))
        valid_from = request.POST.get('valid_from')
        valid_until = request.POST.get('valid_until')
        is_active = 'is_active' in request.POST
        try:
            Coupon.objects.create(
                code=code, discount_percent=discount_percent,
                max_uses=max_uses,
                valid_from=datetime.strptime(valid_from, '%Y-%m-%d').date(),
                valid_until=datetime.strptime(valid_until, '%Y-%m-%d').date(),
                is_active=is_active
            )
            messages.success(request, f'Coupon {code} created!')
        except Exception as e:
            messages.error(request, f'Error: {e}')
    return redirect('manager:coupons')

@staff_required
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    code = coupon.code
    coupon.delete()
    messages.success(request, f'Coupon {code} deleted.')
    return redirect('manager:coupons')


# ── Hero Banners / Storefront Carousel ────────────────────────────────────────
@staff_required
def hero_banners_list(request):
    slides = HeroSlide.objects.order_by('display_order', '-created_at')
    return render(request, 'manager/hero_banners.html', {'slides': slides})


@staff_required
def hero_banner_add(request):
    if request.method == 'POST':
        image = request.FILES.get('image')
        if not image:
            messages.error(request, 'Please select a banner image to upload.')
            return redirect('manager:hero_banners')

        title = request.POST.get('title', '').strip() or 'Thoughtful Gifts, Handpicked for Them.'
        description = request.POST.get('description', '').strip()
        primary_btn_text = request.POST.get('primary_btn_text', '').strip()
        primary_btn_url = request.POST.get('primary_btn_url', '').strip() or '/shop/?q=hamper'
        secondary_btn_text = request.POST.get('secondary_btn_text', '').strip()
        secondary_btn_url = request.POST.get('secondary_btn_url', '').strip() or '/shop/?customizable=yes'
        try:
            display_order = int(request.POST.get('display_order', 0) or 0)
        except ValueError:
            display_order = 0
        is_active = 'is_active' in request.POST

        HeroSlide.objects.create(
            title=title,
            description=description,
            image=image,
            primary_btn_text=primary_btn_text,
            primary_btn_url=primary_btn_url,
            secondary_btn_text=secondary_btn_text,
            secondary_btn_url=secondary_btn_url,
            display_order=display_order,
            is_active=is_active,
        )
        messages.success(request, f'Hero banner "{title}" added!')
    return redirect('manager:hero_banners')


@staff_required
def hero_banner_edit(request, pk):
    slide = get_object_or_404(HeroSlide, pk=pk)
    if request.method == 'POST':
        slide.title = request.POST.get('title', '').strip() or slide.title
        slide.description = request.POST.get('description', '').strip()
        slide.primary_btn_text = request.POST.get('primary_btn_text', '').strip()
        slide.primary_btn_url = request.POST.get('primary_btn_url', '').strip() or '/shop/?q=hamper'
        slide.secondary_btn_text = request.POST.get('secondary_btn_text', '').strip()
        slide.secondary_btn_url = request.POST.get('secondary_btn_url', '').strip() or '/shop/?customizable=yes'
        try:
            slide.display_order = int(request.POST.get('display_order', 0) or 0)
        except ValueError:
            slide.display_order = 0
        slide.is_active = 'is_active' in request.POST
        if 'image' in request.FILES:
            slide.image = request.FILES['image']
        slide.save()
        messages.success(request, f'Hero banner "{slide.title}" updated!')
    return redirect('manager:hero_banners')


@staff_required
def hero_banner_toggle(request, pk):
    slide = get_object_or_404(HeroSlide, pk=pk)
    if request.method == 'POST':
        slide.is_active = not slide.is_active
        slide.save()
        status_label = 'activated' if slide.is_active else 'hidden'
        messages.success(request, f'Hero banner "{slide.title}" {status_label}.')
    return redirect('manager:hero_banners')


@staff_required
def hero_banner_delete(request, pk):
    slide = get_object_or_404(HeroSlide, pk=pk)
    if request.method == 'POST':
        title = slide.title
        slide.delete()
        messages.success(request, f'Hero banner "{title}" deleted.')
    return redirect('manager:hero_banners')


# ── Storefront Footer Settings ───────────────────────────────────────────────
FOOTER_EDITABLE_FIELDS = [
    'brand_name', 'brand_tagline', 'brand_description',
    'col1_title',
    'col1_link1_label', 'col1_link1_url',
    'col1_link2_label', 'col1_link2_url',
    'col1_link3_label', 'col1_link3_url',
    'col1_link4_label', 'col1_link4_url',
    'col1_link5_label', 'col1_link5_url',
    'col2_title',
    'col2_link1_label', 'col2_link1_url',
    'col2_link2_label', 'col2_link2_url',
    'col2_link3_label', 'col2_link3_url',
    'col2_link4_label', 'col2_link4_url',
    'col2_link5_label', 'col2_link5_url',
    'contact_title', 'address_line_1', 'address_line_2',
    'phone_number', 'contact_email', 'opening_hours', 'extra_note',
    'social_title',
    'instagram_label', 'instagram_url',
    'whatsapp_label', 'whatsapp_url',
    'mail_label', 'mail_url',
    'facebook_label', 'facebook_url',
    'threads_label', 'threads_url',
    'copyright_text', 'bottom_tagline',
    'bottom_link1_label', 'bottom_link1_url',
    'bottom_link2_label', 'bottom_link2_url',
]


@staff_required
def footer_edit(request):
    footer = FooterSettings.get_solo()
    if request.method == 'POST':
        for field in FOOTER_EDITABLE_FIELDS:
            value = request.POST.get(field, '').strip()
            if field == 'brand_name' and not value:
                value = 'KAVS GIFT STUDIO'
            setattr(footer, field, value)
        footer.save()
        messages.success(request, 'Storefront footer details updated successfully!')
        return redirect('manager:footer_edit')

    return render(request, 'manager/footer_edit.html', {'footer': footer})


@staff_required
def footer_reset(request):
    if request.method == 'POST':
        FooterSettings.objects.all().delete()
        FooterSettings.get_solo()
        messages.success(request, 'Footer details reset to default studio values.')
    return redirect('manager:footer_edit')
