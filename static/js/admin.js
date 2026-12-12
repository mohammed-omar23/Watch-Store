/* ==========================================================================
   لوحة التحكم الإدارية - السكربت الموحد والشامل
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    loadAdminStats();
    loadAdminOrders();
    loadAdminCategories();
    loadAdminProducts();
    loadAdminReviews();
    loadBlacklist();

    setupTabNavigation();
});

function setupTabNavigation() {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const tabId = this.getAttribute('data-tab');
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

            this.classList.add('active');
            const target = document.getElementById(tabId);
            if (target) target.classList.add('active');
        });
    });
}

function openAdminModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.add('active');
}

function closeAdminModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) modal.classList.remove('active');
}

// ----------------- الإحصائيات (Stats) -----------------

function loadAdminStats() {
    fetch('/api/admin/stats')
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                document.getElementById('stat-sales').textContent = `$${data.total_sales}`;
                document.getElementById('stat-orders').textContent = data.active_orders;
                document.getElementById('stat-products').textContent = data.total_products;
                document.getElementById('stat-blacklist').textContent = data.blacklist_count;
            }
        });
}

// ----------------- الطلبات (Orders) -----------------

function loadAdminOrders() {
    fetch('/api/admin/orders')
        .then(res => res.json())
        .then(data => {
            const tbody = document.getElementById('admin-orders-tbody');
            if (!tbody) return;

            if (!data.success || data.orders.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" style="color:var(--text-secondary);">لا توجد طلبات حالياً.</td></tr>`;
                return;
            }

            tbody.innerHTML = data.orders.map(o => {
                const itemsStr = o.items.map(i => `${i.product_title || 'منتج'} x${i.quantity}`).join(', ');
                const waText = encodeURIComponent(`مرحباً ${o.customer_name}، بخصوص طلبكم رقم ${o.order_number}`);
                return `
                    <tr>
                        <td><strong>${o.order_number}</strong></td>
                        <td>${o.customer_name}<br><small style="color:var(--text-secondary);">${o.phone}</small></td>
                        <td style="max-width:200px;">${itemsStr}</td>
                        <td style="color:var(--accent-gold); font-weight:800;">${o.total_price} $</td>
                        <td>
                            <select onchange="updateOrderStatus(${o.id}, this.value)" class="form-select" style="padding:4px 8px; font-size:0.85rem;">
                                <option value="قيد الانتظار" ${o.status === 'قيد الانتظار' ? 'selected' : ''}>قيد الانتظار</option>
                                <option value="تم الشحن" ${o.status === 'تم الشحن' ? 'selected' : ''}>تم الشحن</option>
                                <option value="ملغى" ${o.status === 'ملغى' ? 'selected' : ''}>ملغى</option>
                            </select>
                        </td>
                        <td>
                            <a href="https://wa.me/${o.phone}?text=${waText}" target="_blank" class="action-btn-sm edit" style="text-decoration:none;">📱 واتساب</a>
                        </td>
                        <td>
                            <button class="action-btn-sm delete" onclick="deleteOrder(${o.id})">حذف</button>
                        </td>
                    </tr>
                `;
            }).join('');
        });
}

function updateOrderStatus(orderId, newStatus) {
    fetch('/api/admin/orders/status', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_id: orderId, status: newStatus })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminStats();
    });
}

function deleteOrder(orderId) {
    if (!confirm('هل أنت تأكد من حذف هذا الطلب؟')) return;
    fetch('/api/admin/orders/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_id: orderId })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminOrders();
        loadAdminStats();
    });
}

function clearAllOrders() {
    if (!confirm('⚠️ تحذير: هل أنت تأكد من تصفير وحذف جميع الطلبات؟')) return;
    fetch('/api/admin/orders/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clear_all: true })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminOrders();
        loadAdminStats();
    });
}

// ----------------- المجموعات (Categories) -----------------

function loadAdminCategories() {
    fetch('/api/admin/categories')
        .then(res => res.json())
        .then(data => {
            const listContainer = document.getElementById('admin-categories-list');
            const selectContainer = document.getElementById('prod-category-select');
            
            if (data.success && data.categories) {
                if (listContainer) {
                    listContainer.innerHTML = data.categories.map(c => `
                        <div style="display:flex; justify-content:space-between; align-items:center; background:var(--bg-input); padding:10px 15px; border-radius:8px; border:1px solid var(--border-color);">
                            <div style="display:flex; align-items:center; gap:10px;">
                                <img src="${c.image_url}" style="width:40px; height:40px; object-fit:cover; border-radius:6px;">
                                <strong>${c.name}</strong>
                            </div>
                            <div>
                                <button class="action-btn-sm edit" onclick="openEditCategoryModal(${c.id}, '${c.name}', '${c.image_url}')">تعديل</button>
                                <button class="action-btn-sm delete" onclick="deleteCategory(${c.id})">حذف</button>
                            </div>
                        </div>
                    `).join('');
                }

                if (selectContainer) {
                    selectContainer.innerHTML = data.categories.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
                }
            }
        });
}

function submitCategoryForm(e, isEdit = false) {
    e.preventDefault();
    const form = e.target;
    const formData = new FormData(form);
    formData.append('action', isEdit ? 'edit' : 'add');

    fetch('/api/admin/categories', {
        method: 'POST',
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        if (data.success) {
            closeAdminModal(isEdit ? 'edit-category-modal' : 'add-category-modal');
            loadAdminCategories();
        }
    });
}

function openEditCategoryModal(id, name, imageUrl) {
    document.getElementById('edit-cat-id').value = id;
    document.getElementById('edit-cat-name').value = name;
    document.getElementById('edit-cat-image-url').value = imageUrl;
    openAdminModal('edit-category-modal');
}

function deleteCategory(catId) {
    if (!confirm('هل أنت تأكد من حذف هذه المجموعة؟')) return;
    fetch('/api/admin/categories', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'delete', id: catId })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminCategories();
    });
}

// ----------------- المنتجات والألوان (Products) -----------------

function loadAdminProducts() {
    fetch('/api/admin/products')
        .then(res => res.json())
        .then(data => {
            const container = document.getElementById('admin-products-list');
            if (!container) return;

            if (!data.success || data.products.length === 0) {
                container.innerHTML = `<div style="text-align:center; padding:2rem; color:var(--text-secondary);">لا توجد منتجات مسجلة.</div>`;
                return;
            }

            container.innerHTML = data.products.map(p => `
                <div style="background:var(--bg-input); border:1px solid var(--border-color); border-radius:10px; padding:14px; margin-bottom:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:15px;">
                    <div style="display:flex; align-items:center; gap:15px;">
                        <img src="${p.main_image_url}" class="variant-img-preview">
                        <div>
                            <strong style="font-size:1.05rem; color:var(--text-primary);">${p.title}</strong>
                            <div style="font-size:0.85rem; color:var(--accent-gold);">${p.price} $ | المخزون: ${p.stock} قطعة | القسم: ${p.category_name || 'عام'}</div>
                        </div>
                    </div>
                    <div style="display:flex; gap:8px;">
                        <button class="action-btn-sm edit" onclick="openAddVariantModal(${p.id})">🎨 إضافة لون/خامة</button>
                        <button class="action-btn-sm edit" onclick="openEditProductModal(${p.id}, '${p.title}', ${p.category_id}, ${p.price}, ${p.stock}, '${p.main_image_url}', '${p.description || ''}')">تعديل</button>
                        <button class="action-btn-sm delete" onclick="deleteProduct(${p.id})">حذف</button>
                    </div>
                </div>
            `).join('');
        });
}

function submitProductForm(e, isEdit = false) {
    e.preventDefault();
    const form = e.target;
    const formData = new FormData(form);
    formData.append('action', isEdit ? 'edit' : 'add');

    fetch('/api/admin/products', {
        method: 'POST',
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        if (data.success) {
            closeAdminModal(isEdit ? 'edit-product-modal' : 'add-product-modal');
            loadAdminProducts();
            loadAdminStats();
        }
    });
}

function openEditProductModal(id, title, categoryId, price, stock, imageUrl, desc) {
    document.getElementById('edit-prod-id').value = id;
    document.getElementById('edit-prod-title').value = title;
    document.getElementById('edit-prod-category').value = categoryId;
    document.getElementById('edit-prod-price').value = price;
    document.getElementById('edit-prod-stock').value = stock;
    document.getElementById('edit-prod-image-url').value = imageUrl;
    document.getElementById('edit-prod-desc').value = desc;
    openAdminModal('edit-product-modal');
}

function deleteProduct(prodId) {
    if (!confirm('هل أنت تأكد من حذف هذا المنتج؟')) return;
    fetch('/api/admin/products', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'delete', id: prodId })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminProducts();
        loadAdminStats();
    });
}

function openAddVariantModal(productId) {
    document.getElementById('var-prod-id').value = productId;
    openAdminModal('add-variant-modal');
}

function submitVariantForm(e) {
    e.preventDefault();
    const formData = new FormData(e.target);

    fetch('/api/admin/products/variants/add', {
        method: 'POST',
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        if (data.success) {
            closeAdminModal('add-variant-modal');
            loadAdminProducts();
        }
    });
}

// ----------------- التقييمات (Reviews Moderation) -----------------

function loadAdminReviews() {
    fetch('/api/admin/reviews')
        .then(res => res.json())
        .then(data => {
            const tbody = document.getElementById('admin-reviews-tbody');
            if (!tbody) return;

            if (!data.success || data.reviews.length === 0) {
                tbody.innerHTML = `<tr><td colspan="5" style="color:var(--text-secondary);">لا توجد تقييمات مسجلة.</td></tr>`;
                return;
            }

            tbody.innerHTML = data.reviews.map(r => `
                <tr>
                    <td><strong>${r.customer_name}</strong></td>
                    <td>${r.product_title || 'عام'}</td>
                    <td><span style="color:#f1c40f;">${'★'.repeat(r.rating)}</span></td>
                    <td>${r.comment}</td>
                    <td>
                        ${r.is_approved ? '<span style="color:var(--success-color); font-weight:bold;">مقبول ومقيد</span>' : `
                            <button class="action-btn-sm approve" onclick="approveReview(${r.id})">✅ موافقة ونشر</button>
                        `}
                        <button class="action-btn-sm delete" onclick="deleteReview(${r.id})">حذف</button>
                    </td>
                </tr>
            `).join('');
        });
}

function approveReview(reviewId) {
    fetch('/api/admin/reviews', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'approve', id: reviewId })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminReviews();
    });
}

function deleteReview(reviewId) {
    if (!confirm('هل أنت تأكد من حذف هذا التقييم؟')) return;
    fetch('/api/admin/reviews', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'delete', id: reviewId })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadAdminReviews();
    });
}

// ----------------- القائمة السوداء (Blacklist) -----------------

function loadBlacklist() {
    fetch('/api/admin/blacklist')
        .then(res => res.json())
        .then(data => {
            const tbody = document.getElementById('admin-blacklist-tbody');
            if (!tbody) return;

            if (!data.success || data.blacklist.length === 0) {
                tbody.innerHTML = `<tr><td colspan="4" style="color:var(--text-secondary);">لا توجد أرقام محظورة حالياً.</td></tr>`;
                return;
            }

            tbody.innerHTML = data.blacklist.map(b => `
                <tr>
                    <td>${b.customer_name || 'غير محدد'}</td>
                    <td><strong>${b.phone}</strong></td>
                    <td>${b.reason || 'طلب وهمي / عدم استلام'}</td>
                    <td>
                        <button class="action-btn-sm delete" onclick="deleteBlacklistEntry(${b.id})">إلغاء الحظر</button>
                    </td>
                </tr>
            `).join('');
        });
}

function submitAddBlacklist(e) {
    e.preventDefault();
    const phone = document.getElementById('bl-phone').value;
    const name = document.getElementById('bl-name').value;
    const reason = document.getElementById('bl-reason').value;

    fetch('/api/admin/blacklist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'add', phone, customer_name: name, reason })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        if (data.success) {
            document.getElementById('add-bl-form').reset();
            loadBlacklist();
            loadAdminStats();
        }
    });
}

function deleteBlacklistEntry(id) {
    if (!confirm('هل أنت تأكد من إلغاء الحظر عن هذا الرقم؟')) return;
    fetch('/api/admin/blacklist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'delete', id })
    })
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        loadBlacklist();
        loadAdminStats();
    });
}
