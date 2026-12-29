from .cart import get_cart
from .models import Category


def cart_summary(request):
    cart = get_cart(request)
    return {
        "cart_item_count": sum(item["quantity"] for item in cart.values()),
        "nav_categories": Category.objects.all(),
    }
