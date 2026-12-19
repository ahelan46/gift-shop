from django.urls import path
from . import views

app_name = 'manager'

urlpatterns = [
    # Auth
    path('login/', views.manager_login, name='login'),
    path('logout/', views.manager_logout, name='logout'),

    # Main Dashboard
    path('', views.dashboard, name='dashboard'),

    # Products
    path('products/', views.products_list, name='products'),
    path('products/add/', views.product_add, name='product_add'),
    path('products/edit/<int:pk>/', views.product_edit, name='product_edit'),
    path('products/sub-products/', views.sub_products_list, name='sub_products'),
    path('products/sub-products/add/', views.add_sub_product, name='add_sub_product'),
    path('products/sub-products/edit/<int:pk>/', views.sub_product_edit, name='sub_product_edit'),
    path('products/sub-products/delete/<int:pk>/', views.sub_product_delete, name='sub_product_delete'),
    path('products/sub-products/bulk-delete/', views.sub_products_bulk_delete, name='sub_products_bulk_delete'),
    path('products/delete/<int:pk>/', views.product_delete, name='product_delete'),
    path('products/toggle-availability/<int:pk>/', views.product_toggle_availability, name='product_toggle_availability'),
    path('products/update-item-limit/<int:pk>/', views.product_update_item_limit, name='product_update_item_limit'),
    path('products/bulk-delete/', views.products_bulk_delete, name='products_bulk_delete'),
    path('products/bulk-assign-category/', views.products_bulk_assign_category, name='products_bulk_assign_category'),

    # Categories
    path('categories/', views.categories_list, name='categories'),
    path('categories/add/', views.category_add, name='category_add'),
    path('categories/edit/<int:pk>/', views.category_edit, name='category_edit'),
    path('categories/assign-products/<int:pk>/', views.category_assign_products, name='category_assign_products'),
    path('categories/delete/<int:pk>/', views.category_delete, name='category_delete'),
    path('categories/bulk-delete/', views.categories_bulk_delete, name='categories_bulk_delete'),

    # Items
    path('items/', views.items_list, name='items'),
    path('items/add/', views.item_add, name='item_add'),
    path('items/edit/<int:pk>/', views.item_edit, name='item_edit'),
    path('items/delete/<int:pk>/', views.item_delete, name='item_delete'),
    path('items/bulk-delete/', views.items_bulk_delete, name='items_bulk_delete'),

    # Orders
    path('orders/', views.orders_list, name='orders'),
    path('orders/update/<int:pk>/', views.order_update_status, name='order_update_status'),

    # Custom Orders
    path('custom-orders/', views.custom_orders, name='custom_orders'),
    path('custom-orders/update/<int:pk>/', views.custom_order_update, name='custom_order_update'),

    # Customers
    path('customers/', views.customers_list, name='customers'),
    path('customers/delete/<int:pk>/', views.customer_delete, name='customer_delete'),

    # Inventory
    path('inventory/', views.inventory, name='inventory'),
    path('inventory/update/<int:pk>/', views.inventory_update_stock, name='inventory_update_stock'),
    path('inventory/update-subproduct/<int:pk>/', views.inventory_update_subproduct_stock, name='inventory_update_subproduct_stock'),
    path('inventory/update-item/<int:pk>/', views.inventory_update_item_stock, name='inventory_update_item_stock'),

    # Reviews
    path('reviews/', views.reviews_list, name='reviews'),
    path('reviews/approve/<int:pk>/', views.review_approve, name='review_approve'),
    path('reviews/delete/<int:pk>/', views.review_delete, name='review_delete'),
    path('reviews/reply/<int:pk>/', views.review_reply, name='review_reply'),

    # Coupons
    path('coupons/', views.coupons_list, name='coupons'),
    path('coupons/add/', views.coupon_add, name='coupon_add'),
    path('coupons/delete/<int:pk>/', views.coupon_delete, name='coupon_delete'),

    # Storefront Hero Banners
    path('hero-banners/', views.hero_banners_list, name='hero_banners'),
    path('hero-banners/add/', views.hero_banner_add, name='hero_banner_add'),
    path('hero-banners/edit/<int:pk>/', views.hero_banner_edit, name='hero_banner_edit'),
    path('hero-banners/toggle/<int:pk>/', views.hero_banner_toggle, name='hero_banner_toggle'),
    path('hero-banners/delete/<int:pk>/', views.hero_banner_delete, name='hero_banner_delete'),

    # Storefront Footer Settings
    path('footer/', views.footer_edit, name='footer_edit'),
    path('footer/reset/', views.footer_reset, name='footer_reset'),

    # Reports / Analytics (AJAX endpoints)
    path('api/sales-data/', views.api_sales_data, name='api_sales_data'),
    path('api/order-status-data/', views.api_order_status_data, name='api_order_status_data'),
    path('api/products/search/', views.api_products_search, name='api_products_search'),
    path('api/sub-products/search/', views.api_sub_products_search, name='api_sub_products_search'),
    path('api/items/search/', views.api_items_search, name='api_items_search'),
    path('api/categories/products/', views.api_products_for_category_assign, name='api_category_assign_products'),
]
