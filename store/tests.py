import json
from decimal import Decimal

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test import RequestFactory
from django.urls import reverse

from .admin import OrderItemAdmin, OrderItemAdminForm
from .models import Category, Order, OrderItem, Product, ProductVariant


class StoreFlowTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Groceries")
        self.product = Product.objects.create(
            category=self.category,
            name="Village Rice",
            telugu_name="బియ్యం",
            image_url="https://images.unsplash.com/photo-1586201375761-83865001e31c",
            is_featured=True,
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            name="1kg",
            price=Decimal("70.00"),
            stock=8,
        )

    def test_home_and_shop_render_seedable_products(self):
        self.assertContains(self.client.get(reverse("store:home")), "Village Rice")
        self.assertContains(self.client.get(reverse("store:shop")), "Groceries")

    def test_product_availability_tracks_stock_and_shop_filter(self):
        self.assertEqual(self.product.availability_status, "In stock")
        self.assertContains(
            self.client.get(reverse("store:shop"), {"availability": "in_stock"}),
            "Village Rice",
        )

        self.variant.stock = 5
        self.variant.save(update_fields=["stock"])
        self.product.refresh_from_db()
        self.assertEqual(self.variant.availability_status, "Low stock")
        self.assertEqual(self.product.availability_status, "Low stock")
        self.assertContains(
            self.client.get(reverse("store:shop"), {"availability": "low_stock"}),
            "Low stock",
        )

        self.variant.stock = 0
        self.variant.save(update_fields=["stock"])
        self.product.refresh_from_db()
        self.assertEqual(self.product.availability_status, "Out of stock")
        self.assertContains(
            self.client.get(reverse("store:shop"), {"availability": "out_of_stock"}),
            "Out of stock",
        )

        self.variant.is_active = False
        self.variant.save(update_fields=["is_active"])
        self.product.refresh_from_db()
        self.assertEqual(self.product.availability_status, "Unavailable")

    def test_order_history_shows_fulfillment_and_payment_status(self):
        user = get_user_model().objects.create_user(username="order-tracker", password="test-pass")
        Order.objects.create(
            user=user,
            full_name="Lakshmi",
            phone="9876543210",
            address="1 Main Street",
            village="Palle",
            district="Guntur",
            pincode="522001",
            payment_method=Order.PaymentMethod.COD,
            status=Order.Status.SHIPPED,
            subtotal=Decimal("70.00"),
            delivery_fee=Decimal("40.00"),
            total=Decimal("110.00"),
        )
        self.client.force_login(user)

        response = self.client.get(reverse("store:orders"))

        self.assertContains(response, "Order fulfillment progress")
        self.assertContains(response, "Shipped")
        self.assertContains(response, "Cash due on delivery")
        self.assertContains(response, "is-complete")
        self.assertContains(response, "is-current")

    def test_admin_home_shows_store_dashboard_and_recent_orders(self):
        admin_user = get_user_model().objects.create_superuser(
            username="store-admin",
            email="admin@example.com",
            password="test-pass",
        )
        Order.objects.create(
            full_name="Lakshmi",
            phone="9876543210",
            address="1 Main Street",
            village="Palle",
            district="Guntur",
            pincode="522001",
            payment_method=Order.PaymentMethod.COD,
            subtotal=Decimal("70.00"),
            delivery_fee=Decimal("40.00"),
            total=Decimal("110.00"),
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:index"))

        self.assertContains(response, "Village store overview")
        self.assertContains(response, "Active products")
        self.assertContains(response, "Recent orders")
        self.assertContains(response, "Lakshmi")
        self.assertContains(response, "Manage your store")

    def test_ajax_add_and_update_enforce_stock(self):
        response = self.client.post(
            reverse("store:cart_add"),
            data=json.dumps({"variant_id": self.variant.pk, "quantity": 2}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)
        self.assertEqual(response.json()["subtotal"], "140.00")

        rejected = self.client.post(
            reverse("store:cart_update"),
            data=json.dumps({"variant_id": self.variant.pk, "quantity": 9}),
            content_type="application/json",
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(rejected.json()["count"], 2)

    def test_guest_checkout_creates_order_and_decrements_stock(self):
        self.client.post(
            reverse("store:cart_add"),
            data=json.dumps({"variant_id": self.variant.pk, "quantity": 2}),
            content_type="application/json",
        )
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Lakshmi",
                "phone": "9876543210",
                "address": "1 Main Street",
                "village": "Palle",
                "district": "Guntur",
                "pincode": "522001",
                "payment_method": Order.PaymentMethod.COD,
            },
        )
        order = Order.objects.get()
        self.assertRedirects(
            response,
            reverse("store:order_success", kwargs={"reference": order.reference}),
            fetch_redirect_response=False,
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 6)
        self.assertEqual(order.total, Decimal("180.00"))
        self.assertEqual(OrderItem.objects.get(order=order).quantity, 2)

    def test_upi_demo_payment_can_fail_then_succeed_idempotently(self):
        self.client.post(
            reverse("store:cart_add"),
            data=json.dumps({"variant_id": self.variant.pk, "quantity": 1}),
            content_type="application/json",
        )
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Lakshmi",
                "phone": "9876543210",
                "address": "1 Main Street",
                "village": "Palle",
                "district": "Guntur",
                "pincode": "522001",
                "payment_method": Order.PaymentMethod.UPI,
            },
        )
        order = Order.objects.get()
        payment_url = reverse("store:payment_demo", kwargs={"reference": order.reference})
        success_url = reverse("store:order_success", kwargs={"reference": order.reference})
        self.assertRedirects(response, payment_url, fetch_redirect_response=False)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertContains(self.client.get(payment_url), "No payment gateway is connected")

        failure_response = self.client.post(
            reverse("store:simulate_payment", kwargs={"reference": order.reference}),
            {"result": "failure"},
        )
        self.assertRedirects(failure_response, payment_url, fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.FAILED)
        self.assertEqual(order.status, Order.Status.PENDING)

        success_response = self.client.post(
            reverse("store:simulate_payment", kwargs={"reference": order.reference}),
            {"result": "success"},
        )
        self.assertRedirects(success_response, success_url, fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.DEMO_PAID)

        duplicate_response = self.client.post(
            reverse("store:simulate_payment", kwargs={"reference": order.reference}),
            {"result": "failure"},
        )
        self.assertRedirects(duplicate_response, success_url, fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.DEMO_PAID)

    def test_upi_demo_payment_requires_order_owner(self):
        user = get_user_model().objects.create_user(username="order-owner", password="test-pass")
        order = Order.objects.create(
            user=user,
            full_name="Lakshmi",
            phone="9876543210",
            address="1 Main Street",
            village="Palle",
            district="Guntur",
            pincode="522001",
            payment_method=Order.PaymentMethod.UPI,
            payment_status=Order.PaymentStatus.PENDING,
            subtotal=Decimal("70.00"),
            delivery_fee=Decimal("40.00"),
            total=Decimal("110.00"),
        )
        response = self.client.post(
            reverse("store:simulate_payment", kwargs={"reference": order.reference}),
            {"result": "success"},
        )

        self.assertRedirects(response, reverse("store:login"), fetch_redirect_response=False)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)


class OrderItemAdminCrudTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Groceries")
        product = Product.objects.create(category=category, name="Village Rice")
        self.variant = ProductVariant.objects.create(
            product=product,
            name="1kg",
            price=Decimal("70.00"),
            stock=8,
        )
        self.order = Order.objects.create(
            full_name="Lakshmi",
            phone="9876543210",
            address="1 Main Street",
            village="Palle",
            district="Guntur",
            pincode="522001",
            payment_method=Order.PaymentMethod.COD,
            subtotal=Decimal("0.00"),
            delivery_fee=Decimal("0.00"),
            total=Decimal("0.00"),
        )
        self.request = RequestFactory().post("/admin/store/orderitem/add/")
        self.order_item_admin = OrderItemAdmin(OrderItem, AdminSite())

    def test_pending_order_item_crud_keeps_stock_and_totals_in_sync(self):
        form = OrderItemAdminForm(
            data={"order": self.order.pk, "variant": self.variant.pk, "quantity": 2}
        )
        self.assertTrue(form.is_valid(), form.errors)
        item = form.save(commit=False)
        self.order_item_admin.save_model(self.request, item, form, change=False)

        self.variant.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.variant.stock, 6)
        self.assertEqual(self.order.subtotal, Decimal("140.00"))
        self.assertEqual(self.order.delivery_fee, Decimal("40.00"))
        self.assertEqual(self.order.total, Decimal("180.00"))

        edit_form = OrderItemAdminForm(
            data={"order": self.order.pk, "variant": self.variant.pk, "quantity": 3},
            instance=item,
        )
        self.assertTrue(edit_form.is_valid(), edit_form.errors)
        item = edit_form.save(commit=False)
        self.order_item_admin.save_model(self.request, item, edit_form, change=True)

        self.variant.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.variant.stock, 5)
        self.assertEqual(self.order.total, Decimal("250.00"))

        self.order_item_admin.delete_model(self.request, item)
        self.variant.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.variant.stock, 8)
        self.assertEqual(self.order.total, Decimal("0.00"))
