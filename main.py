# -*- coding: utf-8 -*-
"""
كاشير كافتريا التكل - نسخة الهاتف (Android APK / Flet + SQLite)
تعمل محلياً بالكامل بدون إنترنت
"""
import flet as ft
import sqlite3
from pathlib import Path
from datetime import datetime, date
import os

# مسار حفظ قاعدة البيانات داخل مجلد التطبيق في الهاتف
APP_DATA_DIR = Path(os.getenv("FLET_APP_STORAGE_DATA", Path(__file__).resolve().parent))
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = APP_DATA_DIR / "alkatl_pos.db"

STARTER_PRODUCTS = [
    ("برجر عادي", "سندوتشات", 10000),
    ("برجر جامبو", "سندوتشات", 12000),
    ("طعمية عيش", "سندوتشات", 3500),
    ("طعمية فطيرة", "سندوتشات", 4000),
    ("طعمية جامبو", "سندوتشات", 7000),
    ("بيض بالطماطم", "سندوتشات", 5000),
    ("طعمية شيبس", "سندوتشات", 5000),
    ("شاورما", "سندوتشات", 8000),
    ("كبدة", "سندوتشات", 8000),
    ("شيش طاووق", "سندوتشات", 9000),
    ("كرسبي", "سندوتشات", 9000),
    ("فطيرة فراخ", "فطائر", 10000),
    ("فطيرة هوت دوق", "فطائر", 9000),
    ("فطيرة خضار", "فطائر", 8000),
    ("مانجو", "عصائر", 6000),
    ("فراولة", "عصائر", 7000),
    ("برتقال", "عصائر", 4000),
    ("مياه غازية", "مشروبات", 3000),
    ("مياه معدنية كبيرة", "مشروبات", 2000),
    ("مياه معدنية صغيرة", "مشروبات", 1500),
    ("ليمون نعناع", "عصائر", 3000),
    ("أيسكريم كاسة كبيرة", "إيس كريم", 3000),
    ("قهوة", "مشروبات ساخنة", 2000),
    ("شاي", "مشروبات ساخنة", 1000),
    ("نسكافيه", "مشروبات ساخنة", 3000),
]

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'عام',
    price INTEGER NOT NULL CHECK(price >= 0),
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    total INTEGER NOT NULL,
    payment_method TEXT NOT NULL,
    received INTEGER NOT NULL DEFAULT 0,
    change_amount INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id),
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    description TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK(amount > 0),
    notes TEXT DEFAULT ''
);
"""

def db():
    return sqlite3.connect(DB_PATH)

def init_db():
    with db() as con:
        con.executescript(SCHEMA)
        count = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            con.executemany(
                "INSERT INTO products(name, category, price) VALUES(?,?,?)",
                STARTER_PRODUCTS
            )

def money(val):
    return f"{int(val):,}"

def main(page: ft.Page):
    init_db()
    page.title = "كاشير كافتريا التكل"
    page.rtl = True
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#f2f4f3"
    page.padding = 0
    page.scroll = ft.ScrollMode.AUTO

    cart = {}
    selected_category = ["الكل"]
    editing_product_id = [None]

    def show_msg(text, color="#153d32"):
        page.snack_bar = ft.SnackBar(ft.Text(text, color="white", weight=ft.FontWeight.BOLD), bgcolor=color)
        page.snack_bar.open = True
        page.update()

    # ---------------- شاشة البيع والكاشير ----------------
    search_field = ft.TextField(
        hint_text="ابحث عن صنف...",
        prefix_icon=ft.Icons.SEARCH,
        bgcolor="white",
        border_radius=10,
        dense=True,
        on_change=lambda e: render_catalog()
    )
    categories_row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=6)
    catalog_grid = ft.GridView(
        expand=False,
        runs_count=2,
        max_extent=190,
        child_aspect_ratio=1.55,
        spacing=8,
        run_spacing=8,
    )

    cart_list = ft.Column(spacing=6)
    total_text = ft.Text("الإجمالي: 0 جنيه", size=18, weight=ft.FontWeight.BOLD, color="#146c43")
    payment_dropdown = ft.Dropdown(
        label="طريقة الدفع",
        value="كاش",
        options=[
            ft.dropdown.Option("كاش"),
            ft.dropdown.Option("بنكك"),
            ft.dropdown.Option("أوكاش"),
        ],
        width=140,
        bgcolor="white",
        dense=True,
    )
    received_field = ft.TextField(
        label="المبلغ المستلم (للكاش)",
        keyboard_type=ft.KeyboardType.NUMBER,
        width=165,
        bgcolor="white",
        dense=True,
    )

    def add_to_cart(pid, name, price):
        if pid in cart:
            cart[pid]["qty"] += 1
        else:
            cart[pid] = {"name": name, "price": price, "qty": 1}
        render_cart()
        show_msg(f"أُضيف: {name}", "#1b5e20")

    def change_qty(pid, delta):
        if pid in cart:
            cart[pid]["qty"] += delta
            if cart[pid]["qty"] <= 0:
                del cart[pid]
            render_cart()

    def render_cart():
        cart_list.controls.clear()
        total = 0
        if not cart:
            cart_list.controls.append(ft.Text("السلة فارغة — اضغط على أي صنف لإضافته", color="#666666", size=13))
        for pid, item in cart.items():
            line = item["price"] * item["qty"]
            total += line
            cart_list.controls.append(
                ft.Container(
                    bgcolor="white",
                    padding=8,
                    border_radius=8,
                    border=ft.border.all(1, "#dce3df"),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Column(
                                spacing=2,
                                controls=[
                                    ft.Text(item["name"], weight=ft.FontWeight.BOLD, size=14),
                                    ft.Text(f"{money(item['price'])} × {item['qty']} = {money(line)} ج", size=12, color="#146c43"),
                                ],
                            ),
                            ft.Row(
                                spacing=2,
                                controls=[
                                    ft.IconButton(ft.Icons.ADD_CIRCLE, icon_color="#146c43", on_click=lambda e, p=pid: change_qty(p, 1)),
                                    ft.Text(str(item["qty"]), weight=ft.FontWeight.BOLD),
                                    ft.IconButton(ft.Icons.REMOVE_CIRCLE, icon_color="#c62828", on_click=lambda e, p=pid: change_qty(p, -1)),
                                ],
                            ),
                        ],
                    ),
                )
            )
        total_text.value = f"الإجمالي: {money(total)} جنيه"
        page.update()

    def complete_sale(e):
        if not cart:
            show_msg("السلة فارغة!", "#c62828")
            return
        total = sum(x["price"] * x["qty"] for x in cart.values())
        method = payment_dropdown.value or "كاش"
        received = total
        if method == "كاش" and received_field.value.strip():
            try:
                received = int(received_field.value.strip())
                if received < total:
                    show_msg("المبلغ المستلم أقل من الإجمالي!", "#c62828")
                    return
            except ValueError:
                show_msg("أدخل رقماً صحيحاً للمبلغ المستلم", "#c62828")
                return

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with db() as con:
            cur = con.execute(
                "INSERT INTO sales(created_at,total,payment_method,received,change_amount) VALUES(?,?,?,?,?)",
                (now, total, method, received, received - total),
            )
            sale_id = cur.lastrowid
            for pid, item in cart.items():
                line = item["price"] * item["qty"]
                con.execute(
                    "INSERT INTO sale_items(sale_id,product_id,product_name,quantity,unit_price,line_total) VALUES(?,?,?,?,?,?)",
                    (sale_id, pid, item["name"], item["qty"], item["price"], line),
                )

        change_amt = received - total
        cart.clear()
        received_field.value = ""
        render_cart()
        render_reports()
        show_msg(f"تم حفظ الفاتورة #{sale_id} | الإجمالي: {money(total)} | الباقي: {money(change_amt)} ج", "#153d32")

    def render_catalog():
        categories_row.controls.clear()
        with db() as con:
            cats = [r[0] for r in con.execute("SELECT DISTINCT category FROM products WHERE active=1 ORDER BY category").fetchall()]
            all_cats = ["الكل"] + cats
            for c in all_cats:
                is_sel = (selected_category[0] == c)
                categories_row.controls.append(
                    ft.ElevatedButton(
                        c,
                        bgcolor="#153d32" if is_sel else "white",
                        color="white" if is_sel else "#153d32",
                        on_click=lambda e, cat=c: (selected_category.__setitem__(0, cat), render_catalog())
                    )
                )

            q = f"%{search_field.value.strip()}%" if search_field.value else "%"
            if selected_category[0] == "الكل":
                rows = con.execute("SELECT id,name,category,price FROM products WHERE active=1 AND name LIKE ? ORDER BY category,name", (q,)).fetchall()
            else:
                rows = con.execute("SELECT id,name,category,price FROM products WHERE active=1 AND category=? AND name LIKE ? ORDER BY name", (selected_category[0], q)).fetchall()

        catalog_grid.controls.clear()
        for pid, name, cat, price in rows:
            catalog_grid.controls.append(
                ft.Container(
                    bgcolor="white",
                    border_radius=12,
                    padding=10,
                    border=ft.border.all(1, "#d5e0db"),
                    ink=True,
                    on_click=lambda e, p=pid, n=name, pr=price: add_to_cart(p, n, pr),
                    content=ft.Column(
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=4,
                        controls=[
                            ft.Text(name, weight=ft.FontWeight.BOLD, size=14, text_align=ft.TextAlign.CENTER, max_lines=2),
                            ft.Text(f"{money(price)} جنيه", color="#146c43", weight=ft.FontWeight.BOLD, size=13),
                            ft.Text(cat, size=10, color="#6c757d"),
                        ],
                    ),
                )
            )
        page.update()

    sales_view = ft.Column(
        padding=12,
        spacing=10,
        controls=[
            search_field,
            categories_row,
            ft.Text("الأصناف (اضغط للإضافة للسلة):", weight=ft.FontWeight.BOLD, size=14),
            catalog_grid,
            ft.Divider(),
            ft.Text("سلة الفاتورة الحالية:", weight=ft.FontWeight.BOLD, size=15, color="#153d32"),
            cart_list,
            ft.Container(
                bgcolor="#e8f3ee",
                padding=12,
                border_radius=12,
                content=ft.Column(
                    spacing=8,
                    controls=[
                        total_text,
                        ft.Row([payment_dropdown, received_field], wrap=True),
                        ft.ElevatedButton(
                            "إتمام البيع وحفظ الفاتورة",
                            icon=ft.Icons.CHECK_CIRCLE,
                            bgcolor="#153d32",
                            color="white",
                            width=400,
                            height=46,
                            on_click=complete_sale,
                        ),
                    ],
                ),
            ),
        ],
    )

    # ---------------- شاشة الأصناف والأسعار ----------------
    p_name_f = ft.TextField(label="اسم الصنف", bgcolor="white", dense=True)
    p_cat_f = ft.TextField(label="القسم", value="عام", bgcolor="white", dense=True)
    p_price_f = ft.TextField(label="السعر بالجنيه", keyboard_type=ft.KeyboardType.NUMBER, bgcolor="white", dense=True)
    products_list_col = ft.Column(spacing=6)

    def save_product(e):
        name = p_name_f.value.strip()
        cat = p_cat_f.value.strip() or "عام"
        try:
            price = int(p_price_f.value.strip())
        except ValueError:
            show_msg("أدخل سعراً صحيحاً", "#c62828")
            return
        if not name or price < 0:
            show_msg("أدخل اسم الصنف والسعر", "#c62828")
            return
        try:
            with db() as con:
                if editing_product_id[0]:
                    con.execute("UPDATE products SET name=?,category=?,price=? WHERE id=?", (name, cat, price, editing_product_id[0]))
                    editing_product_id[0] = None
                else:
                    con.execute("INSERT INTO products(name,category,price) VALUES(?,?,?)", (name, cat, price))
        except sqlite3.IntegrityError:
            show_msg("اسم الصنف موجود مسبقاً", "#c62828")
            return
        p_name_f.value = ""
        p_cat_f.value = "عام"
        p_price_f.value = ""
        render_products_admin()
        render_catalog()
        show_msg("تم حفظ الصنف بنجاح")

    def edit_product(pid, name, cat, price):
        editing_product_id[0] = pid
        p_name_f.value = name
        p_cat_f.value = cat
        p_price_f.value = str(price)
        page.update()

    def toggle_product(pid, current_active):
        with db() as con:
            con.execute("UPDATE products SET active=? WHERE id=?", (0 if current_active else 1, pid))
        render_products_admin()
        render_catalog()

    def render_products_admin():
        products_list_col.controls.clear()
        with db() as con:
            rows = con.execute("SELECT id,name,category,price,active FROM products ORDER BY category,name").fetchall()
        for pid, name, cat, price, active in rows:
            products_list_col.controls.append(
                ft.Container(
                    bgcolor="white" if active else "#eeeeee",
                    padding=10,
                    border_radius=8,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Column(
                                spacing=2,
                                controls=[
                                    ft.Text(f"{name} ({'نشط' if active else 'متوقف'})", weight=ft.FontWeight.BOLD),
                                    ft.Text(f"{cat} • {money(price)} جنيه", size=12, color="#146c43"),
                                ],
                            ),
                            ft.Row(
                                controls=[
                                    ft.IconButton(ft.Icons.EDIT, on_click=lambda e, p=pid, n=name, c=cat, pr=price: edit_product(p, n, c, pr)),
                                    ft.IconButton(
                                        ft.Icons.VISIBILITY if active else ft.Icons.VISIBILITY_OFF,
                                        icon_color="#153d32" if active else "#c62828",
                                        on_click=lambda e, p=pid, a=active: toggle_product(p, a),
                                    ),
                                ]
                            ),
                        ],
                    ),
                )
            )
        page.update()

    products_view = ft.Column(
        padding=12,
        spacing=10,
        controls=[
            ft.Text("إضافة أو تعديل صنف:", weight=ft.FontWeight.BOLD, size=15),
            p_name_f,
            ft.Row([ft.Container(p_cat_f, expand=True), ft.Container(p_price_f, expand=True)]),
            ft.Row([
                ft.ElevatedButton("حفظ الصنف", bgcolor="#153d32", color="white", on_click=save_product),
                ft.OutlinedButton("تفريغ", on_click=lambda e: (editing_product_id.__setitem__(0, None), setattr(p_name_f, "value", ""), setattr(p_price_f, "value", ""), page.update())),
            ]),
            ft.Divider(),
            products_list_col,
        ],
    )

    # ---------------- شاشة المصروفات ----------------
    e_desc_f = ft.TextField(label="بيان المصروف (مثال: ثلج، غاز، خبز)", bgcolor="white", dense=True)
    e_amount_f = ft.TextField(label="المبلغ بالجنيه", keyboard_type=ft.KeyboardType.NUMBER, bgcolor="white", dense=True)
    expenses_list_col = ft.Column(spacing=6)

    def save_expense(e):
        desc = e_desc_f.value.strip()
        try:
            amt = int(e_amount_f.value.strip())
        except ValueError:
            show_msg("أدخل مبلغاً صحيحاً", "#c62828")
            return
        if not desc or amt <= 0:
            show_msg("أدخل البيان والمبلغ", "#c62828")
            return
        with db() as con:
            con.execute("INSERT INTO expenses(created_at,description,amount) VALUES(?,?,?)", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), desc, amt))
        e_desc_f.value = ""
        e_amount_f.value = ""
        render_expenses()
        render_reports()
        show_msg("تم تسجيل المصروف")

    def delete_expense(eid):
        with db() as con:
            con.execute("DELETE FROM expenses WHERE id=?", (eid,))
        render_expenses()
        render_reports()
        show_msg("تم حذف المصروف", "#c62828")

    def render_expenses():
        expenses_list_col.controls.clear()
        with db() as con:
            rows = con.execute("SELECT id,created_at,description,amount FROM expenses ORDER BY id DESC LIMIT 100").fetchall()
        for eid, dt, desc, amt in rows:
            expenses_list_col.controls.append(
                ft.Container(
                    bgcolor="white",
                    padding=10,
                    border_radius=8,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Column(
                                spacing=2,
                                controls=[
                                    ft.Text(desc, weight=ft.FontWeight.BOLD),
                                    ft.Text(f"{money(amt)} جنيه • {dt}", size=12, color="#666666"),
                                ],
                            ),
                            ft.IconButton(ft.Icons.DELETE, icon_color="#c62828", on_click=lambda e, i=eid: delete_expense(i)),
                        ],
                    ),
                )
            )
        page.update()

    expenses_view = ft.Column(
        padding=12,
        spacing=10,
        controls=[
            ft.Text("تسجيل مصروف يومي:", weight=ft.FontWeight.BOLD, size=15),
            e_desc_f,
            e_amount_f,
            ft.ElevatedButton("حفظ المصروف", bgcolor="#153d32", color="white", on_click=save_expense),
            ft.Divider(),
            expenses_list_col,
        ],
    )

    # ---------------- شاشة التقارير ----------------
    report_cards_col = ft.Column(spacing=10)

    def render_reports():
        report_cards_col.controls.clear()
        today = date.today().isoformat()
        with db() as con:
            rows = con.execute("SELECT payment_method,COUNT(*),COALESCE(SUM(total),0) FROM sales WHERE substr(created_at,1,10)=? GROUP BY payment_method", (today,)).fetchall()
            total_sales, count_sales = con.execute("SELECT COALESCE(SUM(total),0),COUNT(*) FROM sales WHERE substr(created_at,1,10)=?", (today,)).fetchone()
            total_exp = con.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE substr(created_at,1,10)=?", (today,)).fetchone()[0]

        net = total_sales - total_exp
        report_cards_col.controls.append(
            ft.Container(
                bgcolor="#153d32",
                padding=16,
                border_radius=12,
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Text(f"ملخص اليوم ({today})", color="#d8eee5", size=14),
                        ft.Text(f"إجمالي المبيعات: {money(total_sales)} جنيه ({count_sales} فاتورة)", color="white", size=18, weight=ft.FontWeight.BOLD),
                        ft.Text(f"المصروفات: {money(total_exp)} جنيه", color="#ffcdd2", size=15),
                        ft.Text(f"الصافي: {money(net)} جنيه", color="#a5d6a7", size=18, weight=ft.FontWeight.BOLD),
                    ],
                ),
            )
        )
        for method, cnt, amt in rows:
            report_cards_col.controls.append(
                ft.Container(
                    bgcolor="white",
                    padding=12,
                    border_radius=8,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(f"الدفع: {method} ({cnt} فاتورة)", weight=ft.FontWeight.BOLD),
                            ft.Text(f"{money(amt)} جنيه", color="#146c43", weight=ft.FontWeight.BOLD),
                        ],
                    ),
                )
            )
        page.update()

    reports_view = ft.Column(
        padding=12,
        spacing=10,
        controls=[
            ft.ElevatedButton("تحديث التقرير", icon=ft.Icons.REFRESH, on_click=lambda e: render_reports()),
            report_cards_col,
        ],
    )

    # ---------------- التنقل السفلي والرأس ----------------
    header = ft.Container(
        bgcolor="#153d32",
        padding=ft.padding.symmetric(horizontal=16, vertical=14),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Text("كافتريا التكل", color="white", size=20, weight=ft.FontWeight.BOLD),
                ft.Text("كاشير الهاتف", color="#d8eee5", size=13),
            ],
        ),
    )

    body_container = ft.Container(content=sales_view, expand=True)

    def on_nav_change(e):
        idx = e.control.selected_index
        if idx == 0:
            render_catalog()
            body_container.content = sales_view
        elif idx == 1:
            render_products_admin()
            body_container.content = products_view
        elif idx == 2:
            render_expenses()
            body_container.content = expenses_view
        elif idx == 3:
            render_reports()
            body_container.content = reports_view
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.POINT_OF_SALE, label="الكاشير"),
            ft.NavigationBarDestination(icon=ft.Icons.RESTAURANT_MENU, label="الأصناف"),
            ft.NavigationBarDestination(icon=ft.Icons.MONEY_OFF, label="المصروفات"),
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="التقارير"),
        ],
    )

    page.add(header, body_container)
    render_catalog()
    render_cart()
    render_reports()

if __name__ == "__main__":
    ft.app(target=main)
