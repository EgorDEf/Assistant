import sys

from PyQt5 import QtCore, QtGui, QtWidgets

from .client import AssistantClient, DEFAULT_BASE_URL


class LoginDialog(QtWidgets.QDialog):
    def __init__(self, client, parent=None):
        super().__init__(parent)
        self.client = client
        self.setWindowTitle('Вход в ассистент')
        self.setModal(True)

        self.email = QtWidgets.QLineEdit()
        self.email.setPlaceholderText('email@example.com')
        self.password = QtWidgets.QLineEdit()
        self.password.setEchoMode(QtWidgets.QLineEdit.Password)

        self.error = QtWidgets.QLabel('')
        self.error.setStyleSheet('color: red;')
        self.error.setWordWrap(True)

        login_btn = QtWidgets.QPushButton('Войти')
        login_btn.clicked.connect(self._on_login)
        cancel_btn = QtWidgets.QPushButton('Отмена')
        cancel_btn.clicked.connect(self.reject)

        form = QtWidgets.QFormLayout()
        form.addRow('Email:', self.email)
        form.addRow('Пароль:', self.password)
        form.addRow(self.error)

        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()
        btns.addWidget(cancel_btn)
        btns.addWidget(login_btn)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(btns)

        self.password.returnPressed.connect(self._on_login)

    def _on_login(self):
        email = self.email.text().strip()
        password = self.password.text()
        if not email or not password:
            self.error.setText('Заполни email и пароль.')
            return
        try:
            ok = self.client.login(email, password)
        except Exception as e:
            self.error.setText(f'Не удалось подключиться: {e}')
            return
        if ok:
            self.accept()
        else:
            self.error.setText('Неверная почта или пароль (или сервер не запущен).')


class MessageBubble(QtWidgets.QFrame):
    def __init__(self, text, is_user, image_bytes=None):
        super().__init__()
        self.setFrameShape(QtWidgets.QFrame.NoFrame)

        bubble = QtWidgets.QFrame()
        bubble.setStyleSheet(
            'background-color: %s; border-radius: 8px; padding: 8px;'
            % ('#0d6efd' if is_user else '#f1f3f5')
        )
        bubble.setMaximumWidth(500)

        v = QtWidgets.QVBoxLayout(bubble)
        v.setContentsMargins(8, 6, 8, 6)
        v.setSpacing(4)

        label = QtWidgets.QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet('color: %s;' % ('white' if is_user else 'black'))
        v.addWidget(label)

        if image_bytes:
            pix = QtGui.QPixmap()
            if pix.loadFromData(image_bytes):
                img_label = QtWidgets.QLabel()
                img_label.setPixmap(pix)
                v.addWidget(img_label)

        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        if is_user:
            row.addStretch()
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch()


class ChatWindow(QtWidgets.QMainWindow):
    def __init__(self, client):
        super().__init__()
        self.client = client
        self.setWindowTitle('Ассистент')
        self.resize(700, 600)

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_inner = QtWidgets.QWidget()
        self.messages_layout = QtWidgets.QVBoxLayout(self.scroll_inner)
        self.messages_layout.addStretch()
        self.scroll.setWidget(self.scroll_inner)
        layout.addWidget(self.scroll, stretch=1)

        input_row = QtWidgets.QHBoxLayout()
        self.input = QtWidgets.QLineEdit()
        self.input.setPlaceholderText('Спроси что-нибудь — например «погода в Москве»')
        self.input.returnPressed.connect(self._on_send)
        send_btn = QtWidgets.QPushButton('Отправить')
        send_btn.clicked.connect(self._on_send)
        input_row.addWidget(self.input)
        input_row.addWidget(send_btn)
        layout.addLayout(input_row)

        self._load_history()

    def _append(self, text, is_user, image_url=None):
        image_bytes = self.client.fetch_image(image_url) if image_url else None
        bubble = MessageBubble(text, is_user, image_bytes)
        self.messages_layout.insertWidget(self.messages_layout.count() - 1, bubble)
        QtCore.QTimer.singleShot(0, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _load_history(self):
        for m in self.client.history():
            text = m['text']
            image_url = None
            if not m['is_user'] and '\n[image] ' in text:
                text, _, image_url = text.partition('\n[image] ')
            self._append(text, m['is_user'], image_url)

    def _on_send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._append(text, is_user=True)
        self.input.setDisabled(True)
        try:
            resp = self.client.ask(text)
        except Exception as e:
            self._append(f'Ошибка соединения: {e}', is_user=False)
            self.input.setDisabled(False)
            self.input.setFocus()
            return
        self._append(resp.get('answer', ''), is_user=False, image_url=resp.get('image_url'))
        self.input.setDisabled(False)
        self.input.setFocus()


def main():
    app = QtWidgets.QApplication(sys.argv)

    base_url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE_URL
    client = AssistantClient(base_url=base_url)

    login = LoginDialog(client)
    if login.exec_() != QtWidgets.QDialog.Accepted:
        sys.exit(0)

    win = ChatWindow(client)
    win.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
