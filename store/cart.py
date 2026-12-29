from decimal import Decimal

from .models import ProductVariant

CART_SESSION_KEY = "mana_store_cart"


def get_cart(request):
    stored = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(stored, dict):
        return {}
    cart = {}
    for variant_id, stored_quantity in stored.items():
        try:
            normalized_id = str(int(variant_id))
            if isinstance(stored_quantity, dict):
                stored_quantity = stored_quantity.get("quantity")
            normalized_quantity = int(stored_quantity)
        except (TypeError, ValueError):
            continue
        if normalized_quantity > 0:
            cart[normalized_id] = {"quantity": min(normalized_quantity, 99)}
    return cart


def cart_details(request):
    cart = get_cart(request)
    variants = ProductVariant.objects.filter(
        id__in=cart.keys(),
        is_active=True,
        product__is_active=True,
    ).select_related("product", "product__category")
    items = []
    subtotal = Decimal("0.00")
    for variant in variants:
        quantity = cart[str(variant.pk)]["quantity"]
        line_total = variant.price * quantity
        subtotal += line_total
        items.append(
            {
                "variant": variant,
                "product": variant.product,
                "quantity": quantity,
                "line_total": line_total,
            }
        )
    return items, subtotal


def add_to_cart(request, variant_id, quantity):
    variant = ProductVariant.objects.select_related("product").get(
        pk=variant_id,
        is_active=True,
        product__is_active=True,
    )
    if quantity < 1:
        raise ValueError("Choose a quantity of at least one.")
    if variant.stock < 1:
        raise ValueError("This variant is currently out of stock.")
    cart = get_cart(request)
    key = str(variant.pk)
    cart[key] = {"quantity": min(cart.get(key, {}).get("quantity", 0) + quantity, variant.stock, 99)}
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return variant
