from decimal import Decimal

from django import forms
from django.contrib import admin, messages
from django.contrib.admin import SimpleListFilter
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Exists, Min, OuterRef, Q, Sum
from django.utils.html import format_html

from .models import LOW_STOCK_THRESHOLD, Category, Order, OrderItem, Product, ProductVariant
from .pricing import delivery_fee_for


def _refresh_order_totals(order):
    subtotal = sum(
        (item.line_total for item in OrderItem.objects.filter(order=order)),
        Decimal("0.00"),
    )
    order.subtotal = subtotal
    order.delivery_fee = delivery_fee_for(subtotal)
    order.total = subtotal + order.delivery_fee
    order.save(update_fields=("subtotal", "delivery_fee", "total"))


def _restock_order_items(items):
    items = list(items)
    if not items:
        return

    variant_query = Q()
    for item in items:
        variant_query |= Q(product_id=item.product_id, name=item.variant_name)

    variants = {
        (variant.product_id, variant.name): variant
        for variant in ProductVariant.objects.select_for_update().filter(variant_query)
    }
    for item in items:
        variant = variants.get((item.product_id, item.variant_name))
        if variant is None:
            raise ValidationError(
                f"Cannot restock {item.product.name} ({item.variant_name}): its variant no longer exists."
            )
        variant.stock += item.quantity

    for variant in variants.values():
        variant.save(update_fields=("stock",))


class OrderItemAdminForm(forms.ModelForm):
    variant = forms.ModelChoiceField(
        queryset=ProductVariant.objects.none(),
        label="Product variant",
    )
    quantity = forms.IntegerField(min_value=1)

    class Meta:
        model = OrderItem
        fields = ("order", "quantity")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pending_orders = Order.objects.filter(status=Order.Status.PENDING)
        variants = ProductVariant.objects.filter(is_active=True)

        if self.instance.pk:
            current_order = Order.objects.filter(pk=self.instance.order_id)
            self.fields["order"].queryset = pending_orders | current_order
            current_variant = ProductVariant.objects.filter(
                product_id=self.instance.product_id,
                name=self.instance.variant_name,
            ).first()
            if current_variant:
                variants = ProductVariant.objects.filter(
                    Q(is_active=True) | Q(pk=current_variant.pk)
                )
                self.initial["variant"] = current_variant.pk
        else:
            self.fields["order"].queryset = pending_orders

        self.fields["variant"].queryset = variants.select_related("product").order_by(
            "product__name", "price"
        )

    def clean(self):
        cleaned_data = super().clean()
        order = cleaned_data.get("order")
        variant = cleaned_data.get("variant")
        quantity = cleaned_data.get("quantity")

        if order and order.status != Order.Status.PENDING:
            self.add_error("order", "Order items can only be changed while an order is Pending.")
        if self.instance.pk:
            old_order = Order.objects.filter(pk=self.instance.order_id).first()
            if old_order and old_order.status != Order.Status.PENDING:
                self.add_error("order", "Order items can only be changed while an order is Pending.")

        if variant and quantity:
            available = variant.stock
            if self.instance.pk:
                old_variant = ProductVariant.objects.filter(
                    product_id=self.instance.product_id,
                    name=self.instance.variant_name,
                ).first()
                if old_variant is None:
                    self.add_error(
                        "variant",
                        "The original variant is missing; repair the product inventory before editing this order.",
                    )
                elif old_variant.pk == variant.pk:
                    available += self.instance.quantity
            if quantity > available:
                self.add_error("quantity", f"Only {available} units are available.")

        return cleaned_data

    def save(self, commit=True):
        item = super().save(commit=False)
        variant = self.cleaned_data["variant"]
        old_variant = None
        if self.instance.pk:
            old_variant = ProductVariant.objects.filter(
                product_id=self.instance.product_id,
                name=self.instance.variant_name,
            ).first()

        item.product = variant.product
        item.variant_name = variant.name
        if old_variant is None or old_variant.pk != variant.pk:
            item.unit_price = variant.price

        if commit:
            item.save()
            self.save_m2m()
        return item


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("image_preview", "name", "telugu_name", "product_count", "sort_order")
    list_editable = ("sort_order",)
    list_per_page = 25
    ordering = ("sort_order", "name")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "telugu_name", "description")
    readonly_fields = ("image_preview",)
    fields = ("name", "telugu_name", "slug", "description", "image_url", "image_preview", "sort_order")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(product_count_value=Count("products"))

    @admin.display(description="Image")
    def image_preview(self, obj):
        if obj is None or not obj.image_url:
            return "No image"
        return format_html(
            '<img src="{}" alt="" width="58" height="42" '
            'style="object-fit:cover;border-radius:6px" loading="lazy">',
            obj.image_url,
        )

    @admin.display(description="Products", ordering="product_count_value")
    def product_count(self, obj):
        return obj.product_count_value


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    can_delete = False
    fields = ("name", "price", "stock", "is_active")
    show_change_link = True


class ProductAvailabilityFilter(SimpleListFilter):
    title = "availability"
    parameter_name = "availability"

    def lookups(self, request, model_admin):
        return (
            ("in_stock", "In stock"),
            ("low_stock", "Low stock"),
            ("out_of_stock", "Out of stock"),
            ("unavailable", "Unavailable"),
        )

    def queryset(self, request, queryset):
        active_variants = ProductVariant.objects.filter(
            product_id=OuterRef("pk"),
            is_active=True,
        )
        stocked_variants = active_variants.filter(stock__gt=0)
        well_stocked_variants = active_variants.filter(stock__gt=LOW_STOCK_THRESHOLD)

        if self.value() == "in_stock":
            return queryset.filter(is_active=True).filter(Exists(well_stocked_variants))
        if self.value() == "low_stock":
            return queryset.filter(is_active=True).filter(
                Exists(stocked_variants),
                ~Exists(well_stocked_variants),
            )
        if self.value() == "out_of_stock":
            return queryset.filter(is_active=True).filter(
                Exists(active_variants),
                ~Exists(stocked_variants),
            )
        if self.value() == "unavailable":
            return queryset.filter(Q(is_active=False) | ~Exists(active_variants))
        return queryset


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "image_preview",
        "name",
        "category",
        "starting_price",
        "availability",
        "active_stock",
        "badge",
        "is_featured",
        "is_active",
    )
    list_display_links = ("image_preview", "name")
    list_editable = ("is_featured", "is_active")
    list_filter = ("category", "is_featured", "is_active", "badge", ProductAvailabilityFilter)
    list_per_page = 25
    list_select_related = ("category",)
    ordering = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "telugu_name", "description", "category__name")
    readonly_fields = ("image_preview", "created_at")
    fieldsets = (
        ("Product", {"fields": ("name", "telugu_name", "slug", "category", "description")}),
        ("Storefront", {"fields": ("image_url", "image_preview", "badge", "is_featured", "is_active")}),
        ("Record", {"fields": ("created_at",)}),
    )
    inlines = (ProductVariantInline,)
    actions = ("mark_available", "mark_unavailable")

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                active_min_price=Min("variants__price", filter=Q(variants__is_active=True)),
                active_stock_total=Sum("variants__stock", filter=Q(variants__is_active=True)),
            )
            .prefetch_related("variants")
        )

    @admin.display(description="Image")
    def image_preview(self, obj):
        if obj is None or not obj.image_url:
            return "No image"
        return format_html(
            '<img src="{}" alt="" width="58" height="46" '
            'style="object-fit:cover;border-radius:6px" loading="lazy">',
            obj.image_url,
        )

    @admin.display(description="From price", ordering="active_min_price")
    def starting_price(self, obj):
        if obj.active_min_price is None:
            return "No variants"
        return f"₹{obj.active_min_price}"

    @admin.display(description="Availability")
    def availability(self, obj):
        return obj.availability_status

    @admin.display(description="Active stock", ordering="active_stock_total")
    def active_stock(self, obj):
        return obj.active_stock_total or 0

    @admin.action(description="Mark selected products available")
    def mark_available(self, request, queryset):
        queryset.update(is_active=True)

    @admin.action(description="Mark selected products unavailable")
    def mark_unavailable(self, request, queryset):
        queryset.update(is_active=False)


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("product", "category", "name", "price", "stock", "is_active")
    list_filter = ("is_active", "product__category")
    list_editable = ("price", "stock", "is_active")
    list_per_page = 50
    list_select_related = ("product", "product__category")
    search_fields = ("product__name", "product__telugu_name", "name")
    autocomplete_fields = ("product",)
    actions = ("delete_unreferenced_variants",)

    @admin.display(description="Category", ordering="product__category__name")
    def category(self, obj):
        return obj.product.category

    def has_delete_permission(self, request, obj=None):
        if obj and OrderItem.objects.filter(product_id=obj.product_id, variant_name=obj.name).exists():
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Delete selected variants not used by orders")
    def delete_unreferenced_variants(self, request, queryset):
        removable_ids = []
        protected_count = 0
        for variant in queryset:
            referenced = OrderItem.objects.filter(
                product_id=variant.product_id,
                variant_name=variant.name,
            ).exists()
            if referenced:
                protected_count += 1
            else:
                removable_ids.append(variant.pk)
        if removable_ids:
            self.delete_queryset(request, ProductVariant.objects.filter(pk__in=removable_ids))
            self.message_user(request, f"Deleted {len(removable_ids)} variant(s).", messages.SUCCESS)
        if protected_count:
            self.message_user(
                request,
                f"Kept {protected_count} variant(s) referenced by order history.",
                messages.WARNING,
            )

    def delete_queryset(self, request, queryset):
        if any(
            OrderItem.objects.filter(product_id=variant.product_id, variant_name=variant.name).exists()
            for variant in queryset
        ):
            raise PermissionDenied("Variants referenced by order history cannot be deleted.")
        super().delete_queryset(request, queryset)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ("product", "variant_name", "quantity", "unit_price", "line_total")
    readonly_fields = fields
    can_delete = False
    show_change_link = True


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "short_reference",
        "full_name",
        "phone",
        "village",
        "total",
        "payment_method",
        "payment_status",
        "status",
        "created_at",
    )
    list_filter = ("status", "payment_method", "payment_status", "created_at", "district")
    list_editable = ("status", "payment_status")
    list_per_page = 30
    list_select_related = ("user",)
    date_hierarchy = "created_at"
    search_fields = ("reference", "full_name", "phone", "village", "district", "user__username")
    readonly_fields = ("reference", "subtotal", "delivery_fee", "total", "created_at")
    fieldsets = (
        ("Order", {"fields": ("reference", "user", "status", "payment_method", "payment_status", "created_at")}),
        ("Delivery", {"fields": ("full_name", "phone", "address", "village", "district", "pincode")}),
        ("Totals", {"fields": ("subtotal", "delivery_fee", "total")}),
    )
    inlines = (OrderItemInline,)
    actions = ("delete_pending_orders",)

    @admin.display(description="Order ID", ordering="reference")
    def short_reference(self, obj):
        return str(obj.reference).split("-")[0].upper()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.subtotal = Decimal("0.00")
            obj.delivery_fee = Decimal("0.00")
            obj.total = Decimal("0.00")
            if obj.payment_method == Order.PaymentMethod.UPI:
                obj.payment_status = Order.PaymentStatus.PENDING
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status != Order.Status.PENDING:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Delete selected Pending orders and restock their items")
    def delete_pending_orders(self, request, queryset):
        pending_orders = queryset.filter(status=Order.Status.PENDING)
        skipped_count = queryset.exclude(status=Order.Status.PENDING).count()
        deleted_count = pending_orders.count()
        if deleted_count:
            self.delete_queryset(request, pending_orders)
            self.message_user(
                request,
                f"Deleted {deleted_count} Pending order(s) and returned their items to stock.",
                messages.SUCCESS,
            )
        if skipped_count:
            self.message_user(
                request,
                f"Kept {skipped_count} non-Pending order(s) to preserve order history.",
                messages.WARNING,
            )

    @transaction.atomic
    def delete_model(self, request, obj):
        self.delete_queryset(request, Order.objects.filter(pk=obj.pk))

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        orders = list(
            Order.objects.select_for_update()
            .filter(pk__in=queryset.values_list("pk", flat=True))
            .order_by("pk")
        )
        if any(order.status != Order.Status.PENDING for order in orders):
            raise PermissionDenied("Only Pending orders can be deleted.")
        order_ids = [order.pk for order in orders]
        items = OrderItem.objects.select_for_update().filter(order_id__in=order_ids).select_related("product")
        _restock_order_items(items)
        Order.objects.filter(pk__in=order_ids).delete()


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    form = OrderItemAdminForm
    list_display = ("order", "product", "variant_name", "quantity", "unit_price", "line_total")
    list_filter = ("order__status", "product__category")
    list_per_page = 50
    list_select_related = ("order", "product", "product__category")
    search_fields = ("order__reference", "product__name", "product__telugu_name", "variant_name")
    fields = ("order", "variant", "quantity", "line_total")
    readonly_fields = ("line_total",)
    actions = ("delete_pending_items",)

    @admin.display(description="Line total")
    def line_total(self, obj):
        if obj is None or obj.quantity is None or obj.unit_price is None:
            return "Calculated on save"
        return obj.line_total

    def has_change_permission(self, request, obj=None):
        if obj and obj.order.status != Order.Status.PENDING:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.order.status != Order.Status.PENDING:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Delete selected Pending order items and restock them")
    def delete_pending_items(self, request, queryset):
        pending_items = queryset.filter(order__status=Order.Status.PENDING)
        skipped_count = queryset.exclude(order__status=Order.Status.PENDING).count()
        deleted_count = pending_items.count()
        if deleted_count:
            self.delete_queryset(request, pending_items)
            self.message_user(
                request,
                f"Deleted {deleted_count} Pending order item(s) and returned them to stock.",
                messages.SUCCESS,
            )
        if skipped_count:
            self.message_user(
                request,
                f"Kept {skipped_count} item(s) belonging to non-Pending orders.",
                messages.WARNING,
            )

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        old_item = None
        if change:
            old_item = OrderItem.objects.select_for_update().get(pk=obj.pk)

        order_ids = {obj.order_id}
        if old_item:
            order_ids.add(old_item.order_id)
        orders = {
            order.pk: order
            for order in Order.objects.select_for_update().filter(pk__in=order_ids).order_by("pk")
        }
        if any(order.status != Order.Status.PENDING for order in orders.values()):
            raise ValidationError("Order items can only be changed while an order is Pending.")

        selected_variant = form.cleaned_data["variant"]
        variant_query = Q(pk=selected_variant.pk)
        if old_item:
            variant_query |= Q(product_id=old_item.product_id, name=old_item.variant_name)
        variants = {
            variant.pk: variant
            for variant in ProductVariant.objects.select_for_update()
            .filter(variant_query)
            .order_by("pk")
        }
        new_variant = variants.get(selected_variant.pk)
        old_variant = None
        if old_item:
            old_variant = next(
                (
                    variant
                    for variant in variants.values()
                    if variant.product_id == old_item.product_id and variant.name == old_item.variant_name
                ),
                None,
            )
            if old_variant is None:
                raise ValidationError("The original product variant no longer exists.")

        if new_variant is None:
            raise ValidationError("The selected product variant is no longer available.")
        if old_variant and old_variant.pk == new_variant.pk:
            available = new_variant.stock + old_item.quantity
            if obj.quantity > available:
                raise ValidationError(f"Only {available} units are available.")
            new_variant.stock += old_item.quantity - obj.quantity
            new_variant.save(update_fields=("stock",))
        else:
            if new_variant.stock < obj.quantity:
                raise ValidationError(f"Only {new_variant.stock} units are available.")
            if old_variant:
                old_variant.stock += old_item.quantity
                old_variant.save(update_fields=("stock",))
            new_variant.stock -= obj.quantity
            new_variant.save(update_fields=("stock",))

        super().save_model(request, obj, form, change)
        for order in orders.values():
            _refresh_order_totals(order)

    @transaction.atomic
    def delete_model(self, request, obj):
        self.delete_queryset(request, OrderItem.objects.filter(pk=obj.pk))

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        items = list(
            OrderItem.objects.select_for_update()
            .filter(pk__in=queryset.values_list("pk", flat=True))
            .select_related("order", "product")
        )
        if any(item.order.status != Order.Status.PENDING for item in items):
            raise PermissionDenied("Only items from Pending orders can be deleted.")
        order_ids = {item.order_id for item in items}
        orders = list(
            Order.objects.select_for_update().filter(pk__in=order_ids).order_by("pk")
        )
        _restock_order_items(items)
        OrderItem.objects.filter(pk__in=[item.pk for item in items]).delete()
        for order in orders:
            _refresh_order_totals(order)


admin.site.site_header = "మన ఊరి సరుకులు · Mana Ouri Sarukulu"
admin.site.site_title = "Mana Ouri Sarukulu Admin"
admin.site.index_title = "Store management"
admin.site.index_template = "admin/index.html"
admin.site.empty_value_display = "—"
