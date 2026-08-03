import subprocess
import os
from datetime import datetime

class NikoExecutor:
    def __init__(self):
        # Alias de nombres comunes en español -> ejecutable real de Windows.
        # Permite que el usuario diga "abre el navegador" o "abre la calculadora"
        # sin tener que conocer el nombre exacto del ejecutable.
        self.app_aliases = {
            "chrome": "chrome",
            "google chrome": "chrome",
            "navegador": "chrome",
            "edge": "msedge",
            "microsoft edge": "msedge",
            "firefox": "firefox",
            "bloc de notas": "notepad.exe",
            "notepad": "notepad.exe",
            "explorador": "explorer",
            "explorador de archivos": "explorer",
            "calculadora": "calc",
            "word": "winword",
            "excel": "excel",
            "spotify": "spotify",
            "vscode": "code",
            "visual studio code": "code",
            "terminal": "wt",
            "consola": "cmd",
            "cmd": "cmd",
            "paint": "mspaint",
        }

    def _get_desktop_path(self) -> str:
        """Obtiene la ruta absoluta del Escritorio compatible con OneDrive y Windows.

        Orden de resolución:
        1. Registro de Windows (respeta redirecciones de OneDrive).
        2. Rutas candidatas típicas (OneDrive/Escritorio, OneDrive/Desktop, etc).
        3. Carpeta Desktop en el home del usuario, creándola si no existe.
        """
        if os.name == 'nt':
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, 
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
                )
                desktop_path, _ = winreg.QueryValueEx(key, "Desktop")
                winreg.CloseKey(key)
                expanded_path = os.path.expandvars(desktop_path)
                if os.path.exists(expanded_path):
                    return expanded_path
            except Exception:
                pass

        from pathlib import Path
        user_home = Path.home()
        candidate_paths = [
            user_home / "OneDrive" / "Escritorio",
            user_home / "OneDrive" / "Desktop",
            user_home / "Escritorio",
            user_home / "Desktop",
        ]

        for path in candidate_paths:
            if path.exists():
                return str(path)

        # Ninguna ruta conocida existe: crear el Desktop por defecto
        fallback = user_home / "Desktop"
        fallback.mkdir(parents=True, exist_ok=True)
        return str(fallback)

    def execute_action(self, action: dict) -> bool:
        if not action or action.get("type") in ["none", None]:
            return False

        action_type = action.get("type")
        target = str(action.get("target", "")).strip()
        content = action.get("content", "")

        try:
            # Crear y abrir archivo en el escritorio
            if action_type == "write_notepad":
                return self.create_and_open_notepad(file_name=target, content=content)

            if not target:
                return False

            executable = self.app_aliases.get(target.lower(), target)

            # Abrir aplicaciones
            if action_type == "open_app":
                print(f"⚡ [NIKO Executor] Abriendo: {executable}")
                subprocess.Popen(executable, shell=True)
                return True

            # Ejecutar comandos de consola o Git (ej: git clone <url>)
            elif action_type == "run_cmd":
                print(f"⚡ [NIKO Executor] Ejecutando comando en consola: {target}")
                desktop = self._get_desktop_path()
                subprocess.Popen(target, shell=True, cwd=desktop)
                return True

        except Exception as e:
            print(f"❌ [NIKO Executor] Error al ejecutar acción '{action_type}': {e}")
            return False

        return False

    def create_and_open_notepad(self, file_name: str, content) -> bool:
        """Crea un archivo en el Escritorio con un timestamp único y lo abre con Notepad."""
        try:
            desktop = self._get_desktop_path()

            # Normalizar el contenido a string sin importar qué llegue
            if isinstance(content, list):
                content_str = "\n".join(map(str, content))
            elif content is None:
                content_str = ""
            else:
                content_str = str(content)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Generar nombre único con marca de tiempo
            if not file_name or file_name.lower() in ["none", "target", "undefined", "script_niko.py"]:
                file_name = f"script_niko_{timestamp}.py"
            else:
                base, ext = os.path.splitext(file_name)
                if not ext:
                    is_python = any(kw in content_str for kw in ["def ", "import ", "print(", "class "])
                    ext = ".py" if is_python else ".txt"
                    file_name = f"{base}_{timestamp}{ext}"
                else:
                    file_name = f"{base}_{timestamp}{ext}"

            file_path = os.path.join(desktop, file_name)

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content_str)

            print(f"📄 [NIKO Executor] Archivo guardado en Escritorio: {file_path}")
            subprocess.Popen(["notepad.exe", file_path])
            return True

        except Exception as e:
            print(f"❌ [NIKO Executor] Error al crear/abrir el archivo en Bloc de Notas: {e}")
            return False