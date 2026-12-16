import os
import sys

from PyQt6 import uic
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QPixmap, QIcon, QMovie
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QLineEdit, QFrame, QApplication, QMessageBox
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
    return os.path.join(PHOTOS, "gif.gif")


def set_product_image(label, image_name):
    path = photo_path(image_name)
    if path.lower().endswith(".gif"):
        movie = QMovie(path)
        label.setMovie(movie)
        label.movie_ref = movie
        movie.start()
    else:
        label.setPixmap(QPixmap(path))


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
        if is_manager_admin:
            self.btn_orders.clicked.connect(self.open_orders)
        self.setup(with_filters=with_filters)

    def open_cart(self):
        self.cart_win = CartWindow(self.user, on_updated=self.load)
        self.cart_win.show()

    def open_orders(self):
        is_admin = isinstance(self, Admin)
        self.orders_win = OrdersWindow(is_admin=is_admin, on_updated=self.load)
        self.orders_win.show()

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
            set_product_image(card.lbl_photo, p.get("image_path"))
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
    def __init__(self, user, on_updated=None):
        try:
            super().__init__()
            load_ui('cart.ui', self)
            self.setWindowModality(Qt.WindowModality.ApplicationModal)
            self.user = user
            self.on_updated = on_updated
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
        if self.on_updated:
            self.on_updated()
        self.close()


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


class OrdersWindow(QWidget):
    """Окно списка заказов (orders.ui)"""
    def __init__(self, is_admin=False, on_updated=None):
        super().__init__()
        load_ui('orders.ui', self)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Список заказов")
        self.is_admin = is_admin
        self.on_updated = on_updated
        self.selected_order_id = None

        # Менеджер не может добавлять, редактировать и удалять заказы
        self.btn_add.setVisible(is_admin)
        self.btn_edt.setVisible(is_admin)
        self.btn_del.setVisible(is_admin)

        self.btn_back.clicked.connect(self.close)
        self.btn_add.clicked.connect(self.add_order)
        self.btn_edt.clicked.connect(self.edit_selected_order)
        self.btn_del.clicked.connect(self.delete_selected_order)

        self.load_orders()

    def _refresh_all(self):
        self.load_orders()
        if self.on_updated:
            self.on_updated()

    def load_orders(self):
        layout = self.scrollWidget.layout()
        if layout is None:
            layout = QVBoxLayout(self.scrollWidget)
            layout.setSpacing(10)

        while layout.count():
            w = layout.takeAt(0).widget()
            if w:
                w.deleteLater()

        self.selected_order_id = None

        for o in get_all_orders():
            card = load_ui('card_orders.ui')
            card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

            card.lbl_order_num.setText(str(o['id']))
            card.lbl_client_fio.setText(o['client_fio'] or "")
            date_str = o['date_created'].strftime("%d.%m.%Y") if o['date_created'] else ""
            card.lbl_date_created.setText(date_str)

            oid = o['id']
            card.mousePressEvent = lambda e, order_id=oid: self.on_card_click(order_id)
            layout.addWidget(card)

        layout.addStretch()

    def on_card_click(self, order_id):
        self.selected_order_id = order_id
        # Для менеджера одиночный клик сразу открывает просмотр заказа
        if not self.is_admin:
            self.open_card_order(order_id)

    def add_order(self):
        self.open_card_order(None)

    def edit_selected_order(self):
        if not self.selected_order_id:
            QMessageBox.warning(self, "Внимание", "Сначала кликните по карточке заказа в списке.")
            return
        self.open_card_order(self.selected_order_id)

    def open_card_order(self, order_id):
        self.card_win = OrderFormWindow(
            order_id=order_id,
            is_admin=self.is_admin,
            on_saved=self._refresh_all
        )
        self.card_win.show()

    def delete_selected_order(self):
        if not self.selected_order_id:
            QMessageBox.warning(self, "Внимание", "Сначала кликните по карточке заказа для удаления.")
            return
        reply = QMessageBox.question(
            self, "Удаление заказа",
            f"Удалить заказ №{self.selected_order_id}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            delete_order_full(self.selected_order_id)
            self._refresh_all()


class OrderFormWindow(QWidget):
    """Окно просмотра / редактирования / создания заказа (card_order.ui)"""
    def __init__(self, order_id=None, is_admin=False, on_saved=None):
        super().__init__()
        load_ui('card_order.ui', self)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.order_id = order_id
        self.is_admin = is_admin
        self.on_saved = on_saved
        self.items = []  # Текущий список позиций заказа в памяти

        self.setWindowTitle(f"Заказ №{order_id}" if order_id else "Новый заказ")

        # Настройка QDateEdit
        self.dateEdit.setCalendarPopup(True)
        self.dateEdit.setDisplayFormat("dd.MM.yyyy")

        # Заполняем список клиентов в comboBox
        self.comboBox.clear()
        for c in get_clients():
            self.comboBox.addItem(c['fio'], c['id'])

        # Настройка прав Менеджера и Администратора
        self.comboBox.setEnabled(is_admin)
        self.dateEdit.setReadOnly(not is_admin)
        self.pushButton.setVisible(is_admin)
        self.pushButton.clicked.connect(self.save_order)

        # Загружаем данные существующего заказа или ставим значения для нового
        if order_id is not None:
            order, db_items = get_order_by_id(order_id)
            self.label_2.setText(str(order['id']))
            idx = self.comboBox.findData(order['id_user'])
            if idx >= 0:
                self.comboBox.setCurrentIndex(idx)
            if order['date_created']:
                self.dateEdit.setDate(order['date_created'])
            for it in db_items:
                self.items.append({
                    'stock_id': it['stock_id'],
                    'product_name': it['product_name'],
                    'manufacturer': it['manufacturer'] or '-',
                    'size_name': it['size_name'],
                    'count': int(it['count']),
                    'unit_price': float(it['unit_price'] or 0)
                })
        else:
            self.label_2.setText("Новый")
            self.dateEdit.setDate(QDate.currentDate())

        self.render_items()

    def render_items(self):
        layout = self.scrollAreaWidgetContents.layout()
        if layout is None:
            layout = QVBoxLayout(self.scrollAreaWidgetContents)
            layout.setSpacing(8)

        while layout.count():
            w = layout.takeAt(0).widget()
            if w:
                w.deleteLater()

        # Для Администратора добавляем кнопку выбора товара из каталога
        if self.is_admin:
            btn_add_prod = QPushButton("+ Добавить товар из каталога")
            btn_add_prod.clicked.connect(self.open_product_picker)
            layout.addWidget(btn_add_prod)

        total_sum = 0.0
        for idx, item in enumerate(self.items):
            frame = QFrame()
            frame.setFrameShape(QFrame.Shape.StyledPanel)
            row = QHBoxLayout(frame)

            price = item['unit_price']
            count = item['count']
            total_sum += price * count

            info_text = (
                f"<b>{item['product_name']}</b> ({item['manufacturer']})<br>"
                f"Размер: {item['size_name']:g} | Кол-во: {count} шт. | Цена: {price:,.2f} ₽"
            ).replace(",", " ")

            row.addWidget(QLabel(info_text))
            row.addStretch()

            if self.is_admin:
                btn_del = QPushButton("Удалить")
                btn_del.clicked.connect(lambda _, i=idx: self.remove_item(i))
                row.addWidget(btn_del)

            layout.addWidget(frame)

        layout.addStretch()
        self.label_6.setText(f"Итоговая сумма: {total_sum:,.2f} ₽".replace(",", " "))

    def open_product_picker(self):
        self.picker_win = CatalogPickerWindow(on_item_selected=self.add_item_from_catalog)
        self.picker_win.show()

    def add_item_from_catalog(self, new_item):
        for existing in self.items:
            if existing['stock_id'] == new_item['stock_id']:
                existing['count'] += new_item['count']
                self.render_items()
                return
        self.items.append(new_item)
        self.render_items()

    def remove_item(self, idx):
        self.items.pop(idx)
        self.render_items()

    def save_order(self):
        client_id = self.comboBox.currentData()
        if not client_id:
            QMessageBox.warning(self, "Ошибка", "Выберите клиента.")
            return
        if self.order_id is None and not self.items:
            QMessageBox.warning(self, "Ошибка", "Добавьте хотя бы один товар в новый заказ.")
            return

        date_str = self.dateEdit.date().toString("yyyy-MM-dd")
        save_order_changes(self.order_id, client_id, date_str, self.items)
        QMessageBox.information(self, "Готово", "Изменения сохранены.")
        if self.on_saved:
            self.on_saved()
        self.close()


class CatalogPickerWindow(QWidget):
    """Окно выбора товара из каталога с поиском по наименованию"""
    def __init__(self, on_item_selected):
        super().__init__()
        self.on_item_selected = on_item_selected
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("Выбор товара из каталога")
        self.resize(800, 550)
        self.setStyleSheet("background-color: white; font-family: 'Times New Roman'; font-size: 13pt;")

        main_layout = QVBoxLayout(self)
        self.line_search = QLineEdit()
        self.line_search.setPlaceholderText("Поиск по наименованию...")
        self.line_search.textChanged.connect(self.load_products)
        main_layout.addWidget(self.line_search)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_widget = QWidget()
        self.list_layout = QVBoxLayout(self.scroll_widget)
        self.scroll.setWidget(self.scroll_widget)
        main_layout.addWidget(self.scroll)

        self.load_products()

    def load_products(self):
        while self.list_layout.count():
            w = self.list_layout.takeAt(0).widget()
            if w:
                w.deleteLater()

        for p in get_products(search=self.line_search.text().strip()):
            card = load_ui("card.ui")
            card.lbl_photo.setPixmap(QPixmap(photo_path(p.get("image_path"))))
            card.lbl_name.setText(p.get("name", ""))
            card.lbl_cat.setText(p.get("category", ""))
            card.lbl_manuf.setText(p.get("manufacturer", ""))
            card.lbl_comp.setText(f"Состав: {p.get('compound', '')}")
            amount = p.get("total_amount") or 0
            card.lbl_amount.setText(f"На складе: {amount}")

            price = float(p.get("final_price") or p.get("price_for_one") or 0)
            card.lbl_price.setText(f"Цена: {price:,.2f} ₽".replace(",", " "))

            card.mousePressEvent = lambda e, prod=p: self.open_item_card(prod)
            self.list_layout.addWidget(card)
        self.list_layout.addStretch()

    def open_item_card(self, product):
        self.item_win = SelectProductItemDialog(product, on_add=self.handle_selected)
        self.item_win.show()

    def handle_selected(self, item_data):
        self.on_item_selected(item_data)
        self.close()


class SelectProductItemDialog(CardItem):
    """Переиспользуем card_item.ui для выбора размера и количества"""
    def __init__(self, product, on_add):
        super().__init__(product, user=None)
        self.on_add = on_add
        self.pushButton.setText("Добавить в заказ")

    def add_product(self):
        size_data = self.box_sizes.currentData()
        if not size_data:
            return
        price = float(self.product.get("final_price") or self.product.get("price_for_one") or 0)
        self.on_add({
            'stock_id': size_data['stock_id'],
            'product_name': self.product.get('name', ''),
            'manufacturer': self.product.get('manufacturer') or '-',
            'size_name': size_data['size_name'],
            'count': self.spinBox.value(),
            'unit_price': price
        })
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
