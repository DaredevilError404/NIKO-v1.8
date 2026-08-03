from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QStackedWidget, QCheckBox, QComboBox, QTimeEdit, QTextEdit,
    QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QTime

from ui.workers import NikoAlarmManager


class NikoMenuWidget(QWidget):
    """Ventana emergente Pop-Up para el menú de opciones de NIKO."""
    quit_requested = pyqtSignal()
    alarm_created = pyqtSignal(str)
    voice_toggled = pyqtSignal(bool)
    look_mode_changed = pyqtSignal(str)
    model_changed = pyqtSignal(str)
    memory_reset_requested = pyqtSignal()

    def __init__(self, brain=None, alarm_manager=None, parent=None, voice_enabled=True, installed_models=None):
        super().__init__(parent)
        self.brain = brain
        self.alarm_manager = alarm_manager or NikoAlarmManager()
        # Lista de modelos ya obtenida en segundo plano por NikoOrb (ver _refresh_installed_models_cache).
        # Nunca se llama a Ollama desde aquí, para que abrir el menú no bloquee la UI.
        self._installed_models_cache = installed_models if installed_models is not None else []

        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(270, 360)

        self.look_modes = ["follow_mouse", "avoid_mouse", "distracted", "stare_straight"]
        self.look_mode_labels = {
            "follow_mouse": "👀 Seguir Mouse",
            "avoid_mouse": "🙈 Evitar Mouse",
            "distracted": "🙄 Distraído",
            "stare_straight": "😐 Mirada Fija"
        }
        self.current_look_idx = 0

        self.main_frame = QWidget(self)
        self.main_frame.setGeometry(0, 0, 270, 360)
        self.main_frame.setStyleSheet("""
            QWidget {
                background-color: rgba(28, 32, 42, 0.96);
                border: 2px solid #4a5268;
                border-radius: 18px;
                color: #ffffff;
                font-family: 'Segoe UI', sans-serif;
            }
            QPushButton {
                background-color: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 10px;
                padding: 6px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: rgba(0, 210, 255, 0.25);
                border: 1px solid #00d2ff;
            }
            QCheckBox {
                font-size: 12px;
                border: none;
            }
            QComboBox {
                background-color: rgba(15, 20, 35, 0.9);
                border: 1px solid #00d2ff;
                border-radius: 8px;
                padding: 4px;
                color: #ffffff;
                font-size: 11px;
            }
            QTimeEdit {
                background-color: rgba(15, 20, 35, 0.9);
                border: 2px solid #00d2ff;
                border-radius: 8px;
                color: #ffffff;
                font-size: 16px;
                font-weight: bold;
                padding: 4px;
            }
            QTextEdit {
                background-color: rgba(15, 20, 30, 0.85);
                border: 1px solid #3a4258;
                border-radius: 8px;
                color: #d0e0ff;
                font-size: 11px;
            }
        """)

        layout = QVBoxLayout(self.main_frame)
        layout.setContentsMargins(10, 8, 10, 10)

        top_bar = QHBoxLayout()
        self.back_btn = QPushButton("←")
        self.back_btn.setFixedSize(28, 28)
        self.back_btn.clicked.connect(self._go_back)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.clicked.connect(self.close)

        top_bar.addWidget(self.back_btn)
        top_bar.addStretch()
        top_bar.addWidget(self.close_btn)
        layout.addLayout(top_bar)

        self.stacked = QStackedWidget()
        self.stacked.currentChanged.connect(self._update_header)

        # Vista 0: Menú Principal
        self.view_main = QWidget()
        v_main = QVBoxLayout(self.view_main)
        v_main.setSpacing(8)

        btn_alarm = QPushButton("🔔 Alarmas")
        btn_alarm.clicked.connect(self._show_alarms_view)

        btn_history = QPushButton("💬 Historial de Chat")
        btn_history.clicked.connect(self._show_history_view)

        btn_settings = QPushButton("⚙ Configuración")
        btn_settings.clicked.connect(lambda: self.stacked.setCurrentIndex(3))

        btn_quit = QPushButton("✕ Salir")
        btn_quit.setStyleSheet("background-color: rgba(230, 50, 50, 0.3); border: 1px solid #ff4444;")
        btn_quit.clicked.connect(self._on_quit)

        v_main.addWidget(btn_alarm)
        v_main.addWidget(btn_history)
        v_main.addWidget(btn_settings)
        v_main.addWidget(btn_quit)

        # Vista 1: Lista de Alarmas
        self.view_alarms = QWidget()
        v_alarms = QVBoxLayout(self.view_alarms)
        v_alarms.setSpacing(6)
        lbl_a = QLabel("Alarmas Programadas")
        lbl_a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_a.setStyleSheet("font-weight: bold; border: none;")

        self.alarms_container = QVBoxLayout()
        scroll_alarms = QScrollArea()
        scroll_widget = QWidget()
        scroll_widget.setLayout(self.alarms_container)
        scroll_alarms.setWidget(scroll_widget)
        scroll_alarms.setWidgetResizable(True)
        scroll_alarms.setStyleSheet("border: none; background: transparent;")

        btn_add = QPushButton("＋ Nueva Alarma")
        btn_add.clicked.connect(lambda: self.stacked.setCurrentIndex(2))

        v_alarms.addWidget(lbl_a)
        v_alarms.addWidget(scroll_alarms)
        v_alarms.addWidget(btn_add)

        # Vista 2: Selector Interactivo de Alarma
        self.view_set_time = QWidget()
        v_set = QVBoxLayout(self.view_set_time)
        lbl_t = QLabel("Nueva Alarma")
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_t.setStyleSheet("font-weight: bold; border: none;")

        self.time_picker = QTimeEdit()
        self.time_picker.setTime(QTime.currentTime())
        self.time_picker.setDisplayFormat("hh:mm AP")
        self.time_picker.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_set = QPushButton("Guardar Alarma")
        btn_set.clicked.connect(self._save_alarm)

        v_set.addWidget(lbl_t)
        v_set.addWidget(self.time_picker)
        v_set.addStretch()
        v_set.addWidget(btn_set)

        # Vista 3: Configuración
        self.view_settings = QWidget()
        v_sett = QVBoxLayout(self.view_settings)
        lbl_s = QLabel("Configuración")
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_s.setStyleSheet("font-weight: bold; border: none;")

        self.chk_voice = QCheckBox("🔊 Respuesta por Voz")
        self.chk_voice.setChecked(voice_enabled)
        self.chk_voice.toggled.connect(lambda chk: self.voice_toggled.emit(chk))

        self.btn_look = QPushButton("👀 Mirada: Seguir Mouse")
        self.btn_look.clicked.connect(self._rotate_look_mode)

        curr_m = getattr(self.brain, 'local_model', "llama3.2") if self.brain else "N/A"
        self.lbl_active_model = QLabel(f"Modelo activo: {curr_m}")
        self.lbl_active_model.setStyleSheet("font-size: 11px; color: #00d2ff; border: none; font-weight: bold;")

        lbl_model = QLabel("🧠 Cambiar Modelo Ollama:")
        lbl_model.setStyleSheet("font-size: 11px; border: none; margin-top: 4px;")

        self.combo_model = QComboBox()
        self._populate_models()
        self.combo_model.currentTextChanged.connect(self._on_model_selected)

        self.btn_reset_memory = QPushButton("🗑️ Reiniciar Memoria")
        self.btn_reset_memory.setStyleSheet("""
            QPushButton {
                background-color: rgba(230, 50, 50, 0.3);
                border: 1px solid #ff4444;
                margin-top: 6px;
            }
            QPushButton:hover {
                background-color: rgba(255, 30, 30, 0.5);
                border: 1px solid #ff6666;
            }
        """)
        self.btn_reset_memory.clicked.connect(self._on_reset_memory_clicked)

        v_sett.addWidget(lbl_s)
        v_sett.addWidget(self.chk_voice)
        v_sett.addWidget(self.btn_look)
        v_sett.addWidget(self.lbl_active_model)
        v_sett.addWidget(lbl_model)
        v_sett.addWidget(self.combo_model)
        v_sett.addStretch()
        v_sett.addWidget(self.btn_reset_memory)

        # Vista 4: Historial
        self.view_chat_history = QWidget()
        v_hist = QVBoxLayout(self.view_chat_history)
        lbl_h = QLabel("Historial Reciente")
        lbl_h.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_h.setStyleSheet("font-weight: bold; border: none;")

        self.txt_history = QTextEdit()
        self.txt_history.setReadOnly(True)

        v_hist.addWidget(lbl_h)
        v_hist.addWidget(self.txt_history)

        self.stacked.addWidget(self.view_main)
        self.stacked.addWidget(self.view_alarms)
        self.stacked.addWidget(self.view_set_time)
        self.stacked.addWidget(self.view_settings)
        self.stacked.addWidget(self.view_chat_history)

        layout.addWidget(self.stacked)
        self._update_header()

    def _show_alarms_view(self):
        self._refresh_alarm_list()
        self.stacked.setCurrentIndex(1)

    def _show_history_view(self):
        self._load_chat_history()
        self.stacked.setCurrentIndex(4)

    def _rotate_look_mode(self):
        self.current_look_idx = (self.current_look_idx + 1) % len(self.look_modes)
        mode = self.look_modes[self.current_look_idx]
        self.btn_look.setText(self.look_mode_labels[mode])
        self.look_mode_changed.emit(mode)

    def _populate_models(self):
        installed = self._installed_models_cache
        sugeridos = [
            ("gemma2:2b", "⚡ Ultraligero"),
            ("llama3.2:3b", "🏎️ Ligero"),
            ("llama3:8b", "⚖️ Balanceado"),
            ("mistral:7b", "⚖️ Balanceado"),
            ("qwen2.5:14b", "🧠 Avanzado")
        ]

        self.combo_model.blockSignals(True)
        self.combo_model.clear()
        
        for m in installed:
            self.combo_model.addItem(f"{m} (Instalado)")

        for name, tag in sugeridos:
            if not any(name in m for m in installed):
                self.combo_model.addItem(f"{name} ({tag})")
        self.combo_model.blockSignals(False)

    def update_installed_models(self, installed_models):
        """Permite a NikoOrb refrescar la lista en vivo si el menú ya está abierto
        cuando termina el fetch en segundo plano."""
        self._installed_models_cache = installed_models or []
        self._populate_models()

    def _on_model_selected(self, text):
        if not text:
            return
        clean_name = text.split(" ")[0].strip()
        self.model_changed.emit(clean_name)
        self.lbl_active_model.setText(f"Modelo activo: {clean_name}")

    def _on_reset_memory_clicked(self):
        """Pide confirmación antes de borrar toda la memoria de NIKO (acción irreversible)."""
        confirm = QMessageBox.question(
            self,
            "Reiniciar memoria",
            "¿Seguro que quieres borrar toda la memoria de NIKO?\n\n"
            "Esto elimina el historial de chat y los recuerdos guardados a largo plazo. "
            "Esta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.memory_reset_requested.emit()
            self.close()

    def _refresh_alarm_list(self):
        for i in reversed(range(self.alarms_container.count())):
            w = self.alarms_container.itemAt(i).widget()
            if w:
                w.deleteLater()

        if not self.alarm_manager.alarms:
            lbl_empty = QLabel("Sin alarmas activas")
            lbl_empty.setStyleSheet("color: #888888; border: none; font-size: 11px;")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.alarms_container.addWidget(lbl_empty)
            return

        for alarm in self.alarm_manager.alarms:
            item = QWidget()
            h_layout = QHBoxLayout(item)
            h_layout.setContentsMargins(4, 2, 4, 2)
            
            lbl_time = QLabel(f"⏰ {alarm['time']}")
            lbl_time.setStyleSheet("border: none; font-size: 12px; font-weight: bold;")
            
            btn_del = QPushButton("🗑")
            btn_del.setFixedSize(26, 26)
            btn_del.setStyleSheet("background-color: rgba(255, 50, 50, 0.2); border: 1px solid #ff4444;")
            btn_del.clicked.connect(lambda _, a_id=alarm['id']: self._delete_alarm(a_id))

            h_layout.addWidget(lbl_time)
            h_layout.addStretch()
            h_layout.addWidget(btn_del)
            self.alarms_container.addWidget(item)

    def _save_alarm(self):
        time_str = self.time_picker.time().toString("hh:mm AP")
        self.alarm_created.emit(time_str)
        self._refresh_alarm_list()
        self.stacked.setCurrentIndex(1)

    def _delete_alarm(self, alarm_id):
        self.alarm_manager.remove_alarm(alarm_id)
        self._refresh_alarm_list()

    def _load_chat_history(self):
        if self.brain and hasattr(self.brain, 'memory'):
            history = self.brain.memory.get_recent_history(limit=10)
            if not history:
                self.txt_history.setPlainText("No hay conversación grabada aún.")
                return
            
            formatted = ""
            for msg in history:
                role = "👤 Tú" if msg.get('role') == 'user' else "🤖 NIKO"
                formatted += f"{role}:\n{msg.get('content', '')}\n\n"
            self.txt_history.setPlainText(formatted)
        else:
            self.txt_history.setPlainText("Memoria de chat no disponible.")

    def _go_back(self):
        if self.stacked.currentIndex() > 0:
            self.stacked.setCurrentIndex(0)

    def _update_header(self):
        self.back_btn.setVisible(self.stacked.currentIndex() > 0)

    def _on_quit(self):
        self.close()
        self.quit_requested.emit()
