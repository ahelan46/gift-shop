from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from urllib.parse import urlencode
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
    ProductReview, UserProfile, Coupon, CalendarEvent, StoreReview, HeroSlide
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
        Q(custom_name__isnull=False) | Q(custom_image__isnull=False)
    ).exclude(custom_name='').count()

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
        Q(custom_name__gt='') | Q(custom_image__gt='')
    ).select_related('order', 'product').order_by('-order__created_at')[:10]

    # Inventory: low stock (<=5)
    low_stock = Product.objects.filter(stock__lte=5).order_by('stock')[:6]

    # Best-selling products (by total ordered quantity)
    best_sellers = OrderItem.objects.values(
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

# ── Bulk Delete Helper ────────────────────────────────────────────────────────
def _handle_bulk_delete(request, model, singular_label, plural_label, redirect_url):
    if request.method == 'POST':
        raw_ids = request.POST.getlist('selected_ids')
        valid_ids = [int(i) for i in raw_ids if str(i).isdigit()]
        if not valid_ids:
            messages.warning(request, f'No {plural_label} selected for deletion.')
            return redirect(redirect_url)
        qs = model.objects.filter(id__in=valid_ids)
        count = qs.count()
        qs.delete()
        label = singular_label if count == 1 else plural_label
        messages.success(request, f'Deleted {count} {label}.')
    return redirect(redirect_url)


# ── Products ──────────────────────────────────────────────────────────────────
@staff_required
def products_list(request):
    query = request.GET.get('q', '')
    products = Product.objects.select_related('category').order_by('-created_at')
    categories = Category.objects.all()
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(category__name__icontains=query)
        )
    return render(request, 'manager/products.html', {
        'products': products, 'query': query, 'categories': categories
    })

@staff_required
def product_add(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        category_id = request.POST.get('category')
        description = request.POST.get('description', '')
        price = 0
        discount_price = None
        stock = 0
        is_customizable = 'is_customizable' in request.POST
        is_trending = 'is_trending' in request.POST
        is_best_seller = 'is_best_seller' in request.POST
        is_personalized = 'is_personalized' in request.POST
        image_1 = request.FILES.get('image_1')
        image_2 = request.FILES.get('image_2')
        image_3 = request.FILES.get('image_3')
        
        category = get_object_or_404(Category, id=category_id)
        
        # Generate unique slug
        base_slug = slugify(name)
        slug = base_slug
        import time
        if Product.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{int(time.time())}"
            
        Product.objects.create(
            name=name,
            slug=slug,
            category=category,
            description=description,
            price=price,
            discount_price=discount_price,
            stock=stock,
            is_customizable=is_customizable,
            is_trending=is_trending,
            is_best_seller=is_best_seller,
            is_personalized=is_personalized,
            image_1=image_1,
            image_2=image_2,
            image_3=image_3
        )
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
        product.is_customizable = 'is_customizable' in request.POST
        product.is_trending = 'is_trending' in request.POST
        product.is_best_seller = 'is_best_seller' in request.POST
        product.is_personalized = 'is_personalized' in request.POST
        cat_id = request.POST.get('category')
        if cat_id:
            product.category = Category.objects.get(id=cat_id)
        if request.FILES.get('image_1'):
            product.image_1 = request.FILES['image_1']
        if request.FILES.get('image_2'):
            product.image_2 = request.FILES['image_2']
        if request.FILES.get('image_3'):
            product.image_3 = request.FILES['image_3']
        product.save()
        messages.success(request, f'Product "{product.name}" updated.')
        return redirect('manager:products')
    
    all_products = Product.objects.all()
    all_items = Item.objects.all()
    return render(request, 'manager/product_form.html', {
        'product': product, 'categories': categories, 'action': 'Edit', 'sub_products': sub_products, 'all_products': all_products, 'all_items': all_items
    })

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
    sub_products = SubProduct.objects.select_related('product').order_by('-created_at')
    if query:
        sub_products = sub_products.filter(
            Q(name__icontains=query) | Q(product__name__icontains=query)
        )
    all_products = Product.objects.all()
    all_items = Item.objects.all()
    return render(request, 'manager/sub_products.html', {
        'sub_products': sub_products,
        'query': query,
        'all_products': all_products,
        'all_items': all_items,
    })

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
    return redirect('manager:sub_products')

@staff_required
def sub_product_delete(request, pk):
    sp = get_object_or_404(SubProduct, pk=pk)
    name = sp.name
    sp.delete()
    messages.success(request, f'Sub-product "{name}" deleted.')
    return redirect('manager:sub_products')

@staff_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f'Product "{name}" deleted.')
    return redirect('manager:products')

<<<<<<< HEAD
@staff_required
def products_bulk_delete(request):
    return _handle_bulk_delete(request, Product, 'product', 'products', 'manager:products')

@staff_required
def sub_products_bulk_delete(request):
    return _handle_bulk_delete(request, SubProduct, 'sub-product', 'sub-products', 'manager:sub_products')
=======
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

    query = request.POST.get('q', '').strip()
    target = reverse(redirect_url)
    if query:
        target = f'{target}?{urlencode({"q": query})}'
    return redirect(target)

@staff_required
def products_bulk_delete(request):
    return _bulk_delete_records(request, Product, 'manager:products', 'product', 'products')

@staff_required
def sub_products_bulk_delete(request):
    return _bulk_delete_records(request, SubProduct, 'manager:sub_products', 'sub-product', 'sub-products')
>>>>>>> f06e991e00edf56f148f07faee14058530e2e4b3

# ── Items ─────────────────────────────────────────────────────────────────────
@staff_required
def items_list(request):
    query = request.GET.get('q', '')
    items = Item.objects.select_related('category').order_by('-created_at')
    categories = Category.objects.all()
    if query:
        items = items.filter(
            Q(name__icontains=query) | Q(category__name__icontains=query)
        )
    return render(request, 'manager/items.html', {
        'items': items, 'query': query, 'categories': categories
    })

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
<<<<<<< HEAD
    return _handle_bulk_delete(request, Item, 'item', 'items', 'manager:items')
=======
    return _bulk_delete_records(request, Item, 'manager:items', 'item', 'items')
>>>>>>> f06e991e00edf56f148f07faee14058530e2e4b3

# ── Categories ────────────────────────────────────────────────────────────────
@staff_required
def categories_list(request):
    categories = Category.objects.annotate(product_count=Count('products')).order_by('-id')
    return render(request, 'manager/categories.html', {'categories': categories})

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
<<<<<<< HEAD
    return _handle_bulk_delete(request, Category, 'category', 'categories', 'manager:categories')
=======
    return _bulk_delete_records(request, Category, 'manager:categories', 'category', 'categories')
>>>>>>> f06e991e00edf56f148f07faee14058530e2e4b3

# ── Orders ────────────────────────────────────────────────────────────────────
@staff_required
def orders_list(request):
    status_filter = request.GET.get('status', '')
    orders = Order.objects.select_related('user').prefetch_related('items__product').order_by('-created_at')
    if status_filter:
        orders = orders.filter(status=status_filter)
    status_choices = [
        'Order Confirmed', 'Customization Started', 'Printing',
        'Packing', 'Shipped', 'Out for Delivery', 'Delivered'
    ]
    return render(request, 'manager/orders.html', {
        'orders': orders,
        'status_choices': status_choices,
        'selected_status': status_filter,
    })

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
        Q(custom_name__gt='') | Q(custom_image__isnull=False)
    ).select_related('order', 'product', 'order__user').order_by('-order__created_at')

    stage_list = [
        {'label': 'Order Confirmed',       'icon': '⏳', 'bg': '#FEF3C7', 'color': '#92400E'},
        {'label': 'Customization Started', 'icon': '🎨', 'bg': '#F3E5F5', 'color': '#4A148C'},
        {'label': 'Printing',              'icon': '🖨', 'bg': '#DBEAFE', 'color': '#1E40AF'},
        {'label': 'Shipped',               'icon': '📦', 'bg': '#D1FAE5', 'color': '#065F46'},
    ]

    return render(request, 'manager/custom_orders.html', {
        'custom_items': custom_items,
        'stage_list': stage_list,
    })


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
    ).order_by('-date_joined')
    return render(request, 'manager/customers.html', {'customers': customers})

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
    products = Product.objects.select_related('category').order_by('stock')
    sub_products = SubProduct.objects.select_related('product').order_by('stock')
    items = Item.objects.select_related('category').order_by('stock')
    LOW_STOCK_THRESHOLD = 5
    return render(request, 'manager/inventory.html', {
        'products': products,
        'sub_products': sub_products,
        'items': items,
        'LOW_STOCK_THRESHOLD': LOW_STOCK_THRESHOLD,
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
    reviews = ProductReview.objects.select_related(
        'user', 'product'
    ).order_by('-created_at')
    # Ensure StoreReview exists for each
    for rev in reviews:
        StoreReview.objects.get_or_create(product_review=rev)
    reviews = ProductReview.objects.select_related(
        'user', 'product', 'store_review'
    ).order_by('-created_at')
    return render(request, 'manager/reviews.html', {'reviews': reviews})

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
    coupons = Coupon.objects.order_by('-created_at')
    return render(request, 'manager/coupons.html', {'coupons': coupons})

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
