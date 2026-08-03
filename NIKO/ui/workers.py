import time
import threading

# Importación condicional para prevenir crashes fuera de Windows
try:
    import winsound
except ImportError:
    winsound = None

from PyQt6.QtCore import QThread, pyqtSignal


class NikoModelWorker(QThread):
    """Hilo secundario para cambiar o descargar modelos de Ollama de forma asíncrona."""
    progress_signal = pyqtSignal(str)
    finish_signal = pyqtSignal(bool, str)

    def __init__(self, brain, model_name):
        super().__init__()
        self.brain = brain
        self.model_name = model_name

    def run(self):
        if not self.brain:
            self.finish_signal.emit(False, "Cerebro no inicializado.")
            return

        def on_progress(msg):
            self.progress_signal.emit(str(msg))

        def on_finish(success, msg):
            self.finish_signal.emit(bool(success), str(msg))

        try:
            self.brain.set_or_download_model(
                self.model_name, 
                on_finish_callback=on_finish, 
                on_progress_callback=on_progress
            )
        except Exception as e:
            self.finish_signal.emit(False, f"Error al cambiar modelo: {e}")


class NikoModelListWorker(QThread):
    """Hilo secundario para consultar los modelos instalados en Ollama sin bloquear la UI.

    Antes, NikoMenuWidget llamaba a brain.get_installed_models() (una petición HTTP
    síncrona) dentro de su propio __init__, y como el menú se reconstruye cada vez
    que se abre, esto congelaba el orbe hasta 3 segundos en cada apertura. Este
    worker se ejecuta en segundo plano y el resultado se guarda en caché en NikoOrb.
    """
    models_fetched = pyqtSignal(list)

    def __init__(self, brain):
        super().__init__()
        self.brain = brain

    def run(self):
        installed = []
        if self.brain and hasattr(self.brain, 'get_installed_models'):
            try:
                installed = self.brain.get_installed_models()
            except Exception:
                installed = []
        self.models_fetched.emit(installed)


class NikoAlarmManager:
    """Maneja el monitoreo de alarmas y la reproducción del sonido de alerta."""
    def __init__(self):
        self.alarms = []
        self.is_ringing = False
        self._beep_thread = None
        self._next_id = 1

    def add_alarm(self, time_str):
        alarm_id = self._next_id
        self.alarms.append({"id": alarm_id, "time": time_str, "active": True})
        self._next_id += 1
        return alarm_id

    def remove_alarm(self, alarm_id):
        self.alarms = [a for a in self.alarms if a["id"] != alarm_id]

    def start_ringing(self):
        if self.is_ringing:
            return
        self.is_ringing = True
        self._beep_thread = threading.Thread(target=self._play_beep_loop, daemon=True)
        self._beep_thread.start()

    def stop_ringing(self):
        self.is_ringing = False

    def _play_beep_loop(self):
        while self.is_ringing:
            try:
                if winsound:
                    winsound.Beep(1200, 400)
                time.sleep(0.2)
            except Exception:
                break
