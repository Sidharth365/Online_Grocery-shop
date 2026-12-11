/* MATHA STORES — counter sale (POS) screen */
(function () {
  "use strict";

  const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  const HELD_KEY = "matha-counter-held-v1";
  const phoneQuery = window.matchMedia("(max-width: 760px)");

  const el = (id) => document.getElementById(id);
  const grid = el("pos-grid");
  const emptyState = el("pos-empty");
  const countLabel = el("pos-count");
  const searchInput = el("pos-search");
  const linesBox = el("pos-lines");
  const totalEl = el("pos-total");
  const headTotal = el("pos-head-total");
  const cartSub = el("pos-cart-sub");
  const completeBtn = el("pos-complete");
  const errorEl = el("pos-error");
  const nameInput = el("pos-name");
  const phoneInput = el("pos-phone");
  const cashBlock = el("pos-cash");
  const tenderedInput = el("pos-tendered");
  const changeLabel = el("pos-change");
  const chipsBox = el("pos-cash-chips");
  const todayChip = el("pos-today");
  const heldCount = el("pos-held-count");
  const cart = el("pos-cart");
  const cartHead = el("pos-cart-head");
  const sheetToggle = el("pos-sheet-toggle");
  const modal = el("pos-modal");
  const heldModal = el("pos-held-modal");
  const heldList = el("pos-held-list");
  const qrWrap = el("pos-qr-wrap");
  const qrImage = el("pos-qr");
  const modalTitle = el("pos-modal-title");
  const modalSub = el("pos-modal-sub");
  const changeLine = el("pos-change-line");
  const receiptLink = el("pos-receipt-link");
  const printLink = el("pos-print-link");
  const quickBox = el("pos-quick");
  const quickList = el("pos-quick-list");
  const discountBox = el("pos-discount");
  const discountInput = el("pos-discount-input");
  const discountToggle = el("pos-disc-toggle");
  const subtotalEl = el("pos-subtotal");
  const customerHint = el("pos-customer-hint");

  if (!grid || !linesBox) return;

  const state = {
    products: new Map(),
    cart: new Map(),
    held: [],
    category: "",
    query: "",
    payment: "cash",
    busy: false,
    lastResults: [],
    quick: [],
    quickLoaded: false,
    discount: 0,
  };

  try {
    state.held = JSON.parse(localStorage.getItem(HELD_KEY) || "[]");
    if (!Array.isArray(state.held)) state.held = [];
  } catch (err) {
    state.held = [];
  }

  const money = (value) => "₹" + Number(value || 0).toFixed(2);
  const escapeHtml = (value) =>
    String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));

  function saveHeld() {
    try { localStorage.setItem(HELD_KEY, JSON.stringify(state.held)); } catch (err) { /* private mode */ }
  }

  function toast(message, kind) {
    errorEl.textContent = message || "";
    errorEl.className = "pos-error" + (kind === "ok" ? " is-ok" : "");
    if (message) setTimeout(() => { errorEl.textContent = ""; }, 5000);
  }

  /* ---------- product grid ---------- */
  function renderProducts(products) {
    state.products.clear();
    products.forEach((p) => state.products.set(String(p.id), p));
    grid.innerHTML = products
      .map((p) => {
        const inCart = state.cart.get(String(p.id));
        return (
          '<button type="button" class="pos-tile' + (inCart ? " is-in-cart" : "") + '" data-add="' + p.id + '">' +
          '<span class="pos-tile-media">' +
          (p.image
            ? '<img src="' + escapeHtml(p.image) + '" alt="" loading="lazy">'
            : '<span class="media-fallback">' + escapeHtml(p.name.charAt(0)) + "</span>") +
          (inCart ? '<span class="pos-tile-qty">' + inCart.quantity + "</span>" : "") +
          "</span>" +
          '<span class="pos-tile-body">' +
          '<span class="pos-tile-name">' + escapeHtml(p.name) + "</span>" +
          '<span class="pos-tile-unit">' + escapeHtml(p.unit) + " · " + escapeHtml(p.sku) + "</span>" +
          '<span class="pos-tile-foot"><strong>' + money(p.price) + "</strong>" +
          '<small class="' + (p.stock <= 5 ? "is-low" : "") + '">' + p.stock + " left</small></span>" +
          "</span></button>"
        );
      })
      .join("");
    emptyState.hidden = products.length > 0;
    countLabel.textContent = products.length + " product" + (products.length === 1 ? "" : "s");
    state.lastResults = products;
    syncQuick();
  }

  function syncQuick() {
    if (!quickBox) return;
    const filtering = Boolean(state.query || state.category);
    quickBox.hidden = filtering || (state.quickLoaded && state.quick.length === 0);
  }

  function renderQuick(products) {
    state.quick = Array.isArray(products) ? products : [];
    state.quickLoaded = true;
    if (!quickList) return;
    quickList.innerHTML = state.quick
      .map((p) =>
        '<button type="button" data-quick="' + p.id + '">' + escapeHtml(p.name) +
        "<span>" + money(p.price) + "</span></button>"
      )
      .join("");
    syncQuick();
  }

  async function loadProducts() {
    const params = new URLSearchParams();
    if (state.query) params.set("q", state.query);
    if (state.category) params.set("category", state.category);
    countLabel.textContent = "Loading…";
    try {
      const res = await fetch("/dashboard/counter/products/?" + params.toString(), {
        headers: { Accept: "application/json" },
      });
      if (!res.ok) throw new Error("failed");
      const data = await res.json();
      renderProducts(data.products || []);
      renderQuick(data.quick || []);
    } catch (err) {
      countLabel.textContent = "Could not load products";
      toast("Could not load products. Refresh the page.");
    }
  }

  /* ---------- cart ---------- */
  function cartCount() {
    let count = 0;
    state.cart.forEach((line) => { count += line.quantity; });
    return count;
  }

  function cartSubtotal() {
    let total = 0;
    state.cart.forEach((line) => { total += Number(line.product.price) * line.quantity; });
    return total;
  }

  function discountAmount() {
    return Math.min(Math.max(Number(state.discount) || 0, 0), cartSubtotal());
  }

  function cartTotal() {
    return Math.max(cartSubtotal() - discountAmount(), 0);
  }

  function tenderState() {
    const total = cartTotal();
    const raw = parseFloat(tenderedInput.value);
    const hasTender = !isNaN(raw) && raw > 0;
    return { total, raw, hasTender, short: hasTender && raw < total, change: hasTender ? raw - total : 0 };
  }

  function syncCash() {
    const onCash = state.payment === "cash";
    cashBlock.hidden = !onCash || state.cart.size === 0;
    if (!onCash) return;

    const { total, hasTender, short, change } = tenderState();
    if (!hasTender) {
      changeLabel.textContent = "Exact cash";
      changeLabel.classList.remove("is-short");
    } else if (short) {
      changeLabel.textContent = "Short " + money(-change);
      changeLabel.classList.add("is-short");
    } else {
      changeLabel.textContent = "Change " + money(change);
      changeLabel.classList.remove("is-short");
    }

    const suggestions = [total, Math.ceil(total / 50) * 50, Math.ceil(total / 100) * 100, Math.ceil(total / 500) * 500]
      .filter((v, i, arr) => v > 0 && arr.indexOf(v) === i)
      .slice(0, 4);
    chipsBox.innerHTML = suggestions
      .map((v) => '<button type="button" data-tender="' + v.toFixed(2) + '">' + (v === total ? "Exact " : "") + money(v) + "</button>")
      .join("");
  }

  function updateComplete() {
    const { short } = tenderState();
    const blocked = state.cart.size === 0 || state.busy || (state.payment === "cash" && short);
    completeBtn.disabled = blocked;
    completeBtn.textContent = state.busy
      ? "Saving sale…"
      : "Complete sale" + (cartCount() ? " · " + money(cartTotal()) : "");
  }

  function renderCart() {
    const entries = Array.from(state.cart.values());
    if (!entries.length) {
      linesBox.innerHTML = '<div class="pos-cart-empty"><span>🧺</span><p>Tap a product to start the bill.</p></div>';
    } else {
      linesBox.innerHTML = entries
        .map((line) => (
          '<div class="pos-line">' +
          "<div><strong>" + escapeHtml(line.product.name) + "</strong>" +
          '<small>' + money(line.product.price) + " · " + escapeHtml(line.product.unit) + "</small></div>" +
          '<div class="pos-line-controls">' +
          '<button type="button" data-dec="' + line.product.id + '" aria-label="Decrease">−</button>' +
          "<span>" + line.quantity + "</span>" +
          '<button type="button" data-inc="' + line.product.id + '" aria-label="Increase">+</button>' +
          '<button type="button" class="pos-line-remove" data-remove="' + line.product.id + '" aria-label="Remove">×</button>' +
          "</div>" +
          '<strong class="pos-line-total">' + money(Number(line.product.price) * line.quantity) + "</strong>" +
          "</div>"
        ))
        .join("");
    }

    const subtotalValue = cartSubtotal();
    const discountValue = discountAmount();
    const total = money(subtotalValue - discountValue);
    totalEl.textContent = total;
    headTotal.textContent = total;
    subtotalEl.hidden = discountValue <= 0;
    subtotalEl.textContent = money(subtotalValue);
    discountToggle.textContent = discountValue > 0
      ? "Discount − " + money(discountValue)
      : "+ Discount";
    discountToggle.classList.toggle("is-on", discountValue > 0);
    const n = cartCount();
    cartSub.textContent = n + " item" + (n === 1 ? "" : "s");

    grid.querySelectorAll("[data-add]").forEach((tile) => {
      const id = tile.getAttribute("data-add");
      const line = state.cart.get(id);
      tile.classList.toggle("is-in-cart", Boolean(line));
      const badge = tile.querySelector(".pos-tile-qty");
      if (line && badge) badge.textContent = line.quantity;
      else if (line) {
        const media = tile.querySelector(".pos-tile-media");
        const span = document.createElement("span");
        span.className = "pos-tile-qty";
        span.textContent = line.quantity;
        media.appendChild(span);
      } else if (badge) badge.remove();
    });

    syncCash();
    updateComplete();
  }

  function renderHeldCount() {
    heldCount.textContent = state.held.length;
  }

  function addProduct(product) {
    const id = String(product.id);
    const existing = state.cart.get(id);
    const nextQty = (existing ? existing.quantity : 0) + 1;
    if (nextQty > product.stock) {
      toast("Only " + product.stock + " of " + product.name + " in stock.");
      return;
    }
    state.cart.set(id, { product, quantity: nextQty });
    renderCart();
  }

  function changeQty(id, delta) {
    const line = state.cart.get(id);
    if (!line) return;
    const next = line.quantity + delta;
    if (next <= 0) state.cart.delete(id);
    else if (next > line.product.stock) {
      toast("Only " + line.product.stock + " of " + line.product.name + " in stock.");
      return;
    } else line.quantity = next;
    renderCart();
  }

  function setPayment(method) {
    state.payment = method;
    document.querySelectorAll("[data-pay]").forEach((b) => {
      b.classList.toggle("is-active", b.getAttribute("data-pay") === method);
    });
    el("pos-note").textContent = method === "upi"
      ? "A UPI QR for the exact total is shown after the sale is saved. Confirm once the money arrives."
      : "Collect cash before handing over the goods. Type the amount received to see the change.";
    renderCart();
  }

  /* ---------- held bills ---------- */
  function heldTotal(entry) {
    const gross = (entry.items || []).reduce((sum, it) => sum + Number(it.product.price) * it.quantity, 0);
    return Math.max(gross - (Number(entry.discount) || 0), 0);
  }

  function setLookupHint(text) {
    if (!customerHint) return;
    customerHint.hidden = !text;
    customerHint.textContent = text || "";
  }

  function resetBill() {
    state.cart.clear();
    state.discount = 0;
    if (discountInput) discountInput.value = "";
    if (discountBox) discountBox.hidden = true;
    if (discountToggle) discountToggle.setAttribute("aria-expanded", "false");
    nameInput.value = "";
    phoneInput.value = "";
    tenderedInput.value = "";
    setLookupHint("");
  }

  function holdCurrent() {
    if (!state.cart.size) {
      toast("Add products before holding a bill.");
      return;
    }
    state.held.unshift({
      id: String(Date.now()),
      at: new Date().toISOString(),
      name: nameInput.value.trim(),
      phone: phoneInput.value.trim(),
      discount: discountAmount(),
      items: Array.from(state.cart.values()).map((line) => ({
        quantity: line.quantity,
        product: {
          id: line.product.id,
          name: line.product.name,
          price: line.product.price,
          unit: line.product.unit,
          stock: line.product.stock,
        },
      })),
    });
    saveHeld();
    resetBill();
    renderCart();
    renderHeldCount();
    toast("Bill held. Open “Held bills” to resume it.", "ok");
    if (phoneQuery.matches) setSheet(false);
  }

  function openHeldModal() {
    if (!state.held.length) {
      heldList.innerHTML = '<p class="pos-held-empty">No bills on hold right now.</p>';
    } else {
      heldList.innerHTML = state.held
        .map((entry) => {
          const n = (entry.items || []).reduce((sum, it) => sum + it.quantity, 0);
          const when = new Date(entry.at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
          return (
            '<div class="pos-held-item">' +
            "<div><strong>" + n + " item" + (n === 1 ? "" : "s") + " · " + money(heldTotal(entry)) + "</strong>" +
            "<small>" + when + (entry.name ? " · " + escapeHtml(entry.name) : "") + "</small></div>" +
            '<div style="display:flex;gap:6px;">' +
            '<button type="button" data-resume="' + entry.id + '">Resume</button>' +
            '<button type="button" class="is-danger" data-forget="' + entry.id + '" aria-label="Discard held bill">×</button>' +
            "</div></div>"
          );
        })
        .join("");
    }
    openModal(heldModal);
  }

  function resumeHeld(id) {
    const entry = state.held.find((h) => h.id === id);
    if (!entry) return;
    if (state.cart.size) {
      toast("Hold or clear the current bill before resuming another.");
      return;
    }
    entry.items.forEach((it) => {
      const fresh = state.products.get(String(it.product.id));
      const product = fresh || it.product;
      state.cart.set(String(product.id), { product, quantity: it.quantity });
    });
    nameInput.value = entry.name || "";
    phoneInput.value = entry.phone || "";
    state.discount = Number(entry.discount) || 0;
    discountInput.value = state.discount ? state.discount.toFixed(2) : "";
    setLookupHint("");
    state.held = state.held.filter((h) => h.id !== id);
    saveHeld();
    closeModal(heldModal);
    renderCart();
    renderHeldCount();
    if (phoneQuery.matches) setSheet(true);
    toast("Held bill resumed.", "ok");
  }

  /* ---------- bill sheet (phones) ---------- */
  function setSheet(open) {
    cart.classList.toggle("is-collapsed", !open);
    sheetToggle.setAttribute("aria-expanded", String(open));
    sheetToggle.textContent = open ? "⌄" : "⌃";
    sheetToggle.setAttribute("aria-label", open ? "Hide the bill" : "Show the bill");
  }

  cartHead.addEventListener("click", (event) => {
    if (!phoneQuery.matches || event.target.closest("button:not(.pos-sheet-toggle)")) return;
    setSheet(cart.classList.contains("is-collapsed"));
  });

  /* ---------- modals ---------- */
  function openModal(target) {
    target.hidden = false;
    document.body.style.overflow = "hidden";
  }

  function closeModal(target) {
    target.hidden = true;
    document.body.style.overflow = "";
    if (phoneQuery.matches) setSheet(false);
    searchInput.focus();
  }

  /* ---------- events ---------- */
  grid.addEventListener("click", (event) => {
    const tile = event.target.closest("[data-add]");
    if (!tile) return;
    const product = state.products.get(tile.getAttribute("data-add"));
    if (product) addProduct(product);
  });

  linesBox.addEventListener("click", (event) => {
    const inc = event.target.closest("[data-inc]");
    const dec = event.target.closest("[data-dec]");
    const remove = event.target.closest("[data-remove]");
    if (inc) changeQty(inc.getAttribute("data-inc"), 1);
    if (dec) changeQty(dec.getAttribute("data-dec"), -1);
    if (remove) { state.cart.delete(remove.getAttribute("data-remove")); renderCart(); }
  });

  el("pos-clear").addEventListener("click", () => {
    if (!state.cart.size) return;
    if (!window.confirm("Clear this bill?")) return;
    resetBill();
    renderCart();
  });

  /* ---------- quick picks ---------- */
  if (quickList) {
    quickList.addEventListener("click", (event) => {
      const chip = event.target.closest("[data-quick]");
      if (!chip) return;
      const id = chip.getAttribute("data-quick");
      const product = state.quick.find((p) => String(p.id) === id) || state.products.get(id);
      if (product) addProduct(product);
    });
  }

  /* ---------- bill discount ---------- */
  function setDiscount(value, fillInput) {
    let next = Number(value) || 0;
    if (next < 0) next = 0;
    next = Math.min(next, cartSubtotal());
    state.discount = Math.round(next * 100) / 100;
    if (fillInput !== false) discountInput.value = state.discount ? state.discount.toFixed(2) : "";
    renderCart();
  }

  discountToggle.addEventListener("click", () => {
    discountBox.hidden = !discountBox.hidden;
    discountToggle.setAttribute("aria-expanded", String(!discountBox.hidden));
    if (!discountBox.hidden) discountInput.focus();
  });

  discountInput.addEventListener("input", () => setDiscount(discountInput.value, false));

  discountBox.addEventListener("click", (event) => {
    const pct = event.target.closest("[data-discount-pct]");
    const flat = event.target.closest("[data-discount-flat]");
    if (pct) setDiscount(cartSubtotal() * Number(pct.getAttribute("data-discount-pct")) / 100);
    else if (flat) setDiscount(Number(flat.getAttribute("data-discount-flat")));
  });

  el("pos-discount-clear").addEventListener("click", () => {
    setDiscount(0);
    discountBox.hidden = true;
    discountToggle.setAttribute("aria-expanded", "false");
  });

  /* ---------- returning customer lookup ---------- */
  let lookupTimer = null;
  phoneInput.addEventListener("input", () => {
    clearTimeout(lookupTimer);
    const digits = phoneInput.value.replace(/\D/g, "");
    if (digits.length < 10) {
      setLookupHint("");
      return;
    }
    setLookupHint("Looking up…");
    lookupTimer = setTimeout(async () => {
      try {
        const res = await fetch(
          "/dashboard/counter/lookup/?phone=" + encodeURIComponent(digits.slice(-10)),
          { headers: { Accept: "application/json" } }
        );
        if (!res.ok) { setLookupHint(""); return; }
        const data = await res.json();
        if (data.found) {
          if (!nameInput.value.trim() && data.name && data.name !== "Walk-in customer") {
            nameInput.value = data.name;
          }
          setLookupHint(
            "Returning customer · " + data.bills + " bill" + (Number(data.bills) === 1 ? "" : "s") +
            (data.last_visit ? " · last " + data.last_visit : "")
          );
        } else {
          setLookupHint("New customer");
        }
      } catch (err) { setLookupHint(""); }
    }, 350);
  });

  el("pos-hold").addEventListener("click", holdCurrent);
  el("pos-held-btn").addEventListener("click", openHeldModal);
  el("pos-held-close").addEventListener("click", () => closeModal(heldModal));

  heldModal.addEventListener("click", (event) => {
    if (event.target === heldModal) closeModal(heldModal);
    const resume = event.target.closest("[data-resume]");
    const forget = event.target.closest("[data-forget]");
    if (resume) resumeHeld(resume.getAttribute("data-resume"));
    if (forget) {
      state.held = state.held.filter((h) => h.id !== forget.getAttribute("data-forget"));
      saveHeld();
      renderHeldCount();
      openHeldModal();
    }
  });

  document.querySelectorAll("[data-pay]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.disabled) return;
      setPayment(btn.getAttribute("data-pay"));
    });
  });

  tenderedInput.addEventListener("input", () => {
    syncCash();
    updateComplete();
  });

  chipsBox.addEventListener("click", (event) => {
    const chip = event.target.closest("[data-tender]");
    if (!chip) return;
    tenderedInput.value = chip.getAttribute("data-tender");
    syncCash();
    updateComplete();
  });

  let searchTimer = null;
  searchInput.addEventListener("input", () => {
    state.query = searchInput.value.trim();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadProducts, 220);
  });

  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      if (state.lastResults.length) addProduct(state.lastResults[0]);
      searchInput.select();
    }
  });

  el("pos-cats").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-category]");
    if (!chip) return;
    document.querySelectorAll("[data-category]").forEach((c) => c.classList.remove("is-active"));
    chip.classList.add("is-active");
    state.category = chip.getAttribute("data-category");
    loadProducts();
  });

  completeBtn.addEventListener("click", async () => {
    if (state.busy || state.cart.size === 0) return;
    const { total, hasTender, raw, short } = tenderState();
    if (state.payment === "cash" && short) {
      toast("Cash received is less than the total.");
      return;
    }
    const changeDue = state.payment === "cash" && hasTender && raw > total ? raw - total : 0;

    state.busy = true;
    renderCart();
    try {
      const payload = {
        items: Array.from(state.cart.values()).map((line) => ({
          product_id: Number(line.product.id),
          quantity: line.quantity,
        })),
        customer_name: nameInput.value.trim(),
        phone: phoneInput.value.trim(),
        discount: discountAmount(),
        payment_method: state.payment,
      };
      const res = await fetch("/dashboard/counter/checkout/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrf,
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) {
        toast(data.message || "Could not save the sale.");
        return;
      }
      showSuccess(data, changeDue);
      resetBill();
      if (data.today_bills != null && todayChip) {
        todayChip.innerHTML = "Today: <strong>" + data.today_bills + "</strong> bill" +
          (Number(data.today_bills) === 1 ? "" : "s") + " · " + money(data.today_total);
      }
      loadProducts();
    } catch (err) {
      toast("Network problem — the sale was not saved. Check the connection and retry.");
    } finally {
      state.busy = false;
      renderCart();
    }
  });

  /* ---------- success modal ---------- */
  function showSuccess(data, changeDue) {
    modalTitle.textContent = data.paid ? "Sale complete" : "Sale saved — awaiting UPI payment";
    modalSub.textContent = data.order_number + " · " + money(data.total) + " · " + data.payment_method + " (" + data.payment_status + ")";
    receiptLink.href = data.receipt_url;
    if (printLink) printLink.href = data.receipt_url + "?print=1";

    if (changeDue > 0) {
      changeLine.hidden = false;
      changeLine.textContent = "Return change: " + money(changeDue);
    } else {
      changeLine.hidden = true;
      changeLine.textContent = "";
    }

    if (data.qr) {
      qrImage.src = data.qr;
      qrWrap.hidden = false;
    } else {
      qrWrap.hidden = true;
      qrImage.removeAttribute("src");
    }
    openModal(modal);
    if (phoneQuery.matches) setSheet(false);
  }

  el("pos-new-sale").addEventListener("click", () => closeModal(modal));
  modal.addEventListener("click", (event) => {
    if (event.target === modal) closeModal(modal);
  });

  document.addEventListener("keydown", (event) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "");
    if (event.key === "Escape") {
      if (!modal.hidden) closeModal(modal);
      if (!heldModal.hidden) closeModal(heldModal);
      return;
    }
    if (event.key === "F2" || (event.key === "/" && !typing)) {
      event.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      completeBtn.click();
    }
  });

  /* ---------- clock ---------- */
  const clock = el("pos-clock");
  if (clock) {
    const tick = () => {
      const now = new Date();
      clock.textContent = now.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
    };
    tick();
    setInterval(tick, 30000);
  }

  if (typeof phoneQuery.addEventListener === "function") {
    phoneQuery.addEventListener("change", (event) => setSheet(!event.matches));
  }
  setSheet(!phoneQuery.matches);

  renderHeldCount();
  renderCart();
  loadProducts();
})();
