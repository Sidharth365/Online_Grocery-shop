/* MATHA STORES — storefront interactions */
(function () {
  "use strict";

  const $ = (sel, ctx) => (ctx || document).querySelector(sel);
  const $$ = (sel, ctx) => Array.from((ctx || document).querySelectorAll(sel));
  const csrfToken = ($('meta[name="csrf-token"]') || {}).content || "";
  const isAuthenticated = document.body.dataset.authenticated === "true";
  const money = (value) => "₹" + Number(value || 0).toFixed(2);

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  /* ---------------- toasts ---------------- */
  function toastStack() {
    let stack = $("[data-toasts]");
    if (!stack) {
      stack = document.createElement("div");
      stack.className = "toast-stack";
      stack.setAttribute("data-toasts", "");
      document.body.appendChild(stack);
    }
    return stack;
  }

  function dismissToast(el) {
    el.classList.add("is-hidden");
    setTimeout(() => el.remove(), 320);
  }

  function toast(message, type) {
    if (!message) return;
    const stack = toastStack();
    const el = document.createElement("div");
    el.className = "toast toast--" + (type || "success");
    el.setAttribute("role", "status");
    el.innerHTML =
      '<span class="toast-dot"></span><p>' + escapeHtml(message) +
      '</p><button type="button" class="toast-close" aria-label="Dismiss">&times;</button>';
    stack.appendChild(el);
    el.querySelector(".toast-close").addEventListener("click", () => dismissToast(el));
    setTimeout(() => dismissToast(el), 5200);
  }
  window.mathaToast = toast;

  $$("[data-toast-close]").forEach((btn) => {
    btn.addEventListener("click", () => dismissToast(btn.closest(".toast")));
  });

  /* ---------------- sticky header ---------------- */
  const header = $("[data-header]");
  if (header) {
    const onScroll = () => header.classList.toggle("is-scrolled", window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------------- mobile nav ---------------- */
  const mobileNav = $("[data-mobile-nav]");
  const toggle = $("[data-mobile-toggle]");
  if (mobileNav && toggle) {
    const close = () => {
      mobileNav.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
      document.body.style.overflow = "";
    };
    toggle.addEventListener("click", () => {
      mobileNav.hidden = false;
      toggle.setAttribute("aria-expanded", "true");
      document.body.style.overflow = "hidden";
    });
    const closeBtn = $("[data-mobile-close]");
    if (closeBtn) closeBtn.addEventListener("click", close);
    $$("a", mobileNav).forEach((link) => link.addEventListener("click", close));
    document.addEventListener("keydown", (e) => e.key === "Escape" && close());
  }

  /* ---------------- account dropdown ---------------- */
  $$("[data-dropdown]").forEach((wrap) => {
    const btn = $("[data-dropdown-toggle]", wrap);
    const menu = $("[data-dropdown-menu]", wrap);
    if (!btn || !menu) return;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      menu.hidden = !menu.hidden;
      btn.setAttribute("aria-expanded", menu.hidden ? "false" : "true");
    });
    document.addEventListener("click", (e) => {
      if (!wrap.contains(e.target)) {
        menu.hidden = true;
        btn.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") menu.hidden = true;
    });
  });

  /* ---------------- search suggestions ---------------- */
  const searchWrap = $("[data-search]");
  const searchInput = $("[data-search-input]");
  const suggestionBox = $("[data-suggestions]");
  if (searchWrap && searchInput && suggestionBox) {
    let timer = null;
    let controller = null;

    const hide = () => { suggestionBox.hidden = true; suggestionBox.innerHTML = ""; };

    const render = (data) => {
      const parts = [];
      if (data.categories && data.categories.length) {
        parts.push('<div class="suggestion-group-label">Categories</div>');
        data.categories.forEach((cat) => {
          parts.push(
            '<a class="suggestion-item" href="' + escapeHtml(cat.url) + '">' +
            '<span class="suggestion-thumb media-fallback">' + escapeHtml(cat.name.charAt(0)) + "</span>" +
            "<strong>" + escapeHtml(cat.name) + "</strong></a>"
          );
        });
      }
      if (data.products && data.products.length) {
        parts.push('<div class="suggestion-group-label">Products</div>');
        data.products.forEach((p) => {
          parts.push(
            '<a class="suggestion-item" href="' + escapeHtml(p.url) + '">' +
            (p.image
              ? '<img src="' + escapeHtml(p.image) + '" alt="">'
              : '<span class="suggestion-thumb media-fallback">' + escapeHtml(p.name.charAt(0)) + "</span>") +
            "<span><strong>" + escapeHtml(p.name) + "</strong><small>" +
            escapeHtml(p.category + " · " + p.unit) + "</small></span>" +
            '<span class="suggestion-price">₹' + escapeHtml(p.price) + "</span></a>"
          );
        });
      }
      suggestionBox.innerHTML = parts.length
        ? parts.join("")
        : '<div class="suggestion-empty">No matches. Try “tomato”, “biscuit” or “soap”.</div>';
      suggestionBox.hidden = false;
    };

    searchInput.addEventListener("input", () => {
      const query = searchInput.value.trim();
      clearTimeout(timer);
      if (query.length < 2) { hide(); return; }
      timer = setTimeout(async () => {
        if (controller) controller.abort();
        controller = new AbortController();
        try {
          const res = await fetch(
            searchWrap.dataset.suggestUrl || "/search/suggestions/?q=" + encodeURIComponent(query),
            { headers: { Accept: "application/json" }, signal: controller.signal }
          );
          if (!res.ok) return;
          render(await res.json());
        } catch (err) {
          if (err.name !== "AbortError") hide();
        }
      }, 220);
    });

    searchInput.addEventListener("focus", () => {
      if (searchInput.value.trim().length >= 2 && suggestionBox.innerHTML) suggestionBox.hidden = false;
    });
    document.addEventListener("click", (e) => {
      if (!searchWrap.contains(e.target)) hide();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
  }

  /* ---------------- cart count ---------------- */
  function setCartCount(count) {
    $$("[data-cart-count]").forEach((el) => {
      el.textContent = count;
      el.hidden = !count;
    });
  }

  /* ---------------- add to cart (AJAX) ---------------- */
  $$("form[data-ajax-cart]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      if (button && button.disabled) return;
      const label = button ? button.textContent : "";
      if (button) { button.disabled = true; button.textContent = "Adding…"; }
      try {
        const res = await fetch(form.action, {
          method: "POST",
          body: new FormData(form),
          headers: { "X-Requested-With": "XMLHttpRequest", "X-CSRFToken": csrfToken },
        });
        const data = await res.json();
        toast(data.message, data.ok ? "success" : "error");
        if (data.ok) {
          setCartCount(data.cart_count);
          const cartBtn = $('[aria-label="Shopping cart"]');
          if (cartBtn) {
            cartBtn.animate(
              [{ transform: "scale(1)" }, { transform: "scale(1.18)" }, { transform: "scale(1)" }],
              { duration: 380, easing: "ease-out" }
            );
          }
        }
      } catch (err) {
        toast("Could not add to cart. Please try again.", "error");
      } finally {
        if (button) { button.disabled = false; button.textContent = label; }
      }
    });
  });

  /* ---------------- wishlist ---------------- */
  $$("form[data-wishlist-form]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!isAuthenticated) {
        window.location.href = "/accounts/login/?next=" + encodeURIComponent(window.location.pathname);
        return;
      }
      try {
        const res = await fetch(form.action, {
          method: "POST",
          body: new FormData(form),
          headers: { "X-Requested-With": "XMLHttpRequest", "X-CSRFToken": csrfToken },
        });
        if (!res.headers.get("content-type")?.includes("application/json")) {
          window.location.reload();
          return;
        }
        const data = await res.json();
        const button = form.querySelector("button");
        if (button) button.classList.toggle("is-active", !!data.wishlisted);
        toast(data.message, "success");
        $$("[data-wishlist-count]").forEach((el) => {
          el.textContent = data.wishlist_count;
          el.hidden = !data.wishlist_count;
        });
      } catch (err) {
        toast("Could not update your wishlist. Please try again.", "error");
      }
    });
  });

  /* ---------------- quantity steppers ---------------- */
  $$("[data-stepper]").forEach((stepper) => {
    const input = stepper.querySelector("input");
    if (!input) return;
    const min = Number(input.min || 1);
    const max = Number(input.max || 50);
    const commit = (next) => {
      input.value = Math.min(max, Math.max(min, next));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    };
    $$("[data-step]", stepper).forEach((btn) => {
      btn.addEventListener("click", () => {
        commit(Number(input.value || min) + Number(btn.dataset.step));
      });
    });
  });

  /* cart page line quantity auto-updates */
  $$("form[data-cart-update] input[name='quantity']").forEach((input) => {
    input.addEventListener("change", () => {
      const form = input.closest("form");
      if (form) form.requestSubmit();
    });
  });

  /* protecting forms from accidental double submits */
  $$("form[data-protect]").forEach((form) => {
    form.addEventListener("submit", () => {
      const button = form.querySelector('button[type="submit"]');
      if (button && !button.dataset.busy) {
        button.dataset.busy = "1";
        setTimeout(() => { button.dataset.busy = ""; }, 4000);
      }
    });
  });

  /* ---------------- reveal on scroll ---------------- */
  const revealEls = $$("[data-reveal]");
  if (revealEls.length) {
    if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      revealEls.forEach((el) => el.classList.add("is-visible"));
    } else {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
      );
      revealEls.forEach((el) => observer.observe(el));
    }
  }

  /* ---------------- checkout address selection ---------------- */
  const addressRadios = $$('input[name="address_id"]');
  if (addressRadios.length) {
    addressRadios.forEach((radio) => {
      radio.addEventListener("change", () => {
        $$(".address-option").forEach((label) => label.classList.remove("is-selected"));
        const label = radio.closest(".address-option");
        if (label) label.classList.add("is-selected");
      });
    });
  }

  /* ---------------- payment method hint ---------------- */
  const paymentRadios = $$('input[name="payment_method"]');
  const placeOrderBtn = $("[data-place-order]");
  if (paymentRadios.length && placeOrderBtn) {
    const sync = () => {
      const selected = paymentRadios.find((r) => r.checked);
      const online = selected && selected.value === "online";
      placeOrderBtn.textContent = online ? "Continue to secure payment" : "Place order";
    };
    paymentRadios.forEach((r) => r.addEventListener("change", sync));
    sync();
  }
})();
