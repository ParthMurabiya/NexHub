from store.models import Cart


def cart_data(request):
    if request.user.is_authenticated:
        cart_items = Cart.objects.filter(user=request.user)

        cart_count = cart_items.count()  # ✅ FIXED
        cart_total = sum(item.total_price for item in cart_items)
    else:
        cart_count = 0
        cart_total = 0

    return {
        "cart_count": cart_count,
        "cart_total": cart_total,
    }
from .models import Wishlist

def global_data(request):
    if request.user.is_authenticated:
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
    else:
        wishlist_count = 0

    return {
        "wishlist_count": wishlist_count
    }