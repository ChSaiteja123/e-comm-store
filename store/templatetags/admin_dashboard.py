from django import template
from django.db.models import Exists, OuterRef

from store.models import LOW_STOCK_THRESHOLD, Order, Product, ProductVariant


register = template.Library()


@register.simple_tag(takes_context=True)
def store_dashboard_data(context):
    request = context["request"]
    user = request.user
    can_view_products = user.has_perm("store.view_product")
    can_view_orders = user.has_perm("store.view_order")
    dashboard = {
        "can_view_products": can_view_products,
        "can_view_orders": can_view_orders,
    }

    if can_view_products:
        active_products = Product.objects.filter(is_active=True)
        active_variants = ProductVariant.objects.filter(
            product_id=OuterRef("pk"),
            is_active=True,
        )
        stocked_variants = active_variants.filter(stock__gt=0)
        well_stocked_variants = active_variants.filter(stock__gt=LOW_STOCK_THRESHOLD)
        dashboard.update(
            {
                "product_count": Product.objects.count(),
                "active_product_count": active_products.count(),
                "low_stock_count": active_products.filter(Exists(stocked_variants))
                .filter(~Exists(well_stocked_variants))
                .count(),
                "out_of_stock_count": active_products.filter(Exists(active_variants))
                .filter(~Exists(stocked_variants))
                .count(),
            }
        )

    if can_view_orders:
        dashboard.update(
            {
                "pending_order_count": Order.objects.filter(status=Order.Status.PENDING).count(),
                "pending_payment_count": Order.objects.filter(
                    payment_status=Order.PaymentStatus.PENDING
                ).count(),
                "failed_payment_count": Order.objects.filter(
                    payment_status=Order.PaymentStatus.FAILED
                ).count(),
                "recent_orders": Order.objects.order_by("-created_at")[:6],
            }
        )

    return dashboard
