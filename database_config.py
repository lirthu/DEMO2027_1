import pymysql
import pymysql.cursors


class Database:
    def __init__(self):
        self.connection = pymysql.connect(
            host="localhost",
            user="root",
            password="root",
            database="newshop",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True
        )

    def one(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchone()

    def all(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()

    def exec(self, sql, params=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.lastrowid


db = Database()


def auth_user(login):
    return db.one('SELECT u.id, u.surname, u.name, u.patronymic, r.name AS role '
                  'FROM users u '
                  'JOIN roles r on u.id_role = r.id '
                  'WHERE u.login = %s',
                  (login,))


def get_categories():
    rows = db.all("SELECT name FROM categories")
    return [r["name"] for r in rows]


def get_products(search="", category="Все категории", only_discount=False, sort_col=None, sort_dir="asc"):
    sql = (
        'SELECT p.id, p.name, p.description, p.image_path, c.name AS category, '
        'm.name AS manufacturer, p.price_for_one, p.compound, p.last_order_date, '
        'SUM(s.amount) AS total_amount, '
        'CASE '
        '   WHEN p.last_order_date IS NULL OR p.last_order_date <= DATE_SUB(CURDATE(), INTERVAL 1 MONTH) '
        '   THEN 1 ELSE 0 '
        'END AS has_discount, '
        'CASE '
        '   WHEN p.last_order_date IS NULL OR p.last_order_date <= DATE_SUB(CURDATE(), INTERVAL 1 MONTH) '
        '   THEN p.price_for_one * 0.75 ELSE p.price_for_one '
        'END AS final_price '
        'FROM products p '
        'LEFT JOIN categories c ON p.id_category = c.id '
        'LEFT JOIN manufacturers m ON p.id_manufacturer = m.id '
        'LEFT JOIN stock_items s ON p.id = s.id_product '
        'WHERE 1=1'
    )
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (p.name LIKE %s OR p.description LIKE %s)"
        params += [like, like]

    if category != "Все категории":
        sql += " AND c.name = %s"
        params.append(category)

    if only_discount:
        sql += " AND (p.last_order_date IS NULL OR p.last_order_date <= DATE_SUB(CURDATE(), INTERVAL 1 MONTH))"

    sql += " GROUP BY p.id"

    allowed = {
        "price_for_one": "final_price",
        "name": "p.name",
        "total_amount": "total_amount",
        "has_discount": "has_discount"
    }
    if sort_col in allowed:
        col = allowed[sort_col]
        direction = "DESC" if sort_dir == "desc" else "ASC"
        sql += f" ORDER BY {col} {direction}, p.id ASC"
    else:
        sql += " ORDER BY p.id ASC"
    return db.all(sql, params)


def get_product_sizes(product_id):
    sql = (
        'SELECT s.id AS stock_id, sz.name AS size_name, s.amount '
        'FROM stock_items s '
        'JOIN sizes sz ON s.id_size = sz.id '
        'WHERE s.id_product = %s AND s.amount > 0 '
        'ORDER BY sz.name ASC'
    )
    return db.all(sql, (product_id,))


def add_to_cart(user_id, stock_id, count):
    order = db.one(
        'SELECT id FROM orders WHERE id_user = %s AND date_created IS NULL LIMIT 1',
        (user_id,)
    )

    if order:
        order_id = order['id']
    else:
        order_id = db.exec(
            'INSERT INTO orders (date_created, id_user) VALUES (NULL, %s)',
            (user_id,)
        )

    existing = db.one(
        'SELECT id, count FROM order_compounds WHERE id_order = %s AND id_stock = %s',
        (order_id, stock_id)
    )

    if existing:
        db.exec(
            'UPDATE order_compounds SET count = count + %s WHERE id = %s',
            (count, existing['id'])
        )
    else:
        db.exec(
            'INSERT INTO order_compounds (id_stock, id_order, count) VALUES (%s, %s, %s)',
            (stock_id, order_id, count)
        )


def get_cart_items(user_id):
    order = db.one('SELECT id FROM orders WHERE id_user = %s AND date_created IS NULL LIMIT 1', (user_id,))
    if not order:
        return None, []
    sql = (
        'SELECT oc.id AS compound_id, oc.id_stock, oc.count, '
        'p.id AS product_id, p.name, p.image_path, p.compound, '
        'c.name AS category, m.name AS manufacturer, si.amount AS stock_amount, '
        'IF(p.last_order_date IS NULL OR p.last_order_date <= DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '
        '   p.price_for_one * 0.75, p.price_for_one) AS final_price '
        'FROM order_compounds oc '
        'JOIN stock_items si ON oc.id_stock = si.id '
        'JOIN products p ON si.id_product = p.id '
        'LEFT JOIN categories c ON p.id_category = c.id '
        'LEFT JOIN manufacturers m ON p.id_manufacturer = m.id '
        'WHERE oc.id_order = %s'
    )
    return order['id'], db.all(sql, (order['id'],))


def remove_cart_item(compound_id, order_id):
    db.exec('DELETE FROM order_compounds WHERE id = %s', (compound_id,))
    left = db.one('SELECT COUNT(*) AS cnt FROM order_compounds WHERE id_order = %s', (order_id,))
    if left['cnt'] == 0:
        db.exec('DELETE FROM orders WHERE id = %s AND date_created IS NULL', (order_id,))


def checkout_order(order_id, rows):
    for r in rows:
        db.exec(
            'UPDATE order_compounds SET id_stock = %s, count = %s WHERE id = %s',
            (r['id_stock'], r['count'], r['compound_id'])
        )
        db.exec(
            'UPDATE stock_items SET amount = amount - %s WHERE id = %s',
            (r['count'], r['id_stock'])
        )
    db.exec('UPDATE orders SET date_created = CURDATE() WHERE id = %s', (order_id,))


def get_all_orders():
    sql = (
        'SELECT o.id, o.date_created, '
        'CONCAT_WS(" ", u.surname, u.name, u.patronymic) AS client_fio '
        'FROM orders o '
        'JOIN users u ON o.id_user = u.id '
        'WHERE o.date_created IS NOT NULL '
        'ORDER BY o.date_created DESC, o.id DESC'
    )
    return db.all(sql)


def get_order_by_id(order_id):
    order = db.one(
        'SELECT o.id, o.id_user, o.date_created, '
        'CONCAT_WS(" ", u.surname, u.name, u.patronymic) AS client_fio '
        'FROM orders o '
        'JOIN users u ON o.id_user = u.id '
        'WHERE o.id = %s',
        (order_id,)
    )
    items_sql = (
        'SELECT oc.id AS compound_id, oc.id_stock AS stock_id, oc.count, '
        'p.name AS product_name, m.name AS manufacturer, sz.name AS size_name, '
        'IF(p.last_order_date IS NULL OR p.last_order_date <= DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '
        '   p.price_for_one * 0.75, p.price_for_one) AS unit_price '
        'FROM order_compounds oc '
        'JOIN stock_items si ON oc.id_stock = si.id '
        'JOIN products p ON si.id_product = p.id '
        'LEFT JOIN manufacturers m ON p.id_manufacturer = m.id '
        'LEFT JOIN sizes sz ON si.id_size = sz.id '
        'WHERE oc.id_order = %s'
    )
    return order, db.all(items_sql, (order_id,))


def get_clients():
    sql = (
        'SELECT u.id, CONCAT_WS(" ", u.surname, u.name, u.patronymic) AS fio '
        'FROM users u '
        'JOIN roles r ON u.id_role = r.id '
        'WHERE r.name = "Авторизованный пользователь" '
        'ORDER BY u.surname ASC'
    )
    return db.all(sql)


def save_order_changes(order_id, user_id, date_str, items):
    """
    Сохраняет новый заказ (если order_id is None) или обновляет существующий.
    items: список словарей {'stock_id': int, 'count': int, ...}
    """
    if order_id is None:
        order_id = db.exec(
            'INSERT INTO orders (date_created, id_user) VALUES (%s, %s)',
            (date_str, user_id)
        )
    else:
        # Возвращаем старые остатки на склад перед перезаписью состава
        old_items = db.all('SELECT id_stock, count FROM order_compounds WHERE id_order = %s', (order_id,))
        for old in old_items:
            db.exec('UPDATE stock_items SET amount = amount + %s WHERE id = %s', (old['count'], old['id_stock']))
        db.exec('DELETE FROM order_compounds WHERE id_order = %s', (order_id,))
        db.exec('UPDATE orders SET date_created = %s, id_user = %s WHERE id = %s', (date_str, user_id, order_id))

    # Если после редактирования не осталось ни одной позиции — удаляем сам заказ
    if not items:
        db.exec('DELETE FROM orders WHERE id = %s', (order_id,))
        return

    # Записываем актуальный состав и списываем остатки
    for item in items:
        db.exec(
            'INSERT INTO order_compounds (id_stock, id_order, count) VALUES (%s, %s, %s)',
            (item['stock_id'], order_id, item['count'])
        )
        db.exec(
            'UPDATE stock_items SET amount = amount - %s WHERE id = %s',
            (item['count'], item['stock_id'])
        )


def delete_order_full(order_id):
    items = db.all('SELECT id_stock, count FROM order_compounds WHERE id_order = %s', (order_id,))
    for item in items:
        db.exec('UPDATE stock_items SET amount = amount + %s WHERE id = %s', (item['count'], item['id_stock']))
    db.exec('DELETE FROM order_compounds WHERE id_order = %s', (order_id,))
    db.exec('DELETE FROM orders WHERE id = %s', (order_id,))


if __name__ == '__main__':
    result = auth_user('isivanov')
    # print(result)
    # print(get_manufacturers())
    # print(get_categories())
    print(get_products())
