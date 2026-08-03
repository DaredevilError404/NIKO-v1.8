import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

# Importación de tus módulos internos
from core.brain import NikoBrain
from core.executor import NikoExecutor
from core.voice import NikoVoice
from ui.orb import NikoOrb


def main():
    # Asegurar soporte para pantallas de alta densidad (HiDPI)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    print("🧠 Inicializando componentes de NIKO...")

    # 1. Inicializar el motor/cerebro de NIKO
    # (Asegúrate de que NikoBrain gestione sus excepciones si Ollama no está corriendo)
    try:
        brain = NikoBrain()
    except Exception as e:
        print(f"⚠️ Advertencia al cargar el cerebro: {e}")
        brain = None

    # 2. Inicializar Módulos de Ejecución de Comandos y Voz
    executor = NikoExecutor()
    try:
        voice = NikoVoice()
    except Exception as e:
        print(f"⚠️ Advertencia al cargar el módulo de voz: {e}")
        voice = None

    # 3. Creación de la Interfaz del Orbe
    # Le pasamos las instancias para que el menú emergente (NikoMenuWidget) pueda interactuar
    orb = NikoOrb(brain=brain, executor=executor, voice=voice)
    orb.show()

    print("✨ NIKO iniciado correctamente.")
    
    # Ejecutar el bucle de eventos de PyQt6
    sys.exit(app.exec())


if __name__ == "__main__":
    main()