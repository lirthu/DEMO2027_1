import sys

from PyQt6.QtWidgets import QWidget, QApplication, QMessageBox
from PyQt6.uic import loadUi
from database_config import *


class Catalog:
    def __init__(self):
        pass


class Auth(QWidget):
    def __init__(self):
        super().__init__()
        loadUi('ui/auth_win.ui', self)

    def login(self):
        user = auth_user(self.ln_logn.text().strip())
        if not user:
            QMessageBox.warning(self, "Ошибка", "Несуществующий логин")
            return
        role = (user.get('role') or '').strip()
        cls = {"admin": Admin, "manager": Manager, 'user': Client}.get(role)
        if cls:
            self._open(cls, user)

    def _open(self, cls, user=None):
        self.w = cls(user) if user else cls()
        self.w.show()
        self.close()


class Guest:
    pass


class Client:
    pass


class Admin:
    pass


class Manager:
    pass

if __name__ == '__main__':
    app = QApplication(sys.argv)
    win = Auth()
    win.show()
    sys.exit(app.exec())
