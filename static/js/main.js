/* ==========================================================================
   المتجر الملكي - السكربت الرئيسي الموحد والنظيف
   ========================================================================== */

let cart = JSON.parse(localStorage.getItem('luxury_cart')) || [];
let activePreviewVariant = null;

document.addEventListener('DOMContentLoaded', () => {
    updateCartUI();
    setupColorSwatches();
    setupSearchFilter();
    setupCategoryChips();
});

// ----------------- فتح وإغلاق السلة -----------------

function openCartDrawer() {
    const overlay = document.getElementById('cart-drawer-overlay');
    const drawer = document.getElementById('cart-drawer');
    if (overlay) overlay.classList.add('active');
    if (drawer) drawer.classList.add('active');
}

function closeCartDrawer() {
    const overlay = document.getElementById('cart-drawer-overlay');
    const drawer = document.getElementById('cart-drawer');
    if (overlay) overlay.classList.remove('active');
    if (drawer) drawer.classList.remove('active');
}

// ----------------- فتح وإغلاق النوافذ -----------------

function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add('active');
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove('active');
}

function scrollToProducts() {
    const section = document.getElementById('products-section');
    if (section) section.scrollIntoView({ behavior: 'smooth' });
}

// ----------------- السلة (Cart Logic) -----------------

function saveCart() {
    localStorage.setItem('luxury_cart', JSON.stringify(cart));
    updateCartUI();
}

function addToCart(productId, title, price, imageUrl, qty = 1, variantId = null, colorName = '', selectedSize = '') {
    const existingIndex = cart.findIndex(i => 
        i.product_id === productId && 
        i.variant_id === variantId && 
        i.selected_size === selectedSize
    );

    if (existingIndex > -1) {
        cart[existingIndex].quantity += qty;
    } else {
        cart.push({
            product_id: productId,
            title: title,
            price: price,
            image_url: imageUrl,
            variant_id: variantId,
            color_name: colorName,
            selected_size: selectedSize,
            quantity: qty
        });
    }

    saveCart();
    openCartDrawer();
}

function updateCartQty(index, delta) {
    if (cart[index]) {
        cart[index].quantity += delta;
        if (cart[index].quantity <= 0) {
            cart.splice(index, 1);
        }
        saveCart();
    }
}

function removeFromCart(index) {
    cart.splice(index, 1);
    saveCart();
}

function updateCartUI() {
    const countEl = document.getElementById('cart-count');
    const totalEl = document.getElementById('cart-total-price');
    const listEl = document.getElementById('cart-items-list');

    const totalCount = cart.reduce((sum, item) => sum + item.quantity, 0);
    const totalPrice = cart.reduce((sum, item) => sum + (item.price * item.quantity), 0);

    if (countEl) countEl.textContent = totalCount;
    if (totalEl) totalEl.textContent = totalPrice.toFixed(2) + ' $';

    if (!listEl) return;

    if (cart.length === 0) {
        listEl.innerHTML = `
            <div style="text-align:center; padding: 2.5rem 1rem; color: var(--text-secondary);">
                <div style="font-size:2.5rem; margin-bottom:8px;">🛍️</div>
                <p>سلة المشتريات فارغة حالياً</p>
            </div>
        `;
        return;
    }

    listEl.innerHTML = cart.map((item, idx) => `
        <div class="cart-item-card">
            <img src="${item.image_url}" class="cart-item-img" alt="${item.title}">
            <div class="cart-item-info">
                <div class="cart-item-title">${item.title}</div>
                <div class="cart-item-meta">
                    ${item.color_name ? `الخامة: ${item.color_name}` : ''}
                    ${item.selected_size ? ` | مقاس: ${item.selected_size}` : ''}
                </div>
                <div class="cart-item-price">${(item.price * item.quantity).toFixed(2)} $</div>
                <div class="cart-qty-ctrls">
                    <button class="btn-qty-mini" onclick="updateCartQty(${idx}, -1)">-</button>
                    <span style="font-weight:bold; font-size:0.88rem;">${item.quantity}</span>
                    <button class="btn-qty-mini" onclick="updateCartQty(${idx}, 1)">+</button>
                    <button class="btn-remove-item" onclick="removeFromCart(${idx})">حذف</button>
                </div>
            </div>
        </div>
    `).join('');
}

// ----------------- تبديل الألوان والصور التفاعلية -----------------

function setupColorSwatches() {
    document.querySelectorAll('.color-swatch-circle').forEach(btn => {
        btn.addEventListener('click', function() {
            const targetImgId = this.getAttribute('data-target-img');
            const newImg = this.getAttribute('data-image');
            const imgEl = document.getElementById(targetImgId);
            if (imgEl && newImg) {
                imgEl.src = newImg;
            }
            this.parentElement.querySelectorAll('.color-swatch-circle').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
        });
    });
}

// ----------------- معاينة المنتج Quick Preview -----------------

function openPreviewModal(productId) {
    fetch(`/api/product/${productId}`)
        .then(res => res.json())
        .then(data => {
            if (!data.success) {
                alert(data.message);
                return;
            }

            const p = data.product;
            const variants = data.variants || [];

            document.getElementById('preview-title').textContent = p.title;
            document.getElementById('preview-price').textContent = `${p.price} $`;
            document.getElementById('preview-stock').textContent = `المتوفر بالمخزون: ${p.stock} قطعة`;
            document.getElementById('preview-desc').textContent = p.description || 'قطعة فاخرة مصنعة بحرفية عالية.';
            
            const mainImg = document.getElementById('preview-img');
            mainImg.src = p.main_image_url;

            activePreviewVariant = {
                product_id: p.id,
                title: p.title,
                price: p.price,
                image_url: p.main_image_url,
                variant_id: null,
                color_name: ''
            };

            const swatchesContainer = document.getElementById('preview-swatches-container');
            if (swatchesContainer) {
                if (variants.length > 0) {
                    swatchesContainer.innerHTML = variants.map((v, idx) => `
                        <button class="color-swatch-circle ${idx === 0 ? 'active' : ''}" 
                                style="background-color: ${v.color_code || '#d4af37'};"
                                title="${v.color_name}"
                                onclick="selectPreviewVariant('${v.image_url}', '${v.color_name}', ${v.id}, this)">
                        </button>
                    `).join('');

                    selectPreviewVariant(variants[0].image_url, variants[0].color_name, variants[0].id, swatchesContainer.children[0]);
                } else {
                    swatchesContainer.innerHTML = `<span style="font-size:0.85rem; color:var(--text-secondary);">اللون الأصلي المصور</span>`;
                }
            }

            openModal('product-preview-modal');
        });
}

function selectPreviewVariant(imgUrl, colorName, variantId, btn) {
    document.getElementById('preview-img').src = imgUrl;
    if (btn && btn.parentElement) {
        btn.parentElement.querySelectorAll('.color-swatch-circle').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
    }
    if (activePreviewVariant) {
        activePreviewVariant.image_url = imgUrl;
        activePreviewVariant.color_name = colorName;
        activePreviewVariant.variant_id = variantId;
    }
}

function addFromPreviewToCart() {
    if (!activePreviewVariant) return;
    const qtyInput = document.getElementById('preview-qty-input');
    const qty = qtyInput ? parseInt(qtyInput.value) || 1 : 1;

    addToCart(
        activePreviewVariant.product_id,
        activePreviewVariant.title,
        activePreviewVariant.price,
        activePreviewVariant.image_url,
        qty,
        activePreviewVariant.variant_id,
        activePreviewVariant.color_name
    );

    closeModal('product-preview-modal');
}

// ----------------- إرسال الطلب (Submit Order) -----------------

function submitOrder(e) {
    e.preventDefault();

    const name = document.getElementById('checkout-name').value.trim();
    const phone = document.getElementById('checkout-phone').value.trim();
    const address = document.getElementById('checkout-address').value.trim();

    if (cart.length === 0) {
        alert('سلة المشتريات فارغة!');
        return;
    }

    const payload = {
        customer_name: name,
        phone: phone,
        address: address,
        total_price: cart.reduce((sum, item) => sum + (item.price * item.quantity), 0),
        items: cart
    };

    fetch('/api/orders/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            alert(`🎉 ${data.message}\nرقم طلبك: ${data.order_number}`);
            
            // فتح الواتساب تلقائياً
            if (data.whatsapp_message) {
                const waUrl = `https://wa.me/966500000000?text=${encodeURIComponent(data.whatsapp_message)}`;
                window.open(waUrl, '_blank');
            }

            cart = [];
            saveCart();
            closeModal('checkout-modal');
            closeCartDrawer();
        } else {
            alert(`❌ ${data.message}`);
        }
    })
    .catch(err => {
        alert('حدث خطأ أثناء الاتصال، يرجى إعادة المحاولة.');
    });
}

// ----------------- تقديم التقييمات -----------------

function submitReview(e) {
    e.preventDefault();
    const name = document.getElementById('review-name').value.trim();
    const rating = document.getElementById('review-rating').value;
    const comment = document.getElementById('review-comment').value.trim();

    fetch('/api/reviews/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_name: name, rating, comment })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        closeModal('reviews-modal');
    });
}

// ----------------- البحث والتصفية -----------------

function setupSearchFilter() {
    const input = document.getElementById('search-input');
    if (!input) return;

    input.addEventListener('input', function() {
        const query = this.value.trim().toLowerCase();
        document.querySelectorAll('.product-card').forEach(card => {
            const title = card.getAttribute('data-title').toLowerCase();
            if (title.includes(query)) {
                card.style.display = 'flex';
            } else {
                card.style.display = 'none';
            }
        });
    });
}

function setupCategoryChips() {
    document.querySelectorAll('.category-chip').forEach(btn => {
        btn.addEventListener('click', function() {
            const catId = this.getAttribute('data-category-id');
            document.querySelectorAll('.category-chip').forEach(b => b.classList.remove('active'));
            this.classList.add('active');

            document.querySelectorAll('.product-card').forEach(card => {
                if (catId === 'all' || card.getAttribute('data-category-id') === catId) {
                    card.style.display = 'flex';
                } else {
                    card.style.display = 'none';
                }
            });
        });
    });
}
