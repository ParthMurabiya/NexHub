import json
import random

from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.db import transaction
from django.core.paginator import Paginator
from .models import *
from django.db.models import Count, Q, Prefetch, Sum
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from django.db.models.signals import post_save
from django.dispatch import receiver
import uuid
# Create your views here.

@login_required(login_url="login:login")
def index(request):

    products = Product.objects.filter(is_active=True).prefetch_related(
        "variants__images", "category", "company"
    )

    categories = Category.objects.filter(parent__isnull=True)

    # 🎲 Random products
    product_list = list(products)
    random_products = random.sample(product_list, min(2, len(product_list)))

    #  In-stock products
    in_stock_products = [p for p in products if p.in_stock]

    # ⚠ Low stock (<=5)
    low_stock_products = []
    for p in products:
        variant = p.first_available_variant
        if variant and variant.stock <= 5:
            low_stock_products.append(p)

    low_stock_product = low_stock_products[0] if low_stock_products else None

   
    out_stock_product = products.exclude(variants__stock__gt=0).first()

    user = request.user
    is_admin_or_seller = user.is_superuser or user.is_staff or hasattr(user, "seller")
    
    top_products = (
    Product.objects
    .annotate(total_sold=Sum('orderitem__quantity'))
    .filter(total_sold__isnull=False)
    .order_by('-total_sold')[:6]
        )
    top_product = top_products.first()

    context = {
        "categories": categories,
        "products": products,  # 👈 used in your carousel
        "random_products": random_products,
        "top_products": top_products,  
        "top_product": top_product,
        "in_stock_product": in_stock_products[0] if in_stock_products else None,
        "out_stock_product": out_stock_product,
        "low_stock_product": low_stock_product,
        "is_admin_or_seller": is_admin_or_seller,
    }

    return render(request, "index.html", context)


def admin_panel(request):
    return render(request, "admin.html")







def shop(request):
    companies = Company.objects.all()
    categories = Category.objects.filter(parent__isnull=True)

    products = Product.objects.filter(is_active=True).prefetch_related(
        Prefetch("variants", queryset=ProductVariant.objects.prefetch_related("images"))
    )

    company_id = request.GET.get("company")
    category_id = request.GET.get("category")
    min_price = request.GET.get("min_price")
    max_price = request.GET.get("max_price")

    wishlist_products = []

    if request.user.is_authenticated:
        wishlist_products = Wishlist.objects.filter(user=request.user)\
            .values_list("product_id", flat=True)

    # =========================
    # APPLY FILTERS
    # =========================
    if company_id:
        products = products.filter(company_id=company_id)

    if category_id:
        products = products.filter(category_id=category_id)

    if min_price and min_price.strip():
        products = products.filter(variants__price__gte=float(min_price))

    if max_price and max_price.strip():
        products = products.filter(variants__price__lte=float(max_price))

    products = products.distinct()

    # =========================
    #  PAGINATION START
    # =========================
    page_number = request.GET.get("page")
    paginator = Paginator(products, 4)   # 6 products per page
    page_obj = paginator.get_page(page_number)

    # =========================
    # CATEGORY COUNT (same)
    # =========================
    filter_query = Q()

    if company_id:
        filter_query &= Q(products__company_id=company_id)

    if min_price and min_price.strip():
        filter_query &= Q(products__variants__price__gte=float(min_price))

    if max_price and max_price.strip():
        filter_query &= Q(products__variants__price__lte=float(max_price))

    categories = categories.annotate(
        filtered_count=Count("products", filter=filter_query, distinct=True)
    )

    context = {
        "categories": categories,
        "companies": companies,
        "products": page_obj,   #  IMPORTANT CHANGE
        "page_obj": page_obj,   #  send this
        "selected_company": company_id,
        "selected_category": category_id,
        "wishlist_products": wishlist_products
    }

    return render(request, "shop.html", context)

def cart(request):
    return render(request, "cart.html")


def bestseller(request):
    return render(request, "bestseller.html")


def single(request):
    return render(request, "single.html")


def shop_detail(request):
    return render(request, "shop-detail.html")


def about(request):
    return render(request, "about.html")

def custom_error_view(request, exception=None):
    if exception:
        code = 404
        message = "Page not found"
    else:
        code = 500
        message = "Something went wrong"

    return render(request, "404.html", {
        "code": code,
        "message": message
    }, status=code)

from .ai_service import classify_product, extract_electronics_data

@login_required
@transaction.atomic
def add_product(request):

    if not hasattr(request.user, "seller"):
        return redirect("login:login")

    seller = request.user.seller

    if request.method == "POST":
        
        ai_input = request.POST.get("ai_input")
        ai_data = extract_electronics_data(ai_input) if ai_input else {}

        # -------------------------
        # 1️⃣ Create Product
        # -------------------------
        category_id = request.POST.get("category")
        company_id = request.POST.get("company")

#  AI TITLE
        title = ai_data.get("title") or request.POST.get("title")

        #  AI BRAND → COMPANY
        company = None
        if ai_data.get("brand"):
            company = Company.objects.filter(
                name__icontains=ai_data["brand"]
            ).first()

        if not company:
            company = Company.objects.get(id=company_id)

        product = Product.objects.create(
            seller=seller,
            category=Category.objects.get(id=category_id),
            company=company,
            title=title,
            description=request.POST.get("description") or f"{title} electronic product",
        )
        #  AI ATTRIBUTES
        if ai_data.get("storage"):
            attr = Attribute.objects.filter(name__iexact="Storage").first()
            if attr:
                ProductAttributeValue.objects.create(
                    product=product,
                    attribute=attr,
                    value=ai_data["storage"]
                )

        if ai_data.get("ram"):
            attr = Attribute.objects.filter(name__iexact="RAM").first()
            if attr:
                ProductAttributeValue.objects.create(
                    product=product,
                    attribute=attr,
                    value=ai_data["ram"]
                )

        # -------------------------
        # 2️⃣ Product Attributes
        # -------------------------
        product_attributes = request.POST.getlist("product_attribute")
        product_values = request.POST.getlist("product_value")

        for attr_id, value in zip(product_attributes, product_values):
            if value:
                ProductAttributeValue.objects.create(
                    product=product,
                    attribute=Attribute.objects.get(id=attr_id),
                    value=value,
                )

        # -------------------------
        # 3️⃣ Variants
        # -------------------------
        prices = request.POST.getlist("price")
        stocks = request.POST.getlist("stock")

        for i in range(len(prices)):

            color_obj = None
            size = None
            material = None

            variant_attributes = request.POST.getlist(f"variant_{i}_attribute")
            variant_values = request.POST.getlist(f"variant_{i}_value")

            for attr_id, value in zip(variant_attributes, variant_values):

                if not value:
                    continue

                attribute = Attribute.objects.get(id=attr_id)

                # 🎨 COLOR
                if attribute.name.lower() == "color":

                    #  AI COLOR FIRST
                    ai_color = ai_data.get("color")

                    if ai_color:
                        color_obj, created = Color.objects.get_or_create(
                            name=ai_color,
                            defaults={
                                "hex_code": "#000000",
                                "created_by": seller,
                            },
                        )
                    else:
                        color_name = request.POST.get(f"variant_{i}_color_name")
                        hex_code = value

                        color_obj, created = Color.objects.get_or_create(
                            hex_code=hex_code,
                            defaults={
                                "name": color_name if color_name else hex_code,
                                "created_by": seller,
                            },
                        )

                    color_name = request.POST.get(f"variant_{i}_color_name")
                    hex_code = value

                    color_obj, created = Color.objects.get_or_create(
                        hex_code=hex_code,
                        defaults={
                            "name": color_name if color_name else hex_code,
                            "created_by": seller,
                        },
                    )

                # 📏 SIZE
                elif attribute.name.lower() == "size":
                    size = value

                # 🧵 MATERIAL
                elif attribute.name.lower() == "material":
                    material = value

            # Create variant with attributes
            variant = ProductVariant.objects.create(
                product=product,
                price=prices[i],
                stock=stocks[i],
                color=color_obj,
            )

            # -------------------------
            # 4️⃣ Variant Images
            # -------------------------
            images = request.FILES.getlist(f"variant_{i}_images")

            for index, image in enumerate(images):
                ProductImage.objects.create(
                    variant=variant,
                    image=image,
                    is_primary=True if index == 0 else False,
                )

        return redirect("store:admin_dashboard")

    context = {
        "categories": Category.objects.all(),
        "companies": Company.objects.filter(approved=True),
        "attributes": Attribute.objects.all(),
    }

    return render(request, "add_product.html", context)

@login_required
@transaction.atomic
def update_product(request, product_id):

    product = get_object_or_404(Product, id=product_id)

    # 🔐 Permission check
    if not request.user.is_superuser:
        if not hasattr(request.user, "seller") or product.seller != request.user.seller:
            return redirect("store:admin_dashboard")

    if request.method == "POST":

        # -------------------------
        # BASIC INFO
        # -------------------------
        product.title = request.POST.get("title")
        product.description = request.POST.get("description")
        product.category_id = request.POST.get("category")
        product.company_id = request.POST.get("company")
        product.save()

        # -------------------------
        # DELETE SELECTED IMAGES
        # -------------------------
        delete_images = request.POST.getlist("delete_image")
        if delete_images:
            ProductImage.objects.filter(id__in=delete_images).delete()

        # -------------------------
        # DELETE SELECTED VARIANTS
        # -------------------------
        delete_variants = request.POST.getlist("delete_variant")
        if delete_variants:
            ProductVariant.objects.filter(id__in=delete_variants).delete()

        # -------------------------
        # UPDATE PRODUCT ATTRIBUTES
        # -------------------------
        product.attributes.all().delete()

        attributes = request.POST.getlist("product_attribute")
        values = request.POST.getlist("product_value")

        for attr_id, value in zip(attributes, values):
            if value:
                ProductAttributeValue.objects.create(
                    product=product,
                    attribute_id=attr_id,
                    value=value
                )

        # -------------------------
        # HANDLE VARIANTS
        # -------------------------
        variant_ids = request.POST.getlist("variant_id")
        prices = request.POST.getlist("price")
        stocks = request.POST.getlist("stock")

        for i in range(len(prices)):

            variant_id = variant_ids[i] if i < len(variant_ids) else None

            color_obj = None

            variant_attributes = request.POST.getlist(f"variant_{i}_attribute")
            variant_values = request.POST.getlist(f"variant_{i}_value")

            for attr_id, value in zip(variant_attributes, variant_values):

                if not value:
                    continue

                attribute = Attribute.objects.get(id=attr_id)

                if attribute.name.lower() == "color":
                    created_by = request.user.seller if hasattr(request.user, "seller") else None

                    color_obj, _ = Color.objects.get_or_create(
                        hex_code=value,
                        defaults={
                            "name": value,
                            "created_by": created_by
                        }
                    )

            # -------------------------
            # UPDATE OR CREATE VARIANT
            # -------------------------
            if variant_id:
                variant = ProductVariant.objects.get(id=variant_id)
                variant.price = prices[i]
                variant.stock = stocks[i]
                variant.color = color_obj
                variant.save()
            else:
                variant = ProductVariant.objects.create(
                    product=product,
                    price=prices[i],
                    stock=stocks[i],
                    color=color_obj,
                )

            # -------------------------
            # ADD NEW IMAGES
            # -------------------------
            images = request.FILES.getlist(f"variant_{i}_images")

            for index, image in enumerate(images):
                ProductImage.objects.create(
                    variant=variant,
                    image=image,
                    is_primary=(index == 0),
                )

        return redirect("store:admin_dashboard")

    context = {
        "product": product,
        "categories": Category.objects.all(),
        "companies": Company.objects.filter(approved=True),
        "attributes": Attribute.objects.all(),
        "variants": product.variants.prefetch_related("images"),
        "product_attributes": product.attributes.all(),
    }

    return render(request, "add_product.html", context)

@login_required
def delete_product(request, product_id):

    product = get_object_or_404(Product, id=product_id)

    # 🔐 Permission check
    if not request.user.is_superuser:
        if not hasattr(request.user, "seller") or product.seller != request.user.seller:
            return redirect("store:admin_dashboard")

    if request.method == "POST":
        product.delete()
        return redirect("store:admin_dashboard")

    return render(request, "confirm_delete.html", {"product": product})


# import pandas as pd
from django.db import transaction
from django.contrib import messages
from django.shortcuts import render, redirect
from django.core.files.storage import default_storage

@login_required
def upload_excel(request):
    if request.method == "POST":
        file = request.FILES.get('file')
        if not file:
            messages.error(request, "No file uploaded")
            return redirect('store:upload_excel')

        try:
            if file.name.endswith(('.xlsx', '.xls')):
                df = pd.read_excel(file, engine='openpyxl')
            elif file.name.endswith('.csv'):
                df = pd.read_csv(file)
            else:
                messages.error(request, "Unsupported file format. Use .xlsx or .csv")
                return redirect('store:upload_excel')

            # Clean column names
            df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_')

            # Convert to list of dicts
            data = df.to_dict('records')

            context = {
                "excel_products": data,
                "categories": Category.objects.all(),
                "companies": Company.objects.filter(approved=True),
                "attributes": Attribute.objects.all(),
            }
            return render(request, "bulk_upload.html", context)

        except Exception as e:
            messages.error(request, f"Error reading file: {str(e)}")
            return redirect('store:upload_excel')

    return render(request, "bulk_upload.html")


@transaction.atomic
@login_required
def save_bulk_products(request):
    if request.method != "POST":
        return redirect('store:upload_excel')

    if not hasattr(request.user, "seller"):
        messages.error(request, "Only sellers can upload products")
        return redirect('store:upload_excel')

    seller = request.user.seller
    total = int(request.POST.get("total_rows", 0))

    success_count = 0
    errors = []

    for i in range(total):
        try:
            title = request.POST.get(f"title_{i}")
            if not title:
                continue

            category_id = request.POST.get(f"category_{i}")
            company_id = request.POST.get(f"company_{i}")
            price = float(request.POST.get(f"price_{i}", 0))
            stock = int(request.POST.get(f"stock_{i}", 0))
            color_name = request.POST.get(f"color_{i}", "")

            # 1. Create Product
            product = Product.objects.create(
                seller=seller,
                category_id=category_id,
                company_id=company_id,
                title=title,
                description=request.POST.get(f"description_{i}", title),
            )

            # 2. Handle Color
            color_obj = None
            if color_name:
                color_obj, _ = Color.objects.get_or_create(
                    name=color_name,
                    defaults={
                        "hex_code": "#000000",
                        "created_by": seller
                    }
                )

            # 3. Create Variant
            variant = ProductVariant.objects.create(
                product=product,
                price=price,
                stock=stock,
                color=color_obj,
            )

            # 4. Handle Multiple Images
            images = request.FILES.getlist(f"images_{i}")
            for idx, image in enumerate(images):
                ProductImage.objects.create(
                    variant=variant,
                    image=image,
                    is_primary=(idx == 0)
                )

            # 5. (Optional) Handle dynamic attributes
            # Example: if you have columns like ram_0, storage_0 etc.
            # You can loop through known attributes

            success_count += 1

        except Exception as e:
            errors.append(f"Row {i+1} ({title}): {str(e)}")

    if success_count > 0:
        messages.success(request, f"Successfully uploaded {success_count} products!")
    if errors:
        messages.warning(request, f"Failed to upload {len(errors)} rows.")

    return redirect('store:admin_dashboard')
    
from django.http import JsonResponse
from .ai_service import extract_electronics_data

def ai_autofill(request):
    text = request.GET.get("text")

    if not text:
        return JsonResponse({"error": "No input"}, status=400)

    data = extract_electronics_data(text)

    return JsonResponse(data)

def get_category_attributes(request):
    category_id = request.GET.get("category_id")

    attributes = CategoryAttribute.objects.filter(
        category_id=category_id
    ).select_related("attribute")

    data = [
        {"id": attr.attribute.id, "name": attr.attribute.name} for attr in attributes
    ]

    return JsonResponse(data, safe=False)


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.filter(is_active=True).select_related("company", "category").prefetch_related(
            "variants__images", "variants__attribute_values__attribute"
        ),
        pk=pk
    )

    variants = product.variants.all()
    selected_variant = variants.first()

    variant_id = request.GET.get("variant")
    if variant_id:
        selected_variant = variants.filter(id=variant_id).first() or selected_variant

    # ⭐ ADD THIS
    quantity = request.GET.get("quantity", 1)

    context = {
        "product": product,
        "variants": variants,
        "selected_variant": selected_variant,
        "quantity": int(quantity),  # ⭐ SEND TO TEMPLATE
        "variant_attributes": selected_variant.attribute_values.all(),

    }

    return render(request, "single.html", context)


@login_required
def product_list(request):
    if not hasattr(request.user, "seller"):
        return redirect("login:login")

    products = Product.objects.filter(seller=request.user.seller)

    return render(request, "product_list.html", {"products": products})

from django.http import HttpResponseForbidden

from django.db.models import Count, Q, Sum

from django.shortcuts import render

from store.models import Product, Seller, Company, Order, ProductVariant, OrderItem
from login.models import Account   #  IMPORT USER MODEL


@login_required
def admin_dashboard(request):

    user = request.user

    #  Block unauthorized users
    if not (user.is_superuser or hasattr(user, "seller")):
        return HttpResponseForbidden("You are not allowed to access this page.")

    search_query = request.GET.get("search", "")
    page_number = request.GET.get("page")

    context = {}

    # =====================================================
    #  ADMIN DASHBOARD (ONLY SUPERUSER)
    # =====================================================
    if user.is_superuser:

        context["role"] = "admin"

        # =========================
        #  STATS
        # =========================
        context["total_products"] = Product.objects.count()
        context["total_sellers"] = Seller.objects.count()
        context["total_companies"] = Company.objects.count()
        context["total_orders"] = Order.objects.count()

        #  USER STATS
        context["total_users"] = Account.objects.count()
        context["total_buyers"] = Account.objects.filter(role='buyer').count()
        context["total_seller_users"] = Account.objects.filter(
    role='seller',
    seller__status='approved'
).count()
        context["verified_users"] = Account.objects.filter(is_email_verified=True).count()
        context["locked_users"] = Account.objects.filter(is_locked=True).count()

        context["total_revenue"] = Order.objects.aggregate(
            total=Sum("total_amount")
        )["total"] or 0

        context["pending_sellers"] = Seller.objects.filter(status='pending').count()
        context["pending_companies"] = Company.objects.filter(approved=False).count()

        # =========================
        #  CHART
        # =========================
        company_chart = Company.objects.annotate(
            product_count=Count("products")
        ).values("name", "product_count")

        context["company_chart"] = list(company_chart)

        # =========================
        #  LOW STOCK
        # =========================
        context["low_stock"] = ProductVariant.objects.filter(
            stock__lte=5
        ).select_related("product")

        # =========================
        #  RECENT USERS
        # =========================
        context["recent_users"] = Account.objects.order_by("-date_joined")[:5]

        # =========================
        #  RECENT PRODUCTS
        # =========================
        context["recent_products"] = Product.objects.order_by("-created_at")[:5]

        # =========================
        #  RECENT ORDERS
        # =========================
        context["recent_orders"] = Order.objects.select_related("user")\
            .order_by("-created_at")[:5]

        # =========================
        #  PENDING LISTS
        # =========================
        context["companies_pending"] = Company.objects.filter(approved=False)
        context["sellers_pending"] = Seller.objects.filter(status='pending')

        # =========================
        #  PRODUCTS LIST
        # =========================
        products = Product.objects.select_related("company", "seller")

        if search_query:
            products = products.filter(
                Q(title__icontains=search_query) |
                Q(company__name__icontains=search_query)
            )

        paginator = Paginator(products.order_by("-created_at"), 10)
        context["page_obj"] = paginator.get_page(page_number)

        # =========================
        #  ORDERS LIST
        # =========================
        orders = Order.objects.select_related("user")

        if search_query:
            orders = orders.filter(
                Q(id__icontains=search_query) |
                Q(user__email__icontains=search_query)
            )

        order_paginator = Paginator(orders.order_by("-created_at"), 10)
        context["order_page_obj"] = order_paginator.get_page(page_number)

        # =========================
        #  USERS LIST (PAGINATION)
        # =========================
        users = Account.objects.all()

        if search_query:
            users = users.filter(
                Q(email__icontains=search_query) |
                Q(name__icontains=search_query)
            )

        user_paginator = Paginator(users.order_by("-date_joined"), 10)
        context["user_page_obj"] = user_paginator.get_page(page_number)

        context["search_query"] = search_query

    # =====================================================
    #  BLOCK PENDING / REJECTED SELLERS
    # =====================================================
    elif hasattr(user, "seller") and user.seller.status != "approved":
        return HttpResponseForbidden("Your seller account is not approved yet.")

    # =====================================================
    #  SELLER DASHBOARD
    # =====================================================
    elif hasattr(user, "seller") and user.seller.status == "approved":

        seller = user.seller
        context["role"] = "seller"

        # =========================
        # PRODUCTS
        # =========================
        seller_products = Product.objects.filter(seller=seller)
        context["total_products"] = seller_products.count()

        context["low_stock"] = ProductVariant.objects.filter(
            product__seller=seller, stock__lte=5
        )

        context["recent_products"] = seller_products.order_by("-created_at")[:5]

        # =========================
        # SELLER ORDERS (IMPORTANT FIX)
        # =========================
        seller_orders = OrderItem.objects.filter(
            variant__product__seller=seller   #  FIXED (use variant)
        ).select_related("order", "product")

        #  TOTAL EARNINGS
        total_earnings = seller_orders.aggregate(
            total=Sum("total")
        )["total"] or 0

        #  TOTAL ORDERS (unique orders)
        total_orders = seller_orders.values("order").distinct().count()

        context["total_earnings"] = total_earnings
        context["total_orders"] = total_orders

        # =========================
        # SEARCH
        # =========================
        if search_query:
            seller_orders = seller_orders.filter(
                Q(order__id__icontains=search_query) |
                Q(product__title__icontains=search_query)
            )

        order_paginator = Paginator(
            seller_orders.order_by("-order__created_at"), 10
        )
        context["seller_order_page_obj"] = order_paginator.get_page(page_number)

        # =========================
        # PRODUCTS PAGINATION
        # =========================
        if search_query:
            seller_products = seller_products.filter(title__icontains=search_query)

        paginator = Paginator(seller_products.order_by("-created_at"), 10)
        context["page_obj"] = paginator.get_page(page_number)

        context["search_query"] = search_query

    return render(request, "admin_dashboard.html", context)


@login_required
def create_company(request):

    if not request.user.is_superuser:
        return redirect("store:index")

    edit_id = request.GET.get("edit")
    company = None

    #  If edit mode
    if edit_id:
        company = get_object_or_404(Company, id=edit_id)

    if request.method == "POST":

        #  EDIT
        if company:
            company.name = request.POST.get("name")
            company.description = request.POST.get("description")

            if request.FILES.get("logo"):
                company.logo = request.FILES.get("logo")

            company.approved = False  # re-approval
            company.save()

        #  CREATE
        else:
            Company.objects.create(
                name=request.POST.get("name"),
                description=request.POST.get("description"),
                logo=request.FILES.get("logo"),
                approved=False
            )

        return redirect("store:create_company")

    companies = Company.objects.all().order_by("-id")

    return render(request, "create_company.html", {
        "companies": companies,
        "edit_company": company   # 👈 send to template
    })
    
from django.shortcuts import get_object_or_404

@login_required
def approve_company(request, id):

    if not request.user.is_staff:
        return redirect("store:admin_dashboard")

    company = get_object_or_404(Company, id=id)
    company.approved = True
    company.save()

    return redirect("store:create_company")

@login_required
def delete_company(request, id):

    company = get_object_or_404(Company, id=id)

    # admin OR owner can delete
    if request.user.is_staff or company.created_by == getattr(request.user, "seller", None):
        company.delete()

    return redirect("store:store:create_company")

@login_required
def pending_companies(request):

    if not request.user.is_staff:
        return redirect("store:admin_dashboard")

    companies = Company.objects.filter(approved=False)

    return render(request, "pending_companies.html", {
        "companies": companies
    })
    
@login_required
def edit_company(request, id):

    company = get_object_or_404(Company, id=id)

    if company.created_by != getattr(request.user, "seller", None):
        return redirect("store:create_company")

    if request.method == "POST":
        company.name = request.POST.get("name")
        company.description = request.POST.get("description")

        if request.FILES.get("logo"):
            company.logo = request.FILES.get("logo")

        company.approved = False  #  re-approval after edit
        company.save()

        return redirect("store:create_company")

    return render(request, "edit_company.html", {"company": company})


@login_required
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user,
        product=product
    )

    if not created:
        wishlist_item.delete()
        status = "removed"
    else:
        status = "added"

    wishlist_count = Wishlist.objects.filter(user=request.user).count()

    return JsonResponse({
        "status": status,
        "wishlist_count": wishlist_count
    })
    
@login_required
def wishlist_page(request):
    items = Wishlist.objects.filter(user=request.user).select_related("product")

    wishlist_products = items.values_list("product_id", flat=True)

    return render(request, "wishlist.html", {
        "wishlist_items": items,
        "wishlist_products": wishlist_products
    })

@login_required
def move_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    variant = product.variants.first()  # pick default variant

    #  add to cart
    cart_item, created = Cart.objects.get_or_create(
        user=request.user,
        variant=variant
    )

    if not created:
        cart_item.quantity += 1
    else:
        cart_item.quantity = 1

    cart_item.save()

    #  remove from wishlist
    Wishlist.objects.filter(user=request.user, product=product).delete()

    #  counts
    cart_count = Cart.objects.filter(user=request.user).count()

    return JsonResponse({
        "status": "moved",
        "cart_count": cart_count
    })
    
def calculate_cart_total(user):
    cart_items = Cart.objects.filter(user=user)

    subtotal = sum(item.total_price for item in cart_items)
    shipping = 3

    return subtotal, shipping, subtotal + shipping


@login_required
def cart_page(request):

    cart_items = Cart.objects.filter(user=request.user)

    subtotal, shipping, total = calculate_cart_total(request.user)

    context = {
        "cart_items": cart_items,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": total
    }

    return render(request, "cart.html", context)


def add_to_cart(request):
    if request.method == "POST":
        variant_id = request.POST.get("variant_id")
        quantity = int(request.POST.get("quantity"))

        variant = ProductVariant.objects.get(id=variant_id)

        cart_item, created = Cart.objects.get_or_create(
            user=request.user,
            variant=variant
        )

        if not created:
            cart_item.quantity += quantity
        else:
            cart_item.quantity = quantity

        cart_item.save()

    return redirect("store:cart_page")

def remove_cart_item(request, item_id):
    item = get_object_or_404(Cart, id=item_id, user=request.user)
    item.delete()
    return redirect('store:cart_page')

def update_cart_quantity(request, item_id):
    if request.method == "POST":
        quantity = int(request.POST.get("quantity"))

        item = get_object_or_404(Cart, id=item_id, user=request.user)
        item.quantity = quantity
        item.save()

    return redirect("store:cart_page")

def increase_cart_item(request, item_id):

    cart_item = get_object_or_404(Cart, id=item_id, user=request.user)

    stock = cart_item.variant.stock

    if cart_item.quantity < stock:
        cart_item.quantity += 1
        cart_item.save()

    return redirect("store:cart_page")

def decrease_cart_item(request, item_id):

    cart_item = get_object_or_404(Cart, id=item_id, user=request.user)

    if cart_item.quantity > 1:
        cart_item.quantity -= 1
        cart_item.save()
    else:
        cart_item.delete()

    return redirect("store:cart_page")

def update_cart_ajax(request, item_id, action):

    item = get_object_or_404(Cart, id=item_id, user=request.user)

    if action == "increase":
        if item.quantity < item.variant.stock:
            item.quantity += 1

    elif action == "decrease":
        if item.quantity > 1:
            item.quantity -= 1

    item.save()

    cart_items = Cart.objects.filter(user=request.user)
    subtotal = sum(i.total_price for i in cart_items)
    subtotal, shipping, total = calculate_cart_total(request.user)

    total = subtotal + shipping

    return JsonResponse({
        "quantity": item.quantity,
        "item_total": item.total_price,
        "subtotal": subtotal,
        "total": total
    })



@login_required
def ajax_add_to_cart(request):
    if request.method == "POST":
        variant_id = request.POST.get("variant_id")

        variant = ProductVariant.objects.get(id=variant_id)

        cart_item, created = Cart.objects.get_or_create(
            user=request.user,
            variant=variant
        )

        if not created:
            cart_item.quantity += 1
            cart_item.save()

        cart_items = Cart.objects.filter(user=request.user)

        cart_count = cart_items.count()
        subtotal = sum(item.total_price for item in cart_items)

        subtotal, shipping, total = calculate_cart_total(request.user)
        total = subtotal + shipping

        return JsonResponse({
            "success": True,
            "cart_count": cart_count,
            "subtotal": float(subtotal),
            "total": float(total)
        })
        
@login_required
def ajax_remove_cart(request):
    if request.method == "POST":
        item_id = request.POST.get("item_id")

        item = Cart.objects.get(id=item_id, user=request.user)
        item.delete()

        cart_items = Cart.objects.filter(user=request.user)

        cart_count = sum(i.quantity for i in cart_items)
        subtotal = sum(i.total_price for i in cart_items)

        subtotal, shipping, total = calculate_cart_total(request.user) # or your logic
        total = subtotal + shipping

        return JsonResponse({
            "success": True,
            "cart_count": cart_count,
            "subtotal": float(subtotal),
            "total": float(total)
        })
        
@login_required
def get_cart_data(request):
    cart_items = Cart.objects.filter(user=request.user)

    cart_count = cart_items.count()
    cart_total = sum(item.total_price for item in cart_items)

    return JsonResponse({
        "cart_count": cart_count,
        "cart_total": float(cart_total)
    })
    
    
@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).prefetch_related(
        "items__product",
        "items__variant__images"
    ).select_related('delivery').order_by("-created_at")

    return render(request, "orders.html", {
        "orders": orders
    })
    
@login_required
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related(
            "items__variant__images"
        ).select_related("delivery", "address", "user"),
        id=order_id,
        user=request.user
    )

    return render(request, "order_detail.html", {
        "order": order
    })
    


@login_required
def update_order_status(request, order_id):

    order = get_object_or_404(Order, id=order_id)
    user = request.user

    # ----------------------------
    # PERMISSION CHECK (KEEP SAME)
    # ----------------------------
    if user.is_superuser or user.is_staff:
        pass

    elif hasattr(user, "seller") and user.seller.status == "approved":

        seller = user.seller

        is_allowed = OrderItem.objects.filter(
            order=order,
            product__seller=seller
        ).exists()

        if not is_allowed:
            return HttpResponseForbidden("You cannot update this order.")

    else:
        return HttpResponseForbidden("Not allowed")

    # ----------------------------
    # UPDATE DELIVERY STATUS (FIX 🔥)
    # ----------------------------
# ----------------------------
# UPDATE DELIVERY STATUS
# ----------------------------
    new_status = request.POST.get("status")

    if new_status:
        delivery, created = Delivery.objects.get_or_create(order=order)

        delivery.status = new_status

        today = timezone.now().date()

        # 🔥 SMART DELIVERY DATE LOGIC
        if new_status == "ordered":
            delivery.estimated_delivery_date = today + timedelta(days=5)

        elif new_status == "packed":
            delivery.estimated_delivery_date = today + timedelta(days=4)

        elif new_status == "shipped":
            delivery.estimated_delivery_date = today + timedelta(days=3)

        elif new_status == "out_for_delivery":
            delivery.estimated_delivery_date = today + timedelta(days=1)

        elif new_status == "delivered":
            delivery.estimated_delivery_date = today
            delivery.delivered_at = timezone.now()   # optional but 🔥

        delivery.save()
    return redirect("store:admin_dashboard")

@login_required
def download_invoice(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="invoice_{order.id}.pdf"'

    doc = SimpleDocTemplate(response)
    styles = getSampleStyleSheet()

    elements = []

    # Title
    elements.append(Paragraph(f"Invoice - Order #{order.id}", styles["Title"]))
    elements.append(Spacer(1, 12))

    # Customer Info
    elements.append(Paragraph(f"Customer: {order.user.email}", styles["Normal"]))
    elements.append(Paragraph(f"Date: {order.created_at}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Address
    elements.append(Paragraph("Shipping Address:", styles["Heading3"]))
    elements.append(Paragraph(
        f"{order.address.first_name} {order.address.last_name}, "
        f"{order.address.address}, {order.address.city}, "
        f"{order.address.country}", styles["Normal"]
    ))
    elements.append(Spacer(1, 12))

    # Table Data
    data = [["Product", "Qty", "Price", "Total"]]

    for item in order.items.all():
        data.append([
            item.product.title,
            str(item.quantity),
            f"₹{item.price}",
            f"₹{item.total}"
        ])

    table = Table(data)
    table.setStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ])

    elements.append(table)
    elements.append(Spacer(1, 12))

    # Total
    elements.append(Paragraph(
        f"Total Amount: ₹{order.total_amount}", styles["Heading2"]
    ))

    doc.build(elements)
    return response


from .ai_api import search_product_rapidapi
from .ai_service import extract_electronics_data

from django.http import JsonResponse
from .ai_api import search_product_rapidapi
from .ai_service import extract_electronics_data, classify_product

def ai_autofill(request):

    text = request.GET.get("text")

    #  1. RapidAPI data
    api_data = search_product_rapidapi(text)

    #  2. Local AI extraction
    ai_data = extract_electronics_data(text)

    #  3. Category classification
    category_data = classify_product(text)

    final_data = {}

    if api_data:
        final_data.update(api_data)

    final_data.update(ai_data)

    #  Extract best category
    if "labels" in category_data:
        final_data["category"] = category_data["labels"][0]

    return JsonResponse(final_data)

@login_required
def become_seller(request):
    # check if already applied
    existing = Seller.objects.filter(account=request.user).first()
    if existing:
        return render(request, 'status.html', {'seller': existing})

    if request.method == 'POST':
        store_name = request.POST.get('store_name')

        Seller.objects.create(
            account=request.user,
            store_name=store_name,
            approved=False  # default
        )

        return redirect('store:seller_status')

    return render(request, 'become_seller.html')

@login_required
def seller_status(request):
    seller = Seller.objects.filter(account=request.user).first()
    return render(request, 'status.html', {'seller': seller})

from django.contrib.admin.views.decorators import staff_member_required

@staff_member_required
def approve_seller(request, seller_id):
    seller = get_object_or_404(Seller, id=seller_id)

    seller.status = 'approved'
    seller.approved = True
    seller.save()

    #  FIX: update user role
    user = seller.account
    user.role = 'seller'
    user.save()

    return redirect('store:seller_management')

@staff_member_required
def reject_seller(request, seller_id):
    seller = get_object_or_404(Seller, id=seller_id)
    seller.status = 'rejected'
    seller.approved = False   #  IMPORTANT
    seller.save()
    return redirect('store:seller_management')

@staff_member_required
def make_pending(request, seller_id):
    seller = get_object_or_404(Seller, id=seller_id)
    seller.status = 'pending'
    seller.save()
    return redirect('store:seller_management')

@staff_member_required
def seller_management(request):
    pending = Seller.objects.filter(status='pending')
    approved = Seller.objects.filter(status='approved')
    rejected = Seller.objects.filter(status='rejected')

    return render(request, 'seller_management.html', {
        'pending_sellers': pending,
        'approved_sellers': approved,
        'rejected_sellers': rejected,
    })

@staff_member_required
def pending_sellers(request):
    sellers = Seller.objects.filter(approved=False)
    return render(request, 'sellers_pending.html', {'sellers': sellers})

def seller_dashboard(request):
    seller = Seller.objects.filter(
        account=request.user,
        status='approved'   #  use status
    ).first()

    if not seller:
        return redirect('store:become_seller')

    return render(request, 'admin_dashboard.html')



import razorpay

# Razorpay client
client = razorpay.Client(
    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
)

def create_order(request):
    # get amount from form / cart / database
    amount_rupees = int(request.POST.get("amount"))  # ₹ from user/cart
    amount_paise = amount_rupees * 100               # convert to paise

    order = client.order.create({
        "amount": amount_paise,
        "currency": "INR",
        "payment_capture": "1"
    })

    return render(request, "payment.html", {
        "order": order,
        "razorpay_key": settings.RAZORPAY_KEY_ID
    })
    
@login_required
def checkout(request):
    user = request.user
    cart_items = Cart.objects.filter(user=user)
    print("METHOD:", request.method)

    if not cart_items.exists():
        return redirect("store:cart_page")

    #  ALWAYS calculate once
    subtotal, shipping, _ = calculate_cart_total(user)

    discount = 0
    applied_coupon = None
    final_total = subtotal + shipping

    addresses = Address.objects.filter(user=user)

    # ----------------------------
    # HANDLE POST
    # ----------------------------
    if request.method == "POST":

        payment_method = request.POST.get("payment_method")
        coupon_code = request.POST.get("coupon")

        if not payment_method:
            return render(request, "checkout.html", {
                "error": "Please select payment method",
                "cart_items": cart_items,
                "subtotal": subtotal,
                "addresses": addresses,
                "shipping": shipping,
                "total": final_total
            })

        # ----------------------------
        # APPLY COUPON
        # ----------------------------
        if coupon_code:
            result = apply_coupon(user, coupon_code, subtotal)

            if "error" in result:
                return render(request, "checkout.html", {
                    "error": result["error"],
                    "cart_items": cart_items,
                    "subtotal": subtotal,
                    "addresses": addresses,
                    "shipping": shipping,
                    "total": final_total
                })

            discount = result["discount"]
            applied_coupon = result["coupon"]

        #  FINAL TOTAL (ONLY HERE)
        final_total = subtotal - discount + shipping
        print("SUBTOTAL:", subtotal)
        print("DISCOUNT:", discount)
        print("SHIPPING:", shipping)
        print("FINAL TOTAL:", final_total)
        print("RAZORPAY AMOUNT:", int(final_total * 100))
        
        # ----------------------------
        # ADDRESS HANDLING
        # ----------------------------
        address_id = request.POST.get("address_id")
        first_name = request.POST.get("first_name")

        if address_id and not first_name:
            address = Address.objects.get(id=address_id, user=user)

        elif address_id and first_name:
            address = Address.objects.get(id=address_id, user=user)
            address.first_name = first_name
            address.last_name = request.POST.get("last_name")
            address.mobile = request.POST.get("mobile")
            address.email = request.POST.get("email")
            address.address = request.POST.get("address")
            address.city = request.POST.get("city")
            address.country = request.POST.get("country")
            address.postcode = request.POST.get("zipcode")
            address.save()

        elif not address_id and first_name:
            address = Address.objects.create(
                user=user,
                first_name=first_name,
                last_name=request.POST.get("last_name"),
                mobile=request.POST.get("mobile"),
                email=request.POST.get("email"),
                address=request.POST.get("address"),
                city=request.POST.get("city"),
                country=request.POST.get("country"),
                postcode=request.POST.get("zipcode"),
            )

        else:
            return render(request, "checkout.html", {
                "error": "Please select or fill address",
                "cart_items": cart_items,
                "subtotal": subtotal,
                "addresses": addresses,
                "shipping": shipping,
                "total": final_total
            })

        # ----------------------------
        # RAZORPAY PAYMENT
        # ----------------------------
        if payment_method == "razorpay":

            print("SUBTOTAL:", subtotal)
            print("DISCOUNT:", discount)
            print("SHIPPING:", shipping)
            print("FINAL TOTAL:", final_total)
            print("RAZORPAY AMOUNT:", int(final_total * 100))

            razorpay_order = client.order.create({
                "amount": int(final_total * 100),  #  correct
                "currency": "INR",
                "payment_capture": "1"
            })

            #  STORE EVERYTHING
            request.session["pending_address"] = address.id
            request.session["razorpay_order"] = razorpay_order
            request.session["final_total"] = float(final_total)
            request.session["open_razorpay"] = True 

            if applied_coupon:
                request.session["applied_coupon"] = applied_coupon.id

            request.session.modified = True

            return redirect("store:checkout")

        # ----------------------------
        # COD / OTHER PAYMENTS
        # ----------------------------
        order = Order.objects.create(
            user=user,
            address=address,
            payment_method=payment_method,
            total_amount=final_total  #  FIXED
        )


        #  CREATE ORDER ITEMS
        for item in cart_items:
            item_total = item.variant.price * item.quantity
            


            OrderItem.objects.create(
                order=order,
                product=item.variant.product,
                variant=item.variant,
                price=item.variant.price,
                quantity=item.quantity,
                total=item_total
            )
            Delivery.objects.create(
                order=order,
                tracking_id=str(uuid.uuid4())[:10],
                estimated_delivery_date=timezone.now().date() + timedelta(days=5)
            )

            # stock update
            item.variant.stock -= item.quantity
            item.variant.save()

            product = item.variant.product
            total_stock = sum(v.stock for v in product.variants.all())

            if total_stock <= 0:
                product.is_active = False
                product.save()

        cart_items.delete()

        #  SAVE COUPON
        if applied_coupon:
            CouponUsage.objects.create(
                user=user,
                coupon=applied_coupon
            )
            applied_coupon.used_count += 1
            applied_coupon.save()

        return redirect("store:order_success")

    # ----------------------------
    # HANDLE GET
    # ----------------------------
    razorpay_order = request.session.get("razorpay_order")
    open_razorpay = request.session.pop("open_razorpay", False)

    context = {
        "cart_items": cart_items,
        "subtotal": subtotal,
        "addresses": addresses,
        "razorpay_order": razorpay_order,
        "razorpay_key": settings.RAZORPAY_KEY_ID,
        "shipping": shipping,
        "total": final_total,
        "open_razorpay": open_razorpay
    }

    return render(request, "checkout.html", context)

@login_required
def payment_success(request):
    user = request.user

    address = Address.objects.get(id=request.session.get("pending_address"))
    cart_items = Cart.objects.filter(user=user)

    order = Order.objects.create(
        user=user,
        address=address,
        payment_method="razorpay",
        total_amount=0,
        payment_id=request.GET.get("payment_id")
    )
    Delivery.objects.create(
        order=order,
        tracking_id=str(uuid.uuid4())[:10],
        estimated_delivery_date=timezone.now().date() + timedelta(days=5)
    )

    total = 0
    for item in cart_items:
        item_total = item.variant.price * item.quantity
        total += item_total

        OrderItem.objects.create(
            order=order,
            product=item.variant.product,
            variant=item.variant,
            price=item.variant.price,
            quantity=item.quantity,
            total=item_total
        )

        item.variant.stock -= item.quantity
        item.variant.save()

        #  CHECK PRODUCT STOCK
        product = item.variant.product
        total_stock = sum(v.stock for v in product.variants.all())

        if total_stock <= 0:
            product.is_active = False
            product.save()

    order.total_amount = total
    order.save()
    cart_items.delete()
    
    coupon_id = request.session.get("applied_coupon")

    if coupon_id:
        coupon = Coupon.objects.get(id=coupon_id)

        CouponUsage.objects.create(user=user, coupon=coupon)

        coupon.used_count += 1
        coupon.save()

        request.session.pop("applied_coupon", None)
    
    # clear Razorpay session after success
    request.session.pop("razorpay_order", None)
    request.session.pop("pending_address", None)
    request.session.pop("razorpay_order_id", None)

    return redirect("store:order_success")
@login_required
def track_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    delivery = order.delivery

    steps = ['ordered', 'packed', 'shipped', 'out_for_delivery', 'delivered']
    current_index = steps.index(delivery.status)

    return render(request, 'track_order.html', {
        'order': order,
        'steps': steps,
        'current_index': current_index
    })

def order_success(request):
    order = Order.objects.filter(user=request.user).order_by('-id').first()
    return render(request, "order_success.html", {"order": order})


    

def search(request):
    query = request.GET.get("q")
    category = request.GET.get("category")

    products = Product.objects.none()
    message = ""

    #  If empty search
    if not query:
        message = "Please enter something to search 🔍"

    else:
        products = Product.objects.filter(is_active=True).filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(company__name__icontains=query) |
            Q(category__name__icontains=query) |
            Q(attributes__value__icontains=query) |
            Q(variants__attribute_values__value__icontains=query) |
            Q(variants__color__name__icontains=query)
        ).distinct()

        if category:
            products = products.filter(category_id=category)

        #  If no results found
        if not products.exists():
            message = "No products found 😔"

    context = {
        "products": products,
        "query": query,
        "message": message
    }

    return render(request, "search.html", context)

import string

def generate_coupon_code():
    return "SAVE" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))

from django.http import JsonResponse
from django.utils import timezone
from django.utils.timezone import make_aware, timedelta
import datetime

@login_required
def create_coupon(request):
    if not (request.user.is_superuser or hasattr(request.user, "seller")):
        return JsonResponse({"error": "Unauthorized"}, status=403)

    if request.method == "POST":
        code = request.POST.get("code") or generate_coupon_code()

        #  HANDLE DATES FIRST
        valid_from = timezone.now()
        valid_to_input = request.POST.get("valid_to")

        if valid_to_input:
            valid_to = make_aware(datetime.datetime.fromisoformat(valid_to_input))
        else:
            valid_to = timezone.now() + timezone.timedelta(days=7)

        #  NOW CREATE COUPON
        coupon = Coupon.objects.create(
            code=code,
            discount_type=request.POST.get("discount_type"),
            discount_value=request.POST.get("discount"),
            min_order_amount=request.POST.get("min_order"),
            valid_from=valid_from,
            valid_to=valid_to,
            max_usage=request.POST.get("max_usage"),
            seller=request.user.seller if hasattr(request.user, "seller") else None,
            created_by_admin=request.user.is_superuser
        )

        return JsonResponse({
            "success": True,
            "id": coupon.id,
            "code": coupon.code,
            "type": coupon.discount_type,
            "value": str(coupon.discount_value),
            "min_order": str(coupon.min_order_amount)
        })

    coupons = Coupon.objects.all().order_by("-id")
    return render(request, "create_coupon.html", {"coupons": coupons})

def apply_coupon(user, coupon_code, subtotal):
    try:
        coupon = Coupon.objects.get(code=coupon_code, is_active=True)
    except Coupon.DoesNotExist:
        return {"error": "Invalid coupon"}

    #  date check
    now = timezone.now()
    if not (coupon.valid_from <= now <= coupon.valid_to):
        return {"error": "Coupon expired"}

    #  min order
    if subtotal < coupon.min_order_amount:
        return {"error": "Minimum order not met"}

    #  global usage
    if coupon.used_count >= coupon.max_usage:
        return {"error": "Coupon usage limit reached"}

    #  one-time per user
    if CouponUsage.objects.filter(user=user, coupon=coupon).exists():
        return {"error": "You already used this coupon"}

    #  discount calculation
    if coupon.discount_type == "percentage":
        discount = subtotal * (coupon.discount_value / 100)
        discount = min(discount, subtotal)  #  prevent over-discount
    else:
        discount = coupon.discount_value

    return {
        "coupon": coupon,
        "discount": discount
    }
    
@login_required
def coupon_list(request):
    if not (request.user.is_superuser or hasattr(request.user, "seller")):
        return redirect("store:index")

    coupons = Coupon.objects.all().order_by("-id")

    return render(request, "coupon_list.html", {
        "coupons": coupons
    })
    
@login_required
def delete_coupon(request, id):
    coupon = Coupon.objects.get(id=id)

    if request.user.is_superuser or coupon.seller == getattr(request.user, "seller", None):
        coupon.delete()

    return redirect("store:coupon_list")

@login_required
def apply_coupon_ajax(request):
    data = json.loads(request.body)
    code = data.get("code")

    cart_items = Cart.objects.filter(user=request.user)
    subtotal = sum(item.total_price for item in cart_items)

    result = apply_coupon(request.user, code, subtotal)

    if "error" in result:
        return JsonResponse({"error": result["error"]})

    discount = result["discount"]
    final_total = subtotal - discount

    return JsonResponse({
        "code": code,
        "discount": float(discount),
        "final_total": float(final_total)
    })


def admin_only(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            return HttpResponseForbidden("Only admin can access this page")
        return view_func(request, *args, **kwargs)
    return wrapper


# ==========================================
# CATEGORY + ATTRIBUTE (MASTER PAGE)
# ==========================================

@login_required
@admin_only
def category_attribute(request):

    # CATEGORY CREATE / UPDATE
    if request.method == "POST" and request.POST.get("type") == "category":
        cat_id = request.POST.get("id")
        name = request.POST.get("name")
        parent_id = request.POST.get("parent")

        parent = Category.objects.filter(id=parent_id).first() if parent_id else None

        if cat_id:
            category = get_object_or_404(Category, id=cat_id)
            category.name = name
            category.parent = parent
            category.save()
        else:
            Category.objects.create(name=name, parent=parent)

        return redirect('store:category_attribute')


    # ATTRIBUTE CREATE / UPDATE
    if request.method == "POST" and request.POST.get("type") == "attribute":
        attr_id = request.POST.get("id")
        name = request.POST.get("name")

        if attr_id:
            attribute = get_object_or_404(Attribute, id=attr_id)
            attribute.name = name
            attribute.save()
        else:
            Attribute.objects.create(name=name)

        return redirect('store:category_attribute')

    categories = Category.objects.all()
    attributes = Attribute.objects.all()

    return render(request, 'category_attribute.html', {
        'categories': categories,
        'attributes': attributes
    })


@login_required
@admin_only
def delete_category(request, pk):
    Category.objects.filter(id=pk).delete()
    return redirect('store:category_attribute')

\
@login_required
@admin_only
def delete_attribute(request, pk):
    Attribute.objects.filter(id=pk).delete()
    return redirect('store:category_attribute')


@login_required
@admin_only
def ca_attribute(request):

    if request.method == "POST":
        ca_id = request.POST.get("id")
        category_id = request.POST.get("category")
        attribute_id = request.POST.get("attribute")

        if ca_id:
            obj = get_object_or_404(CategoryAttribute, id=ca_id)
            obj.category_id = category_id
            obj.attribute_id = attribute_id
            obj.save()
        else:
            CategoryAttribute.objects.get_or_create(
                category_id=category_id,
                attribute_id=attribute_id
            )

        return redirect('store:ca_attribute')


    data = CategoryAttribute.objects.select_related('category', 'attribute')
    categories = Category.objects.all()
    attributes = Attribute.objects.all()

    return render(request, 'ca_attribute.html', {
        'data': data,
        'categories': categories,
        'attributes': attributes
    })

@login_required
@admin_only
def delete_ca_attribute(request, pk):
    CategoryAttribute.objects.filter(id=pk).delete()
    return redirect('store:ca_attribute')


