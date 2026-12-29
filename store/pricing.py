from decimal import Decimal


FREE_DELIVERY_THRESHOLD = Decimal("499.00")
DELIVERY_FEE = Decimal("40.00")


def delivery_fee_for(subtotal):
    if subtotal > 0 and subtotal < FREE_DELIVERY_THRESHOLD:
        return DELIVERY_FEE
    return Decimal("0.00")
