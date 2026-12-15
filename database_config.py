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


if __name__ == '__main__':
    result = auth_user('isivanov')
    # print(result)
    # print(get_manufacturers())
    # print(get_categories())
    print(get_products())
