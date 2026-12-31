"""شطرنج اندروید با Kivy. با نسخه‌ی کامپیوتر (chess_lan.py) هم وصل می‌شود."""
import socket
import threading

import arabic_reshaper
from bidi.algorithm import get_display
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex as hex_color

from rules import *

FONT = "DejaVuSans"  # همراه Kivy است و مهره‌ها و حروف فارسی را دارد


def fa(text):
    """حروف فارسی را به هم می‌چسباند و راست‌به‌چپ می‌کند (Kivy خودش بلد نیست)."""
    return "\n".join(get_display(arabic_reshaper.reshape(line)) for line in text.split("\n"))


def my_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # چیزی فرستاده نمی‌شود
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


class Board(Widget):
    def __init__(self, game, **kwargs):
        super().__init__(**kwargs)
        self.game = game
        self.bind(pos=lambda *a: self.draw(), size=lambda *a: self.draw())

    def area(self):
        cell = min(self.width, self.height) / 8
        return cell, self.center_x - 4 * cell, self.center_y - 4 * cell

    def draw(self):
        g, s = self.game, self.game.history[-1]
        cell, left, bottom = self.area()
        hints = {m[1] for m in legal(s) if m[0] == g.selected}
        check = s["board"].index("K" if s["white"] else "k") if in_check(s["board"], s["white"]) else None
        self.canvas.clear()
        with self.canvas:
            for sq in range(64):
                row, col = divmod(g.view(sq), 8)
                x, y = left + col * cell, bottom + (7 - row) * cell
                color = "#eed9b6" if (row + col) % 2 == 0 else "#a87b59"
                if sq in g.last:
                    color = "#cdd26a"
                if sq == g.selected:
                    color = "#6fae6f"
                if sq == check:
                    color = "#e06666"
                Color(*hex_color(color))
                Rectangle(pos=(x, y), size=(cell, cell))
                piece = s["board"][sq]
                if piece != ".":
                    white = piece.isupper()
                    text = CoreLabel(text=ICONS[piece.lower()], font_name=FONT, font_size=cell * 0.75,
                                     color=(1, 1, 1, 1) if white else (0, 0, 0, 1), outline_width=2,
                                     outline_color=(0, 0, 0) if white else (1, 1, 1))
                    text.refresh()
                    w, h = text.texture.size
                    Color(1, 1, 1, 1)
                    Rectangle(texture=text.texture, pos=(x + (cell - w) / 2, y + (cell - h) / 2), size=(w, h))
                if sq in hints:
                    Color(0.18, 0.49, 0.2, 0.85)
                    Ellipse(pos=(x + cell * 0.38, y + cell * 0.38), size=(cell * 0.24, cell * 0.24))

    def on_touch_down(self, touch):
        cell, left, bottom = self.area()
        col, row = int((touch.x - left) // cell), 7 - int((touch.y - bottom) // cell)
        if 0 <= col < 8 and 0 <= row < 8:
            self.game.tap(self.game.view(row * 8 + col))
            return True
        return False


class ChessApp(App):
    def build(self):
        self.socks, self.session = [], 0
        self.root_box = BoxLayout(orientation="vertical", padding=20, spacing=15)
        Window.bind(on_keyboard=self.back)
        self.menu()
        return self.root_box

    def on_pause(self):
        return True

    def back(self, window, key, *args):
        if key == 27:  # دکمه‌ی برگشت گوشی
            if self.mode == "menu":
                return False
            self.menu()
            return True
        return False

    def label(self, text):
        widget = Label(text=fa(text), font_name=FONT, font_size="18sp", halign="center")
        self.root_box.add_widget(widget)
        return widget

    def button(self, text, command, parent=None):
        b = Button(text=fa(text), font_name=FONT, font_size="18sp", size_hint_y=None, height="56dp")
        b.bind(on_release=lambda *a: command())
        (parent or self.root_box).add_widget(b)

    def close(self):
        self.session += 1  # پیام‌های اتصال قبلی نادیده گرفته می‌شوند
        for sock in self.socks:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
        self.socks, self.conn = [], None
        self.root_box.clear_widgets()

    def menu(self):
        self.close()
        self.mode = "menu"
        self.label("♞ شطرنج ♞")
        self.button("دو نفره روی همین گوشی", lambda: self.start("offline", True))
        self.button("ساختن بازی در وای‌فای", self.host)
        self.button("پیدا کردن بازی در وای‌فای", self.search)

    def run_net(self, work):
        """کار شبکه در پس‌زمینه؛ نتیجه در نخ اصلی اجرا می‌شود."""
        session = self.session

        def send(function, *args):
            Clock.schedule_once(lambda dt: session == self.session and function(*args))

        def safe():
            try:
                work(send)
            except OSError:
                send(self.lost)

        threading.Thread(target=safe, daemon=True).start()

    def host(self):
        self.close()
        self.mode = "wait"
        try:
            server, finder = socket.socket(), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socks += [server, finder]
            server.bind(("", GAME_PORT))
            server.listen(1)
            finder.bind(("", FIND_PORT))
        except OSError:
            return self.lost()
        self.label("منتظر حریف...\nIP این گوشی:\n" + my_ip())
        self.button("برگشت", self.menu)

        def answer():
            try:
                while True:
                    data, address = finder.recvfrom(100)
                    if data == b"CHESS?":
                        finder.sendto(b"CHESS!Phone", address)
            except OSError:
                pass  # سوکت بسته شد

        threading.Thread(target=answer, daemon=True).start()
        self.run_net(lambda send: send(self.connected, server.accept()[0], True))

    def search(self):
        self.close()
        self.mode = "search"
        status = self.label("در حال جستجو...")
        found = BoxLayout(orientation="vertical")
        self.root_box.add_widget(found)
        entry = TextInput(hint_text="IP", multiline=False, size_hint_y=None, height="48dp")
        self.root_box.add_widget(entry)
        self.button("وصل شو به این IP", lambda: self.join(entry.text.strip()))
        self.button("جستجوی دوباره", self.search)
        self.button("برگشت", self.menu)

        def look(send):
            seen, ip = set(), my_ip()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                u.settimeout(2)
                try:
                    for dest in ("255.255.255.255", ip.rsplit(".", 1)[0] + ".255"):
                        u.sendto(b"CHESS?", (dest, FIND_PORT))
                    while True:
                        data, address = u.recvfrom(100)
                        if data.startswith(b"CHESS!") and address[0] not in seen:
                            seen.add(address[0])
                            send(self.button, address[0], lambda a=address[0]: self.join(a), found)
                except OSError:
                    pass
            if not seen:
                send(setattr, status, "text", fa("پیدا نشد؛ IP را دستی بنویس"))

        self.run_net(look)

    def join(self, ip):
        def connect(send):
            conn = socket.create_connection((ip, GAME_PORT), timeout=5)
            conn.settimeout(None)
            send(self.connected, conn, False)

        if ip:
            self.run_net(connect)

    def connected(self, conn, white):
        self.conn = conn
        self.socks.append(conn)
        self.start("lan", white)

        def read(send):
            for line in conn.makefile("r"):
                send(self.remote, line.strip())
            send(self.lost)

        self.run_net(read)

    def lost(self):
        self.menu()
        self.label("ارتباط قطع شد یا وصل نشد")

    def start(self, mode, white):
        self.root_box.clear_widgets()
        self.mode, self.me_white = mode, white
        self.history, self.selected, self.last = [new_state()], None, []
        self.status = Label(font_name=FONT, font_size="18sp", size_hint_y=None, height="48dp")
        self.board = Board(self)
        self.root_box.add_widget(self.status)
        self.root_box.add_widget(self.board)
        if mode == "offline":
            self.button("آندو", self.undo)
            self.button("بازی جدید", lambda: self.start("offline", True))
        self.button("منو", self.menu)
        self.refresh()

    def view(self, sq):
        return sq if self.me_white else 63 - sq

    def refresh(self):
        s = self.history[-1]
        text = result(self.history) or ("نوبت سفید" if s["white"] else "نوبت سیاه")
        if self.mode == "lan":
            text += " | تو " + ("سفید" if self.me_white else "سیاه") + " هستی"
        self.status.text = fa(text)
        self.board.draw()

    def tap(self, sq):
        s = self.history[-1]
        if result(self.history) or (self.mode == "lan" and s["white"] != self.me_white):
            return
        moves = [m for m in legal(s) if m[0] == self.selected and m[1] == sq]
        if not moves:
            self.selected = sq if mine(s["board"][sq], s["white"]) else None
            self.board.draw()
        elif len(moves) == 1:
            self.send_move(moves[0])
        else:  # ترفیع
            row = BoxLayout()
            popup = Popup(title=fa("ترفیع"), title_font=FONT, content=row, size_hint=(0.9, 0.25))
            for m in moves:
                b = Button(text=ICONS[m[2]], font_name=FONT, font_size="40sp")
                b.bind(on_release=lambda w, m=m: (popup.dismiss(), self.send_move(m)))
                row.add_widget(b)
            popup.open()

    def send_move(self, move):
        if self.mode == "lan":
            try:
                self.conn.sendall(f"{move[0]},{move[1]},{move[2]}\n".encode())
            except (OSError, AttributeError):
                return self.lost()
        self.move(move)

    def move(self, move):
        self.history.append(play(self.history[-1], move))
        self.selected, self.last = None, list(move[:2])
        self.refresh()

    def remote(self, text):
        s = self.history[-1]
        for m in legal(s):
            if s["white"] != self.me_white and f"{m[0]},{m[1]},{m[2]}" == text:
                return self.move(m)

    def undo(self):
        if len(self.history) > 1:
            self.history.pop()
            self.selected, self.last = None, []
            self.refresh()


if __name__ == "__main__":
    ChessApp().run()
