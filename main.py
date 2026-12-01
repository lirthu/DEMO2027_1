import os
import sys

from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QWidget, QFileDialog, QVBoxLayout,
    QApplication, QMessageBox
)
from database_config import *

BASE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(BASE, "ui")
PHOTOS = os.path.join(BASE, "photos")

def photo_path(name):
    if name:
        full2 = os.path.join(PHOTOS, os.path.basename(name))
        if os.path.exists(full2):
            return full2
    return os.path.join(PHOTOS, "z.png")

def load_ui(name, target=None):
    path = os.path.join(UI, name)
    if target:
        uic.loadUi(path, target)
    else:
        return uic.loadUi(path)


class Catalog:
    def setup(self, with_filters=True):
        self.sel = None
        self.children = []

        if with_filters:
            self.combo_manuf.addItem("Все")
            self.combo_manuf.addItems(get_manufacturers())
            self.combo_manuf.currentTextChanged.connect(self.load)

            self.combo_cat.addItem("Все")
            self.combo_cat.addItems(get_categories())
            self.combo_cat.currentTextChanged.connect(self.load)

            self.line.textChanged.connect(self.load)
            self.combo_sort.currentIndexChanged.connect(self.load)

        self.load()

    def _filters(self):
        search = self.line.text() if hasattr(self, "line") else ""
        manuf = self.combo_manuf.currentText() if hasattr(self, "combo_manuf") else "Все"
        cat = self.combo_cat.currentText() if hasattr(self, "combo_cat") else "Все"
        sort_map = {0: ("price_for_one", "asc"), 1: ("price_for_one", "desc"),
                    2: ("name", "asc"), 3: ("total_amount", "asc")}
        col, direction = sort_map.get(
            self.combo_sort.currentIndex() if hasattr(self, "combo_sort") else 0,
            ("price", "asc")
        )
        return search, manuf, cat, col, direction

    def _clear(self):
        layout = self.scrollAreaWidgetContents.layout()
        if layout is None:
            layout = QVBoxLayout()
            layout.setSpacing(10)
            self.scrollAreaWidgetContents.setLayout(layout)
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        return layout

    def load(self):
        data = get_products(*self._filters())
        layout = self._clear()
        for p in data:
            card = load_ui("card.ui")
            card.lbl_photo.setPixmap(QPixmap(photo_path(p.get("photo"))))
            card.lbl_name.setText(p.get("name", ""))
            card.lbl_category.setText(p.get("category", ""))
            card.lbl_manufacturer.setText(p.get("manufacturer", ""))
            card.lbl_price.setText(f"{p.get('price_for_one', 0):,} ₽".replace(",", " "))
            card.lbl_amount.setText(f"На складе: {p.get('amount', 0)}")
            pid = p["id"]
            card.mousePressEvent = lambda e, _id=pid: self._select(_id)
            layout.addWidget(card)
        layout.addStretch()

    def _select(self, product_id):
        self.sel = product_id

    def open_child(self, window):
        self.children.append(window)
        window.setParent(self)
        window.setWindowFlags(window.windowFlags() | Qt.WindowType.Window)
        window.show()

class Auth(QWidget):
    def __init__(self):
        super().__init__()
        uic.loadUi('ui/auth_win.ui', self)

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
