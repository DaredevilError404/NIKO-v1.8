import math
import time
import random
import sys

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLineEdit, QPushButton, QGraphicsOpacityEffect
)
from PyQt6.QtCore import (
    Qt, QTimer, QPointF, QRectF, QPoint, pyqtSignal,
    QPropertyAnimation, QEasingCurve
)
from PyQt6.QtGui import (
    QPainter, QColor, QRadialGradient, QPen, QBrush, 
    QFont, QCursor, QPainterPath
)

from core.niko_worker import NikoWorkerThread as NikoWorker
from ui.workers import NikoModelWorker, NikoAlarmManager, NikoModelListWorker
from ui.menu import NikoMenuWidget


class NikoOrb(QWidget):
    response_signal = pyqtSignal(dict)

    def __init__(self, brain=None, executor=None, voice=None, parent=None):
        super().__init__(parent)
        self.brain = brain
        self.executor = executor
        self.voice = voice

        self.state = "idle"
        self.radius = 65
        self.min_radius = 35
        self.max_radius = 120

        self.is_exiting = False
        self.voice_active = True

        self.alarm_manager = NikoAlarmManager()
        self.alarm_check_timer = QTimer(self)
        self.alarm_check_timer.timeout.connect(self._check_alarms)
        self.alarm_check_timer.start(1000)

        self.full_speech_text = ""
        self.displayed_speech_text = ""
        self.typewriter_index = 0

        self.bubble_timer = QTimer(self)
        self.bubble_timer.setSingleShot(True)
        self.bubble_timer.timeout.connect(self._clear_speech_bubble)

        self.look_mode = "follow_mouse"
        self.target_look_x = -0.35
        self.target_look_y = 0.0
        self.curr_look_x = -0.35
        self.curr_look_y = 0.0

        self.last_cursor_pos = QCursor.pos()
        self.last_mouse_move_time = time.time()
        self.wander_target_x = 0.0
        self.wander_target_y = 0.0
        self.next_wander_time = 0.0

        self.blink_factor = 1.0
        self.is_blinking = False
        self.next_blink_time = time.time() + random.uniform(2, 5)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(380, 420)
        self._drag_pos = QPoint()

        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0.0)

        self.popup_menu = None

        self.input_box = QLineEdit(self)
        self.input_box.setGeometry(40, 360, 300, 38)
        self.input_box.setPlaceholderText("Escribe un mensaje para NIKO...")
        self.input_box.setStyleSheet("""
            QLineEdit {
                background-color: rgba(15, 20, 35, 0.92);
                color: #e0f0ff;
                border: 2px solid #00d2ff;
                border-radius: 12px;
                padding: 6px 12px;
                font-size: 13px;
                font-family: 'Segoe UI', sans-serif;
            }
            QLineEdit:focus {
                border: 2px solid #50b4ff;
                background-color: rgba(25, 35, 60, 0.98);
            }
        """)
        self.input_box.returnPressed.connect(self._on_user_submit)

        self.stop_alarm_btn = QPushButton("🔔 Apagar Alarma", self)
        self.stop_alarm_btn.setGeometry(110, 320, 160, 32)
        self.stop_alarm_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(230, 50, 50, 0.9);
                color: white;
                font-weight: bold;
                border-radius: 10px;
                border: 1px solid #ff6666;
            }
            QPushButton:hover {
                background-color: rgba(255, 30, 30, 1.0);
            }
        """)
        self.stop_alarm_btn.setVisible(False)
        self.stop_alarm_btn.clicked.connect(self._dismiss_alarm)

        self.response_signal.connect(self._handle_brain_response)

        self.typewriter_timer = QTimer(self)
        self.typewriter_timer.timeout.connect(self._update_typewriter)
        self.typewriter_timer.start(25)

        self.start_time = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._game_loop)
        self.timer.start(16)

        self.worker = None
        self.model_worker = None

        # Caché de modelos instalados en Ollama: se llena en segundo plano para que
        # abrir el menú (clic derecho) nunca tenga que esperar una respuesta de red.
        self.installed_models_cache = []
        self.model_list_worker = None
        self._refresh_installed_models_cache()

        self._animate_fade_in()
        self._start_worker("[SISTEMA: El usuario acaba de iniciar la app. Da una bienvenida corta y natural.]")

    def _refresh_installed_models_cache(self):
        """Dispara en segundo plano la consulta de modelos instalados en Ollama."""
        if self.model_list_worker and self.model_list_worker.isRunning():
            return
        self.model_list_worker = NikoModelListWorker(self.brain)
        self.model_list_worker.models_fetched.connect(self._on_models_fetched)
        self.model_list_worker.start()

    def _on_models_fetched(self, installed_models):
        self.installed_models_cache = installed_models or []
        # Si el menú ya está abierto cuando llega la respuesta, se refresca en vivo.
        if self.popup_menu and hasattr(self.popup_menu, 'update_installed_models'):
            try:
                self.popup_menu.update_installed_models(self.installed_models_cache)
            except Exception:
                pass

    def _check_alarms(self):
        now_str = time.strftime("%I:%M %p")
        for alarm in self.alarm_manager.alarms:
            if alarm["active"] and alarm["time"] == now_str:
                alarm["active"] = False
                self._trigger_alarm_event(alarm["time"])
                break

    def _trigger_alarm_event(self, alarm_time):
        self.alarm_manager.start_ringing()
        self.set_state_color("alert")
        self.stop_alarm_btn.setVisible(True)
        self._start_worker(f"[SISTEMA: Sonó la alarma programada de las {alarm_time}. Avisa al usuario con tono de alerta.]")

    def _dismiss_alarm(self):
        self.alarm_manager.stop_ringing()
        self.stop_alarm_btn.setVisible(False)
        self.set_state_color("idle")
        self.set_speech_text("Alarma apagada. Todo en orden.")

    def _animate_fade_in(self):
        self.fade_anim = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_anim.setDuration(800)
        self.fade_anim.setStartValue(0.0)
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.fade_anim.start()

    def start_exit_sequence(self):
        if self.is_exiting:
            return
        self.is_exiting = True

        self._start_worker("[SISTEMA: El usuario presionó Quit. Despídete amablemente y muy brevemente.]")

        self.fade_out = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_out.setDuration(1200)
        self.fade_out.setStartValue(1.0)
        self.fade_out.setEndValue(0.0)
        self.fade_out.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.fade_out.finished.connect(self._close_app_completely)
        
        QTimer.singleShot(1500, self.fade_out.start)

    def _close_app_completely(self):
        self.alarm_manager.stop_ringing()
        
        if self.worker and self.worker.isRunning():
            self._safe_disconnect(self.worker.result_ready)
            self.worker.quit()
            self.worker.wait(500)
        if self.model_worker and self.model_worker.isRunning():
            self._safe_disconnect(self.model_worker.finish_signal)
            self._safe_disconnect(self.model_worker.progress_signal)
            self.model_worker.quit()
            self.model_worker.wait(500)
        if self.model_list_worker and self.model_list_worker.isRunning():
            self._safe_disconnect(self.model_list_worker.models_fetched)
            self.model_list_worker.quit()
            self.model_list_worker.wait(500)

        if self.popup_menu:
            self.popup_menu.close()
        self.close()
        
        app = QApplication.instance()
        if app:
            app.quit()

    @staticmethod
    def _safe_disconnect(signal):
        """Desconecta todos los slots de una señal sin tronar si ya no había ninguno
        conectado (PyQt6 lanza TypeError en ese caso, y es una condición de carrera
        que puede pasar de forma normal, no un error real)."""
        try:
            signal.disconnect()
        except TypeError:
            pass

    def closeEvent(self, event):
        self._close_app_completely()
        event.accept()

    def _start_worker(self, text: str):
        if self.worker and self.worker.isRunning():
            self._safe_disconnect(self.worker.result_ready)
            self.worker.quit()
            self.worker.wait(300)

        self.worker = NikoWorker(self.brain, text)
        self.worker.result_ready.connect(self.response_signal.emit)
        self.worker.start()

    def set_state_color(self, state: str):
        self.state = str(state or "idle").lower()
        self.update()

    def set_speech_text(self, text: str):
        self.bubble_timer.stop()
        self.full_speech_text = str(text or "")
        self.typewriter_index = 0
        self.displayed_speech_text = ""

    def _clear_speech_bubble(self):
        self.full_speech_text = ""
        self.displayed_speech_text = ""
        self.update()

    def _update_typewriter(self):
        if self.typewriter_index < len(self.full_speech_text):
            self.typewriter_index += 1
            self.displayed_speech_text = self.full_speech_text[:self.typewriter_index]
            self.update()

            if self.typewriter_index == len(self.full_speech_text) and self.full_speech_text.strip():
                display_time = max(4500, len(self.full_speech_text) * 65)
                self.bubble_timer.start(display_time)

    def _on_user_submit(self):
        text = self.input_box.text().strip()
        if not text:
            return
        self.input_box.clear()
        self.set_state_color("thinking")
        self.set_speech_text("Procesando...")
        self.last_mouse_move_time = time.time()
        self._start_worker(text)

    def _handle_brain_response(self, decision):
        if not isinstance(decision, dict):
            decision = {"state": "idle", "speech": str(decision) if decision else "..."}

        estado = decision.get("state", "idle")
        respuesta = decision.get("speech") or "..."
        
        self.look_mode = decision.get("look_mode", self.look_mode)
        self.set_state_color(estado)
        self.set_speech_text(respuesta)

        if self.voice and respuesta and self.voice_active and hasattr(self.voice, 'speak'):
            QTimer.singleShot(0, lambda: self.voice.speak(respuesta))

        action = decision.get("action")
        if self.executor and isinstance(action, dict) and action.get("type") != "none" and hasattr(self.executor, 'execute_action'):
            self.executor.execute_action(action)

    def _on_model_change_requested(self, model_name: str):
        if not self.brain:
            self.set_speech_text("No hay conexión con el cerebro para cambiar de modelo.")
            return

        if self.model_worker and self.model_worker.isRunning():
            self._safe_disconnect(self.model_worker.finish_signal)
            self._safe_disconnect(self.model_worker.progress_signal)
            self.model_worker.quit()
            self.model_worker.wait(300)

        self.model_worker = NikoModelWorker(self.brain, model_name)

        def on_progress(msg):
            self.set_state_color("thinking")
            self.set_speech_text(msg)

        def on_finish(success, msg):
            self.set_state_color("idle" if success else "alert")
            self.set_speech_text(msg)
            if self.voice and self.voice_active and hasattr(self.voice, 'speak'):
                self.voice.speak(msg)
            if success:
                self._refresh_installed_models_cache()

        self.model_worker.progress_signal.connect(on_progress)
        self.model_worker.finish_signal.connect(on_finish)
        self.model_worker.start()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.radius = min(self.radius + 3, self.max_radius)
        else:
            self.radius = max(self.radius - 3, self.min_radius)
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.input_box.setVisible(not self.input_box.isVisible())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu()

    def _show_context_menu(self):
        if self.popup_menu:
            self.popup_menu.close()

        self.popup_menu = NikoMenuWidget(
            brain=self.brain, 
            alarm_manager=self.alarm_manager, 
            voice_enabled=self.voice_active,
            installed_models=self.installed_models_cache
        )
        self.popup_menu.quit_requested.connect(self.start_exit_sequence)
        self.popup_menu.alarm_created.connect(self._on_alarm_created)
        self.popup_menu.voice_toggled.connect(self._toggle_voice)
        self.popup_menu.look_mode_changed.connect(lambda mode: setattr(self, 'look_mode', mode))
        self.popup_menu.model_changed.connect(self._on_model_change_requested)
        self.popup_menu.memory_reset_requested.connect(self._on_memory_reset)

        global_pos = self.mapToGlobal(QPoint(self.width() - 30, 80))
        self.popup_menu.move(global_pos)
        self.popup_menu.show()

    def _toggle_voice(self, enabled):
        self.voice_active = enabled

    def _on_alarm_created(self, time_str):
        self.alarm_manager.add_alarm(time_str)
        self.set_speech_text(f"Alarma programada para las {time_str}.")

    def _on_memory_reset(self):
        """Ejecuta el reinicio de memoria de NIKO (historial + memoria vectorial) y avisa al usuario."""
        if not (self.brain and hasattr(self.brain, 'reset_memory')):
            self.set_state_color("alert")
            self.set_speech_text("No hay un cerebro conectado para reiniciar la memoria.")
            return

        try:
            self.brain.reset_memory()
            self.set_state_color("idle")
            msg = "Listo, borré toda mi memoria. Empezamos de cero."
            self.set_speech_text(msg)
            if self.voice and self.voice_active and hasattr(self.voice, 'speak'):
                self.voice.speak(msg)
        except Exception as e:
            self.set_state_color("alert")
            self.set_speech_text(f"No pude reiniciar la memoria: {e}")

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def _game_loop(self):
        t = time.time()
        cursor_pos = QCursor.pos()
        
        mouse_delta = (cursor_pos - self.last_cursor_pos).manhattanLength()
        if mouse_delta > 4:
            self.last_cursor_pos = cursor_pos
            self.last_mouse_move_time = t

        win_center = self.mapToGlobal(QPoint(int(self.width() / 2), int(self.height() / 2)))
        dx = cursor_pos.x() - win_center.x()
        dy = cursor_pos.y() - win_center.y()

        active_mode = self.look_mode
        if (t - self.last_mouse_move_time > 7.0) and active_mode == "follow_mouse":
            active_mode = "distracted"

        if active_mode == "follow_mouse":
            self.target_look_x = max(-0.7, min(0.7, dx / 500.0))
            self.target_look_y = max(-0.5, min(0.5, dy / 500.0))

        elif active_mode == "avoid_mouse":
            raw_x = max(-0.7, min(0.7, dx / 500.0))
            raw_y = max(-0.5, min(0.5, dy / 500.0))
            self.target_look_x = -raw_x if abs(raw_x) > 0.1 else -0.5
            self.target_look_y = -raw_y if abs(raw_y) > 0.1 else 0.2

        elif active_mode == "distracted":
            if t > self.next_wander_time:
                self.wander_target_x = random.uniform(-0.6, 0.6)
                self.wander_target_y = random.uniform(-0.4, 0.4)
                self.next_wander_time = t + random.uniform(2.5, 6.0)
            self.target_look_x = self.wander_target_x
            self.target_look_y = self.wander_target_y

        elif active_mode == "stare_straight":
            self.target_look_x = 0.0
            self.target_look_y = 0.0

        self.curr_look_x += (self.target_look_x - self.curr_look_x) * 0.06
        self.curr_look_y += (self.target_look_y - self.curr_look_y) * 0.06

        if t > self.next_blink_time and not self.is_blinking:
            self.is_blinking = True

        if self.is_blinking:
            self.blink_factor -= 0.18
            if self.blink_factor <= 0.0:
                self.blink_factor = 0.0
                self.is_blinking = False
                self.next_blink_time = t + random.uniform(2.5, 6.0)
        else:
            if self.blink_factor < 1.0:
                self.blink_factor = min(1.0, self.blink_factor + 0.18)

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        t = time.time() - self.start_time

        cx = self.width() / 2
        cy = 225 + (math.sin(t * 2.5) * 6)

        if self.displayed_speech_text:
            self._draw_speech_bubble(painter, cx, cy - self.radius - 12)

        self._draw_3d_sphere(painter, cx, cy)
        self._draw_3d_eyes(painter, cx, cy)

    def _draw_speech_bubble(self, painter, cx, cy_top):
        rect = QRectF(25, 15, 330, 115)

        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        
        path.moveTo(cx - 10, rect.bottom())
        path.lineTo(cx, rect.bottom() + 12)
        path.lineTo(cx + 10, rect.bottom())

        painter.setBrush(QBrush(QColor(248, 250, 255, 240)))
        painter.setPen(QPen(QColor(0, 160, 240), 2))
        painter.drawPath(path)

        painter.setPen(QPen(QColor(25, 35, 55)))
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        
        text_rect = rect.adjusted(14, 10, -14, -10)

        painter.drawText(
            text_rect, 
            Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, 
            self.displayed_speech_text
        )

    def _draw_3d_sphere(self, painter, cx, cy):
        light_x = cx - (self.radius * 0.3) - (self.curr_look_x * self.radius * 0.1)
        light_y = cy - (self.radius * 0.3) - (self.curr_look_y * self.radius * 0.1)

        gradient = QRadialGradient(QPointF(light_x, light_y), self.radius * 1.3)
        
        if self.state == "alert":
            gradient.setColorAt(0.0, QColor(255, 100, 100))
            gradient.setColorAt(0.5, QColor(220, 40, 40))
            gradient.setColorAt(1.0, QColor(130, 10, 10))
        elif self.state == "thinking":
            gradient.setColorAt(0.0, QColor(255, 220, 100))
            gradient.setColorAt(0.5, QColor(220, 160, 30))
            gradient.setColorAt(1.0, QColor(130, 90, 10))
        else:
            gradient.setColorAt(0.0, QColor(80, 190, 255))
            gradient.setColorAt(0.5, QColor(30, 130, 220))
            gradient.setColorAt(1.0, QColor(10, 50, 130))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(QPointF(cx, cy), self.radius, self.radius)

    def _draw_3d_eyes(self, painter, cx, cy):
        base_eye_w = self.radius * 0.38
        base_eye_h = self.radius * 0.65 * max(0.05, self.blink_factor)
        spacing = self.radius * 0.18

        face_x = cx + (self.curr_look_x * self.radius * 0.45)
        face_y = cy + (self.curr_look_y * self.radius * 0.35)

        left_compress = max(0.3, 1.0 + (self.curr_look_x * 0.5))
        right_compress = max(0.3, 1.0 - (self.curr_look_x * 0.5))

        left_w = base_eye_w * left_compress
        right_w = base_eye_w * right_compress

        painter.setBrush(QBrush(QColor(180, 245, 255)))
        painter.setPen(Qt.PenStyle.NoPen)

        # Ojo Izquierdo
        left_x = face_x - (spacing * left_compress) - left_w
        left_y = face_y - (base_eye_h / 2)
        painter.drawEllipse(QRectF(left_x, left_y, left_w, base_eye_h))

        # Ojo Derecho
        right_x = face_x + (spacing * right_compress)
        right_y = face_y - (base_eye_h / 2)
        painter.drawEllipse(QRectF(right_x, right_y, right_w, base_eye_h))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    orb = NikoOrb()
    orb.show()
    sys.exit(app.exec())
