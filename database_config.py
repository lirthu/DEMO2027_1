import pymysql

class Database():
    def __init__(self):
        self.connection = None
        self.connection = pymysql.connect(
            host='127.0.0.1',
            user='root',
            password='root',
            database='new_shop'
        )


