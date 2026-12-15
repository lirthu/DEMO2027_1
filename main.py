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
    def __init__(self, with_filters=False, user=None):
        super().__init__()
        load_ui('catalog_win.ui', self)
        self.user = user
        self.lbl_name.setText("Гость")
        self.btn_login.clicked.connect(self.open_auth)
        self.add_item_btn.hide()
        self.btn_orders.hide()

        is_manager_admin = isinstance(self, (Manager, Admin))
        is_client = isinstance(self, Client)
        self.btn_cart.setVisible(is_client)
        self.btn_orders.setVisible(is_manager_admin)
        if is_client:
            self.btn_cart.clicked.connect(self.open_cart)

        self.setup(with_filters=with_filters)

    def open_cart(self):
        self.hide()
        self.cart_win = CartWindow(self.user, catalog_win=self)
        self.cart_win.show()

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

        sort_idx = self.box_sort.currentIndex() if hasattr(self, "box_sort") else 0
        only_discount = (sort_idx == 3)

        sort_map = {
            0: (None, None),
            1: ("price_for_one", "asc"),
            2: ("price_for_one", "desc"),
            3: (None, None)
        }
        col, direction = sort_map.get(sort_idx, (None, None))

        return search, cat, only_discount, col, direction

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
        layout = self._clear()
        for p in data:
            card = load_ui("card.ui")
            card.lbl_photo.setPixmap(QPixmap(photo_path(p.get("image_path"))))
            card.lbl_name.setText(p.get("name", ""))
            card.lbl_cat.setText(p.get("category", ""))
            card.lbl_manuf.setText(p.get("manufacturer", ""))
            card.lbl_comp.setText(f"Состав: {p.get('compound', '')}")

            amount = p.get("total_amount") or 0
            card.lbl_amount.setText(f"На складе: {amount}")

            if amount > 5:
                card.lbl_amount.setText("На складе: Много")

            if amount < 5:
                card.lbl_amount.setText("На складе: Мало")

            if amount <= 3:
                card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
                card.setStyleSheet("background-color: #FFCCCC;")

            price = p.get("price_for_one") or 0
            if p.get("has_discount"):
                new_price = price * 0.75
                card.lbl_price.setText(
                    f"Цена: <s>{price:,.2f} ₽</s><br><b>{new_price:,.2f} ₽</b>".replace(",", " ")
                )
            else:
                card.lbl_price.setText(f"Цена: {price:,.2f} ₽".replace(",", " "))

            if isinstance(self, Client):
                card.mousePressEvent = lambda e, product=p: self.open_child(CardItem(product, self.user))
            layout.addWidget(card)
        layout.addStretch()

    def _select(self, product_id):
        self.sel = product_id

    def open_child(self, window):
        self.children.append(window)
        window.setParent(self)
        window.setWindowFlags(window.windowFlags() | Qt.WindowType.Window)
        window.show()


class CardItem(QWidget):
    def __init__(self, product, user=None):
        super().__init__()
        load_ui('card_item.ui', self)
        self.product = product
        self.user = user
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        self.lbl_photo.setPixmap(QPixmap(photo_path(product.get("image_path"))))
        self.lbl_photo.setScaledContents(True)

        self.label.setText(product.get("manufacturer") or "")
        self.label_2.setText(product.get("name") or "")
        self.label_8.setText(product.get("category") or "")

        price = product.get("price_for_one") or 0
        if product.get("has_discount"):
            new_price = price * 0.75
            self.label_7.setText(f"{new_price:,.2f} ₽".replace(",", " "))
        else:
            self.label_7.setText(f"{price:,.2f} ₽".replace(",", " "))

        self.label_4.setText(product.get("compound") or "")
        self.label_4.setWordWrap(True)

        self.label_6.setText(product.get("description") or "")
        self.label_6.setWordWrap(True)

        sizes = get_product_sizes(product["id"])
        self.box_sizes.clear()
        for item in sizes:
            size_label = f"{item['size_name']:g}"
            self.box_sizes.addItem(f"{size_label} (в наличии: {item['amount']} шт.)", item)

        self.box_sizes.currentIndexChanged.connect(self.on_size_changed)
        self.on_size_changed()

        if not sizes:
            self.box_sizes.addItem("Нет в наличии")
            self.spinBox.setEnabled(False)
            self.pushButton.setEnabled(False)

        self.pushButton.clicked.connect(self.add_product)

    def on_size_changed(self):
        data = self.box_sizes.currentData()
        if data:
            self.spinBox.setMinimum(1)
            self.spinBox.setMaximum(int(data["amount"]))
            self.spinBox.setValue(1)

    def add_product(self):
        size_data = self.box_sizes.currentData()
        if not size_data:
            return

        try:
            add_to_cart(
                user_id=self.user["id"],
                stock_id=size_data["stock_id"],
                count=self.spinBox.value()
            )
            QMessageBox.information(self, "Корзина", "Товар добавлен в корзину")
            self.close()
        except Exception as err:
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить товар: {err}")


class CartWindow(QWidget):
    def __init__(self, user, catalog_win=None):
        try:
            super().__init__()
            load_ui('cart.ui', self)
            self.user = user
            self.catalog_win = catalog_win
            self.order_id = None
            self.rows = []

            self.pushButton.clicked.connect(self.checkout)
            self.load_cart()
        except Exception as err:
            print(err)

    def load_cart(self):
        layout = self.scrollWidget.layout()
        if layout is None:
            layout = QVBoxLayout(self.scrollWidget)
            layout.setSpacing(10)

        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.rows.clear()

        self.order_id, items = get_cart_items(self.user['id'])
        self.pushButton.setEnabled(bool(items))

        if not items:
            self.label_2.setText("Итоговая стоимость: 0.00 ₽")
            return

        for item in items:
            card = load_ui('card_cart.ui')
            card.lbl_photo.setPixmap(QPixmap(photo_path(item.get('image_path'))))
            card.lbl_manuf.setText(item.get('manufacturer') or '')
            card.lbl_name.setText(item.get('name') or '')
            card.lbl_cat.setText(item.get('category') or '')
            card.lbl_comp.setText(f"Состав: {item.get('compound') or ''}")
            card.lbl_amount.hide()

            price = float(item['final_price'] or 0)
            card.lbl_price.setText(f"{price:,.2f} ₽".replace(',', ' '))

            # Заполняем размеры в comboBox
            for i, sz in enumerate(get_product_sizes(item['product_id'])):
                card.comboBox.addItem(f"{sz['size_name']:g}", sz)
                if sz['stock_id'] == item['id_stock']:
                    card.comboBox.setCurrentIndex(i)

            # Настраиваем количество в spinBox
            card.spinBox.setRange(1, max(1, int(item['stock_amount'] or 1)))
            card.spinBox.setValue(int(item['count']))

            # Подключаем события
            card.comboBox.currentIndexChanged.connect(lambda _, c=card: self.update_card_max(c))
            card.spinBox.valueChanged.connect(self.calc_total)
            card.pushButton.clicked.connect(lambda _, cid=item['compound_id']: self.delete_item(cid))

            self.rows.append({
                'compound_id': item['compound_id'],
                'price': price,
                'card': card
            })
            layout.addWidget(card)

        layout.addStretch()
        self.calc_total()

    def update_card_max(self, card):
        sz = card.comboBox.currentData()
        if sz:
            card.spinBox.setMaximum(max(1, int(sz['amount'])))

    def calc_total(self):
        total = sum(r['price'] * r['card'].spinBox.value() for r in self.rows)
        self.label_2.setText(f"Итоговая стоимость: {total:,.2f} ₽".replace(',', ' '))

    def delete_item(self, compound_id):
        remove_cart_item(compound_id, self.order_id)
        self.load_cart()

    def checkout(self):
        if not self.order_id or not self.rows:
            return

        data = [
            {
                'compound_id': r['compound_id'],
                'id_stock': r['card'].comboBox.currentData()['stock_id'],
                'count': r['card'].spinBox.value()
            }
            for r in self.rows
        ]
        checkout_order(self.order_id, data)
        QMessageBox.information(self, "Готово", "Заказ успешно оформлен!")
        self.close()

    def closeEvent(self, event):
        if self.catalog_win:
            self.catalog_win.load()
            self.catalog_win.show()
        super().closeEvent(event)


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
        super().__init__(with_filters=True, user=user)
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
