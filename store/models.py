from django.db import models
from login.models import Account,TimeStampedModel
from django.conf import settings
from django.conf import settings
from django.db.models import Min, Max

class Seller(TimeStampedModel):
    account = models.OneToOneField(Account, on_delete=models.CASCADE)
    store_name = models.CharField(max_length=200)
    approved = models.BooleanField(default=False)
    status = models.CharField(max_length=20, default='pending')

    def __str__(self):
        
        return self.store_name


class Company(TimeStampedModel):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(
        upload_to='brand_logos/',
        blank=True,
        null=True
    )

    approved = models.BooleanField(default=True)  # optional
    created_by = models.ForeignKey(
        Seller,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_brands"
    )

    def __str__(self):
        return self.name

    
class Category(TimeStampedModel):
    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, null=True, blank=True
    )

    def __str__(self):
        return self.name
    
class Attribute(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class CategoryAttribute(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('category', 'attribute')

    def __str__(self):
        return f"{self.category} - {self.attribute}"
    

from django.core.validators import RegexValidator

hex_validator = RegexValidator(
    regex=r'^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$',
    message="Enter valid hex color like #FFFFFF or #FFF"
)

class Color(models.Model):
    name = models.CharField(max_length=50)   # Custom name (e.g. Ocean Blue)
    hex_code = models.CharField(
        max_length=7,
        unique=True,
        validators=[hex_validator]
    )

    created_by = models.ForeignKey(
        Seller,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.name} ({self.hex_code})"


class Product(TimeStampedModel):
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
    category = models.ForeignKey(
    Category,
    on_delete=models.CASCADE,
    related_name="products"   
)
    title = models.CharField(max_length=200)
    description = models.TextField()
    company = models.ForeignKey(
    Company,
    on_delete=models.PROTECT,   
    related_name="products"
)
    is_active = models.BooleanField(default=True)
   

    @property
    def in_stock(self):
        return self.variants.filter(stock__gt=0).exists()

    @property
    def first_available_variant(self):
        return self.variants.filter(stock__gt=0).first() or self.variants.first()
    


    @property
    def price_range(self):
        prices = self.variants.aggregate(
            min_price=Min('price'),
            max_price=Max('price')
        )
        return prices

    def __str__(self):
        return self.title
    
class ProductAttributeValue(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="attributes")
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE)
    value = models.CharField(max_length=255)

    class Meta:
        unique_together = ('product', 'attribute')

    def __str__(self):
        return f"{self.attribute}: {self.value}"

class ProductVariant(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField()
    color = models.ForeignKey(
        Color,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.product.title} variant"

class VariantAttributeValue(models.Model):
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="attribute_values"   # ✅ ADD THIS
    )
    attribute = models.ForeignKey(
        Attribute,
        on_delete=models.CASCADE
    )


    value = models.CharField(max_length=255)
    
    
    def __str__(self):
        return f"{self.attribute}: {self.value}"
        
class ProductImage(TimeStampedModel):
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="images"
    )
    image = models.ImageField(upload_to='product_images/')
    is_primary = models.BooleanField(default=False)

class AttributeRequest(TimeStampedModel):
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    reason = models.TextField()
    approved = models.BooleanField(default=False)
  

    def __str__(self):
        return self.name
    
from django.contrib.auth.models import User

class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')  # prevent duplicate

class Cart(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_price(self):
        return self.variant.price * self.quantity

    def __str__(self):
        return f"{self.user.email} - {self.variant.product.title}"
    
class Address(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15)
    email = models.EmailField()

    address = models.TextField()
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    postcode = models.CharField(max_length=10)

    def __str__(self):
        return self.first_name 
    
class Order(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    address = models.ForeignKey(Address, on_delete=models.CASCADE)

    payment_method = models.CharField(max_length=50)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50, default="pending",null=True,blank=True)  # ✅ SIMPLE
    created_at = models.DateTimeField(auto_now_add=True)
    payment_id = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"Order {self.id}"
    
class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items"   # ✅ ADD THIS
    )

    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True)

    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.IntegerField()
    total = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.product.title
    


User = settings.AUTH_USER_MODEL

class Coupon(models.Model):
    code = models.CharField(max_length=50, unique=True)
    
    DISCOUNT_TYPE = (
        ("percentage", "Percentage"),
        ("fixed", "Fixed Amount"),
    )
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_TYPE)
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)

    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()

    max_usage = models.PositiveIntegerField(default=1)  # global usage
    used_count = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    created_by_admin = models.BooleanField(default=False)
    seller = models.ForeignKey("Seller", null=True, blank=True, on_delete=models.CASCADE)

    def __str__(self):
        return self.code


class CouponUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE)

    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "coupon")  # ✅ one-time use
        
class Delivery(models.Model):
    STATUS_CHOICES = [
        ('ordered', 'Ordered'),
        ('packed', 'Packed'),
        ('shipped', 'Shipped'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
    ]

    order = models.OneToOneField('Order', on_delete=models.CASCADE, related_name='delivery')
    
    tracking_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ordered')

    courier_name = models.CharField(max_length=100, blank=True, null=True)
    estimated_delivery_date = models.DateField(blank=True, null=True)
    delivered_at = models.DateTimeField(blank=True, null=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Delivery for Order #{self.order.id}"