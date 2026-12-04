import os
import sys

from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QIcon
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout,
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
    return os.path.join(PHOTOS, "picture.png")


def load_ui(name, target=None):
    path = os.path.join(UI, name)
    if target:
        uic.loadUi(path, target)
    else:
        return uic.loadUi(path)


class Catalog(QWidget):
    def __init__(self, with_filters=False):
        super().__init__()
        load_ui('catalog_win.ui', self)
        self.lbl_name.setText("Гость")
        self.btn_login.clicked.connect(self.open_auth)
        self.add_item_btn.hide()
        self.setup(with_filters=with_filters)

    def open_auth(self):
        self.close()
        self.auth_win = Auth(catalog_win=self)
        self.auth_win.show()

    def setup(self, with_filters=True):
        self.sel = None
        self.children = []

        filter_widgets = [
            self.line_search,
            self.box_cat,
            self.box_sort
        ]

        for w in filter_widgets:
            w.setVisible(with_filters)

        if with_filters:
            self.box_cat.addItem("Все категории")
            self.box_cat.addItems(get_categories())
            self.box_cat.currentTextChanged.connect(self.load)

            self.box_sort.addItems([
                "Все фильтры",
                "По возрастанию цены",
                "По убыванию цены"
            ])
            self.line_search.textChanged.connect(self.load)

            self.box_sort.currentIndexChanged.connect(self.load)

        self.load()

    def _filters(self):
        search = self.line_search.text() if hasattr(self, "line_search") else ""
        cat = (self.box_cat.currentText() if hasattr(self, "box_cat") else "") or "Все категории"
        sort_map = {0: (None, None), 1: ("price_for_one", "asc"), 2: ("price_for_one", "desc")}
        col, direction = sort_map.get(
            self.box_sort.currentIndex() if hasattr(self, "box_sort") else 0,
            (None, None)
        )
        return search, cat, col, direction

    def _clear(self):
        layout = self.scrollWidget.layout()
        if layout is None:
            layout = QVBoxLayout()
            layout.setSpacing(10)
            self.scrollWidget.setLayout(layout)
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        return layout

    def load(self):
        data = get_products(*self._filters())
        ordered_ids = get_ordered_last_month()
        layout = self._clear()
        for p in data:
            card = load_ui("card.ui")
            card.lbl_photo.setPixmap(QPixmap(photo_path(p.get("image_path"), )))
            card.lbl_name.setText(p.get("name", ""))
            card.lbl_cat.setText(p.get("category", ""))
            card.lbl_manuf.setText(p.get("manufacturer", ""))
            card.lbl_price.setText(f"Цена: {p.get('price_for_one', 0):,} ₽".replace(",", " "))
            card.lbl_amount.setText(f"На складе: {p.get('total_amount', 0)}")
            card.lbl_comp.setText(f"Состав: {p.get("compound", "")}")

            amount = p.get("total_amount") or 0
            card.lbl_amount.setText(f"На складе: {amount}")

            if amount > 5:
                card.lbl_amount.setText(f"На складе: Много")

            if amount < 5:
                card.lbl_amount.setText(f"На складе: Мало")

            if amount <= 3:
                card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
                card.setStyleSheet("background-color: #FFCCCC;")

            price = p.get("price_for_one") or 0
            if p["id"] not in ordered_ids:
                new_price = price * 0.75
                card.lbl_price.setText(
                    f"Цена: <s>{price:,.2f} ₽</s><br><b>{new_price:,.2f} ₽</b>".replace(",", " ")
                )
            else:
                card.lbl_price.setText(f"Цена: {price:,.2f} ₽".replace(",", " "))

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
    def __init__(self, catalog_win=None):
        try:
            super().__init__()
            load_ui('auth_win.ui', self)
            self.login_btn.clicked.connect(self.login)
            self.guest_btn.clicked.connect(lambda: self._open(Catalog))
            self.catalog_win = catalog_win
        except Exception as err:
            print(err)

    def login(self):
        try:
            user = auth_user(self.ln_login.text().strip())
            if not user:
                QMessageBox.warning(self, "Ошибка", "Несуществующий логин")
                return
            role = (user.get('role') or '').strip()
            cls = {"Администратор": Admin, "Менеджер": Manager, 'Авторизованный пользователь': Client}.get(role)
            if cls:
                self._open(cls, user)
            else:
                QMessageBox.warning(self, "Ошибка", f"Неизвестная роль: {role}")
        except Exception as err:
            print(err)

    def _open(self, cls, user=None):
        self.w = cls(user) if user else cls()
        self.w.show()
        if self.catalog_win:
            self.catalog_win.close()
        self.close()


class Client(Catalog):
    def __init__(self, user=None):
        super().__init__(with_filters=True)
        if user:
            self.lbl_name.setText(f"{user['surname']} {user['name']} {user['patronymic']}")


class Manager(Catalog):
    def __init__(self, user=None):
        super().__init__()
        if user:
            self.lbl_name.setText(f"{user['surname']} {user['name']} {user['patronymic']}")


class Admin(Catalog):
    def __init__(self, user=None):
        super().__init__()
        if user:
            self.lbl_name.setText(f"{user['surname']} {user['name']} {user['patronymic']}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    win = Catalog()
    icon = os.path.join(BASE, "Icon.ico")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    win.show()
    sys.exit(app.exec())
