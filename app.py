import os
import random
import string
import time
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image
import database

app = Flask(__name__)
app.secret_key = "exquisite_watches_gemstones_royal_key_2026"
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

UPLOAD_FOLDER = os.path.join(app.static_folder, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def generate_order_number():
    return "ORD-" + ''.join(random.choices(string.digits, k=6))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            if request.is_json or request.path.startswith('/api/admin'):
                return jsonify({'success': False, 'message': 'غير مصرح للوصول'}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def save_and_compress_image(file_obj):
    if not file_obj or file_obj.filename == '':
        return None
    filename = secure_filename(f"{int(time.time())}_{file_obj.filename}")
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    try:
        img = Image.open(file_obj)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        img.thumbnail((1200, 1200))
        img.save(filepath, 'JPEG', quality=82, optimize=True)
        return f"/static/uploads/{filename}"
    except Exception as e:
        print("Image upload error:", e)
        return None

# ----------------- الواجهة العامة للمتجر -----------------

@app.route('/')
def index():
    conn = database.get_db_connection()
    categories = conn.execute('SELECT * FROM categories ORDER BY sort_order ASC, id ASC').fetchall()
    products_raw = conn.execute('SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.is_active = 1 ORDER BY p.id DESC').fetchall()
    
    products = []
    for p in products_raw:
        p_dict = dict(p)
        variants = conn.execute('SELECT * FROM product_variants WHERE product_id = ?', (p['id'],)).fetchall()
        p_dict['variants'] = [dict(v) for v in variants]
        products.append(p_dict)

    reviews = conn.execute('SELECT r.*, p.title as product_title FROM reviews r LEFT JOIN products p ON r.product_id = p.id WHERE r.is_approved = 1 ORDER BY r.id DESC').fetchall()
    conn.close()
    return render_template('index.html', categories=categories, products=products, reviews=reviews)

@app.route('/api/categories', methods=['GET'])
def get_categories():
    conn = database.get_db_connection()
    categories = conn.execute('SELECT * FROM categories ORDER BY sort_order ASC, id ASC').fetchall()
    conn.close()
    return jsonify({'success': True, 'categories': [dict(c) for c in categories]})

@app.route('/api/products/public', methods=['GET'])
def get_public_products():
    category_id = request.args.get('category_id')
    conn = database.get_db_connection()
    if category_id and category_id != 'all':
        query = 'SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.is_active = 1 AND p.category_id = ? ORDER BY p.id DESC'
        products_raw = conn.execute(query, (category_id,)).fetchall()
    else:
        query = 'SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.is_active = 1 ORDER BY p.id DESC'
        products_raw = conn.execute(query).fetchall()

    products = []
    for p in products_raw:
        pd = dict(p)
        pd['variants'] = [dict(v) for v in conn.execute('SELECT * FROM product_variants WHERE product_id = ?', (p['id'],)).fetchall()]
        products.append(pd)
    conn.close()
    return jsonify({'success': True, 'products': products})

@app.route('/api/product/<int:product_id>', methods=['GET'])
def get_product_details(product_id):
    conn = database.get_db_connection()
    product = conn.execute('SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.id = ?', (product_id,)).fetchone()
    if not product:
        conn.close()
        return jsonify({'success': False, 'message': 'المنتج غير موجود'}), 404
        
    variants = conn.execute('SELECT * FROM product_variants WHERE product_id = ?', (product_id,)).fetchall()
    reviews = conn.execute('SELECT * FROM reviews WHERE product_id = ? AND is_approved = 1', (product_id,)).fetchall()
    conn.close()
    
    prod_dict = dict(product)
    prod_dict['variants'] = [dict(v) for v in variants]
    prod_dict['reviews'] = [dict(r) for r in reviews]
    return jsonify({'success': True, 'product': prod_dict})

# API إنشاء طلب جديد مع إرجاع بيانات رسالة الواتساب وتدقيق المخزون
@app.route('/api/orders/create', methods=['POST'])
def create_order():
    data = request.json or {}
    customer_name = data.get('customer_name', '').strip()
    phone = data.get('phone', '').strip()
    address = data.get('address', '').strip()
    items = data.get('items', [])
    total_price = data.get('total_price', 0)

    if not customer_name or not phone or not address or not items:
        return jsonify({'success': False, 'message': 'يرجى إكمال جميع بيانات الطلب والعنوان والعناصر.'}), 400

    conn = database.get_db_connection()
    cursor = conn.cursor()

    # 1. فحص القائمة السوداء
    blacklisted = cursor.execute('SELECT * FROM blacklist WHERE phone = ?', (phone,)).fetchone()
    if blacklisted:
        conn.close()
        return jsonify({'success': False, 'message': 'عذراً، هذا الرقم محظور من إتمام الطلبات.'}), 403

    # 2. فحص توفر الكميات بالمخزون
    for item in items:
        pid = item['product_id']
        req_qty = int(item.get('quantity', 1))
        var_id = item.get('variant_id')

        if var_id:
            var = cursor.execute('SELECT stock, color_name FROM product_variants WHERE id = ?', (var_id,)).fetchone()
            if not var or var['stock'] < req_qty:
                avail = var['stock'] if var else 0
                conn.close()
                return jsonify({
                    'success': False,
                    'message': f'عذراً، الكمية المتوفرة حالياً من "{item.get("title", "المنتج")} ({var["color_name"] if var else ""})" هي {avail} قطعة فقط.'
                }), 400
        else:
            prod = cursor.execute('SELECT stock, title FROM products WHERE id = ?', (pid,)).fetchone()
            if not prod or prod['stock'] < req_qty:
                avail = prod['stock'] if prod else 0
                conn.close()
                return jsonify({
                    'success': False,
                    'message': f'عذراً، الكمية المتوفرة حالياً من "{prod["title"] if prod else "المنتج"}" هي {avail} قطعة فقط.'
                }), 400

    # 3. إنشاء الطلب
    order_num = generate_order_number()
    cursor.execute('''
        INSERT INTO orders (order_number, customer_name, phone, address, total_price, status)
        VALUES (?, ?, ?, ?, ?, 'قيد الانتظار')
    ''', (order_num, customer_name, phone, address, total_price))
    order_id = cursor.lastrowid

    items_text_list = []
    for item in items:
        cursor.execute('''
            INSERT INTO order_items (order_id, product_id, variant_id, color_name, selected_size, quantity, price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (order_id, item['product_id'], item.get('variant_id'), item.get('color_name', ''), item.get('selected_size', ''), item['quantity'], item['price']))
        
        color_str = f" ({item.get('color_name')})" if item.get('color_name') else ""
        size_str = f" [مقاس: {item.get('selected_size')}]" if item.get('selected_size') else ""
        items_text_list.append(f"- {item.get('title', 'منتج')}{color_str}{size_str} x{item['quantity']} بسعر {item['price']} $")

    conn.commit()
    conn.close()

    wa_message = f"مرحباً، أود تأكيد الطلب رقم: *{order_num}*\n" \
                 f"👤 *الاسم:* {customer_name}\n" \
                 f"📱 *الهاتف:* {phone}\n" \
                 f"📍 *العنوان:* {address}\n" \
                 f"🛒 *القطع:*\n" + "\n".join(items_text_list) + f"\n💰 *المجموع:* {total_price} $"

    return jsonify({
        'success': True,
        'order_number': order_num,
        'message': 'تم تسجيل طلبك بنجاح!',
        'whatsapp_message': wa_message
    })

# API إضافة تقييم جديد من المشتري (يتطلب موافقة الإدارة)
@app.route('/api/reviews/add', methods=['POST'])
def add_review():
    data = request.json or {}
    customer_name = data.get('customer_name', '').strip()
    comment = data.get('comment', '').strip()
    rating = int(data.get('rating', 5))
    product_id = data.get('product_id')

    if not customer_name or not comment:
        return jsonify({'success': False, 'message': 'يرجى إدخال الاسم والتعليق'}), 400

    conn = database.get_db_connection()
    conn.execute('''
        INSERT INTO reviews (product_id, customer_name, rating, comment, is_approved)
        VALUES (?, ?, ?, ?, 0)
    ''', (product_id, customer_name, rating, comment))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'شكراً لك! تم إرسال تقييمك بنجاح وسيتم ظهوره فور موافقة الإدارة.'})

# ----------------- تسجيل الدخول للإدارة -----------------

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username') or (request.json and request.json.get('username'))
        password = request.form.get('password') or (request.json and request.json.get('password'))
        
        conn = database.get_db_connection()
        admin = conn.execute('SELECT * FROM admins WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if admin and check_password_hash(admin['password_hash'], password):
            session['admin_logged_in'] = True
            session['admin_username'] = username
            if request.is_json:
                return jsonify({'success': True, 'redirect': url_for('admin_dashboard')})
            return redirect(url_for('admin_dashboard'))
        else:
            if request.is_json:
                return jsonify({'success': False, 'message': 'اسم المستخدم أو كلمة المرور غير صحيحة'}), 401
            return render_template('login.html', error="اسم المستخدم أو كلمة المرور غير صحيحة")
            
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = database.get_db_connection()
    categories = conn.execute('SELECT * FROM categories ORDER BY sort_order ASC, id ASC').fetchall()
    products = conn.execute('SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id ORDER BY p.id DESC').fetchall()
    conn.close()
    return render_template('admin.html', categories=categories, products=products)

# ----------------- ADMIN APIs -----------------

@app.route('/api/admin/stats', methods=['GET'])
@admin_required
def get_admin_stats():
    conn = database.get_db_connection()
    total_sales = conn.execute("SELECT SUM(total_price) FROM orders WHERE status = 'تم الشحن'").fetchone()[0] or 0
    active_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'قيد الانتظار'").fetchone()[0] or 0
    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] or 0
    blacklist_count = conn.execute("SELECT COUNT(*) FROM blacklist").fetchone()[0] or 0
    conn.close()
    return jsonify({
        'success': True,
        'total_sales': round(total_sales, 2),
        'active_orders': active_orders,
        'total_products': total_products,
        'blacklist_count': blacklist_count
    })

# إدارة الطلبات
@app.route('/api/admin/orders', methods=['GET'])
@admin_required
def get_admin_orders():
    conn = database.get_db_connection()
    orders = conn.execute('SELECT * FROM orders ORDER BY id DESC').fetchall()
    orders_list = []
    for o in orders:
        od = dict(o)
        items = conn.execute('''
            SELECT oi.*, p.title as product_title 
            FROM order_items oi 
            LEFT JOIN products p ON oi.product_id = p.id 
            WHERE oi.order_id = ?
        ''', (od['id'],)).fetchall()
        od['items'] = [dict(i) for i in items]
        orders_list.append(od)
    conn.close()
    return jsonify({'success': True, 'orders': orders_list})

@app.route('/api/admin/orders/status', methods=['POST'])
@admin_required
def update_order_status():
    data = request.json or {}
    order_id = data.get('order_id')
    new_status = data.get('status')
    
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    current_order = cursor.execute('SELECT status FROM orders WHERE id = ?', (order_id,)).fetchone()
    if current_order and current_order['status'] != 'تم الشحن' and new_status == 'تم الشحن':
        items = cursor.execute('SELECT * FROM order_items WHERE order_id = ?', (order_id,)).fetchall()
        for item in items:
            cursor.execute('UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?', (item['quantity'], item['product_id']))
            if item['variant_id']:
                cursor.execute('UPDATE product_variants SET stock = MAX(0, stock - ?) WHERE id = ?', (item['quantity'], item['variant_id']))

    cursor.execute('UPDATE orders SET status = ? WHERE id = ?', (new_status, order_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'تم تحديث حالة الطلب بنجاح'})

@app.route('/api/admin/orders/delete', methods=['POST'])
@admin_required
def delete_order():
    data = request.json or {}
    order_id = data.get('order_id')
    clear_all = data.get('clear_all')

    conn = database.get_db_connection()
    cursor = conn.cursor()

    if clear_all:
        cursor.execute('DELETE FROM order_items')
        cursor.execute('DELETE FROM orders')
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم تصفير وحذف جميع الطلبات بنجاح'})

    if order_id:
        cursor.execute('DELETE FROM order_items WHERE order_id = ?', (order_id,))
        cursor.execute('DELETE FROM orders WHERE id = ?', (order_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم حذف الطلب بنجاح'})

    conn.close()
    return jsonify({'success': False, 'message': 'معاملات غير كافية'}), 400

# إدارة المجموعات
@app.route('/api/admin/categories', methods=['GET', 'POST'])
@admin_required
def manage_categories():
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if request.method == 'GET':
        categories = cursor.execute('SELECT * FROM categories ORDER BY sort_order ASC, id ASC').fetchall()
        conn.close()
        return jsonify({'success': True, 'categories': [dict(c) for c in categories]})

    action = request.form.get('action') or (request.json and request.json.get('action'))
    
    if action == 'add':
        name = request.form.get('name') or (request.json and request.json.get('name'))
        image_url = request.form.get('image_url') or (request.json and request.json.get('image_url')) or 'https://images.unsplash.com/photo-1611085583191-a3b181a88401?w=600'
        
        if 'image_file' in request.files and request.files['image_file'].filename != '':
            saved = save_and_compress_image(request.files['image_file'])
            if saved:
                image_url = saved

        slug = name.replace(' ', '-').lower() + '-' + str(random.randint(100, 999))
        cursor.execute('INSERT INTO categories (name, slug, image_url) VALUES (?, ?, ?)', (name, slug, image_url))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تمت إضافة المجموعة بنجاح'})

    elif action == 'edit':
        cat_id = request.form.get('id') or (request.json and request.json.get('id'))
        name = request.form.get('name') or (request.json and request.json.get('name'))
        image_url = request.form.get('image_url') or (request.json and request.json.get('image_url'))

        if 'image_file' in request.files and request.files['image_file'].filename != '':
            saved = save_and_compress_image(request.files['image_file'])
            if saved:
                image_url = saved

        cursor.execute('UPDATE categories SET name = ?, image_url = COALESCE(NULLIF(?, ""), image_url) WHERE id = ?', (name, image_url, cat_id))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم تعديل المجموعة بنجاح'})

    elif action == 'delete':
        cat_id = request.form.get('id') or (request.json and request.json.get('id'))
        cursor.execute('DELETE FROM categories WHERE id = ?', (cat_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم حذف المجموعة بنجاح'})

    conn.close()
    return jsonify({'success': False, 'message': 'إجراء غير متاح'}), 400

# إدارة المنتجات والألوان
@app.route('/api/admin/products', methods=['GET', 'POST'])
@admin_required
def manage_products():
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if request.method == 'GET':
        products_raw = cursor.execute('SELECT p.*, c.name as category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id ORDER BY p.id DESC').fetchall()
        products = []
        for p in products_raw:
            pd = dict(p)
            pd['variants'] = [dict(v) for v in cursor.execute('SELECT * FROM product_variants WHERE product_id = ?', (p['id'],)).fetchall()]
            products.append(pd)
        conn.close()
        return jsonify({'success': True, 'products': products})

    action = request.form.get('action') or (request.json and request.json.get('action'))

    if action == 'add':
        title = request.form.get('title') or (request.json and request.json.get('title'))
        category_id = request.form.get('category_id') or (request.json and request.json.get('category_id'))
        price = float(request.form.get('price', 0) or (request.json and request.json.get('price', 0)))
        stock = int(request.form.get('stock', 10) or (request.json and request.json.get('stock', 10)))
        description = request.form.get('description', '') or (request.json and request.json.get('description', ''))
        main_image_url = request.form.get('main_image_url', '') or (request.json and request.json.get('main_image_url', ''))
        bead_sizes = request.form.get('bead_sizes', '') or (request.json and request.json.get('bead_sizes', ''))
        ring_sizes = request.form.get('ring_sizes', '') or (request.json and request.json.get('ring_sizes', ''))
        is_unique = 1 if (request.form.get('is_unique') or (request.json and request.json.get('is_unique'))) else 0

        if 'image_file' in request.files and request.files['image_file'].filename != '':
            saved = save_and_compress_image(request.files['image_file'])
            if saved:
                main_image_url = saved

        if not main_image_url:
            main_image_url = 'https://images.unsplash.com/photo-1611085583191-a3b181a88401?w=800'

        cursor.execute('''
            INSERT INTO products (category_id, title, description, price, stock, main_image_url, is_unique, bead_sizes, ring_sizes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (category_id, title, description, price, stock, main_image_url, is_unique, bead_sizes, ring_sizes))
        product_id = cursor.lastrowid

        # إضافة لون افتراضي أو متغيرات
        var_color = request.form.get('variant_color_name') or (request.json and request.json.get('variant_color_name')) or "اللون الأصلي"
        var_code = request.form.get('variant_color_code') or (request.json and request.json.get('variant_color_code')) or "#d4af37"
        var_image = main_image_url
        if 'variant_image_file' in request.files and request.files['variant_image_file'].filename != '':
            saved_var = save_and_compress_image(request.files['variant_image_file'])
            if saved_var:
                var_image = saved_var

        cursor.execute('''
            INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock)
            VALUES (?, ?, ?, ?, ?)
        ''', (product_id, var_color, var_code, var_image, stock))

        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تمت إضافة المنتج بنجاح'})

    elif action == 'edit':
        prod_id = request.form.get('id') or (request.json and request.json.get('id'))
        title = request.form.get('title') or (request.json and request.json.get('title'))
        category_id = request.form.get('category_id') or (request.json and request.json.get('category_id'))
        price = float(request.form.get('price', 0) or (request.json and request.json.get('price', 0)))
        stock = int(request.form.get('stock', 0) or (request.json and request.json.get('stock', 0)))
        description = request.form.get('description', '') or (request.json and request.json.get('description', ''))
        bead_sizes = request.form.get('bead_sizes', '') or (request.json and request.json.get('bead_sizes', ''))
        ring_sizes = request.form.get('ring_sizes', '') or (request.json and request.json.get('ring_sizes', ''))
        main_image_url = request.form.get('main_image_url', '') or (request.json and request.json.get('main_image_url', ''))

        if 'image_file' in request.files and request.files['image_file'].filename != '':
            saved = save_and_compress_image(request.files['image_file'])
            if saved:
                main_image_url = saved

        cursor.execute('''
            UPDATE products 
            SET title = ?, category_id = ?, price = ?, stock = ?, description = ?, bead_sizes = ?, ring_sizes = ?,
                main_image_url = COALESCE(NULLIF(?, ''), main_image_url)
            WHERE id = ?
        ''', (title, category_id, price, stock, description, bead_sizes, ring_sizes, main_image_url, prod_id))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم تعديل المنتج بنجاح'})

    elif action == 'delete':
        prod_id = request.form.get('id') or (request.json and request.json.get('id'))
        cursor.execute('DELETE FROM products WHERE id = ?', (prod_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم حذف المنتج بنجاح'})

    conn.close()
    return jsonify({'success': False, 'message': 'إجراء غير متاح'}), 400

# إضافة لون/خامة لمنتج قائمة
@app.route('/api/admin/products/variants/add', methods=['POST'])
@admin_required
def add_product_variant():
    product_id = request.form.get('product_id') or (request.json and request.json.get('product_id'))
    color_name = request.form.get('color_name') or (request.json and request.json.get('color_name'))
    color_code = request.form.get('color_code') or (request.json and request.json.get('color_code')) or '#d4af37'
    stock = int(request.form.get('stock', 10) or (request.json and request.json.get('stock', 10)))
    image_url = request.form.get('image_url', '') or (request.json and request.json.get('image_url', ''))

    if 'image_file' in request.files and request.files['image_file'].filename != '':
        saved = save_and_compress_image(request.files['image_file'])
        if saved:
            image_url = saved

    if not product_id or not color_name or not image_url:
        return jsonify({'success': False, 'message': 'بيانات غير مكتملة لتسجيل اللون'}), 400

    conn = database.get_db_connection()
    conn.execute('''
        INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock)
        VALUES (?, ?, ?, ?, ?)
    ''', (product_id, color_name, color_code, image_url, stock))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'تمت إضافة اللون بنجاح'})

# إدارة التقييمات
@app.route('/api/admin/reviews', methods=['GET', 'POST'])
@admin_required
def manage_admin_reviews():
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if request.method == 'GET':
        reviews = cursor.execute('''
            SELECT r.*, p.title as product_title 
            FROM reviews r 
            LEFT JOIN products p ON r.product_id = p.id 
            ORDER BY r.id DESC
        ''').fetchall()
        conn.close()
        return jsonify({'success': True, 'reviews': [dict(r) for r in reviews]})

    data = request.json or {}
    action = data.get('action')
    review_id = data.get('id')

    if action == 'approve':
        cursor.execute('UPDATE reviews SET is_approved = 1 WHERE id = ?', (review_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تمت الموافقة على التقييم ونشره'})

    elif action == 'delete':
        cursor.execute('DELETE FROM reviews WHERE id = ?', (review_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم حذف التقييم بنجاح'})

    conn.close()
    return jsonify({'success': False, 'message': 'إجراء غير متاح'}), 400

# القائمة السوداء
@app.route('/api/admin/blacklist', methods=['GET', 'POST'])
@admin_required
def manage_blacklist():
    conn = database.get_db_connection()
    cursor = conn.cursor()

    if request.method == 'GET':
        items = cursor.execute('SELECT * FROM blacklist ORDER BY id DESC').fetchall()
        conn.close()
        return jsonify({'success': True, 'blacklist': [dict(i) for i in items]})

    data = request.json or {}
    action = data.get('action')
    
    if action == 'add':
        phone = data.get('phone', '').strip()
        name = data.get('customer_name', '').strip()
        reason = data.get('reason', '').strip()
        if not phone:
            conn.close()
            return jsonify({'success': False, 'message': 'رقم الهاتف مطلوب'}), 400
        try:
            cursor.execute('INSERT INTO blacklist (customer_name, phone, reason) VALUES (?, ?, ?)', (name, phone, reason))
            conn.commit()
            msg = 'تمت إضافة الرقم للقائمة السوداء بنجاح'
            success = True
        except Exception:
            msg = 'الرقم مدرج بالفعل بالقائمة السوداء'
            success = False
        conn.close()
        return jsonify({'success': success, 'message': msg})

    elif action == 'delete':
        item_id = data.get('id')
        cursor.execute('DELETE FROM blacklist WHERE id = ?', (item_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم إلغاء الحظر بنجاح'})

    conn.close()
    return jsonify({'success': False, 'message': 'إجراء غير متاح'}), 400

if __name__ == '__main__':
    database.init_db()
    app.run(debug=True, port=5000)
