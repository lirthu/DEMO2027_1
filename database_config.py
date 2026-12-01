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
    return db.one('SELECT u.id, u.surname, u.name, r.name '
                  'FROM users u '
                  'JOIN roles r on u.id_role = r.id '
                  'WHERE u.login = %s',
                  (login,))
def get_manufacturers():
    rows = db.all('SELECT name FROM manufacturers')
    return [row['name'] for row in rows]

def get_categories():
    rows = db.all("SELECT name FROM categories")
    return [r["name"] for r in rows]

def get_products(search="", manufacturer="Все",
                 category="Все", sort_col="price", sort_dir="asc"):
    sql = (
        'SELECT p.id, p.name, p.description, p.image_path, c.name AS category, '
        'm.name AS manufacturer, p.price_for_one, p.compound, '
        'SUM(s.amount) AS total_amount '
        'FROM products p '
        'JOIN categories c ON p.id_category = c.id '
        'JOIN manufacturers m ON p.id_manufacturer = m.id '
        'LEFT JOIN stock_items s ON p.id = s.id_product '
        'WHERE 1=1'
    )
    params = []
    if search:
        like = f"%{search}%"
        sql += " AND (p.name LIKE %s OR p.description LIKE %s)"
        params += [like, like]
    if manufacturer != "Все":
        sql += " AND m.name = %s"
        params.append(manufacturer)
    if category != "Все":
        sql += " AND c.name = %s"
        params.append(category)

    sql += " GROUP BY p.id"

    allowed = {
        "price_for_one": "p.price_for_one",
        "name": "p.name",
        "total_amount": "total_amount"
    }
    col = allowed.get(sort_col, "p.price_for_one")
    direction = "DESC" if sort_dir == "desc" else "ASC"
    sql += f" ORDER BY {col} {direction}, p.id ASC"
    return db.all(sql, params)

if __name__ == '__main__':
    result = auth_user('isivanov')
    # print(result)
    # print(get_manufacturers())
    # print(get_categories())
    print(get_products())
