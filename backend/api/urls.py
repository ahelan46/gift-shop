from django.urls import path
from . import views_customer, views_manager

app_name = 'api'

urlpatterns = [
    # Health & Bootstrap
    path('health/', views_customer.health_api, name='health'),
    path('bootstrap/', views_customer.bootstrap_api, name='bootstrap'),

    # Auth & Profile
    path('auth/login/', views_customer.auth_login_api, name='auth_login'),
    path('auth/register/', views_customer.auth_register_api, name='auth_register'),
    path('auth/logout/', views_customer.auth_logout_api, name='auth_logout'),
    path('auth/me/', views_customer.auth_me_api, name='auth_me'),
    path('auth/profile/', views_customer.auth_profile_api, name='auth_profile'),

    # Storefront Catalog
    path('home/', views_customer.home_api, name='home'),
    path('shop/', views_customer.shop_api, name='shop'),
    path('categories/', views_customer.categories_api, name='categories'),
    path('products/<slug:slug>/', views_customer.product_detail_api, name='product_detail'),

    # Build Your Own Box
    path('box-builder/', views_customer.box_builder_api, name='box_builder'),
    path('box-builder/add/', views_customer.box_builder_add_api, name='box_builder_add'),

    # Wishlist & Cart
    path('wishlist/', views_customer.wishlist_api, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views_customer.wishlist_toggle_api, name='wishlist_toggle'),
    path('cart/', views_customer.cart_api, name='cart'),
    path('cart/add/<int:product_id>/', views_customer.cart_add_api, name='cart_add'),
    path('cart/update/<int:item_id>/', views_customer.cart_update_api, name='cart_update'),
    path('cart/remove/<int:item_id>/', views_customer.cart_remove_api, name='cart_remove'),

    # Coupon, Checkout & Razorpay
    path('coupon/apply/', views_customer.coupon_apply_api, name='coupon_apply'),
    path('checkout/summary/', views_customer.checkout_summary_api, name='checkout_summary'),
    path('checkout/cod/', views_customer.checkout_cod_api, name='checkout_cod'),
    path('checkout/razorpay/create-order/', views_customer.checkout_razorpay_create_api, name='checkout_razorpay_create'),
    path('checkout/razorpay/verify/', views_customer.checkout_razorpay_verify_api, name='checkout_razorpay_verify'),

    # Orders & Customer Features
    path('orders/', views_customer.my_orders_api, name='my_orders'),
    path('orders/<int:order_id>/', views_customer.order_tracking_api, name='order_tracking'),
    path('orders/<int:order_id>/cancel/', views_customer.cancel_order_api, name='cancel_order'),
    path('orders/feedback/<int:item_id>/', views_customer.submit_feedback_api, name='submit_feedback'),
    path('notifications/', views_customer.notifications_api, name='notifications'),
    path('notifications/read-all/', views_customer.notifications_read_all_api, name='notifications_read_all'),
    path('reminders/', views_customer.reminders_api, name='reminders'),
    path('reminders/<int:reminder_id>/delete/', views_customer.reminder_delete_api, name='reminder_delete'),
    path('ai-gift-finder/', views_customer.ai_gift_finder_api, name='ai_gift_finder'),
    path('faqs/', views_customer.faqs_api, name='faqs'),
    path('contact/', views_customer.contact_api, name='contact'),

    # Manager API
    path('manager/login/', views_manager.manager_login_api, name='manager_login'),
    path('manager/dashboard/', views_manager.manager_dashboard_api, name='manager_dashboard'),

    path('manager/products/', views_manager.manager_products_api, name='manager_products'),
    path('manager/products/add/', views_manager.manager_product_save_api, name='manager_product_add'),
    path('manager/products/<int:pk>/edit/', views_manager.manager_product_save_api, name='manager_product_edit'),
    path('manager/products/<int:pk>/delete/', views_manager.manager_product_delete_api, name='manager_product_delete'),
    path('manager/products/<int:pk>/toggle/', views_manager.manager_product_toggle_api, name='manager_product_toggle'),
    path('manager/products/<int:pk>/item-limit/', views_manager.manager_product_item_limit_api, name='manager_product_item_limit'),
    path('manager/products/bulk-delete/', views_manager.manager_products_bulk_delete_api, name='manager_products_bulk_delete'),
    path('manager/products/bulk-assign/', views_manager.manager_products_bulk_assign_api, name='manager_products_bulk_assign'),

    path('manager/sub-products/', views_manager.manager_sub_products_api, name='manager_sub_products'),
    path('manager/sub-products/add/', views_manager.manager_sub_product_save_api, name='manager_sub_product_add'),
    path('manager/sub-products/<int:pk>/edit/', views_manager.manager_sub_product_save_api, name='manager_sub_product_edit'),
    path('manager/sub-products/<int:pk>/delete/', views_manager.manager_sub_product_delete_api, name='manager_sub_product_delete'),
    path('manager/sub-products/bulk-delete/', views_manager.manager_sub_products_bulk_delete_api, name='manager_sub_products_bulk_delete'),

    path('manager/items/', views_manager.manager_items_api, name='manager_items'),
    path('manager/items/add/', views_manager.manager_item_save_api, name='manager_item_add'),
    path('manager/items/<int:pk>/edit/', views_manager.manager_item_save_api, name='manager_item_edit'),
    path('manager/items/<int:pk>/delete/', views_manager.manager_item_delete_api, name='manager_item_delete'),
    path('manager/items/bulk-delete/', views_manager.manager_items_bulk_delete_api, name='manager_items_bulk_delete'),

    path('manager/categories/', views_manager.manager_categories_api, name='manager_categories'),
    path('manager/categories/add/', views_manager.manager_category_save_api, name='manager_category_add'),
    path('manager/categories/<int:pk>/edit/', views_manager.manager_category_save_api, name='manager_category_edit'),
    path('manager/categories/<int:pk>/delete/', views_manager.manager_category_delete_api, name='manager_category_delete'),
    path('manager/categories/bulk-delete/', views_manager.manager_categories_bulk_delete_api, name='manager_categories_bulk_delete'),
    path('manager/categories/<int:pk>/assign-products/', views_manager.manager_category_assign_products_api, name='manager_category_assign'),

    path('manager/orders/', views_manager.manager_orders_api, name='manager_orders'),
    path('manager/orders/<int:pk>/status/', views_manager.manager_order_update_status_api, name='manager_order_status'),
    path('manager/custom-orders/', views_manager.manager_custom_orders_api, name='manager_custom_orders'),

    path('manager/customers/', views_manager.manager_customers_api, name='manager_customers'),
    path('manager/customers/<int:pk>/delete/', views_manager.manager_customer_delete_api, name='manager_customer_delete'),

    path('manager/inventory/', views_manager.manager_inventory_api, name='manager_inventory'),
    path('manager/inventory/<str:kind>/<int:pk>/', views_manager.manager_inventory_update_api, name='manager_inventory_update'),

    path('manager/reviews/', views_manager.manager_reviews_api, name='manager_reviews'),
    path('manager/reviews/<int:pk>/<str:action>/', views_manager.manager_review_action_api, name='manager_review_action'),

    path('manager/coupons/', views_manager.manager_coupons_api, name='manager_coupons'),
    path('manager/coupons/add/', views_manager.manager_coupon_add_api, name='manager_coupon_add'),
    path('manager/coupons/<int:pk>/delete/', views_manager.manager_coupon_delete_api, name='manager_coupon_delete'),

    path('manager/hero-banners/', views_manager.manager_hero_banners_api, name='manager_hero_banners'),
    path('manager/hero-banners/add/', views_manager.manager_hero_banner_save_api, name='manager_hero_banner_add'),
    path('manager/hero-banners/<int:pk>/edit/', views_manager.manager_hero_banner_save_api, name='manager_hero_banner_edit'),
    path('manager/hero-banners/<int:pk>/<str:action>/', views_manager.manager_hero_banner_action_api, name='manager_hero_banner_action'),

    path('manager/footer/', views_manager.manager_footer_api, name='manager_footer'),
    path('manager/footer/reset/', views_manager.manager_footer_reset_api, name='manager_footer_reset'),
]
