from django.urls import path
from store import views

app_name = "store"   # ⭐ important

urlpatterns = [
    path("", views.index, name="index"),
    path("admin-panel/", views.admin_panel, name="admin-panel"),
    path("shop/", views.shop, name="shop"),
    path("shop-detail/", views.shop_detail, name="shop_detail"),
    path("checkout/", views.checkout, name="checkout"),
    path("success/", views.order_success, name="order_success"),
    path("AboutUs/", views.about, name="about"),
    path("404/", views.custom_error_view, name="404"),
    path("bestseller/", views.bestseller, name="bestseller"),
    path("single/", views.single, name="single"),
    path("add-product/", views.add_product, name="add_product"),
    path('update/<int:product_id>/', views.update_product, name='update_product'),
    path('delete/<int:product_id>/', views.delete_product, name='delete_product'),
    path('get-category-attributes/', views.get_category_attributes, name='get_category_attributes'),
    
    path("my-products/", views.product_list, name="product_list"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("product/<int:pk>/", views.product_detail, name="product_detail"),


    path("approve-seller/<int:seller_id>/", views.approve_seller, name="approve_seller"),
    path("approve-company/<int:company_id>/", views.approve_company, name="approve_company"),
    
    path('cart/', views.cart_page, name='cart_page'),
    path('add-to-cart/', views.add_to_cart, name='add_to_cart'),
    path('remove-cart-item/<int:item_id>/', views.remove_cart_item, name='remove_cart_item'),
    path('update-cart/<int:item_id>/', views.update_cart_quantity, name='update_cart_quantity'),
    path('increase-cart/<int:item_id>/', views.increase_cart_item, name='increase_cart_item'),
    path('decrease-cart/<int:item_id>/', views.decrease_cart_item, name='decrease_cart_item'),
    path('cart/update/<int:item_id>/<str:action>/', views.update_cart_ajax, name='update_cart_ajax'),
    path("ajax/add-to-cart/", views.ajax_add_to_cart, name="ajax_add_to_cart"),
    path("update-order/<int:order_id>/", views.update_order_status, name="update_order_status"), 
    path("get-cart-data/", views.get_cart_data, name="get_cart_data"), 
    # ✅ ADD THIS
    path("ajax/remove-cart/", views.ajax_remove_cart, name="ajax_remove_cart"),
    path('orders/', views.my_orders, name='my_orders'),

    # 📄 Order Detail Page
    path('orders/<int:order_id>/', views.order_detail, name='order_detail'),
    path('invoice/<int:order_id>/', views.download_invoice, name='download_invoice'),
    path("ai-autofill/", views.ai_autofill, name="ai_autofill"),
    # urls.py
    path('bulk-upload/', views.upload_excel, name='upload_excel'),
    path('save-bulk-products/', views.save_bulk_products, name='save_bulk_products'),
    
    
    path('become-seller/', views.become_seller, name='become_seller'),
    path('seller-status/', views.seller_status, name='seller_status'),

    # admin side
    path('approve-seller/<int:seller_id>/', views.approve_seller, name='approve_seller'),
    path('reject-seller/<int:seller_id>/', views.reject_seller, name='reject_seller'),
    path('pending-sellers/', views.pending_sellers, name='pending_sellers'),
    path('seller-management/', views.seller_management, name='seller_management'),
    path('make-pending/<int:seller_id>/', views.make_pending, name='make_pending'),
    
    
    path('company/create/', views.create_company, name='create_company'),

    path('company/approve/<int:id>/', views.approve_company, name='approve_company'),
    path('company/delete/<int:id>/', views.delete_company, name='delete_company'),
    path('company/edit/<int:id>/', views.edit_company, name='edit_company'),
    
    path('wishlist/', views.wishlist_page, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),
    path('wishlist/move-to-cart/<int:product_id>/', views.move_to_cart, name='move_to_cart'),
    
    path("payment-success/", views.payment_success, name="payment_success"),
    path('track-order/<int:order_id>/', views.track_order, name='track_order'),
    
    path('search/', views.search, name='search'),
    
    path("create-coupon/", views.create_coupon, name="create_coupon"),
    path("coupons/", views.coupon_list, name="coupon_list"),
    path("delete-coupon/<int:id>/", views.delete_coupon, name="delete_coupon"),
    path("apply-coupon/", views.apply_coupon_ajax, name="apply_coupon_ajax"),
    
    
    path('category-attribute/', views.category_attribute, name='category_attribute'),
    path('category/delete/<int:pk>/', views.delete_category, name='delete_category'),
    path('attribute/delete/<int:pk>/', views.delete_attribute, name='delete_attribute'),

    path('ca-attribute/', views.ca_attribute, name='ca_attribute'),
    path('ca-attribute/delete/<int:pk>/', views.delete_ca_attribute, name='delete_ca_attribute'),

]
