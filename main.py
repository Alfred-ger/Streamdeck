import sys
import os
import io
import time
import pyqrcode
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QListWidgetItem, QDialog,
    QLineEdit, QComboBox, QFormLayout, QSpinBox, QMessageBox, QColorDialog, QFrame, QScrollArea, QGridLayout, QFileDialog, QDoubleSpinBox, QInputDialog
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QImage, QColor, QFont, QIcon, QKeySequence

from config_manager import load_config, save_config
from core.steam_detector import detect_steam_games
from server.web_server import StreamdeckServer, get_local_ip
PYQT_TO_PYAUTOGUI_KEYS = {
    Qt.Key.Key_Control: "ctrl",
    Qt.Key.Key_Shift: "shift",
    Qt.Key.Key_Alt: "alt",
    Qt.Key.Key_Meta: "win",
    Qt.Key.Key_Return: "enter",
    Qt.Key.Key_Enter: "enter",
    Qt.Key.Key_Escape: "esc",
    Qt.Key.Key_Tab: "tab",
    Qt.Key.Key_Backspace: "backspace",
    Qt.Key.Key_Delete: "delete",
    Qt.Key.Key_Insert: "insert",
    Qt.Key.Key_Home: "home",
    Qt.Key.Key_End: "end",
    Qt.Key.Key_PageUp: "pageup",
    Qt.Key.Key_PageDown: "pagedown",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Space: "space",
    Qt.Key.Key_CapsLock: "capslock",
    Qt.Key.Key_NumLock: "numlock",
    Qt.Key.Key_ScrollLock: "scrolllock",
    Qt.Key.Key_Print: "printscreen",
    Qt.Key.Key_Pause: "pause",
}

for i in range(1, 25):
    PYQT_TO_PYAUTOGUI_KEYS[getattr(Qt.Key, f"Key_F{i}")] = f"f{i}"


class HotkeyRecorderInput(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("Aufnahme starten und Tasten/Maus drücken")
        self.recording = False
        self.keys = []
        self._pressed = set()

    def set_hotkey(self, keys):
        self.keys = list(keys or [])
        self._update_text()

    def start_recording(self):
        self.recording = True
        self.keys = []
        self._pressed = set()
        self.setText("Jetzt Tasten / Maustasten drücken...")
        self.setFocus()

    def stop_recording(self):
        self.recording = False
        self._pressed = set()
        self._update_text()

    def mousePressEvent(self, event):
        if self.recording:
            btn_name = None
            if event.button() == Qt.MouseButton.LeftButton:
                btn_name = "mouse_left"
            elif event.button() == Qt.MouseButton.RightButton:
                btn_name = "mouse_right"
            elif event.button() == Qt.MouseButton.MiddleButton:
                btn_name = "mouse_middle"
            elif event.button() == Qt.MouseButton.BackButton:
                btn_name = "mouse_4"
            elif event.button() == Qt.MouseButton.ForwardButton:
                btn_name = "mouse_5"

            if btn_name:
                if btn_name not in self.keys:
                    self.keys.append(btn_name)
                self._update_text(prefix="Aufnahme: ")
            event.accept()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if not self.recording:
            super().keyPressEvent(event)
            return
        if event.isAutoRepeat():
            event.accept()
            return
        key_name = self._event_to_key_name(event)
        if key_name:
            self._pressed.add(key_name)
            if key_name not in self.keys:
                self.keys.append(key_name)
            self._update_text(prefix="Aufnahme: ")
        event.accept()

    def keyReleaseEvent(self, event):
        if not self.recording:
            super().keyReleaseEvent(event)
            return
        if event.isAutoRepeat():
            event.accept()
            return
        key_name = self._event_to_key_name(event)
        if key_name in self._pressed:
            self._pressed.remove(key_name)
        event.accept()

    def focusOutEvent(self, event):
        if self.recording:
            self.stop_recording()
        super().focusOutEvent(event)

    def _event_to_key_name(self, event):
        qt_key = Qt.Key(event.key())
        if qt_key in PYQT_TO_PYAUTOGUI_KEYS:
            return PYQT_TO_PYAUTOGUI_KEYS[qt_key]
        text = event.text()
        if text and text.isprintable():
            return text.lower()
        sequence = QKeySequence(qt_key).toString().lower()
        return sequence or None

    def _update_text(self, prefix=""):
        if self.keys:
            self.setText(prefix + " + ".join(self.keys))
        else:
            self.clear()


# Dialog for adding or editing a button
class ButtonEditorDialog(QDialog):
    def __init__(self, parent=None, button_data=None):
        super().__init__(parent)
        self.setWindowTitle("Knopf bearbeiten" if button_data else "Neuen Knopf erstellen")
        self.resize(560, 460)
        self.button_data = button_data or {}
        
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        form = QFormLayout()

        # Name
        self.name_input = QLineEdit(self.button_data.get("name", ""))
        form.addRow("Knopf Name:", self.name_input)

        # Icon / Emoji
        self.icon_input = QLineEdit(self.button_data.get("icon", "âš¡"))
        form.addRow("Icon / Emoji:", self.icon_input)

        # Color
        self.color_btn = QPushButton("Farbe wÃ¤hlen")
        self.selected_color = self.button_data.get("bg_color", "#6366f1")
        self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; color: #fff; font-weight: bold; border-radius: 6px; padding: 6px;")
        self.color_btn.clicked.connect(self.choose_color)
        form.addRow("Hintergrundfarbe:", self.color_btn)

        # Action Type
        self.type_combo = QComboBox()
        self.type_combo.addItems([
            "Steam Spiel",
            "Win + R / Befehl",
            "Mediensteuerung",
            "Spotify Playlist / Link",
            "Web-URL",
            "Windows App",
            "Datei / Ordner öffnen",
            "Tastenkombination (Hotkey)",
            "Seite wechseln (Navigation)"
        ])
        
        existing_action = self.button_data.get("action", {})
        action_type = existing_action.get("type", "cmd")
        
        type_index_map = {
            "steam": 0,
            "cmd": 1,
            "media": 2,
            "spotify": 3,
            "url": 4,
            "winapp": 5,
            "file": 6,
            "hotkey": 7,
            "navigate": 8
        }
        self.type_combo.setCurrentIndex(type_index_map.get(action_type, 1))
        
        # We will use QStackedWidget to host the action widgets to avoid layout reconstruction bugs
        from PyQt6.QtWidgets import QStackedWidget, QRadioButton, QButtonGroup
        self.stacked_widget = QStackedWidget()
        
        # 0: Steam
        self.steam_widget = QWidget()
        steam_lay = QVBoxLayout(self.steam_widget)
        steam_lay.setContentsMargins(0, 0, 0, 0)
        self.val_combo = QComboBox()
        try:
            games = detect_steam_games()
        except Exception:
            games = []
        if not games:
            self.val_combo.addItem("Keine Steam Spiele automatisch gefunden (Manuell ID eingeben)", "")
        for g in games:
            self.val_combo.addItem(f"{g['name']} (ID: {g['appid']})", g['appid'])
        existing_val = existing_action.get("value", "")
        for i in range(self.val_combo.count()):
            if self.val_combo.itemData(i) == str(existing_val):
                self.val_combo.setCurrentIndex(i)
                break
        steam_lay.addWidget(self.val_combo)
        self.manual_steam = QLineEdit(str(existing_val) if not games else "")
        self.manual_steam.setPlaceholderText("Manuelle AppID (z.B. 730 für CS:GO)")
        steam_lay.addWidget(self.manual_steam)
        self.stacked_widget.addWidget(self.steam_widget)

        # 1: Command
        self.cmd_widget = QWidget()
        cmd_lay = QVBoxLayout(self.cmd_widget)
        cmd_lay.setContentsMargins(0, 0, 0, 0)
        self.cmd_input = QLineEdit(str(existing_val) if action_type == "cmd" else "")
        self.cmd_input.setPlaceholderText("z.B. calc, notepad, cmd /c echo Hello")
        cmd_lay.addWidget(self.cmd_input)
        self.stacked_widget.addWidget(self.cmd_widget)

        # 2: Media
        self.media_widget = QWidget()
        media_lay = QVBoxLayout(self.media_widget)
        media_lay.setContentsMargins(0, 0, 0, 0)
        self.media_combo = QComboBox()
        media_opts = [
            ("Play / Pause", "play_pause"),
            ("Nächster Titel", "next"),
            ("Vorheriger Titel", "prev"),
            ("Lautstärke +", "vol_up"),
            ("Lautstärke -", "vol_down"),
            ("Stummschalten", "vol_mute")
        ]
        for label, val in media_opts:
            self.media_combo.addItem(label, val)
            if action_type == "media" and val == existing_val:
                self.media_combo.setCurrentIndex(self.media_combo.count() - 1)
        media_lay.addWidget(self.media_combo)
        self.stacked_widget.addWidget(self.media_widget)

        # 3: Spotify
        self.spotify_widget = QWidget()
        spotify_lay = QVBoxLayout(self.spotify_widget)
        spotify_lay.setContentsMargins(0, 0, 0, 0)
        self.spotify_input = QLineEdit(str(existing_val) if action_type == "spotify" else "")
        self.spotify_input.setPlaceholderText("Spotify Playlist ID oder Link (z.B. 37i9dQZF1DXcBWIGoYBM5M)")
        spotify_lay.addWidget(self.spotify_input)
        self.stacked_widget.addWidget(self.spotify_widget)

        # 4: URL
        self.url_widget = QWidget()
        url_lay = QVBoxLayout(self.url_widget)
        url_lay.setContentsMargins(0, 0, 0, 0)
        self.url_input = QLineEdit(str(existing_val) if action_type == "url" else "")
        self.url_input.setPlaceholderText("https://google.com")
        url_lay.addWidget(self.url_input)
        self.stacked_widget.addWidget(self.url_widget)

        # 5: Windows App
        self.winapp_widget = QWidget()
        winapp_lay = QVBoxLayout(self.winapp_widget)
        winapp_lay.setContentsMargins(0, 0, 0, 0)
        self.winapp_input = QLineEdit(str(existing_val) if action_type == "winapp" else "")
        self.winapp_input.setPlaceholderText(r"z.B. shell:AppsFolder\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App oder ms-settings:")
        winapp_lay.addWidget(self.winapp_input)
        self.stacked_widget.addWidget(self.winapp_widget)

        # 6: File / folder
        self.file_widget = QWidget()
        file_lay = QVBoxLayout(self.file_widget)
        file_lay.setContentsMargins(0, 0, 0, 0)
        file_row = QHBoxLayout()
        self.file_input = QLineEdit(str(existing_val) if action_type == "file" else "")
        self.file_input.setPlaceholderText(r"C:\Pfad\zu\Datei.exe, Dokument, Bild oder Ordner")
        browse_file_btn = QPushButton("Datei wählen")
        browse_file_btn.clicked.connect(self.browse_file)
        browse_folder_btn = QPushButton("Ordner wählen")
        browse_folder_btn.clicked.connect(self.browse_folder)
        file_row.addWidget(self.file_input)
        file_row.addWidget(browse_file_btn)
        file_row.addWidget(browse_folder_btn)
        file_lay.addLayout(file_row)
        self.stacked_widget.addWidget(self.file_widget)

        # 7: Hotkey
        hotkey_value = existing_action.get("value", {}) if action_type == "hotkey" else {}
        if not isinstance(hotkey_value, dict):
            hotkey_value = {}
        self.hotkey_widget = QWidget()
        hotkey_lay = QVBoxLayout(self.hotkey_widget)
        hotkey_lay.setContentsMargins(0, 0, 0, 0)
        
        # Recorder bar
        hotkey_row = QHBoxLayout()
        self.hotkey_input = HotkeyRecorderInput(self)
        self.hotkey_input.set_hotkey(hotkey_value.get("keys", []))
        self.record_hotkey_btn = QPushButton("Aufnahme starten")
        self.record_hotkey_btn.clicked.connect(self.toggle_recording)
        
        clear_hotkey_btn = QPushButton("Löschen")
        clear_hotkey_btn.clicked.connect(lambda: self.hotkey_input.set_hotkey([]))

        hotkey_row.addWidget(self.hotkey_input)
        hotkey_row.addWidget(self.record_hotkey_btn)
        hotkey_row.addWidget(clear_hotkey_btn)
        hotkey_lay.addLayout(hotkey_row)

        # Quick add mouse buttons bar
        mouse_bar = QHBoxLayout()
        mouse_label = QLabel("Maus-Tasten hinzufügen:")
        btn_m_left = QPushButton("+ Links-Klick")
        btn_m_left.clicked.connect(lambda: self.add_hotkey_key("mouse_left"))
        btn_m_right = QPushButton("+ Rechts-Klick")
        btn_m_right.clicked.connect(lambda: self.add_hotkey_key("mouse_right"))
        btn_m_mid = QPushButton("+ Mittel-Klick")
        btn_m_mid.clicked.connect(lambda: self.add_hotkey_key("mouse_middle"))

        mouse_bar.addWidget(mouse_label)
        mouse_bar.addWidget(btn_m_left)
        mouse_bar.addWidget(btn_m_right)
        mouse_bar.addWidget(btn_m_mid)
        hotkey_lay.addLayout(mouse_bar)

        # Mode selection: Fixed Duration vs Hold While Pressed
        mode_group_box = QFrame()
        mode_group_box.setStyleSheet("background: rgba(255, 255, 255, 0.05); border-radius: 8px; padding: 6px;")
        mode_lay = QVBoxLayout(mode_group_box)

        self.radio_duration = QRadioButton("Feste Dauer (in Sekunden)")
        self.radio_hold = QRadioButton("Gedrückt halten (solange auf dem Gerät gedrückt wird)")
        
        current_mode = hotkey_value.get("mode", "duration")
        if current_mode == "hold":
            self.radio_hold.setChecked(True)
        else:
            self.radio_duration.setChecked(True)

        mode_lay.addWidget(self.radio_duration)

        dur_sub_lay = QHBoxLayout()
        dur_sub_lay.setContentsMargins(20, 0, 0, 0)
        self.hotkey_duration = QDoubleSpinBox()
        self.hotkey_duration.setRange(0.05, 60.0)
        self.hotkey_duration.setDecimals(2)
        self.hotkey_duration.setSingleStep(0.05)
        self.hotkey_duration.setSuffix(" s")
        self.hotkey_duration.setValue(float(hotkey_value.get("duration", 0.20)))
        dur_sub_lay.addWidget(QLabel("Dauer:"))
        dur_sub_lay.addWidget(self.hotkey_duration)
        dur_sub_lay.addStretch()
        mode_lay.addLayout(dur_sub_lay)

        mode_lay.addWidget(self.radio_hold)

        hotkey_lay.addWidget(mode_group_box)
        self.stacked_widget.addWidget(self.hotkey_widget)

        # 8: Navigation
        self.nav_widget = QWidget()
        nav_lay = QVBoxLayout(self.nav_widget)
        nav_lay.setContentsMargins(0, 0, 0, 0)
        self.page_combo = QComboBox()
        parent_obj = self.parent()
        pages_config = getattr(parent_obj, 'config', {}).get("pages", {}) if parent_obj else {}
        for p_id, p_info in pages_config.items():
            self.page_combo.addItem(f"Seite: {p_info.get('name', p_id)}", p_id)
            if action_type == "navigate" and str(existing_val) == p_id:
                self.page_combo.setCurrentIndex(self.page_combo.count() - 1)
        nav_lay.addWidget(QLabel("Zielseite auswählen:"))
        nav_lay.addWidget(self.page_combo)
        self.stacked_widget.addWidget(self.nav_widget)

        form.addRow("Aktionstyp:", self.type_combo)
        form.addRow("Aktion Details:", self.stacked_widget)
        layout.addLayout(form)

        # OK / Cancel
        btn_box = QHBoxLayout()
        save_btn = QPushButton("Fortfahren / Speichern")
        save_btn.setStyleSheet("background-color: #10b981; color: white; padding: 10px; font-size: 14px; font-weight: bold; border-radius: 6px;")
        save_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Abbrechen")
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(save_btn)
        btn_box.addWidget(cancel_btn)
        layout.addLayout(btn_box)

        self.setLayout(layout)

        # Connect combo change
        self.type_combo.currentIndexChanged.connect(self.stacked_widget.setCurrentIndex)
        
        # Trigger initial view
        self.stacked_widget.setCurrentIndex(self.type_combo.currentIndex())

    def toggle_recording(self):
        if getattr(self.hotkey_input, 'recording', False):
            self.hotkey_input.stop_recording()
            self.record_hotkey_btn.setText("Aufnahme starten")
        else:
            self.hotkey_input.start_recording()
            self.record_hotkey_btn.setText("Fortfahren (Fertig)")

    def add_hotkey_key(self, key_name):
        if key_name not in self.hotkey_input.keys:
            self.hotkey_input.keys.append(key_name)
            self.hotkey_input._update_text()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.selected_color), self)
        if color.isValid():
            self.selected_color = color.name()
            self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; color: #fff; font-weight: bold; border-radius: 6px; padding: 6px;")

    def browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Datei auswählen")
        if file_path:
            self.file_input.setText(file_path)

    def browse_folder(self):
        folder_path = QFileDialog.getExistingDirectory(self, "Ordner auswählen")
        if folder_path:
            self.file_input.setText(folder_path)

    def get_button_data(self):
        index = self.type_combo.currentIndex()
        action_type = ""
        action_val = ""

        if index == 0:
            action_type = "steam"
            if hasattr(self, 'val_combo'):
                action_val = self.val_combo.currentData()
            if not action_val and hasattr(self, 'manual_steam'):
                action_val = self.manual_steam.text().strip()
        elif index == 1:
            action_type = "cmd"
            if hasattr(self, 'cmd_input'):
                action_val = self.cmd_input.text().strip()
        elif index == 2:
            action_type = "media"
            if hasattr(self, 'media_combo'):
                action_val = self.media_combo.currentData()
        elif index == 3:
            action_type = "spotify"
            if hasattr(self, 'spotify_input'):
                action_val = self.spotify_input.text().strip()
        elif index == 4:
            action_type = "url"
            if hasattr(self, 'url_input'):
                action_val = self.url_input.text().strip()
        elif index == 5:
            action_type = "winapp"
            if hasattr(self, 'winapp_input'):
                action_val = self.winapp_input.text().strip()
        elif index == 6:
            action_type = "file"
            if hasattr(self, 'file_input'):
                action_val = self.file_input.text().strip()
        elif index == 7:
            action_type = "hotkey"
            mode = "hold" if self.radio_hold.isChecked() else "duration"
            action_val = {
                "keys": list(getattr(self.hotkey_input, 'keys', [])),
                "mode": mode,
                "duration": round(float(self.hotkey_duration.value()), 2)
            }
        elif index == 8:
            action_type = "navigate"
            if hasattr(self, 'page_combo'):
                action_val = self.page_combo.currentData()


        return {
            "id": self.button_data.get("id", f"btn_{os.urandom(4).hex()}"),
            "name": self.name_input.text().strip() or "Button",
            "icon": self.icon_input.text().strip() or "⚡",
            "bg_color": self.selected_color,
            "action": {
                "type": action_type,
                "value": action_val
            }
        }



# Main Desktop App Window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Custom Streamdeck Creator & Local Host")
        self.resize(950, 650)

        self.config = load_config()
        self.server = StreamdeckServer(port=5000)

        self.init_ui()

    def init_ui(self):
        main_widget = QWidget()
        main_layout = QHBoxLayout(main_widget)

        # Left Column: Streamdeck Preview & Config Editor
        left_box = QVBoxLayout()

        page_bar = QHBoxLayout()
        page_bar.addWidget(QLabel("Aktive Seite:"))
        self.page_combo_ui = QComboBox()
        self.page_combo_ui.currentIndexChanged.connect(self.on_page_changed)
        page_bar.addWidget(self.page_combo_ui, stretch=1)

        add_page_btn = QPushButton("+ Neue Seite")
        add_page_btn.clicked.connect(self.add_page)
        del_page_btn = QPushButton("🗑️ Seite löschen")
        del_page_btn.clicked.connect(self.delete_page)
        page_bar.addWidget(add_page_btn)
        page_bar.addWidget(del_page_btn)

        left_box.addLayout(page_bar)

        # Buttons Scroll Area / Grid Preview
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.grid_layout = QGridLayout(self.scroll_content)
        self.scroll.setWidget(self.scroll_content)
        left_box.addWidget(self.scroll)

        # Action Buttons below editor
        btn_bar = QHBoxLayout()
        add_btn = QPushButton("+ Neuen Knopf hinzufügen")
        add_btn.setStyleSheet("background-color: #6366f1; color: white; padding: 10px; font-size: 14px; font-weight: bold; border-radius: 8px;")
        add_btn.clicked.connect(self.add_button)
        btn_bar.addWidget(add_btn)
        left_box.addLayout(btn_bar)

        main_layout.addLayout(left_box, stretch=2)

        # Right Column: Server Launch, Connection Info & QR Code
        right_box = QVBoxLayout()
        
        server_card = QFrame()
        server_card.setStyleSheet("background-color: #1e293b; border-radius: 12px; padding: 16px; color: #fff;")
        server_layout = QVBoxLayout(server_card)

        server_title = QLabel("WLAN Server Steuerung")
        server_title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        server_layout.addWidget(server_title)

        # Port Selection
        port_form = QFormLayout()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(5000)
        port_form.addRow("Port:", self.port_spin)
        server_layout.addLayout(port_form)

        # Start / Stop Button
        self.server_toggle_btn = QPushButton("🚀 Launch Server")
        self.server_toggle_btn.setStyleSheet("background-color: #10b981; color: white; padding: 12px; font-size: 15px; font-weight: bold; border-radius: 8px;")
        self.server_toggle_btn.clicked.connect(self.toggle_server)
        server_layout.addWidget(self.server_toggle_btn)

        # Status & Links
        self.status_lbl = QLabel("Server gestoppt")
        self.status_lbl.setStyleSheet("color: #ef4444; font-weight: bold; margin-top: 10px;")
        server_layout.addWidget(self.status_lbl)

        self.link_lbl = QLabel("-")
        self.link_lbl.setOpenExternalLinks(True)
        self.link_lbl.setWordWrap(True)
        server_layout.addWidget(self.link_lbl)

        # QR Code Display
        self.qr_lbl = QLabel()
        self.qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_lbl.setFixedSize(220, 220)
        self.qr_lbl.setStyleSheet("background: #ffffff; border-radius: 10px; margin-top: 10px;")
        server_layout.addWidget(self.qr_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        right_box.addWidget(server_card)
        right_box.addStretch()

        main_layout.addLayout(right_box, stretch=1)

        self.setCentralWidget(main_widget)
        self.update_page_combo()
        self.render_grid()

    def update_page_combo(self):
        self.page_combo_ui.blockSignals(True)
        self.page_combo_ui.clear()
        pages = self.config.get("pages", {})
        active_id = self.config.get("active_page_id")

        for p_id, p_info in pages.items():
            self.page_combo_ui.addItem(p_info.get("name", p_id), p_id)
            if p_id == active_id:
                self.page_combo_ui.setCurrentIndex(self.page_combo_ui.count() - 1)
        self.page_combo_ui.blockSignals(False)

    def on_page_changed(self, idx):
        p_id = self.page_combo_ui.currentData()
        if p_id and p_id in self.config.get("pages", {}):
            self.config["active_page_id"] = p_id
            save_config(self.config)
            self.render_grid()

    def add_page(self):
        name, ok = QInputDialog.getText(self, "Neue Seite", "Name der neuen Seite:")
        if ok and name.strip():
            p_id = f"page_{os.urandom(4).hex()}"
            self.config["pages"][p_id] = {
                "id": p_id,
                "name": name.strip(),
                "buttons": []
            }
            self.config["active_page_id"] = p_id
            save_config(self.config)
            self.update_page_combo()
            self.render_grid()

    def delete_page(self):
        pages = self.config.get("pages", {})
        if len(pages) <= 1:
            QMessageBox.warning(self, "Löschen nicht möglich", "Die letzte verbleibende Seite kann nicht gelöscht werden.")
            return

        active_id = self.config.get("active_page_id")
        page_name = pages.get(active_id, {}).get("name", "Seite")

        reply = QMessageBox.question(self, "Seite löschen", f"Möchtest du '{page_name}' wirklich löschen?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            del pages[active_id]
            self.config["active_page_id"] = list(pages.keys())[0]
            save_config(self.config)
            self.update_page_combo()
            self.render_grid()

    def get_current_buttons(self):
        active_id = self.config.get("active_page_id")
        pages = self.config.get("pages", {})
        if active_id not in pages:
            if pages:
                active_id = list(pages.keys())[0]
                self.config["active_page_id"] = active_id
            else:
                return []
        return pages[active_id].get("buttons", [])

    def render_grid(self):
        # Clear existing grid widgets safely
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        buttons = self.get_current_buttons()
        cols = 3
        for idx, btn in enumerate(buttons):
            row = idx // cols
            col = idx % cols

            btn_frame = QFrame()
            bg_col = btn.get("bg_color", "#6366f1")
            btn_frame.setStyleSheet(f"background-color: {bg_col}; border-radius: 10px; color: #fff;")
            f_layout = QVBoxLayout(btn_frame)

            icon_lbl = QLabel(btn.get("icon", "⚡"))
            icon_lbl.setFont(QFont("Segoe UI Emoji", 24))
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            name_lbl = QLabel(btn.get("name", "Button"))
            name_lbl.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_lbl.setWordWrap(True)

            f_layout.addWidget(icon_lbl)
            f_layout.addWidget(name_lbl)

            # Edit/Delete/Reorder buttons
            action_layout = QHBoxLayout()
            action_layout.setSpacing(4)
            move_up_b = QPushButton("↑")
            move_up_b.setFixedSize(28, 28)
            move_up_b.setToolTip("Kachel nach vorne verschieben")
            move_up_b.setEnabled(idx > 0)

            move_down_b = QPushButton("↓")
            move_down_b.setFixedSize(28, 28)
            move_down_b.setToolTip("Kachel nach hinten verschieben")
            move_down_b.setEnabled(idx < len(buttons) - 1)

            edit_b = QPushButton("✏️")
            edit_b.setFixedSize(28, 28)
            edit_b.setToolTip("Kachel bearbeiten")
            
            btn_copy = btn
            btn_id_copy = btn["id"]
            btn_index_copy = idx
            
            move_up_b.clicked.connect(lambda _, i=btn_index_copy: self.move_button(i, -1))
            move_down_b.clicked.connect(lambda _, i=btn_index_copy: self.move_button(i, 1))
            edit_b.clicked.connect(lambda _, b=btn_copy: self.edit_button(b))
            
            del_b = QPushButton("🗑️")
            del_b.setFixedSize(28, 28)
            del_b.setToolTip("Kachel löschen")
            del_b.clicked.connect(lambda _, b_id=btn_id_copy: self.delete_button(b_id))

            action_layout.addWidget(move_up_b)
            action_layout.addWidget(move_down_b)
            action_layout.addWidget(edit_b)
            action_layout.addWidget(del_b)
            f_layout.addLayout(action_layout)

            btn_frame.setFixedSize(140, 140)
            self.grid_layout.addWidget(btn_frame, row, col)

    def add_button(self):
        dialog = ButtonEditorDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_btn = dialog.get_button_data()
            buttons = self.get_current_buttons()
            buttons.append(new_btn)
            save_config(self.config)
            self.render_grid()

    def edit_button(self, btn_data):
        dialog = ButtonEditorDialog(self, button_data=btn_data)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated = dialog.get_button_data()
            buttons = self.get_current_buttons()
            for idx, b in enumerate(buttons):
                if b["id"] == updated["id"]:
                    buttons[idx] = updated
                    break
            save_config(self.config)
            self.render_grid()

    def delete_button(self, btn_id):
        reply = QMessageBox.question(self, "Löschen", "Möchtest du diesen Knopf wirklich löschen?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            active_id = self.config.get("active_page_id")
            pages = self.config.get("pages", {})
            if active_id in pages:
                pages[active_id]["buttons"] = [b for b in pages[active_id].get("buttons", []) if b["id"] != btn_id]
                save_config(self.config)
                self.render_grid()

    def move_button(self, index, direction):
        buttons = self.get_current_buttons()
        new_index = index + direction
        if new_index < 0 or new_index >= len(buttons):
            return

        buttons[index], buttons[new_index] = buttons[new_index], buttons[index]
        save_config(self.config)
        self.render_grid()


    def toggle_server(self):
        if self.server.is_running:
            self.server.stop()
            self.server_toggle_btn.setText("🚀 Launch Server")
            self.server_toggle_btn.setStyleSheet("background-color: #10b981; color: white; padding: 12px; font-size: 15px; font-weight: bold; border-radius: 8px;")
            self.status_lbl.setText("Server gestoppt")
            self.status_lbl.setStyleSheet("color: #ef4444; font-weight: bold; margin-top: 10px;")
            self.link_lbl.setText("-")
            self.qr_lbl.clear()
            self.port_spin.setEnabled(True)
        else:
            port = self.port_spin.value()
            self.server.port = port
            self.server.start()

            local_ip = get_local_ip()
            url = f"http://{local_ip}:{port}"

            self.server_toggle_btn.setText("🛑 Server Stoppen")
            self.server_toggle_btn.setStyleSheet("background-color: #ef4444; color: white; padding: 12px; font-size: 15px; font-weight: bold; border-radius: 8px;")
            self.status_lbl.setText(f"Server Aktiv auf Port {port}")
            self.status_lbl.setStyleSheet("color: #10b981; font-weight: bold; margin-top: 10px;")
            self.link_lbl.setText(f'<a href="{url}" style="color: #6366f1; font-size: 14px;">{url}</a>')
            self.port_spin.setEnabled(False)

            # Generate QR Code
            self.generate_qr(url)


    def generate_qr(self, url):
        qr = pyqrcode.create(url)
        buffer = io.BytesIO()
        qr.png(buffer, scale=5)
        buffer.seek(0)

        img = QImage()
        img.loadFromData(buffer.getvalue())
        pixmap = QPixmap.fromImage(img)
        self.qr_lbl.setPixmap(pixmap.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio))


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()









