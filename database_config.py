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

if __name__ == '__main__':
    result = auth_user('isivanov')
    print(result)
