from PyQt6.QtCore import QThread, pyqtSignal


class NikoWorkerThread(QThread):
    """
    Hilo secundario que ejecuta las consultas pesadas de NikoBrain
    (Ollama, memoria, búsquedas web) sin congelar la interfaz del orbe.
    """
    # OJO: nunca llamar a esta señal 'finished' — QThread ya trae una señal
    # interna con ese mismo nombre para gestionar su ciclo de vida, y
    # sobreescribirla causa comportamiento inestable (desconexiones fantasma).
    result_ready = pyqtSignal(dict)

    def __init__(self, brain_instance, user_text: str):
        super().__init__()
        self.brain = brain_instance
        self.user_text = user_text

    def run(self):
        if not self.brain:
            self.result_ready.emit({
                "state": "alert",
                "speech": "El cerebro de NIKO no está inicializado (¿Ollama está corriendo?)"
            })
            return

        try:
            result = self.brain.process_input(self.user_text)
            if not isinstance(result, dict):
                result = {"state": "idle", "speech": str(result) if result else "..."}
            self.result_ready.emit(result)
        except Exception as e:
            self.result_ready.emit({
                "state": "alert",
                "speech": f"Ocurrió un error interno: {e}"
            })
