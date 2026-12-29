(() => {
  const body = document.body;
  const toast = document.querySelector("[data-toast]");
  const cartCount = document.querySelector("[data-cart-count]");
  const miniCart = document.querySelector("[data-mini-cart]");
  const miniCartItems = document.querySelector("[data-mini-cart-items]");
  let toastTimer;
  let cartTriggerBeforeOpen = null;

  function showToast(message, isError = false) {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.toggle("is-error", isError);
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 2800);
  }

  function csrfToken() {
    const input = document.querySelector("[name=csrfmiddlewaretoken]");
    if (input) return input.value;
    const cookie = document.cookie.split("; ").find((part) => part.startsWith("csrftoken="));
    return cookie ? decodeURIComponent(cookie.split("=")[1]) : "";
  }

  async function postCart(url, payload) {
    try {
      const response = await fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok || !data.ok) {
        throw new Error(data.message || "Could not update your cart.");
      }
      renderCartState(data);
      return data;
    } catch (error) {
      if (error instanceof SyntaxError) {
        throw new Error("The store could not process that request. Please try again.");
      }
      throw error;
    }
  }

  function renderMiniCart(items) {
    if (!miniCartItems) return;
    miniCartItems.replaceChildren();
    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Your cart is ready for something lovely.";
      miniCartItems.append(empty);
      return;
    }
    items.forEach((item) => {
      const row = document.createElement("a");
      row.className = "mini-cart-item";
      row.href = item.url;
      const image = document.createElement("img");
      image.src = item.image_url || "";
      image.alt = "";
      image.addEventListener("error", () => image.remove(), { once: true });
      const info = document.createElement("span");
      const name = document.createElement("strong");
      name.textContent = item.name;
      const variant = document.createElement("small");
      variant.textContent = `${item.variant} × ${item.quantity}`;
      const amount = document.createElement("b");
      amount.textContent = `₹${Number(item.line_total).toFixed(2)}`;
      info.append(name, variant);
      row.append(image, info, amount);
      miniCartItems.append(row);
    });
  }

  function renderCartState(data) {
    if (cartCount) cartCount.textContent = String(data.count);
    renderMiniCart(data.items);
    const subtotal = document.querySelector("[data-cart-subtotal]");
    const delivery = document.querySelector("[data-cart-delivery]");
    const total = document.querySelector("[data-cart-total]");
    if (subtotal) subtotal.textContent = Number(data.subtotal).toFixed(2);
    if (delivery) delivery.textContent = Number(data.delivery_fee) === 0 ? "FREE" : `₹${Number(data.delivery_fee).toFixed(2)}`;
    if (total) total.textContent = Number(data.total).toFixed(2);

    data.items.forEach((item) => {
      const lineTotal = document.querySelector(`[data-line-total="${item.variant_id}"]`);
      const quantity = document.querySelector(`[data-cart-quantity="${item.variant_id}"]`);
      if (lineTotal) lineTotal.textContent = Number(item.line_total).toFixed(2);
      if (quantity && document.activeElement !== quantity) quantity.value = String(item.quantity);
    });

    const rows = document.querySelectorAll("[data-cart-row]");
    rows.forEach((row) => {
      if (!data.items.some((item) => String(item.variant_id) === row.dataset.variantId)) row.remove();
    });
    if (!data.items.length && rows.length) {
      const list = document.querySelector("[data-cart-list]");
      if (list) {
        const empty = document.createElement("div");
        empty.className = "empty-state cart-empty";
        const icon = document.createElement("span");
        icon.textContent = "🧺";
        const heading = document.createElement("h2");
        heading.textContent = "Your basket is waiting";
        const copy = document.createElement("p");
        copy.textContent = "Fill it with something fresh, natural and familiar.";
        const link = document.createElement("a");
        link.className = "button button-primary";
        link.href = "/shop/";
        link.textContent = "Explore the store";
        empty.append(icon, heading, copy, link);
        list.append(empty);
      }
      const summary = document.querySelector(".cart-layout .order-summary");
      if (summary) summary.remove();
    }
  }

  function productCardFor(element) {
    return element.closest("[data-product-card]");
  }

  function selectedVariant(card) {
    return card && card.querySelector("[data-variant].is-selected");
  }

  function updateVariantSelection(card, variantButton) {
    card.querySelectorAll("[data-variant]").forEach((button) => button.classList.remove("is-selected"));
    const addButton = card.querySelector("[data-cart-add]");
    const buyNowButton = card.querySelector("[data-buy-now]");
    const quantity = card.querySelector("[data-quantity]");
    const stockMessage = card.querySelector("[data-variant-stock]");
    const productStock = card.querySelector("[data-product-stock]");

    if (!variantButton) {
      if (addButton) addButton.disabled = true;
      if (buyNowButton) buyNowButton.disabled = true;
      card.querySelectorAll("[data-quantity-step], [data-quantity]").forEach((control) => {
        control.disabled = true;
      });
      if (stockMessage) {
        const label = {
          unavailable: "Unavailable",
          "out-of-stock": "Out of stock",
          "low-stock": "Low stock",
          "in-stock": "In stock",
        }[card.dataset.productAvailability] || "Unavailable";
        stockMessage.textContent = label;
      }
      return;
    }

    variantButton.classList.add("is-selected");
    const stock = Number(variantButton.dataset.stock);
    const stockKey = variantButton.dataset.stockStatus;
    const stockText = stock <= 0
      ? "Out of stock for this pack size"
      : stock <= 5
        ? `Only ${stock} left for this pack size`
        : "In stock";
    const price = card.querySelector("[data-product-price]");
    if (price) price.textContent = Number(variantButton.dataset.price).toFixed(0);
    if (addButton) addButton.disabled = stock < 1;
    if (buyNowButton) buyNowButton.disabled = stock < 1;
    card.querySelectorAll("[data-quantity-step], [data-quantity]").forEach((control) => {
      control.disabled = stock < 1;
    });
    if (quantity) {
      quantity.max = String(Math.max(stock, 1));
      quantity.value = "1";
    }
    if (stockMessage) {
      stockMessage.textContent = stockText;
      stockMessage.className = `variant-stock availability-${stockKey}`;
    }
    if (productStock) {
      productStock.textContent = stockText;
      productStock.className = `stock-state availability-${stockKey}`;
    }
  }

  document.querySelectorAll("[data-product-card]").forEach((card) => {
    const firstAvailable = card.querySelector("[data-variant].is-selected:not(:disabled)")
      || card.querySelector("[data-variant]:not(:disabled)");
    updateVariantSelection(card, firstAvailable);
  });

  document.addEventListener("click", async (event) => {
    const categoryToggle = event.target.closest("[data-category-toggle]");
    if (categoryToggle) {
      const menu = document.querySelector("[data-category-menu]");
      const willOpen = !menu?.classList.contains("is-open");
      menu?.classList.toggle("is-open", willOpen);
      categoryToggle.setAttribute("aria-expanded", String(willOpen));
      if (willOpen) menu.querySelector("a")?.focus();
      return;
    }
    if (event.target.closest("[data-cart-open]")) {
      cartTriggerBeforeOpen = event.target.closest("[data-cart-open]");
      body.classList.add("mini-cart-open");
      cartTriggerBeforeOpen?.setAttribute("aria-expanded", "true");
      if (miniCart) miniCart.setAttribute("aria-hidden", "false");
      window.requestAnimationFrame(() => miniCart?.querySelector("[data-cart-close]")?.focus());
      return;
    }
    if (event.target.closest("[data-cart-close]")) {
      body.classList.remove("mini-cart-open");
      document.querySelector("[data-cart-open]")?.setAttribute("aria-expanded", "false");
      if (miniCart) miniCart.setAttribute("aria-hidden", "true");
      cartTriggerBeforeOpen?.focus();
      cartTriggerBeforeOpen = null;
      return;
    }

    const variantButton = event.target.closest("[data-variant]");
    if (variantButton && !variantButton.disabled) {
      const card = productCardFor(variantButton);
      updateVariantSelection(card, variantButton);
      return;
    }

    const stepper = event.target.closest("[data-quantity-step]");
    if (stepper) {
      const input = stepper.parentElement.querySelector("[data-quantity]");
      const max = Number(input.max) || Number(selectedVariant(productCardFor(stepper))?.dataset.stock) || 99;
      input.value = String(Math.max(1, Math.min(max, Number(input.value || 1) + Number(stepper.dataset.quantityStep))));
      return;
    }

    const cartStep = event.target.closest("[data-cart-quantity-step]");
    if (cartStep) {
      const input = cartStep.parentElement.querySelector("[data-cart-quantity]");
      const max = Number(input.max) || 99;
      const next = Math.max(1, Math.min(max, Number(input.value || 1) + Number(cartStep.dataset.cartQuantityStep)));
      input.value = String(next);
      try {
        await postCart("/cart/update/", { variant_id: input.dataset.cartQuantity, quantity: next });
      } catch (error) {
        showToast(error.message, true);
      }
      return;
    }

    const addButton = event.target.closest("[data-cart-add]");
    if (addButton) {
      const card = productCardFor(addButton);
      const variant = selectedVariant(card);
      if (!variant) {
        showToast("Please choose an available pack size.", true);
        return;
      }
      const quantity = Number(card.querySelector("[data-quantity]")?.value || 1);
      addButton.disabled = true;
      addButton.classList.add("is-loading");
      try {
        const data = await postCart("/cart/add/", { variant_id: variant.dataset.id, quantity });
        showToast(data.message);
      } catch (error) {
        showToast(error.message, true);
      } finally {
        addButton.classList.remove("is-loading");
        addButton.disabled = Number(variant.dataset.stock) < 1;
      }
      return;
    }

    const buyNow = event.target.closest("[data-buy-now]");
    if (buyNow) {
      const card = productCardFor(buyNow);
      const variant = selectedVariant(card);
      if (!variant) {
        showToast("Please choose an available pack size.", true);
        return;
      }
      try {
        await postCart("/cart/add/", {
          variant_id: variant.dataset.id,
          quantity: Number(card.querySelector("[data-quantity]")?.value || 1),
        });
        window.location.assign("/checkout/");
      } catch (error) {
        showToast(error.message, true);
      }
      return;
    }

    const removeButton = event.target.closest("[data-cart-remove]");
    if (removeButton) {
      try {
        const data = await postCart("/cart/remove/", { variant_id: removeButton.dataset.cartRemove });
        showToast(data.message);
      } catch (error) {
        showToast(error.message, true);
      }
    }
  });

  document.addEventListener("change", async (event) => {
    const productQuantity = event.target.closest("[data-quantity]");
    if (productQuantity) {
      const card = productCardFor(productQuantity);
      const variant = selectedVariant(card);
      const max = variant ? Number(variant.dataset.stock) : Number(productQuantity.max) || 99;
      const quantity = Number(productQuantity.value);
      productQuantity.value = String(
        Number.isInteger(quantity)
          ? Math.max(1, Math.min(max, quantity))
          : 1
      );
      return;
    }
    const input = event.target.closest("[data-cart-quantity]");
    if (!input) return;
    const quantity = Number(input.value);
    if (!Number.isInteger(quantity) || quantity < 1) {
      input.value = "1";
      showToast("Quantity must be at least one.", true);
      return;
    }
    try {
      await postCart("/cart/update/", { variant_id: input.dataset.cartQuantity, quantity });
      showToast("Cart updated.");
    } catch (error) {
      showToast(error.message, true);
    }
  });

  document.querySelectorAll("[data-product-image]").forEach((image) => {
    image.addEventListener("error", () => {
      const placeholder = document.createElement("div");
      placeholder.className = "image-placeholder";
      placeholder.textContent = "🌾";
      image.replaceWith(placeholder);
    }, { once: true });
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".category-nav")) {
      const menu = document.querySelector("[data-category-menu]");
      menu?.classList.remove("is-open");
      document.querySelector("[data-category-toggle]")?.setAttribute("aria-expanded", "false");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (body.classList.contains("mini-cart-open")) {
      body.classList.remove("mini-cart-open");
      document.querySelector("[data-cart-open]")?.setAttribute("aria-expanded", "false");
      if (miniCart) miniCart.setAttribute("aria-hidden", "true");
      cartTriggerBeforeOpen?.focus();
      cartTriggerBeforeOpen = null;
    } else {
      const menu = document.querySelector("[data-category-menu]");
      if (menu?.classList.contains("is-open")) {
        menu.classList.remove("is-open");
        document.querySelector("[data-category-toggle]")
          ?.setAttribute("aria-expanded", "false");
        document.querySelector("[data-category-toggle]")?.focus();
      }
    }
  });
})();
