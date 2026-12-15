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
        # 1. Обновляем выбранный размер и количество в составе заказа
        db.exec(
            'UPDATE order_compounds SET id_stock = %s, count = %s WHERE id = %s',
            (r['id_stock'], r['count'], r['compound_id'])
        )
        # 2. Списываем остаток со склада
        db.exec(
            'UPDATE stock_items SET amount = amount - %s WHERE id = %s',
            (r['count'], r['id_stock'])
        )
    # 3. Проставляем дату заказа (сработает ваш триггер)
    db.exec('UPDATE orders SET date_created = CURDATE() WHERE id = %s', (order_id,))


if __name__ == '__main__':
    result = auth_user('isivanov')
    # print(result)
    # print(get_manufacturers())
    # print(get_categories())
    print(get_products())
