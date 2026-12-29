import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.db.models import Exists, Max, Min, OuterRef
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .cart import CART_SESSION_KEY, add_to_cart, cart_details, get_cart
from .forms import CheckoutForm, RegisterForm
from .models import LOW_STOCK_THRESHOLD, Category, Order, OrderItem, Product, ProductVariant
from .pricing import FREE_DELIVERY_THRESHOLD, delivery_fee_for


def _request_data(request):
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None
    return request.POST


def _cart_response(request, message="", status=200):
    items, subtotal = cart_details(request)
    delivery_fee = delivery_fee_for(subtotal)
    return JsonResponse(
        {
            "ok": status < 400,
            "message": message,
            "count": sum(item["quantity"] for item in items),
            "subtotal": str(subtotal),
            "delivery_fee": str(delivery_fee),
            "total": str(subtotal + delivery_fee),
            "items": [
                {
                    "variant_id": item["variant"].pk,
                    "name": item["product"].name,
                    "variant": item["variant"].name,
                    "quantity": item["quantity"],
                    "price": str(item["variant"].price),
                    "line_total": str(item["line_total"]),
                    "image_url": item["product"].image_url,
                    "url": reverse("store:product_detail", args=[item["product"].slug]),
                }
                for item in items
            ],
        },
        status=status,
    )


def home(request):
    categories = Category.objects.all()
    products = Product.objects.filter(is_active=True, is_featured=True).prefetch_related("variants")[:8]
    return render(request, "store/home.html", {"categories": categories, "products": products})


def shop(request):
    products = Product.objects.filter(is_active=True).select_related("category").prefetch_related("variants")
    category_slug = request.GET.get("category", "").strip()
    query = request.GET.get("q", "").strip()
    sort = request.GET.get("sort", "name")
    availability = request.GET.get("availability", "").strip()
    if availability not in {"in_stock", "low_stock", "out_of_stock"}:
        availability = ""
    if category_slug:
        products = products.filter(category__slug=category_slug)
    if query:
        products = products.filter(name__icontains=query) | products.filter(telugu_name__icontains=query)
    if availability in {"in_stock", "low_stock", "out_of_stock"}:
        active_variants = ProductVariant.objects.filter(product_id=OuterRef("pk"), is_active=True)
        stocked_variants = active_variants.filter(stock__gt=0)
        well_stocked_variants = active_variants.filter(stock__gt=LOW_STOCK_THRESHOLD)
        if availability == "in_stock":
            products = products.filter(Exists(well_stocked_variants))
        elif availability == "low_stock":
            products = products.filter(Exists(stocked_variants), ~Exists(well_stocked_variants))
        else:
            products = products.filter(Exists(active_variants), ~Exists(stocked_variants))
    products = products.annotate(
        lowest_price=Min("variants__price"),
        highest_price=Max("variants__price"),
    ).distinct()
    sort_fields = {
        "price_low": ("lowest_price", "name"),
        "price_high": ("-highest_price", "name"),
        "name": ("name",),
    }
    products = products.order_by(*sort_fields.get(sort, ("name",)))
    page_obj = Paginator(products, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "store/shop.html",
        {
            "categories": Category.objects.all(),
            "page_obj": page_obj,
            "selected_category": category_slug,
            "search_query": query,
            "selected_sort": sort,
            "selected_availability": availability,
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.prefetch_related("variants", "category"),
        slug=slug,
        is_active=True,
    )
    related = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)
        .prefetch_related("variants")[:4]
    )
    return render(request, "store/product_detail.html", {"product": product, "related_products": related})


def cart_view(request):
    items, subtotal = cart_details(request)
    delivery_fee = delivery_fee_for(subtotal)
    return render(
        request,
        "store/cart.html",
        {
            "cart_items": items,
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "total": subtotal + delivery_fee,
            "free_delivery_threshold": FREE_DELIVERY_THRESHOLD,
        },
    )


@require_POST
def cart_add(request):
    data = _request_data(request)
    if data is None:
        return _cart_response(request, "Invalid request data.", 400)
    try:
        variant_id = int(data.get("variant_id", 0))
        quantity = int(data.get("quantity", 1))
        variant = add_to_cart(request, variant_id, quantity)
    except (TypeError, ValueError):
        return _cart_response(request, "Choose a valid product and quantity.", 400)
    except ProductVariant.DoesNotExist:
        return _cart_response(request, "That product option is no longer available.", 404)
    return _cart_response(request, f"{variant.product.name} added to your cart.")


@require_POST
def cart_update(request):
    data = _request_data(request)
    if data is None:
        return _cart_response(request, "Invalid request data.", 400)
    try:
        variant_id = str(int(data.get("variant_id", 0)))
        quantity = int(data.get("quantity", 0))
    except (TypeError, ValueError):
        return _cart_response(request, "Choose a valid quantity.", 400)
    cart = get_cart(request)
    if variant_id not in cart:
        return _cart_response(request, "This item is not in your cart.", 404)
    variant = ProductVariant.objects.filter(pk=variant_id, is_active=True, product__is_active=True).first()
    if variant is None:
        cart.pop(variant_id, None)
        request.session[CART_SESSION_KEY] = cart
        request.session.modified = True
        return _cart_response(request, "Unavailable item removed from your cart.")
    if quantity < 1:
        return _cart_response(request, "Quantity must be at least one.", 400)
    if quantity > variant.stock:
        return _cart_response(request, f"Only {variant.stock} available.", 400)
    cart[variant_id] = {"quantity": min(quantity, 99)}
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return _cart_response(request, "Cart updated.")


@require_POST
def cart_remove(request):
    data = _request_data(request)
    if data is None:
        return _cart_response(request, "Invalid request data.", 400)
    try:
        variant_id = str(int(data.get("variant_id", 0)))
    except (TypeError, ValueError):
        return _cart_response(request, "Choose a valid item.", 400)
    cart = get_cart(request)
    cart.pop(variant_id, None)
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return _cart_response(request, "Item removed.")


def checkout(request):
    cart_items, subtotal = cart_details(request)
    if not cart_items:
        messages.info(request, "Your cart is empty. Add something lovely from the village store.")
        return redirect("store:shop")
    delivery_fee = delivery_fee_for(subtotal)
    form = CheckoutForm(request.POST or None)
    if request.user.is_authenticated:
        form.fields["full_name"].initial = request.user.get_full_name()

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                locked_variants = {
                    str(variant.pk): variant
                    for variant in ProductVariant.objects.select_for_update()
                    .filter(pk__in=[item["variant"].pk for item in cart_items])
                    .select_related("product")
                }
                validated_items = []
                current_subtotal = Decimal("0.00")
                for item in cart_items:
                    variant = locked_variants.get(str(item["variant"].pk))
                    quantity = item["quantity"]
                    if variant is None or not variant.is_active or not variant.product.is_active:
                        raise ValueError("A product in your cart is no longer available.")
                    if variant.stock < quantity:
                        raise ValueError(f"Only {variant.stock} of {variant.product.name} ({variant.name}) remain.")
                    current_subtotal += variant.price * quantity
                    validated_items.append((variant, quantity))
                current_delivery_fee = delivery_fee_for(current_subtotal)
                cleaned = form.cleaned_data
                order = Order.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    full_name=cleaned["full_name"],
                    phone=cleaned["phone"],
                    address=cleaned["address"],
                    village=cleaned["village"],
                    district=cleaned["district"],
                    pincode=cleaned["pincode"],
                    payment_method=cleaned["payment_method"],
                    payment_status=(
                        Order.PaymentStatus.PENDING
                        if cleaned["payment_method"] == Order.PaymentMethod.UPI
                        else Order.PaymentStatus.COD_DUE
                    ),
                    subtotal=current_subtotal,
                    delivery_fee=current_delivery_fee,
                    total=current_subtotal + current_delivery_fee,
                )
                for variant, quantity in validated_items:
                    OrderItem.objects.create(
                        order=order,
                        product=variant.product,
                        variant_name=variant.name,
                        quantity=quantity,
                        unit_price=variant.price,
                    )
                    variant.stock -= quantity
                    variant.save(update_fields=["stock"])
        except ValueError as exc:
            form.add_error(None, str(exc))
        else:
            request.session.pop(CART_SESSION_KEY, None)
            if order.payment_method == Order.PaymentMethod.UPI:
                return redirect("store:payment_demo", reference=order.reference)
            return redirect("store:order_success", reference=order.reference)

    return render(
        request,
        "store/checkout.html",
        {
            "form": form,
            "cart_items": cart_items,
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "total": subtotal + delivery_fee,
        },
    )


def order_success(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), reference=reference)
    if order.user_id and order.user_id != request.user.id:
        return redirect("store:login")
    return render(
        request,
        "store/order_success.html",
        {"order": order, "order_status_steps": Order.Status.choices},
    )


def payment_demo(request, reference):
    order = get_object_or_404(
        Order,
        reference=reference,
        payment_method=Order.PaymentMethod.UPI,
    )
    if order.user_id and order.user_id != request.user.id:
        return redirect("store:login")
    return render(request, "store/payment_demo.html", {"order": order})


@require_POST
def simulate_payment(request, reference):
    order = get_object_or_404(
        Order,
        reference=reference,
        payment_method=Order.PaymentMethod.UPI,
    )
    if order.user_id and order.user_id != request.user.id:
        return redirect("store:login")

    result = request.POST.get("result")
    if result not in {"success", "failure"}:
        messages.error(request, "Choose a demo payment result.")
        return redirect("store:payment_demo", reference=order.reference)

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.payment_status == Order.PaymentStatus.DEMO_PAID:
            return redirect("store:order_success", reference=order.reference)
        if order.payment_status not in {
            Order.PaymentStatus.PENDING,
            Order.PaymentStatus.FAILED,
        }:
            messages.error(request, "This order is not awaiting a demo payment.")
            return redirect("store:payment_demo", reference=order.reference)

        if result == "success":
            order.payment_status = Order.PaymentStatus.DEMO_PAID
            messages.success(request, "Demo payment marked successful. No real payment was processed.")
        else:
            order.payment_status = Order.PaymentStatus.FAILED
            messages.warning(request, "Demo payment marked as failed. No money was transferred; you can retry.")
        order.save(update_fields=["payment_status"])

    if result == "success":
        return redirect("store:order_success", reference=order.reference)
    return redirect("store:payment_demo", reference=order.reference)


def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to Mana Ouri Sarukulu!")
        return redirect("store:profile")
    return render(request, "store/register.html", {"form": form})


def login_view(request):
    error = ""
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("username", "").strip(),
            password=request.POST.get("password", ""),
        )
        if user is not None:
            login(request, user)
            redirect_to = request.POST.get("next") or request.GET.get("next") or "store:profile"
            if not url_has_allowed_host_and_scheme(redirect_to, allowed_hosts={request.get_host()}):
                redirect_to = "store:profile"
            return redirect(redirect_to)
        error = "Username or password is incorrect."
    return render(request, "store/login.html", {"error": error})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("store:home")


@login_required
def profile(request):
    return redirect("store:orders")


@login_required
def orders(request):
    order_list = Order.objects.filter(user=request.user).prefetch_related("items__product")
    return render(
        request,
        "store/orders.html",
        {"orders": order_list, "order_status_steps": Order.Status.choices},
    )
