from django.urls import path
from . import views

app_name = 'customer'

urlpatterns = [
    # Auth
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
    path('auto-login/', views.auto_login_jeeva, name='auto_login'),

    # Core Pages
    path('', views.home_view, name='home'),
    path('shop/', views.shop_view, name='shop'),
    path('categories/', views.categories_view, name='categories'),
    path('product/<slug:slug>/', views.product_details_view, name='product_details'),
    path('product/<slug:slug>/options/', views.subproducts_list_view, name='subproducts_list'),
    path('product/<slug:slug>/customize/', views.customize_gift_view, name='customize_gift'),
    path('build-your-own-box/', views.build_your_own_box_view, name='build_your_own_box'),
    path('build-your-own-box/products/', views.api_box_category_products, name='api_box_category_products'),
    path('build-your-own-box/add/', views.add_custom_box_to_cart, name='add_custom_box_to_cart'),
    
    # Wishlist
    path('wishlist/', views.wishlist_view, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),

    # Cart
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart_quantity, name='update_cart_quantity'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),

    # Checkout & Orders
    path('checkout/', views.checkout_view, name='checkout'),
    path('razorpay/create-order/', views.create_razorpay_order, name='create_razorpay_order'),
    path('razorpay/verify-payment/', views.verify_razorpay_payment, name='verify_razorpay_payment'),
    path('apply-coupon/', views.apply_coupon_api, name='apply_coupon_api'),
    path('my-orders/', views.my_orders_view, name='my_orders'),
    path('order-tracking/<int:order_id>/', views.order_tracking_view, name='order_tracking'),
    path('order/cancel/<int:order_id>/', views.cancel_order, name='cancel_order'),
    path('order/feedback/<int:item_id>/', views.submit_feedback, name='submit_feedback'),

    # Profile & Features
    path('profile/', views.profile_view, name='profile'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/read-all/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    path('contact/', views.contact_view, name='contact'),
    path('faq/', views.faq_view, name='faq'),
    path('ai-gift-finder/', views.ai_gift_finder_view, name='ai_gift_finder'),
    
    # Reminders
    path('reminders/', views.reminders_view, name='reminders'),
    path('reminders/add/', views.add_reminder, name='add_reminder'),
    path('reminders/delete/<int:reminder_id>/', views.delete_reminder, name='delete_reminder'),
]
