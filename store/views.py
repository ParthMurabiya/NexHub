from django.shortcuts import redirect, render

from store.models import *

# Create your views here.
def index(request):
    products = Product.objects.all()
    categories = Category.objects.filter(parent__isnull=True)
    context={
             "categories": categories,
             "products": products,}
    return render(request, "index.html",context)

def admin_panel(request):
    return render(request, "admin.html")

def shop(request):
    companies = Company.objects.all()
    categories = Category.objects.filter(parent__isnull=True)
    products = Product.objects.all()
    context={
             "categories": categories,
             "products": products,
             "companies": companies,}
    return render(request, "shop.html",  context)

def cart(request):
    return render(request, "cart.html")

def bestseller(request):
    return render(request, "bestseller.html")

def single(request):
    return render(request, "single.html")

def shop_detail(request):
    return render(request, "shop-detail.html")

def checkout(request):
    return render(request, "checkout.html")

def contact(request):
    return render(request, "contact.html")

def er404(request):
    return render(request, "404.html")

from django.shortcuts import get_object_or_404

from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth.decorators import login_required

@login_required
def add_product_step1(request):

    # 🔹 If Admin
    if request.user.is_superuser:
        seller = None
        categories = Category.objects.all()
        companies = Company.objects.all()   # admin can see all

    else:
        # 🔹 Normal Seller
        seller = get_object_or_404(Seller, account=request.user)
        categories = Category.objects.all()
        companies = Company.objects.filter(seller=seller)

    if request.method == "POST":
        title = request.POST.get('title')
        description = request.POST.get('description')
        category_id = request.POST.get('category')
        company_id = request.POST.get('company')

        category = get_object_or_404(Category, id=category_id)

        if request.user.is_superuser:
            company = get_object_or_404(Company, id=company_id)
            seller = company.seller   # automatically assign correct seller
        else:
            company = get_object_or_404(Company, id=company_id, seller=seller)

        product = Product.objects.create(
            seller=seller,
            category=category,
            title=title,
            description=description,
            company=company
        )

        request.session['product_id'] = product.id
        return redirect('store:add_product_step2')

    return render(request, "add_product_step1.html", {
        "categories": categories,
        "companies": companies,
    })


def add_product_step2(request):

    product_id = request.session.get('product_id')

    if not product_id:
        return redirect('store:add_product_step1')

    product = Product.objects.get(id=product_id)

    category_attributes = CategoryAttribute.objects.filter(
        category=product.category
    ).select_related('attribute')

    attributes = [ca.attribute for ca in category_attributes]

    if request.method == "POST":
        price = request.POST.get('price')
        stock = request.POST.get('stock')

        variant = ProductVariant.objects.create(
            product=product,
            price=price,
            stock=stock
        )

        # Save only category attributes
        for attribute in attributes:
            value = request.POST.get(f'attribute_{attribute.id}')
            if value:
                VariantAttributeValue.objects.create(
                    variant=variant,
                    attribute=attribute,
                    value=value
                )

        request.session['variant_id'] = variant.id

        return redirect('store:add_product_step3')

    return render(request, "add_product_step2.html", {
        "product": product,
        "attributes": attributes
    })


def add_product_step3(request):

    variant_id = request.session.get('variant_id')

    if not variant_id:
        return redirect('store:add_product_step1')

    variant = ProductVariant.objects.get(id=variant_id)

    if request.method == "POST":
        images = request.FILES.getlist('images')

        for image in images:
            ProductImage.objects.create(
                variant=variant,
                image=image
            )

        return redirect('store:index')

    return render(request, "add_product_step3.html", {
        "variant": variant
    })
