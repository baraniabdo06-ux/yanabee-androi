import os
import sqlite3
import shutil
import uuid
from datetime import datetime
from pathlib import Path

APP_NAME = 'الينابيع النقية'


def app_data_dir():
    try:
        from kivy.app import App
        base = App.get_running_app().user_data_dir
    except Exception:
        base = str(Path.home() / '.yanabee')

    os.makedirs(base, exist_ok=True)
    return base


def db_path():
    # مسار قاعدة البيانات داخل مساحة التطبيق
    target = Path(app_data_dir()) / 'yanabee.sqlite'

    # إذا كانت قاعدة البيانات موجودة، نستخدمها مباشرة
    if target.exists():
        return str(target)

    # تحديد مجلد التطبيق ومجلد assets
    app_dir = Path(__file__).resolve().parent
    assets_dir = app_dir / 'assets'

    # البحث عن قاعدة البيانات بالاسم الأصلي
    source = assets_dir / 'الينابيع-النقية.sqlite'

    # البحث عن أي ملف SQLite إذا لم يُعثر على الاسم المحدد
    if not source.exists():
        candidates = list(assets_dir.glob('*.sqlite'))
        if candidates:
            source = candidates[0]
        else:
            raise FileNotFoundError(
                f'لم يتم العثور على قاعدة البيانات داخل: {assets_dir}'
            )

    # نسخ قاعدة البيانات إلى مساحة التطبيق باسم إنجليزي
    shutil.copy2(str(source), str(target))

    return str(target)


def connect():
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def ident():
    return str(uuid.uuid4())


def today():
    return datetime.now().strftime('%Y-%m-%d')


def products():
    with connect() as c:
        return c.execute('''
            SELECT p.*,
            COALESCE((
                SELECT SUM(qty_delta)
                FROM stock_movements m
                WHERE m.product_id=p.id
            ),0) stock
            FROM products p
            WHERE active=1
            ORDER BY name
        ''').fetchall()


def daily_profit():
    """Daily sales profitability after discounts and returns."""
    day = today()

    with connect() as c:
        gross_sales = c.execute(
            "SELECT COALESCE(SUM(subtotal),0) FROM sales_headers "
            "WHERE status IN ('posted','returned') AND date=?",
            (day,)
        ).fetchone()[0]

        discounts = c.execute(
            "SELECT COALESCE(SUM(discount),0) FROM sales_headers "
            "WHERE status IN ('posted','returned') AND date=?",
            (day,)
        ).fetchone()[0]

        sales_after_discount = c.execute(
            "SELECT COALESCE(SUM(total),0) FROM sales_headers "
            "WHERE status IN ('posted','returned') AND date=?",
            (day,)
        ).fetchone()[0]

        returns = c.execute(
            'SELECT COALESCE(SUM(total),0) FROM returns WHERE date=?',
            (day,)
        ).fetchone()[0]

        cogs_sales = c.execute(
            "SELECT COALESCE(SUM(i.qty*i.unit_cost),0) "
            "FROM sales_items i "
            "JOIN sales_headers h ON h.id=i.sale_id "
            "WHERE h.status IN ('posted','returned') AND h.date=?",
            (day,)
        ).fetchone()[0]

        cogs_returns = c.execute(
            'SELECT COALESCE(SUM(i.qty*i.unit_cost),0) '
            'FROM return_items i '
            'JOIN returns r ON r.id=i.return_id '
            'WHERE r.date=?',
            (day,)
        ).fetchone()[0]

        expenses = c.execute(
            'SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date=?',
            (day,)
        ).fetchone()[0]

        net_sales = sales_after_discount - returns
        net_cogs = cogs_sales - cogs_returns
        gross_profit = net_sales - net_cogs

        return {
            'gross_sales': gross_sales,
            'discounts': discounts,
            'sales_after_discount': sales_after_discount,
            'returns': returns,
            'net_sales': net_sales,
            'cogs_sales': cogs_sales,
            'cogs_returns': cogs_returns,
            'net_cogs': net_cogs,
            'gross_profit': gross_profit,
            'expenses': expenses,
            'net_profit': gross_profit - expenses
        }


def dashboard():
    with connect() as c:
        stock = c.execute('''
            SELECT COALESCE(SUM(
                p.cost * COALESCE((
                    SELECT SUM(qty_delta)
                    FROM stock_movements m
                    WHERE m.product_id=p.id
                ),0)
            ),0)
            FROM products p
            WHERE active=1
        ''').fetchone()[0]

        stock_sell = c.execute('''
            SELECT COALESCE(SUM(
                p.price * COALESCE((
                    SELECT SUM(qty_delta)
                    FROM stock_movements m
                    WHERE m.product_id=p.id
                ),0)
            ),0)
            FROM products p
            WHERE active=1
        ''').fetchone()[0]

        sales = c.execute(
            "SELECT COALESCE(SUM(total),0) FROM sales_headers "
            "WHERE status='posted' AND date=?",
            (today(),)
        ).fetchone()[0]

        expenses = c.execute(
            'SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date=?',
            (today(),)
        ).fetchone()[0]

        count = c.execute(
            'SELECT COUNT(*) FROM products WHERE active=1'
        ).fetchone()[0]

        return {
            'stock_cost': stock,
            'stock_sell': stock_sell,
            'today_sales': sales,
            'today_expenses': expenses,
            'products': count
        }


def add_product(name, unit, cost, price, qty=0):
    pid = ident()

    with connect() as c:
        c.execute(
            'INSERT INTO products(id,name,unit,cost,price) VALUES(?,?,?,?,?)',
            (pid, name, unit, float(cost), float(price))
        )

        if float(qty):
            c.execute(
                'INSERT INTO stock_movements'
                '(id,product_id,movement_type,qty_delta,unit_cost,date,note) '
                'VALUES(?,?,?,?,?,?,?)',
                (
                    ident(), pid, 'opening', float(qty),
                    float(cost), today(), 'رصيد افتتاحي من التطبيق'
                )
            )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('products', pid, 'create', name)
        )


def add_sale(product_id, qty, unit_price, paid=0, note='', discount=0):
    return add_sale_items(
        [(product_id, qty, unit_price)],
        paid,
        note,
        discount
    )


def add_sale_items(items, paid=0, note='', discount=0):
    normalized = [
        (pid, float(qty), float(price))
        for pid, qty, price in items
    ]

    paid = float(paid)

    if not normalized or any(
        qty <= 0 or price < 0 for _, qty, price in normalized
    ):
        raise ValueError(
            'أضف صنفاً واحداً على الأقل وتأكد من الكميات والأسعار'
        )

    subtotal = sum(qty * price for _, qty, price in normalized)
    discount = float(discount or 0)

    if discount < 0 or discount > subtotal:
        raise ValueError('قيمة الخصم غير صحيحة')

    total = round(subtotal - discount, 2)

    if paid < 0 or paid > total:
        raise ValueError(
            'المبلغ المدفوع لا يمكن أن يتجاوز الإجمالي بعد الخصم'
        )

    with connect() as c:
        checked = []

        for product_id, qty, price in normalized:
            p = c.execute(
                'SELECT * FROM products WHERE id=? AND active=1',
                (product_id,)
            ).fetchone()

            if not p:
                raise ValueError('أحد الأصناف غير موجود أو غير نشط')

            stock = c.execute(
                'SELECT COALESCE(SUM(qty_delta),0) '
                'FROM stock_movements WHERE product_id=?',
                (product_id,)
            ).fetchone()[0]

            already = sum(
                x[1] for x in checked if x[0]['id'] == product_id
            )

            if qty + already > stock:
                raise ValueError(
                    f'الكمية غير كافية للصنف {p["name"]}. '
                    f'المتوفر: {stock-already:g}'
                )

            checked.append((p, qty, price))

        sid = ident()
        invoice = (
            'S-' + datetime.now().strftime('%y%m%d%H%M%S')
            + '-' + ident()[:6].upper()
        )

        c.execute(
            'INSERT INTO sales_headers'
            '(id,invoice_no,date,subtotal,discount,total,paid,note) '
            'VALUES(?,?,?,?,?,?,?,?)',
            (sid, invoice, today(), subtotal, discount, total, paid, note)
        )

        for p, qty, price in checked:
            line = qty * price

            c.execute(
                'INSERT INTO sales_items'
                '(id,sale_id,product_id,qty,unit_price,unit_cost,line_total) '
                'VALUES(?,?,?,?,?,?,?)',
                (ident(), sid, p['id'], qty, price, p['cost'], line)
            )

            c.execute(
                'INSERT INTO stock_movements'
                '(id,product_id,movement_type,qty_delta,unit_cost,'
                'reference_type,reference_id,date,note) '
                'VALUES(?,?,?,?,?,?,?,?,?)',
                (
                    ident(), p['id'], 'sale', -qty, p['cost'],
                    'sale', sid, today(), invoice
                )
            )

        c.execute(
            'INSERT INTO cash_transactions'
            '(id,direction,category,amount,date,reference_type,reference_id,note) '
            'VALUES(?,?,?,?,?,?,?,?)',
            (ident(), 'in', 'مبيعات', paid, today(), 'sale', sid, invoice)
        )

        if paid > 0:
            c.execute(
                'INSERT INTO payments'
                '(id,contact_id,direction,amount,date,reference,note) '
                'VALUES(?,?,?,?,?,?,?)',
                (ident(), None, 'in', paid, today(), invoice, 'دفعة فاتورة')
            )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('sales', sid, 'create', invoice)
        )

        return invoice, total


def add_purchase(product_id, qty, unit_cost, paid=0, note=''):
    return add_purchase_items(
        [(product_id, qty, unit_cost)],
        paid,
        note
    )


def add_purchase_items(items, paid=0, note=''):
    normalized = [
        (pid, float(qty), float(cost))
        for pid, qty, cost in items
    ]

    paid = float(paid)

    if not normalized or any(
        qty <= 0 or cost < 0 for _, qty, cost in normalized
    ):
        raise ValueError(
            'أضف صنفاً واحداً على الأقل وتأكد من الكميات والتكاليف'
        )

    total = sum(qty * cost for _, qty, cost in normalized)

    if paid < 0 or paid > total:
        raise ValueError('راجع المبلغ المدفوع')

    with connect() as c:
        checked = []

        for product_id, qty, cost in normalized:
            p = c.execute(
                'SELECT * FROM products WHERE id=? AND active=1',
                (product_id,)
            ).fetchone()

            if not p:
                raise ValueError('أحد الأصناف غير موجود أو غير نشط')

            checked.append((p, qty, cost))

        pid = ident()
        invoice = (
            'P-' + datetime.now().strftime('%y%m%d%H%M%S')
            + '-' + ident()[:6].upper()
        )

        c.execute(
            'INSERT INTO purchase_headers'
            '(id,invoice_no,date,subtotal,total,paid,note) '
            'VALUES(?,?,?,?,?,?,?)',
            (pid, invoice, today(), total, total, paid, note)
        )

        for p, qty, cost in checked:
            line = qty * cost

            c.execute(
                'INSERT INTO purchase_items'
                '(id,purchase_id,product_id,qty,unit_cost,line_total) '
                'VALUES(?,?,?,?,?,?)',
                (ident(), pid, p['id'], qty, cost, line)
            )

            c.execute(
                'INSERT INTO stock_movements'
                '(id,product_id,movement_type,qty_delta,unit_cost,'
                'reference_type,reference_id,date,note) '
                'VALUES(?,?,?,?,?,?,?,?,?)',
                (
                    ident(), p['id'], 'purchase', qty, cost,
                    'purchase', pid, today(), invoice
                )
            )

            c.execute(
                'UPDATE products SET cost=?,updated_at=CURRENT_TIMESTAMP '
                'WHERE id=?',
                (cost, p['id'])
            )

        c.execute(
            'INSERT INTO cash_transactions'
            '(id,direction,category,amount,date,reference_type,reference_id,note) '
            'VALUES(?,?,?,?,?,?,?,?)',
            (ident(), 'out', 'مشتريات', paid, today(), 'purchase', pid, invoice)
        )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('purchases', pid, 'create', invoice)
        )

        return invoice, total


def add_expense(category, amount, note=''):
    amount = float(amount)

    if amount <= 0:
        raise ValueError('أدخل قيمة صحيحة')

    with connect() as c:
        eid = ident()

        c.execute(
            'INSERT INTO expenses(id,category,amount,date,note) '
            'VALUES(?,?,?,?,?)',
            (eid, category, amount, today(), note)
        )

        c.execute(
            'INSERT INTO cash_transactions'
            '(id,direction,category,amount,date,reference_type,reference_id,note) '
            'VALUES(?,?,?,?,?,?,?,?)',
            (ident(), 'out', 'مصروف', amount, today(), 'expense', eid, category)
        )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('expenses', eid, 'create', category)
        )


def recent_sales(limit=30):
    with connect() as c:
        return c.execute(
            "SELECT id,invoice_no,date,total,paid,status "
            "FROM sales_headers ORDER BY date DESC, rowid DESC LIMIT ?",
            (limit,)
        ).fetchall()


def return_sale(sale_id, qty=None):
    with connect() as c:
        sale = c.execute(
            "SELECT * FROM sales_headers WHERE id=? AND status='posted'",
            (sale_id,)
        ).fetchone()

        if not sale:
            raise ValueError('الفاتورة غير موجودة أو ملغاة')

        items = c.execute(
            'SELECT * FROM sales_items WHERE sale_id=?',
            (sale_id,)
        ).fetchall()

        if qty is not None and len(items) != 1:
            raise ValueError(
                'تحديد كمية يدوياً متاح لفاتورة الصنف الواحد فقط'
            )

        remaining_items = []

        for item in items:
            already = c.execute(
                'SELECT COALESCE(SUM(ri.qty),0) '
                'FROM return_items ri '
                'JOIN returns r ON r.id=ri.return_id '
                'WHERE r.source_sale_id=? AND ri.product_id=?',
                (sale_id, item['product_id'])
            ).fetchone()[0]

            remaining = item['qty'] - already
            q = remaining if qty is None else float(qty)

            if q > 0:
                if q > remaining:
                    raise ValueError(
                        f'الكمية القابلة للإرجاع: {remaining:g}'
                    )

                remaining_items.append((item, q))

        if not remaining_items:
            raise ValueError('تم إرجاع كامل الفاتورة سابقاً')

        rid = ident()

        discount_factor = (
            float(sale['total']) / float(sale['subtotal'])
            if float(sale['subtotal'] or 0) > 0 else 1.0
        )

        total = sum(
            q * item['unit_price'] * discount_factor
            for item, q in remaining_items
        )

        c.execute(
            'INSERT INTO returns'
            '(id,source_sale_id,customer_id,date,total,note) '
            'VALUES(?,?,?,?,?,?)',
            (
                rid, sale_id, sale['customer_id'],
                today(), total, 'إرجاع من التطبيق'
            )
        )

        for item, q in remaining_items:
            net_unit_price = float(item['unit_price']) * discount_factor
            line = q * net_unit_price

            c.execute(
                'INSERT INTO return_items'
                '(id,return_id,product_id,qty,unit_price,unit_cost,line_total) '
                'VALUES(?,?,?,?,?,?,?)',
                (
                    ident(), rid, item['product_id'], q,
                    net_unit_price, item['unit_cost'], line
                )
            )

            c.execute(
                'INSERT INTO stock_movements'
                '(id,product_id,movement_type,qty_delta,unit_cost,'
                'reference_type,reference_id,date,note) '
                'VALUES(?,?,?,?,?,?,?,?,?)',
                (
                    ident(), item['product_id'], 'return', q,
                    item['unit_cost'], 'return', rid,
                    today(), sale['invoice_no']
                )
            )

        c.execute(
            'INSERT INTO cash_transactions'
            '(id,direction,category,amount,date,reference_type,reference_id,note) '
            'VALUES(?,?,?,?,?,?,?,?)',
            (
                ident(), 'out', 'مرتجع مبيعات', total,
                today(), 'return', rid, sale['invoice_no']
            )
        )

        returned_all = True

        for item in items:
            returned = c.execute(
                'SELECT COALESCE(SUM(ri.qty),0) '
                'FROM return_items ri '
                'JOIN returns r ON r.id=ri.return_id '
                'WHERE r.source_sale_id=? AND ri.product_id=?',
                (sale_id, item['product_id'])
            ).fetchone()[0]

            if returned < item['qty']:
                returned_all = False
                break

        if returned_all:
            c.execute(
                "UPDATE sales_headers SET status='returned' WHERE id=?",
                (sale_id,)
            )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('returns', rid, 'create', sale['invoice_no'])
        )

        return total


def cancel_sale(sale_id):
    with connect() as c:
        sale = c.execute(
            "SELECT * FROM sales_headers WHERE id=? AND status='posted'",
            (sale_id,)
        ).fetchone()

        if not sale:
            raise ValueError('الفاتورة غير موجودة أو غير قابلة للإلغاء')

        if c.execute(
            'SELECT 1 FROM returns WHERE source_sale_id=? LIMIT 1',
            (sale_id,)
        ).fetchone():
            raise ValueError(
                'لا يمكن إلغاء فاتورة لها مرتجع مسجل؛ راجع المرتجعات أولاً'
            )

        items = c.execute(
            'SELECT * FROM sales_items WHERE sale_id=?',
            (sale_id,)
        ).fetchall()

        for item in items:
            c.execute(
                'INSERT INTO stock_movements'
                '(id,product_id,movement_type,qty_delta,unit_cost,'
                'reference_type,reference_id,date,note) '
                'VALUES(?,?,?,?,?,?,?,?,?)',
                (
                    ident(), item['product_id'], 'sale_cancel',
                    item['qty'], item['unit_cost'],
                    'sale_cancel', sale_id, today(),
                    'عكس فاتورة ملغاة ' + str(sale['invoice_no'])
                )
            )

        if sale['paid'] > 0:
            c.execute(
                'INSERT INTO cash_transactions'
                '(id,direction,category,amount,date,reference_type,reference_id,note) '
                'VALUES(?,?,?,?,?,?,?,?)',
                (
                    ident(), 'out', 'استرداد فاتورة ملغاة',
                    sale['paid'], today(), 'sale_cancel',
                    sale_id, sale['invoice_no']
                )
            )

        c.execute(
            "UPDATE sales_headers SET status='cancelled' WHERE id=?",
            (sale_id,)
        )

        c.execute(
            'INSERT INTO audit_log(entity,entity_id,action,details) '
            'VALUES(?,?,?,?)',
            ('sales', sale_id, 'cancel', sale['invoice_no'])
        )


def backup_database(destination):
    src = db_path()

    with sqlite3.connect(src) as c:
        c.execute('PRAGMA wal_checkpoint(FULL)')

    shutil.copy2(src, destination)


def restore_database(source):
    test = sqlite3.connect(source)

    try:
        result = test.execute(
            'PRAGMA integrity_check'
        ).fetchone()[0]

        if result != 'ok':
            raise ValueError('ملف النسخة الاحتياطية غير سليم')

        tables = {
            r[0] for r in test.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if 'products' not in tables or 'sales_headers' not in tables:
            raise ValueError(
                'الملف ليس نسخة من منظومة الينابيع النقية'
            )

    finally:
        test.close()

    target = db_path()
    shutil.copy2(source, target)
