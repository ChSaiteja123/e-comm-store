import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


LOW_STOCK_THRESHOLD = 5


class Category(models.Model):
    name = models.CharField(max_length=100)
    telugu_name = models.CharField(max_length=150, blank=True)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=160)
    telugu_name = models.CharField(max_length=200, blank=True)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    badge = models.CharField(max_length=40, default="Village fresh")
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def starting_price(self):
        variant = self.variants.filter(is_active=True).order_by("price").first()
        return variant.price if variant else None

    @property
    def has_active_variants(self):
        return any(variant.is_active for variant in self.variants.all())

    @property
    def availability_status(self):
        if not self.is_active:
            return "Unavailable"
        variants = [variant for variant in self.variants.all() if variant.is_active]
        if not variants:
            return "Unavailable"
        stocked_variants = [variant for variant in variants if variant.stock > 0]
        if not stocked_variants:
            return "Out of stock"
        if all(variant.stock <= LOW_STOCK_THRESHOLD for variant in stocked_variants):
            return "Low stock"
        return "In stock"

    @property
    def availability_key(self):
        return slugify(self.availability_status)

    @property
    def in_stock(self):
        return self.availability_status in {"In stock", "Low stock"}

    def __str__(self):
        return self.name


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(max_length=40, help_text="For example: 500g, 1kg or 1L")
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price", "name"]
        constraints = [
            models.UniqueConstraint(fields=["product", "name"], name="unique_product_variant_name"),
        ]

    def __str__(self):
        return f"{self.product.name} - {self.name}"

    @property
    def availability_status(self):
        if not self.is_active:
            return "Unavailable"
        if self.stock == 0:
            return "Out of stock"
        if self.stock <= LOW_STOCK_THRESHOLD:
            return "Low stock"
        return "In stock"

    @property
    def availability_key(self):
        return slugify(self.availability_status)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PACKED = "packed", "Packed"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Cash on Delivery"
        UPI = "upi", "UPI"

    class PaymentStatus(models.TextChoices):
        COD_DUE = "cod_due", "Cash due on delivery"
        PENDING = "pending", "Awaiting demo payment"
        DEMO_PAID = "demo_paid", "Demo payment successful"
        FAILED = "failed", "Demo payment failed"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="store_orders",
        null=True,
        blank=True,
    )
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    village = models.CharField(max_length=120)
    district = models.CharField(max_length=120)
    pincode = models.CharField(max_length=10)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    payment_status = models.CharField(
        max_length=12,
        choices=PaymentStatus.choices,
        default=PaymentStatus.COD_DUE,
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {str(self.reference)[:8].upper()}"

    @property
    def status_progress(self):
        return list(self.Status.values).index(self.status)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variant_name = models.CharField(max_length=40)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.product.name} ({self.variant_name})"
