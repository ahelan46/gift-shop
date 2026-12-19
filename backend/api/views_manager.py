from datetime import date, datetime, timedelta
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt

from customer.models import (
    CalendarEvent, Category, Coupon, FooterSettings, HeroSlide,
    Item, Order, OrderItem, Product, StoreReview, SubProduct,
)
from manager.views import (
    ALPHA_FILTER_LETTERS,
    _apply_alpha_filter,
    _parse_decimal,
    _parse_non_neg_int,
    _serialize_item_row,
    _serialize_subproduct_item_row,
)
from .helpers import api_error, api_staff_required, parse_json_body
from .models import ApiAuthToken
from .serializers import (
    serialize_category,
    serialize_footer,
    serialize_hero_slide,
    serialize_order,
    serialize_product,
    serialize_review,
    serialize_subproduct,
    serialize_user,
)


def _paginate_qs(request, qs, serializer_fn, field_name='name', default_per_page=10):
    filtered_qs, selected_alpha = _apply_alpha_filter(request, qs, field_name=field_name)
    raw_per_page = (request.GET.get('per_page') or '').strip()
    per_page = max(1, min(int(raw_per_page), 100)) if raw_per_page.isdigit() else default_per_page
    paginator = Paginator(filtered_qs, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))
    return {
        'items': [serializer_fn(obj) for obj in page_obj.object_list],
        'page': page_obj.number,
        'num_pages': paginator.num_pages,
        'total_count': paginator.count,
        'per_page': per_page,
        'selected_alpha': selected_alpha,
        'alpha_letters': ALPHA_FILTER_LETTERS,
    }


@csrf_exempt
def manager_login_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    username = str(data.get('username') or '').strip()
    password = str(data.get('password') or '')
    user = authenticate(username=username, password=password)
    if not user or not user.is_staff:
        return api_error('Invalid manager credentials or insufficient permissions.', status=401)

    login(request, user)
    token_obj = ApiAuthToken.issue_for_user(user)
    return JsonResponse({
        'success': True,
        'token': token_obj.key,
        'user': serialize_user(user),
    })


@api_staff_required
def manager_dashboard_api(request):
    today = date.today()
    total_revenue = float(
        Order.objects.filter(payment_status='Completed').aggregate(total=Sum('total_price'))['total'] or 0
    )
    today_orders = Order.objects.filter(created_at__date=today).count()
    total_products = Product.objects.count()
    total_customers = User.objects.filter(is_staff=False).count()
    pending_orders = Order.objects.filter(status='Order Confirmed').count()
    custom_orders_count = OrderItem.objects.filter(
        Q(is_custom_box=True) | Q(custom_name__gt='') | Q(custom_image__gt='')
    ).count()
    order_count = Order.objects.filter(payment_status='Completed').count()
    avg_order_value = round(total_revenue / order_count, 2) if order_count else 0.0
    today_revenue = float(
        Order.objects.filter(payment_status='Completed', created_at__date=today)
        .aggregate(total=Sum('total_price'))['total'] or 0
    )

    recent_orders = Order.objects.order_by('-created_at').select_related('user')[:10]
    low_stock = Product.objects.filter(stock__lte=5).select_related('category').order_by('stock')[:6]
    best_sellers = list(
        OrderItem.objects.filter(product__isnull=False)
        .values('product__id', 'product__name')
        .annotate(total_sold=Sum('quantity'), total_revenue=Sum('price'))
        .order_by('-total_sold')[:5]
    )
    top_customers = list(
        Order.objects.filter(user__isnull=False, payment_status='Completed')
        .values('user__id', 'user__username', 'user__email')
        .annotate(order_count=Count('id'), total_spent=Sum('total_price'))
        .order_by('-total_spent')[:5]
    )

    sales_labels, sales_values = [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        day_sum = Order.objects.filter(
            payment_status='Completed', created_at__date=d
        ).aggregate(total=Sum('total_price'))['total'] or 0
        sales_labels.append(d.strftime('%b %d'))
        sales_values.append(float(day_sum))

    status_qs = Order.objects.values('status').annotate(count=Count('id'))
    return JsonResponse({
        'success': True,
        'kpis': {
            'total_revenue': total_revenue,
            'today_orders': today_orders,
            'total_products': total_products,
            'total_customers': total_customers,
            'pending_orders': pending_orders,
            'custom_orders_count': custom_orders_count,
            'avg_order_value': avg_order_value,
            'today_revenue': today_revenue,
        },
        'recent_orders': [serialize_order(o) for o in recent_orders],
        'low_stock': [serialize_product(p) for p in low_stock],
        'best_sellers': [
            {
                'product_id': b['product__id'],
                'name': b['product__name'],
                'total_sold': b['total_sold'] or 0,
                'total_revenue': float(b['total_revenue'] or 0),
            }
            for b in best_sellers
        ],
        'top_customers': [
            {
                'user_id': c['user__id'],
                'username': c['user__username'],
                'email': c['user__email'],
                'order_count': c['order_count'],
                'total_spent': float(c['total_spent'] or 0),
            }
            for c in top_customers
        ],
        'sales_chart': {'labels': sales_labels, 'data': sales_values},
        'status_chart': {
            'labels': [s['status'] for s in status_qs],
            'data': [s['count'] for s in status_qs],
        },
    })


# ── Manager Products ──────────────────────────────────────────────────────────
@api_staff_required
def manager_products_api(request):
    query = request.GET.get('q', '').strip()
    qs = Product.objects.select_related('category').prefetch_related('allowed_items', 'sub_products').order_by('-created_at', '-id')
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(category__name__icontains=query))
    paged = _paginate_qs(
        request,
        qs,
        lambda p: serialize_product(p, include_subproducts=True, include_allowed_items=True),
        field_name='name',
        default_per_page=10,
    )
    return JsonResponse({
        'success': True,
        'products': paged['items'],
        'page': paged['page'],
        'num_pages': paged['num_pages'],
        'total_count': paged['total_count'],
        'per_page': paged['per_page'],
        'selected_alpha': paged['selected_alpha'],
        'alpha_letters': paged['alpha_letters'],
        'categories': [serialize_category(c) for c in Category.objects.all()],
        'all_items': [
            {'id': it.id, 'name': it.name, 'cost_price': float(it.cost_price), 'stock': it.stock}
            for it in Item.objects.order_by('name')
        ],
    })


@csrf_exempt
@api_staff_required
def manager_product_save_api(request, pk=None):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    is_edit = pk is not None
    product = get_object_or_404(Product, pk=pk) if is_edit else None

    cat_id = data.get('category')
    if not cat_id and not is_edit:
        return api_error('Category is required.')
    category = get_object_or_404(Category, pk=cat_id) if cat_id else product.category

    name = str(data.get('name') or (product.name if product else '')).strip()
    if not name:
        return api_error('Product name is required.')

    price = _parse_decimal(data.get('price'), default=(product.price if product else 0))
    discount_price = _parse_decimal(data.get('discount_price'), default=None)
    stock = _parse_non_neg_int(data.get('stock'), default=(product.stock if product else 0))
    item_limit = _parse_non_neg_int(data.get('item_limit'), default=(product.item_limit if product else 0))
    description = str(data.get('description') if 'description' in data else (product.description if product else ''))
    occasion = str(data.get('occasion') if 'occasion' in data else (product.occasion if product else '') or '')
    color = str(data.get('color') if 'color' in data else (product.color if product else '') or '')

    def _flag(key, default=False):
        if key not in data:
            return default
        val = data.get(key)
        if isinstance(val, bool):
            return val
        return str(val).lower() in ('1', 'true', 'on', 'yes')

    if is_edit:
        product.category = category
        product.name = name
        product.description = description
        product.occasion = occasion
        product.color = color
        product.price = price
        product.discount_price = discount_price
        product.stock = stock
        product.item_limit = item_limit
        product.is_available = _flag('is_available', product.is_available)
        product.is_customizable = _flag('is_customizable', product.is_customizable)
        product.is_trending = _flag('is_trending', product.is_trending)
        product.is_best_seller = _flag('is_best_seller', product.is_best_seller)
        product.is_personalized = _flag('is_personalized', product.is_personalized)
        if request.FILES.get('image_1'):
            product.image_1 = request.FILES['image_1']
        if request.FILES.get('image_2'):
            product.image_2 = request.FILES['image_2']
        if request.FILES.get('image_3'):
            product.image_3 = request.FILES['image_3']
        product.save()
    else:
        base_slug = slugify(name) or 'product'
        slug = base_slug
        if Product.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{Product.objects.count() + 1}"
        product = Product.objects.create(
            category=category,
            name=name,
            slug=slug,
            description=description,
            occasion=occasion,
            color=color,
            price=price,
            discount_price=discount_price,
            stock=stock,
            item_limit=item_limit,
            is_available=_flag('is_available', True),
            is_customizable=_flag('is_customizable', False),
            is_trending=_flag('is_trending', False),
            is_best_seller=_flag('is_best_seller', False),
            is_personalized=_flag('is_personalized', False),
            image_1=request.FILES.get('image_1'),
            image_2=request.FILES.get('image_2'),
            image_3=request.FILES.get('image_3'),
        )

    if 'allowed_items' in data or hasattr(request.POST, 'getlist'):
        raw_allowed = data.get('allowed_items') if isinstance(data.get('allowed_items'), list) else request.POST.getlist('allowed_items')
        if raw_allowed is not None:
            valid_ids = [int(i) for i in raw_allowed if str(i).isdigit()]
            if 'allowed_items' in data or 'allowed_items_submitted' in data:
                product.allowed_items.set(Item.objects.filter(pk__in=valid_ids))

    return JsonResponse({
        'success': True,
        'product': serialize_product(product, include_subproducts=True, include_allowed_items=True),
    }, status=200 if is_edit else 201)


@csrf_exempt
@api_staff_required
def manager_product_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    product = get_object_or_404(Product, pk=pk)
    product.delete()
    return JsonResponse({'success': True})


@csrf_exempt
@api_staff_required
def manager_product_toggle_api(request, pk):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    product = get_object_or_404(Product, pk=pk)
    product.is_available = not product.is_available
    product.save(update_fields=['is_available'])
    return JsonResponse({'success': True, 'is_available': product.is_available})


@csrf_exempt
@api_staff_required
def manager_product_item_limit_api(request, pk):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    product = get_object_or_404(Product, pk=pk)
    product.item_limit = _parse_non_neg_int(data.get('item_limit'), default=0)
    product.save(update_fields=['item_limit'])
    return JsonResponse({'success': True, 'item_limit': product.item_limit})


@csrf_exempt
@api_staff_required
def manager_products_bulk_delete_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('ids') if isinstance(data.get('ids'), list) else request.POST.getlist('ids')
    valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    deleted = Product.objects.filter(pk__in=valid_ids).delete()[0] if valid_ids else 0
    return JsonResponse({'success': True, 'deleted': deleted})


@csrf_exempt
@api_staff_required
def manager_products_bulk_assign_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('ids') if isinstance(data.get('ids'), list) else request.POST.getlist('ids')
    valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    target_cat_id = data.get('target_category')
    if not valid_ids or not target_cat_id:
        return api_error('Select products and a target category.')
    cat = get_object_or_404(Category, pk=target_cat_id)
    updated = Product.objects.filter(pk__in=valid_ids).update(category=cat)
    return JsonResponse({'success': True, 'updated': updated})


# ── Manager Sub Products (SubProducts ONLY — excludes standalone Items) ───────
@api_staff_required
def manager_sub_products_api(request):
    query = request.GET.get('q', '').strip()
    qs = SubProduct.objects.select_related('product').order_by('-created_at', '-id')
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(product__name__icontains=query))
    paged = _paginate_qs(request, qs, serialize_subproduct, field_name='name', default_per_page=10)
    return JsonResponse({
        'success': True,
        'sub_products': paged['items'],
        'page': paged['page'],
        'num_pages': paged['num_pages'],
        'total_count': paged['total_count'],
        'per_page': paged['per_page'],
        'selected_alpha': paged['selected_alpha'],
        'alpha_letters': paged['alpha_letters'],
        'all_products': [
            {'id': p.id, 'name': p.name} for p in Product.objects.order_by('name')
        ],
    })


@csrf_exempt
@api_staff_required
def manager_sub_product_save_api(request, pk=None):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    sp = get_object_or_404(SubProduct, pk=pk) if pk is not None else None

    prod_id = data.get('product') or (sp.product_id if sp else None)
    if not prod_id:
        return api_error('Parent product is required.')
    product = get_object_or_404(Product, pk=prod_id)
    name = str(data.get('name') or (sp.name if sp else '')).strip()
    if not name:
        return api_error('Sub-product name is required.')
    price = _parse_decimal(data.get('price'), default=(sp.price if sp else 0))
    discount_price = _parse_decimal(data.get('discount_price'), default=None)
    stock = _parse_non_neg_int(data.get('stock'), default=(sp.stock if sp else 10))
    description = str(data.get('description') if 'description' in data else (sp.description if sp else '') or '')
    extra_features = str(data.get('extra_features') if 'extra_features' in data else (sp.extra_features if sp else '') or '')

    if sp:
        sp.product = product
        sp.name = name
        sp.price = price
        sp.discount_price = discount_price
        sp.stock = stock
        sp.description = description
        sp.extra_features = extra_features
        if 'image' in request.FILES:
            sp.image = request.FILES['image']
        sp.save()
    else:
        sp = SubProduct.objects.create(
            product=product,
            name=name,
            price=price,
            discount_price=discount_price,
            stock=stock,
            description=description,
            extra_features=extra_features,
            image=request.FILES.get('image'),
        )
    return JsonResponse({'success': True, 'sub_product': serialize_subproduct(sp)}, status=200 if pk else 201)


@csrf_exempt
@api_staff_required
def manager_sub_product_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    sp = get_object_or_404(SubProduct, pk=pk)
    sp.delete()
    return JsonResponse({'success': True})


@csrf_exempt
@api_staff_required
def manager_sub_products_bulk_delete_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('ids') if isinstance(data.get('ids'), list) else request.POST.getlist('ids')
    valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    deleted = SubProduct.objects.filter(pk__in=valid_ids).delete()[0] if valid_ids else 0
    return JsonResponse({'success': True, 'deleted': deleted})


# ── Manager Items (displays BOTH standalone Items AND SubProducts) ─────────────
@api_staff_required
def manager_items_api(request):
    query = request.GET.get('q', '').strip()
    items_qs = Item.objects.select_related('category').order_by('-created_at', '-id')
    sps_qs = SubProduct.objects.select_related('product', 'product__category').order_by('-created_at', '-id')
    if query:
        items_qs = items_qs.filter(Q(name__icontains=query) | Q(category__name__icontains=query))
        sps_qs = sps_qs.filter(
            Q(name__icontains=query) | Q(product__name__icontains=query) | Q(product__category__name__icontains=query)
        )

    filtered_items, selected_alpha = _apply_alpha_filter(request, items_qs, field_name='name')
    filtered_sps, _ = _apply_alpha_filter(request, sps_qs, field_name='name')

    combined = (
        [_serialize_item_row(it) for it in filtered_items]
        + [_serialize_subproduct_item_row(sp) for sp in filtered_sps]
    )
    combined.sort(
        key=lambda row: (row['created_at'], 1 if row['entry_type'] == 'item' else 0, row['id']),
        reverse=True,
    )

    raw_per_page = (request.GET.get('per_page') or '').strip()
    per_page = max(1, min(int(raw_per_page), 100)) if raw_per_page.isdigit() else 10
    paginator = Paginator(combined, per_page)
    page_obj = paginator.get_page(request.GET.get('page'))

    serialized_entries = [
        {
            'id': row['id'],
            'entry_type': row['entry_type'],
            'bulk_id': row['bulk_id'],
            'name': row['name'],
            'category_name': row['category_name'],
            'category_id': row['category_id'],
            'parent_product_name': row['parent_product_name'],
            'parent_product_id': row['parent_product_id'],
            'description': row['description'],
            'extra_features': row['extra_features'],
            'cost_price': float(row['cost_price']),
            'price': float(row['price']),
            'discount_price': float(row['discount_price']) if row['discount_price'] != '' else None,
            'stock': row['stock'],
            'image_url': row['image_url'],
        }
        for row in page_obj.object_list
    ]

    return JsonResponse({
        'success': True,
        'items': serialized_entries,
        'page': page_obj.number,
        'num_pages': paginator.num_pages,
        'total_count': paginator.count,
        'per_page': per_page,
        'selected_alpha': selected_alpha,
        'alpha_letters': ALPHA_FILTER_LETTERS,
        'categories': [serialize_category(c) for c in Category.objects.all()],
        'all_products': [{'id': p.id, 'name': p.name} for p in Product.objects.order_by('name')],
    })


@csrf_exempt
@api_staff_required
def manager_item_save_api(request, pk=None):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    item = get_object_or_404(Item, pk=pk) if pk is not None else None
    name = str(data.get('name') or (item.name if item else '')).strip()
    if not name:
        return api_error('Item name is required.')
    cat_id = data.get('category')
    category = Category.objects.filter(pk=cat_id).first() if cat_id else None
    cost_price = _parse_decimal(data.get('cost_price'), default=(item.cost_price if item else 0))
    stock = _parse_non_neg_int(data.get('stock'), default=(item.stock if item else 0))
    description = str(data.get('description') if 'description' in data else (item.description if item else '') or '')

    if item:
        base_slug = slugify(name) or f'item-{item.pk}'
        slug = base_slug
        if Item.objects.filter(slug=slug).exclude(pk=item.pk).exists():
            slug = f"{base_slug}-{item.pk}"
        item.name = name
        item.slug = slug
        item.category = category
        item.description = description
        item.cost_price = cost_price
        item.stock = stock
        if 'image' in request.FILES:
            item.image = request.FILES['image']
        item.save()
    else:
        base_slug = slugify(name) or 'item'
        slug = base_slug
        if Item.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{Item.objects.count() + 1}"
        item = Item.objects.create(
            name=name,
            slug=slug,
            category=category,
            description=description,
            cost_price=cost_price,
            stock=stock,
            image=request.FILES.get('image'),
        )
    return JsonResponse({'success': True, 'id': item.id}, status=200 if pk else 201)


@csrf_exempt
@api_staff_required
def manager_item_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    item = get_object_or_404(Item, pk=pk)
    item.delete()
    return JsonResponse({'success': True})


@csrf_exempt
@api_staff_required
def manager_items_bulk_delete_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('ids') if isinstance(data.get('ids'), list) else request.POST.getlist('ids')
    item_ids, sp_ids = [], []
    for raw in raw_ids:
        val = str(raw).strip()
        if val.startswith('item:') and val[5:].isdigit():
            item_ids.append(int(val[5:]))
        elif val.startswith('sp:') and val[3:].isdigit():
            sp_ids.append(int(val[3:]))
        elif val.isdigit():
            item_ids.append(int(val))
    deleted = 0
    if item_ids:
        deleted += Item.objects.filter(pk__in=item_ids).delete()[0]
    if sp_ids:
        deleted += SubProduct.objects.filter(pk__in=sp_ids).delete()[0]
    return JsonResponse({'success': True, 'deleted': deleted})


# ── Manager Categories ────────────────────────────────────────────────────────
@api_staff_required
def manager_categories_api(request):
    query = request.GET.get('q', '').strip()
    qs = Category.objects.annotate(product_count=Count('products')).order_by('-id')
    if query:
        qs = qs.filter(name__icontains=query)
    paged = _paginate_qs(
        request, qs, lambda c: serialize_category(c, include_count=True), field_name='name', default_per_page=10
    )
    return JsonResponse({
        'success': True,
        'categories': paged['items'],
        'page': paged['page'],
        'num_pages': paged['num_pages'],
        'total_count': paged['total_count'],
        'per_page': paged['per_page'],
        'selected_alpha': paged['selected_alpha'],
        'alpha_letters': paged['alpha_letters'],
    })


@csrf_exempt
@api_staff_required
def manager_category_save_api(request, pk=None):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    cat = get_object_or_404(Category, pk=pk) if pk is not None else None
    name = str(data.get('name') or (cat.name if cat else '')).strip()
    if not name:
        return api_error('Category name is required.')
    icon = str(data.get('icon') if 'icon' in data else (cat.icon if cat else '') or '').strip()

    base_slug = slugify(name) or 'category'
    slug = base_slug
    qs = Category.objects.filter(slug=slug)
    if cat:
        qs = qs.exclude(pk=cat.pk)
    if qs.exists():
        slug = f"{base_slug}-{Category.objects.count() + 1}"

    if cat:
        cat.name = name
        cat.slug = slug
        cat.icon = icon
        if 'image' in request.FILES:
            cat.image = request.FILES['image']
        cat.save()
    else:
        cat = Category.objects.create(name=name, slug=slug, icon=icon, image=request.FILES.get('image'))
    return JsonResponse({'success': True, 'category': serialize_category(cat, include_count=True)}, status=200 if pk else 201)


@csrf_exempt
@api_staff_required
def manager_category_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    cat = get_object_or_404(Category, pk=pk)
    cat.delete()
    return JsonResponse({'success': True})


@csrf_exempt
@api_staff_required
def manager_categories_bulk_delete_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('ids') if isinstance(data.get('ids'), list) else request.POST.getlist('ids')
    valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    deleted = Category.objects.filter(pk__in=valid_ids).delete()[0] if valid_ids else 0
    return JsonResponse({'success': True, 'deleted': deleted})


@csrf_exempt
@api_staff_required
def manager_category_assign_products_api(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    if request.method == 'GET':
        prods = Product.objects.select_related('category').order_by('name')
        return JsonResponse({
            'success': True,
            'category': serialize_category(cat),
            'products': [
                {
                    'id': p.id,
                    'name': p.name,
                    'category_id': p.category_id,
                    'category_name': p.category.name if p.category else '',
                    'assigned': p.category_id == cat.id,
                }
                for p in prods
            ],
        })
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    raw_ids = data.get('product_ids') if isinstance(data.get('product_ids'), list) else request.POST.getlist('product_ids')
    valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
    updated = Product.objects.filter(pk__in=valid_ids).update(category=cat) if valid_ids else 0
    return JsonResponse({'success': True, 'updated': updated})


# ── Manager Orders & Custom Orders ────────────────────────────────────────────
@api_staff_required
def manager_orders_api(request):
    status_filter = request.GET.get('status', '').strip()
    qs = Order.objects.select_related('user').prefetch_related('items__box_items').order_by('-created_at', '-id')
    if status_filter:
        qs = qs.filter(status=status_filter)
    paged = _paginate_qs(
        request, qs, lambda o: serialize_order(o, include_items=True), field_name='full_name', default_per_page=10
    )
    return JsonResponse({
        'success': True,
        'orders': paged['items'],
        'page': paged['page'],
        'num_pages': paged['num_pages'],
        'total_count': paged['total_count'],
        'per_page': paged['per_page'],
        'status_choices': [c[0] for c in Order.STATUS_CHOICES],
        'selected_alpha': paged['selected_alpha'],
        'alpha_letters': paged['alpha_letters'],
    })


@csrf_exempt
@api_staff_required
def manager_order_update_status_api(request, pk):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    order = get_object_or_404(Order, pk=pk)
    data = parse_json_body(request)
    new_status = str(data.get('status') or '').strip()
    if new_status not in dict(Order.STATUS_CHOICES):
        return api_error('Invalid order status.')
    order.status = new_status
    order.save()
    return JsonResponse({'success': True, 'status': order.status})


@api_staff_required
def manager_custom_orders_api(request):
    qs = (
        OrderItem.objects.filter(Q(is_custom_box=True) | Q(custom_name__gt='') | Q(custom_image__gt=''))
        .select_related('order', 'product', 'category')
        .prefetch_related('box_items')
        .order_by('-order__created_at', '-id')
    )
    rows = []
    for oi in qs[:60]:
        rows.append({
            'id': oi.id,
            'order_id': oi.order_id,
            'customer_name': oi.order.full_name,
            'customer_phone': oi.order.phone,
            'order_status': oi.order.status,
            'display_name': oi.display_name,
            'is_custom_box': oi.is_custom_box,
            'quantity': oi.quantity,
            'price': float(oi.price),
            'custom_name': oi.custom_name or '',
            'custom_message': oi.custom_message or '',
            'custom_font': oi.custom_font or '',
            'custom_color': oi.custom_color or '',
            'box_items': [
                {'name': bi.product_name, 'quantity': bi.quantity, 'unit_price': float(bi.unit_price)}
                for bi in oi.box_items.all()
            ],
        })
    return JsonResponse({
        'success': True,
        'custom_orders': rows,
        'status_choices': [c[0] for c in Order.STATUS_CHOICES],
    })


# ── Manager Customers, Inventory, Reviews, Coupons, Hero, Footer ──────────────
@api_staff_required
def manager_customers_api(request):
    qs = (
        User.objects.filter(is_staff=False)
        .select_related('profile')
        .annotate(order_count=Count('orders'), total_spend=Sum('orders__total_price'))
        .order_by('-date_joined', '-id')
    )
    paged = _paginate_qs(
        request,
        qs,
        lambda u: {
            **serialize_user(u),
            'order_count': u.order_count or 0,
            'total_spend': float(u.total_spend or 0),
            'date_joined': u.date_joined.isoformat() if u.date_joined else '',
        },
        field_name='username',
        default_per_page=10,
    )
    return JsonResponse({
        'success': True,
        'customers': paged['items'],
        'page': paged['page'],
        'num_pages': paged['num_pages'],
        'total_count': paged['total_count'],
        'per_page': paged['per_page'],
        'selected_alpha': paged['selected_alpha'],
        'alpha_letters': paged['alpha_letters'],
    })


@csrf_exempt
@api_staff_required
def manager_customer_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    u = get_object_or_404(User, pk=pk, is_staff=False)
    u.delete()
    return JsonResponse({'success': True})


@api_staff_required
def manager_inventory_api(request):
    return JsonResponse({
        'success': True,
        'products': [
            {'id': p.id, 'name': p.name, 'category_name': p.category.name if p.category else '', 'stock': p.stock}
            for p in Product.objects.select_related('category').order_by('stock')
        ],
        'sub_products': [
            {'id': sp.id, 'name': sp.name, 'product_name': sp.product.name, 'stock': sp.stock}
            for sp in SubProduct.objects.select_related('product').order_by('stock')
        ],
        'items': [
            {'id': it.id, 'name': it.name, 'category_name': it.category.name if it.category else '', 'stock': it.stock}
            for it in Item.objects.select_related('category').order_by('stock')
        ],
    })


@csrf_exempt
@api_staff_required
def manager_inventory_update_api(request, kind, pk):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    new_stock = _parse_non_neg_int(data.get('stock'), default=0)
    if kind == 'product':
        obj = get_object_or_404(Product, pk=pk)
        obj.stock = new_stock
        obj.save()
    elif kind == 'subproduct':
        obj = get_object_or_404(SubProduct, pk=pk)
        obj.stock = new_stock
        obj.save()
    elif kind == 'item':
        obj = get_object_or_404(Item, pk=pk)
        obj.stock = new_stock
        obj.save()
    else:
        return api_error('Unknown inventory item type.')
    return JsonResponse({'success': True, 'stock': obj.stock})


@api_staff_required
def manager_reviews_api(request):
    from customer.models import ProductReview
    reviews = ProductReview.objects.select_related('product', 'user', 'store_review').order_by('-created_at')
    return JsonResponse({'success': True, 'reviews': [serialize_review(r) for r in reviews]})


@csrf_exempt
@api_staff_required
def manager_review_action_api(request, pk, action):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    from customer.models import ProductReview
    rev = get_object_or_404(ProductReview, pk=pk)
    if action == 'delete':
        rev.delete()
        return JsonResponse({'success': True})
    sr, _ = StoreReview.objects.get_or_create(product_review=rev)
    if action == 'approve':
        sr.is_approved = not sr.is_approved
        sr.save()
        return JsonResponse({'success': True, 'is_approved': sr.is_approved})
    if action == 'reply':
        data = parse_json_body(request)
        sr.manager_reply = str(data.get('reply') or '').strip()
        sr.replied_at = timezone.now()
        sr.save()
        return JsonResponse({'success': True, 'manager_reply': sr.manager_reply})
    return api_error('Invalid review action.')


@api_staff_required
def manager_coupons_api(request):
    coupons = Coupon.objects.order_by('-created_at')
    return JsonResponse({
        'success': True,
        'coupons': [
            {
                'id': c.id,
                'code': c.code,
                'discount_percent': c.discount_percent,
                'max_uses': c.max_uses,
                'used_count': c.used_count,
                'valid_from': c.valid_from.isoformat(),
                'valid_until': c.valid_until.isoformat(),
                'is_active': c.is_active,
                'is_valid': c.is_valid,
            }
            for c in coupons
        ],
    })


@csrf_exempt
@api_staff_required
def manager_coupon_add_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    code = str(data.get('code') or '').strip().upper()
    if not code:
        return api_error('Coupon code is required.')
    discount = _parse_non_neg_int(data.get('discount_percent'), default=10)
    max_uses = _parse_non_neg_int(data.get('max_uses'), default=100)
    valid_from = data.get('valid_from') or date.today().isoformat()
    valid_until = data.get('valid_until') or (date.today() + timedelta(days=30)).isoformat()
    try:
        vf = datetime.strptime(str(valid_from), '%Y-%m-%d').date()
        vu = datetime.strptime(str(valid_until), '%Y-%m-%d').date()
    except ValueError:
        return api_error('Invalid dates. Use YYYY-MM-DD.')
    c = Coupon.objects.create(
        code=code, discount_percent=discount, max_uses=max_uses,
        valid_from=vf, valid_until=vu, is_active=True,
    )
    return JsonResponse({'success': True, 'id': c.id}, status=201)


@csrf_exempt
@api_staff_required
def manager_coupon_delete_api(request, pk):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    c = get_object_or_404(Coupon, pk=pk)
    c.delete()
    return JsonResponse({'success': True})


@api_staff_required
def manager_hero_banners_api(request):
    slides = HeroSlide.objects.order_by('display_order', '-created_at')
    return JsonResponse({
        'success': True,
        'slides': [serialize_hero_slide(s) for s in slides],
    })


@csrf_exempt
@api_staff_required
def manager_hero_banner_save_api(request, pk=None):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    slide = get_object_or_404(HeroSlide, pk=pk) if pk is not None else None
    title = str(data.get('title') or (slide.title if slide else '')).strip()
    if not title:
        return api_error('Banner title is required.')
    description = str(data.get('description') if 'description' in data else (slide.description if slide else ''))
    primary_btn_text = str(data.get('primary_btn_text') if 'primary_btn_text' in data else (slide.primary_btn_text if slide else 'SHOP CURATED TRAYS'))
    primary_btn_url = str(data.get('primary_btn_url') if 'primary_btn_url' in data else (slide.primary_btn_url if slide else '/shop/?q=hamper'))
    secondary_btn_text = str(data.get('secondary_btn_text') if 'secondary_btn_text' in data else (slide.secondary_btn_text if slide else 'BUILD YOUR OWN BOX'))
    secondary_btn_url = str(data.get('secondary_btn_url') if 'secondary_btn_url' in data else (slide.secondary_btn_url if slide else '/build-your-own-box/'))
    display_order = _parse_non_neg_int(data.get('display_order'), default=(slide.display_order if slide else 0))

    if slide:
        slide.title = title
        slide.description = description
        slide.primary_btn_text = primary_btn_text
        slide.primary_btn_url = primary_btn_url
        slide.secondary_btn_text = secondary_btn_text
        slide.secondary_btn_url = secondary_btn_url
        slide.display_order = display_order
        if 'image' in request.FILES:
            slide.image = request.FILES['image']
        slide.save()
    else:
        slide = HeroSlide.objects.create(
            title=title,
            description=description,
            primary_btn_text=primary_btn_text,
            primary_btn_url=primary_btn_url,
            secondary_btn_text=secondary_btn_text,
            secondary_btn_url=secondary_btn_url,
            display_order=display_order,
            image=request.FILES.get('image'),
        )
    return JsonResponse({'success': True, 'slide': serialize_hero_slide(slide)}, status=200 if pk else 201)


@csrf_exempt
@api_staff_required
def manager_hero_banner_action_api(request, pk, action):
    if request.method not in ('POST', 'DELETE'):
        return api_error('Method not allowed.', status=405)
    slide = get_object_or_404(HeroSlide, pk=pk)
    if action == 'toggle':
        slide.is_active = not slide.is_active
        slide.save(update_fields=['is_active'])
        return JsonResponse({'success': True, 'is_active': slide.is_active})
    if action == 'delete':
        slide.delete()
        return JsonResponse({'success': True})
    return api_error('Invalid hero banner action.')


@csrf_exempt
@api_staff_required
def manager_footer_api(request):
    footer = FooterSettings.get_solo()
    if request.method == 'GET':
        return JsonResponse({'success': True, 'footer': serialize_footer(footer)})
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    data = parse_json_body(request)
    for field in footer._meta.fields:
        if field.name in ('id', 'updated_at'):
            continue
        if field.name in data:
            setattr(footer, field.name, str(data.get(field.name) or '').strip())
    footer.save()
    return JsonResponse({'success': True, 'footer': serialize_footer(footer)})


@csrf_exempt
@api_staff_required
def manager_footer_reset_api(request):
    if request.method != 'POST':
        return api_error('Method not allowed.', status=405)
    FooterSettings.objects.all().delete()
    footer = FooterSettings.get_solo()
    return JsonResponse({'success': True, 'footer': serialize_footer(footer)})
