import sqlite3
import os
from werkzeug.security import generate_password_hash

DB_NAME = "store.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. جدول المجموعات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            image_url TEXT,
            sort_order INTEGER DEFAULT 0
        )
    ''')

    # 2. جدول المنتجات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            stock INTEGER DEFAULT 10,
            main_image_url TEXT NOT NULL,
            is_unique INTEGER DEFAULT 0,
            bead_sizes TEXT,
            ring_sizes TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories (id)
        )
    ''')

    # 3. جدول الألوان والخامات الفرعية للمنتج
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS product_variants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            color_name TEXT NOT NULL,
            color_code TEXT DEFAULT '#d4af37',
            image_url TEXT NOT NULL,
            stock INTEGER DEFAULT 10,
            FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
        )
    ''')

    # 4. جدول الطلبات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total_price REAL NOT NULL,
            status TEXT DEFAULT 'قيد الانتظار',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 5. جدول تفاصيل الطلب
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            variant_id INTEGER,
            color_name TEXT,
            selected_size TEXT,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')

    # 6. جدول التقييمات
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER,
            customer_name TEXT NOT NULL,
            rating INTEGER CHECK(rating >= 1 AND rating <= 5),
            comment TEXT NOT NULL,
            is_approved INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
        )
    ''')

    # 7. جدول القائمة السوداء
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS blacklist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            phone TEXT UNIQUE NOT NULL,
            reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 8. جدول المدراء
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    ''')

    conn.commit()

    # إنشاء حساب المدير الافتراضي إذا لم يكن موجوداً (admin / admin123)
    admin_exists = cursor.execute('SELECT COUNT(*) FROM admins').fetchone()[0]
    if admin_exists == 0:
        cursor.execute('INSERT INTO admins (username, password_hash) VALUES (?, ?)', 
                       ('admin', generate_password_hash('admin123')))

    # بذر بيانات مبدئية إذا كان الجدول فارغاً
    cursor.execute('SELECT COUNT(*) FROM categories')
    if cursor.fetchone()[0] == 0:
        seed_data(cursor)

    conn.commit()
    conn.close()

def seed_data(cursor):
    categories = [
        ("مسابيح كهررمان وفاخرة", "rosaries", "https://images.unsplash.com/photo-1611591475155-42e6de818361?auto=format&fit=crop&w=600&q=80", 1),
        ("خواتم عقيق يماني", "agate-rings", "https://images.unsplash.com/photo-1605100804763-247f67b3557e?auto=format&fit=crop&w=600&q=80", 2),
        ("خواتم فيروز نيشابوري", "turquoise-rings", "https://images.unsplash.com/photo-1603561591411-07134e71a2a9?auto=format&fit=crop&w=600&q=80", 3),
        ("أحجار كريمة نادرة", "rare-gems", "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&w=600&q=80", 4)
    ]
    cursor.executemany('INSERT INTO categories (name, slug, image_url, sort_order) VALUES (?, ?, ?, ?)', categories)

    products = [
        (1, "سبحة كهرب بولندي ملكي معطرة", "سبحة فاخرة مصنوعة من الكهرمان البولندي الطبيعي المضغوط والمعطر برائحة الصنوبر الصافية، خرز متناسق صياغة طربزون فضة 925.", 180.0, 8, "https://images.unsplash.com/photo-1611591475155-42e6de818361?auto=format&fit=crop&w=800&q=80", 1, "10mm, 12mm", ""),
        (2, "خاتم عقيق يماني كبدي فضة 925", "خاتم فضة إيطالية عيار 925 يتوسطه حجر عقيق يماني كبدي أصيل بلون أحمر ياقوتي عميق وصياغة ثقيلة.", 120.0, 5, "https://images.unsplash.com/photo-1605100804763-247f67b3557e?auto=format&fit=crop&w=800&q=80", 1, "", "18, 19, 20, 21, 22"),
        (1, "سبحة يسر حجازي معتق بالفضة", "سبحة من خشب اليسر الطبيعي (المرجان الأسود) مطعمة بالفواصل والشرابات الفضية النقية مع كركوشة تمليكة.", 240.0, 4, "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&w=800&q=80", 0, "11mm, 13mm", ""),
        (3, "خاتم فيروز نيشابوري صياغة ملكية", "حجر فيروز نيشابوري أصلي بلون أزرق سماء صافي وخامة شمعية فاخرة مرصع على فضة 925 صياغة يدوية.", 210.0, 6, "https://images.unsplash.com/photo-1603561591411-07134e71a2a9?auto=format&fit=crop&w=800&q=80", 1, "", "19, 20, 21")
    ]

    for p in products:
        cursor.execute('''
            INSERT INTO products (category_id, title, description, price, stock, main_image_url, is_unique, bead_sizes, ring_sizes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', p)
        pid = cursor.lastrowid

        # ألوان أصلية لكل منتج
        if pid == 1:
            cursor.execute('INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock) VALUES (?, ?, ?, ?, ?)',
                           (pid, "عسلي ملكي", "#d4af37", "https://images.unsplash.com/photo-1611591475155-42e6de818361?auto=format&fit=crop&w=800&q=80", 5))
            cursor.execute('INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock) VALUES (?, ?, ?, ?, ?)',
                           (pid, "أحمر كبدي", "#800020", "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&w=800&q=80", 3))
        elif pid == 2:
            cursor.execute('INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock) VALUES (?, ?, ?, ?, ?)',
                           (pid, "كبدي أحمر", "#6b0000", "https://images.unsplash.com/photo-1605100804763-247f67b3557e?auto=format&fit=crop&w=800&q=80", 3))
            cursor.execute('INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock) VALUES (?, ?, ?, ?, ?)',
                           (pid, "عقيقي أصفر", "#e67e22", "https://images.unsplash.com/photo-1603561591411-07134e71a2a9?auto=format&fit=crop&w=800&q=80", 2))
        else:
            cursor.execute('INSERT INTO product_variants (product_id, color_name, color_code, image_url, stock) VALUES (?, ?, ?, ?, ?)',
                           (pid, "اللون الأصلي", "#d4af37", p[5], p[4]))

        # تقييمات مبدئية مقبولة
        cursor.execute('''
            INSERT INTO reviews (product_id, customer_name, rating, comment, is_approved)
            VALUES (?, ?, ?, ?, 1)
        ''', (pid, "الشيخ خالد العتيبي", 5, "ما شاء الله سبحة ممتازة وصياغة راقية جداً وتوصيل سريع."))

    # طلب نموذجي
    cursor.execute('''
        INSERT INTO orders (order_number, customer_name, phone, address, total_price, status)
        VALUES ('ORD-849201', 'عبدالله الشمري', '0501234567', 'الرياض - حي العليا', 180.0, 'قيد الانتظار')
    ''')
    cursor.execute('''
        INSERT INTO order_items (order_id, product_id, variant_id, color_name, quantity, price)
        VALUES (1, 1, 1, 'عسلي ملكي', 1, 180.0)
    ''')

if __name__ == "__main__":
    init_db()
    print("Database setup completed!")
