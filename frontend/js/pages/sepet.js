/**
 * Pazarist Sepet ve Sipariş Oluşturma Sayfa Denetleyicisi
 */
import { clearElement, createEl, formatCurrency, requireRoleGuard } from "../api/client.js";
import {
  createOrder,
  deleteCartItem,
  getMyCart,
  updateCartItem,
} from "../api/engagement.js";
import { applyCartCoupon } from "../api/promotions.js";
import { renderEmptyState } from "../components/emptyState.js";
import { initNavbar } from "../components/navbar.js";
import { showToast } from "../components/toast.js";

const cartContent = document.getElementById("cart-content");
const coolingAlert = document.getElementById("cart-cooling-alert");
const budgetAlert = document.getElementById("cart-budget-alert");

async function loadCart() {
  clearElement(cartContent);
  cartContent.appendChild(
    createEl("div", {
      className: "skeleton-card",
      children: [
        createEl("div", { className: "skeleton skeleton-line" }),
        createEl("div", { className: "skeleton skeleton-line short" }),
      ],
    })
  );

  try {
    const cart = await getMyCart();
    renderCart(cart);
  } catch (err) {
    clearElement(cartContent);
    renderEmptyState(cartContent, {
      title: "Sepet yüklenemedi",
      description: err.message || "Lütfen daha sonra tekrar deneyin.",
      actionLabel: "Tekrar Dene",
      onAction: loadCart,
    });
  }
}

function renderCart(cart) {
  clearElement(cartContent);

  if (cart.has_cooling_off_notice && cart.cooling_off_notice) {
    coolingAlert.textContent = cart.cooling_off_notice.message;
    coolingAlert.hidden = false;
  } else {
    coolingAlert.hidden = true;
  }

  if (budgetAlert) {
    clearElement(budgetAlert);
    if (cart.budget_warning && cart.budget_warning.active) {
      budgetAlert.appendChild(
        createEl("div", {
          className: "stack-sm",
          children: [
            createEl("strong", { text: "Aylık Bütçe Aşım Uyarısı" }),
            createEl("p", {
              text: cart.budget_warning.message,
              attrs: { style: "margin:0" },
            }),
            createEl("div", {
              className: "row",
              attrs: { style: "gap:8px;flex-wrap:wrap" },
              children: [
                createEl("a", {
                  className: "btn btn-outline btn-sm",
                  text: "72 Saat Bekleme Listesi",
                  attrs: { href: "./suzgec.html" },
                }),
                createEl("a", {
                  className: "btn btn-outline btn-sm",
                  text: "Bütçemi Yönet",
                  attrs: { href: "./pages/butcem.html" },
                }),
              ],
            }),
          ],
        })
      );
      budgetAlert.hidden = false;
    } else {
      budgetAlert.hidden = true;
    }
  }

  const stores = cart.stores || [];
  if (stores.length === 0) {
    renderEmptyState(cartContent, {
      title: "Sepetiniz şu anda boş",
      description: "Mahallenizdeki esnafların Ana Vitrin ve Arka Raf ürünlerini keşfedebilirsiniz.",
      actionLabel: "Keşfe Başla",
      actionHref: "./kesif.html",
    });
    return;
  }

  for (const storeGroup of stores) {
    const itemsList = createEl("div", { className: "stack" });

    for (const item of storeGroup.items || []) {
      const qtyLabel = createEl("span", {
        text: `${item.quantity} adet`,
        attrs: { style: "font-weight:700;min-width:64px;text-align:center" },
      });

      const decBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: "−",
        attrs: {
          type: "button",
          disabled: item.quantity <= 1,
          "aria-label": `${item.product_name} adedini azalt`,
        },
      });
      decBtn.addEventListener("click", async () => {
        try {
          const updated = await updateCartItem(item.id, item.quantity - 1);
          renderCart(updated);
        } catch (err) {
          showToast(err.message || "Adet güncellenemedi.", { type: "danger" });
        }
      });

      const incBtn = createEl("button", {
        className: "btn btn-outline btn-sm",
        text: "+",
        attrs: {
          type: "button",
          disabled: item.quantity >= item.stock_quantity,
          "aria-label": `${item.product_name} adedini artır`,
        },
      });
      incBtn.addEventListener("click", async () => {
        try {
          const updated = await updateCartItem(item.id, item.quantity + 1);
          renderCart(updated);
        } catch (err) {
          showToast(err.message || "Adet güncellenemedi.", { type: "danger" });
        }
      });

      const removeBtn = createEl("button", {
        className: "btn btn-ghost btn-sm",
        text: "Kaldır",
        attrs: { type: "button" },
      });
      removeBtn.addEventListener("click", async () => {
        try {
          const updated = await deleteCartItem(item.id);
          showToast("Ürün sepetten kaldırıldı.", { type: "info" });
          renderCart(updated);
        } catch (err) {
          showToast(err.message || "Ürün kaldırılamadı.", { type: "danger" });
        }
      });

      const row = createEl("div", {
        className: "card",
        children: [
          createEl("div", {
            className: "cluster",
            attrs: { style: "justify-content:space-between" },
            children: [
              createEl("div", {
                children: [
                  createEl("strong", { text: item.product_name }),
                  createEl("p", {
                    className: "meta-text",
                    text: `Birim: ${formatCurrency(item.unit_price)} · Toplam: ${formatCurrency(item.line_total)}`,
                  }),
                  item.availability_message
                    ? createEl("p", { className: "form-error", text: item.availability_message })
                    : null,
                ],
              }),
              createEl("div", {
                className: "cluster",
                children: [decBtn, qtyLabel, incBtn, removeBtn],
              }),
            ],
          }),
        ],
      });
      itemsList.appendChild(row);
    }

    // Teslimat ve Sipariş Formu
    const deliverySelect = createEl("select", {
      className: "select",
      attrs: { id: `delivery-method-${storeGroup.store_id}` },
    });
    if (storeGroup.offers_pickup) {
      deliverySelect.appendChild(
        createEl("option", {
          text: "Mağazadan Teslim Alma (Gel-Al Kodu)",
          attrs: { value: "magazadan_teslim" },
        })
      );
    }
    if (storeGroup.offers_local_delivery) {
      deliverySelect.appendChild(
        createEl("option", {
          text: "Yerel Teslimat (Adrese Teslim)",
          attrs: { value: "yerel_teslimat" },
        })
      );
    }

    const pickupSlotInput = createEl("input", {
      className: "input",
      attrs: {
        type: "text",
        maxlength: 60,
        placeholder: "Örn: Bugün 16:00 - 18:00",
      },
    });
    const pickupGroup = createEl("div", {
      className: "form-group",
      children: [
        createEl("label", { className: "form-label", text: "Gel-Al Saat Aralığı (Opsiyonel)" }),
        pickupSlotInput,
      ],
    });

    const addressInput = createEl("textarea", {
      className: "textarea",
      attrs: {
        maxlength: 300,
        placeholder: "Açık teslimat adresiniz (en az 10 karakter)...",
      },
    });
    const addressGroup = createEl("div", {
      className: "form-group",
      attrs: { hidden: true },
      children: [
        createEl("label", { className: "form-label", text: "Yerel Teslimat Adresi" }),
        addressInput,
      ],
    });

    const noteInput = createEl("input", {
      className: "input",
      attrs: {
        type: "text",
        maxlength: 300,
        placeholder: "Esnafa notunuz (isteğe bağlı)...",
      },
    });

    const syncDeliveryFields = () => {
      const isLocal = deliverySelect.value === "yerel_teslimat";
      addressGroup.hidden = !isLocal;
      pickupGroup.hidden = isLocal;
    };
    deliverySelect.addEventListener("change", syncDeliveryFields);
    syncDeliveryFields();

    let appliedCoupon = null;

    const couponInput = createEl("input", {
      className: "input",
      attrs: {
        type: "text",
        maxlength: 32,
        placeholder: "Örn: MAHALLE15",
        "aria-label": `${storeGroup.store_name} için kupon kodu`,
        style: "text-transform:uppercase",
      },
    });
    const couponApplyBtn = createEl("button", {
      className: "btn btn-secondary btn-sm",
      text: "Kupon Uygula",
      attrs: { type: "button" },
    });
    const couponRemoveBtn = createEl("button", {
      className: "btn btn-outline btn-sm",
      text: "Kaldır",
      attrs: { type: "button", hidden: true },
    });
    const couponFeedbackEl = createEl("p", {
      className: "meta-text",
      attrs: { hidden: true, style: "margin:0" },
    });

    const summarySubtotalEl = createEl("span", { text: formatCurrency(storeGroup.subtotal) });
    const summaryDiscountRow = createEl("div", {
      className: "cluster",
      attrs: { hidden: true, style: "justify-content:space-between;color:var(--color-primary)" },
      children: [
        createEl("span", { text: "Kupon İndirimi" }),
        createEl("strong", { text: "-0,00 TL" }),
      ],
    });
    const summaryTotalEl = createEl("strong", { text: formatCurrency(storeGroup.subtotal) });

    const submitOrderBtn = createEl("button", {
      className: "btn",
      text: `Siparişi Onayla (${formatCurrency(storeGroup.subtotal)})`,
      attrs: { type: "submit" },
    });

    const syncOrderTotals = () => {
      const subtotalNum = Number(storeGroup.subtotal || 0);
      if (appliedCoupon) {
        const discountNum = Number(appliedCoupon.discount_amount || 0);
        const finalNum = Number(appliedCoupon.final_total ?? Math.max(0, subtotalNum - discountNum));
        summaryDiscountRow.hidden = false;
        summaryDiscountRow.lastElementChild.textContent = `-${formatCurrency(discountNum)}`;
        summaryTotalEl.textContent = formatCurrency(finalNum);
        submitOrderBtn.textContent = `Siparişi Onayla (${formatCurrency(finalNum)})`;
      } else {
        summaryDiscountRow.hidden = true;
        summaryTotalEl.textContent = formatCurrency(subtotalNum);
        submitOrderBtn.textContent = `Siparişi Onayla (${formatCurrency(subtotalNum)})`;
      }
    };

    couponApplyBtn.addEventListener("click", async () => {
      const code = couponInput.value.trim().toUpperCase();
      if (code.length < 3) {
        showToast("Lütfen en az 3 karakterli geçerli bir kupon kodu girin.", {
          type: "warning",
        });
        couponInput.focus();
        return;
      }
      couponApplyBtn.disabled = true;
      couponApplyBtn.textContent = "Kontrol ediliyor...";
      try {
        const res = await applyCartCoupon({ code, store_id: storeGroup.store_id });
        appliedCoupon = res;
        couponInput.value = res.coupon_code;
        couponInput.readOnly = true;
        couponRemoveBtn.hidden = false;
        couponFeedbackEl.hidden = false;
        couponFeedbackEl.className = "alert alert-success";
        couponFeedbackEl.textContent = res.message;
        syncOrderTotals();
        showToast(res.message, { type: "success" });
      } catch (err) {
        appliedCoupon = null;
        couponFeedbackEl.hidden = false;
        couponFeedbackEl.className = "alert alert-danger";
        couponFeedbackEl.textContent = err.message || "Kupon uygulanamadı.";
        syncOrderTotals();
        showToast(err.message || "Kupon uygulanamadı.", { type: "danger" });
      } finally {
        couponApplyBtn.disabled = false;
        couponApplyBtn.textContent = "Kupon Uygula";
      }
    });

    couponRemoveBtn.addEventListener("click", () => {
      appliedCoupon = null;
      couponInput.readOnly = false;
      couponInput.value = "";
      couponRemoveBtn.hidden = true;
      couponFeedbackEl.hidden = true;
      syncOrderTotals();
      showToast("Kupon kaldırıldı.", { type: "info" });
    });

    const couponBox = createEl("div", {
      className: "coupon-box stack",
      children: [
        createEl("label", {
          className: "form-label",
          text: "Esnaf Sadakat Kuponu",
        }),
        createEl("div", {
          className: "cluster",
          children: [couponInput, couponApplyBtn, couponRemoveBtn],
        }),
        couponFeedbackEl,
        createEl("div", {
          className: "stack",
          attrs: { style: "gap:var(--space-1);padding-top:var(--space-2)" },
          children: [
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between" },
              children: [createEl("span", { className: "meta-text", text: "Ara Toplam" }), summarySubtotalEl],
            }),
            summaryDiscountRow,
            createEl("div", {
              className: "cluster",
              attrs: { style: "justify-content:space-between;font-size:var(--text-lg)" },
              children: [createEl("strong", { text: "Ödenecek Tutar" }), summaryTotalEl],
            }),
          ],
        }),
      ],
    });

    const orderForm = createEl("form", {
      className: "stack",
      children: [
        couponBox,
        createEl("div", {
          className: "form-group",
          children: [
            createEl("label", {
              className: "form-label",
              text: "Teslimat Yöntemi",
              attrs: { for: `delivery-method-${storeGroup.store_id}` },
            }),
            deliverySelect,
          ],
        }),
        pickupGroup,
        addressGroup,
        createEl("div", {
          className: "form-group",
          children: [
            createEl("label", { className: "form-label", text: "Sipariş Notu" }),
            noteInput,
          ],
        }),
        submitOrderBtn,
      ],
    });

    orderForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const method = deliverySelect.value;
      const address = addressInput.value.trim();
      if (method === "yerel_teslimat" && address.length < 10) {
        showToast("Yerel teslimat için en az 10 karakterlik açık adres girmelisiniz.", {
          type: "warning",
        });
        return;
      }
      submitOrderBtn.disabled = true;
      submitOrderBtn.textContent = "Sipariş oluşturuluyor...";
      try {
        const res = await createOrder({
          store_id: storeGroup.store_id,
          delivery_method: method,
          delivery_address: method === "yerel_teslimat" ? address : null,
          pickup_time_slot: method === "magazadan_teslim" ? pickupSlotInput.value.trim() || null : null,
          customer_note: noteInput.value.trim() || null,
          coupon_code: appliedCoupon ? appliedCoupon.coupon_code : null,
        });
        showToast(res.message || "Siparişiniz oluşturuldu!", { type: "success", durationMs: 7000 });
        window.location.href = "./siparislerim.html";
      } catch (err) {
        showToast(err.message || "Sipariş oluşturulamadı.", { type: "danger" });
        submitOrderBtn.disabled = false;
        syncOrderTotals();
      }
    });

    const storeCard = createEl("section", {
      className: "card card-lg stack",
      children: [
        createEl("div", {
          className: "cluster",
          attrs: { style: "justify-content:space-between" },
          children: [
            createEl("h2", {
              className: "section-title",
              text: storeGroup.store_name,
              attrs: { style: "font-size:var(--text-xl)" },
            }),
            createEl("span", {
              className: "badge badge-vitrin",
              text: `${storeGroup.store_district}, ${storeGroup.store_city}`,
            }),
          ],
        }),
        itemsList,
        createEl("hr", { className: "divider" }),
        orderForm,
      ],
    });

    cartContent.appendChild(storeCard);
  }
}

requireRoleGuard(["musteri"]).then(async (user) => {
  if (!user) return;
  await initNavbar({ activePage: "cart" });
  loadCart();
});
