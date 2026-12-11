from django.shortcuts import render, redirect, get_object_or_404

from django.http import JsonResponse, HttpResponseRedirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from datetime import datetime, date, timedelta
import random

from .models import (
    Category, Product, ProductReview, UserProfile, 
    Wishlist, Cart, CartItem, Order, OrderItem, 
    GiftReminder, FAQ, Notification, Item, SubProduct, Coupon, HeroSlide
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
    trending_products = Product.objects.filter(is_trending=True)
    new_arrivals = Product.objects.filter(is_new_arrival=True)
    best_sellers = Product.objects.filter(is_best_seller=True)
    personalized_collection = Product.objects.filter(is_personalized=True)
    
    # Mock reviews for home testimonial section
    testimonials = ProductReview.objects.select_related('product', 'user').order_by('-created_at')[:4]
    
    # Products with active discounts for the Hero Carousel
    offer_products = Product.objects.filter(discount_price__isnull=False)[:5]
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
    
    products = Product.objects.all()
    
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
    available_items = Item.objects.filter(stock__gt=0).select_related('category').order_by('name')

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
    items = cart.items.all().select_related('product')
    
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
    
    addon_ids = request.POST.getlist('addons')
    subproduct_id = request.POST.get('subproduct_id')
    subproduct = None
    if subproduct_id:
        subproduct = get_object_or_404(SubProduct, id=subproduct_id)
    
    # If the exact same customization exists (and no addons), update quantity, else create new
    item = None
    if not (custom_name or custom_message or custom_image or addon_ids):
        # Standard add
        item = cart.items.filter(product=product, subproduct=subproduct, custom_name='', custom_message='', addons__isnull=True).first()
        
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
        if addon_ids:
            addons = Item.objects.filter(id__in=addon_ids)
            item.addons.set(addons)
            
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
    item = get_object_or_404(CartItem, id=item_id)
    qty = int(request.POST.get('quantity', 1))
    if qty > 0:
        item.quantity = qty
        item.save()
        messages.success(request, "Cart updated.")
    else:
        item.delete()
        messages.success(request, "Item removed from cart.")
    return redirect('customer:cart')

# Remove from Cart
def remove_from_cart(request, item_id):
    item = get_object_or_404(CartItem, id=item_id)
    name = item.product.name
    item.delete()
    messages.info(request, f"Removed {name} from Cart.")
    return redirect('customer:cart')

# 8. Checkout View
def checkout_view(request):
    cart = get_or_create_cart(request)
    items = cart.items.all()
    
    if not items:
        messages.warning(request, "Your cart is empty.")
        return redirect('customer:shop')
        
    subtotal = sum(item.total_item_price for item in items)
    shipping = 0.00 if subtotal > 500 else 80.00
    
    # Loyalty logic
    available_points = 0
    max_redeemable = 0
    discount = 0.0
    
    if request.user.is_authenticated:
        profile = request.user.profile
        available_points = profile.reward_points
        # 10 Points = ₹5 Discount
        # Calculate maximum points that can be redeemed to cover subtotal
        max_points_needed = int((subtotal * 10) / 5)
        max_redeemable = min(available_points, max_points_needed)
        
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        phone = request.POST.get('phone')
        address = request.POST.get('address')
        delivery_date = request.POST.get('delivery_date')
        gift_wrap = 'gift_wrap' in request.POST
        gift_message = request.POST.get('gift_message', '')
        payment_method = request.POST.get('payment_method', 'UPI')
        redeem_points = int(request.POST.get('redeem_points', 0))
        
        # Validate redeem points
        if redeem_points > available_points:
            redeem_points = available_points
        
        applied_coupon_code = request.POST.get('applied_coupon', '').strip()
        coupon_discount_val = 0.0
        
        if applied_coupon_code:
            coupon = Coupon.objects.filter(code__iexact=applied_coupon_code).first()
            if coupon and coupon.is_valid:
                # Discount is applied to subtotal
                coupon_discount_val = (float(subtotal) * coupon.discount_percent) / 100.0
                coupon.used_count += 1
                coupon.save()

        points_discount = (redeem_points / 10.0) * 5.0
        final_total = float(subtotal) + float(shipping) - float(points_discount) - coupon_discount_val
        if final_total < 0:
            final_total = 0.0
            
        # Parse delivery date
        parsed_delivery_date = None
        if delivery_date:
            try:
                parsed_delivery_date = datetime.strptime(delivery_date, '%Y-%m-%d').date()
            except ValueError:
                pass
                
        # Create Order
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            session_id=None if request.user.is_authenticated else cart.session_id,
            full_name=full_name,
            phone=phone,
            address=address,
            delivery_date=parsed_delivery_date,
            gift_wrap=gift_wrap,
            gift_message=gift_message,
            payment_method=payment_method,
            payment_status='Completed' if payment_method != 'Cash on Delivery' else 'Pending',
            status='Order Confirmed',
            estimated_delivery=date.today() + timedelta(days=4),
            tracking_number=f'KAVSGIFT{random.randint(10000, 99999)}',
            delivery_partner='Blue Dart',
            total_price=final_total,
            points_redeemed=redeem_points,
            points_discount=points_discount
        )
        
        # Move items to OrderItem
        for citem in items:
            OrderItem.objects.create(
                order=order,
                product=citem.product,
                subproduct=citem.subproduct,
                quantity=citem.quantity,
                price=citem.product.final_price,
                custom_name=citem.custom_name,
                custom_message=citem.custom_message,
                custom_font=citem.custom_font,
                custom_color=citem.custom_color,
                custom_image=citem.custom_image,
                variant=citem.variant
            )
            
        # Clear Cart
        items.delete()
        
        # Deduct loyalty points and reward new points (100rs = 10 pts)
        if request.user.is_authenticated:
            profile = request.user.profile
            profile.reward_points -= redeem_points
            earned_points = int(subtotal // 10)
            profile.reward_points += earned_points
            profile.save()
            
            # Send Notification
            Notification.objects.create(
                user=request.user,
                title="Order Placed Successfully! 🎉",
                message=f"Thank you for your order #{order.id}. You earned {earned_points} reward points!"
            )
            
        messages.success(request, "Order placed successfully!")
        return redirect('customer:order_tracking', order_id=order.id)
        
    context = {
        'items': items,
        'subtotal': subtotal,
        'shipping': shipping,
        'available_points': available_points,
        'max_redeemable': max_redeemable,
        'points_discount_val': (max_redeemable / 10.0) * 5.0,
        'total': float(subtotal) + float(shipping)
    }
    return render(request, 'customer/checkout.html', context)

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
