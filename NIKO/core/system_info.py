import psutil
import platform
import os
import urllib.request
import json
from datetime import datetime

class SystemMonitor:
    def __init__(self):
        self.cached_location = None
        self.recording_apps = [
            "obs64.exe", "obs.exe", "streamlabs obs.exe", 
            "bdcam.exe", "camtasia.exe", "action.exe", "sharex.exe"
        ]

    def get_location(self) -> str:
        """Obtiene la ciudad y país usando la IP de tu internet."""
        if self.cached_location:
            return self.cached_location
            
        try:
            url = "http://ip-api.com/json/"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3) as response:
                data = json.loads(response.read().decode())
                if data.get("status") == "success":
                    city = data.get("city", "Desconocida")
                    country = data.get("country", "Desconocido")
                    self.cached_location = f"{city}, {country}"
                    return self.cached_location
        except Exception:
            pass
        return "Ubicación desconocida"

    def detect_recording_software(self) -> str | None:
        """Devuelve el nombre del executable si hay un programa de grabación abierto."""
        try:
            for proc in psutil.process_iter(['name']):
                pname = proc.info.get('name')
                if pname and pname.lower() in self.recording_apps:
                    return pname
        except Exception:
            pass
        return None

    def get_system_status(self) -> str:
        """Obtiene fecha, hora, ubicación, consumo de la PC y software en ejecución."""
        try:
            now = datetime.now()
            days = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
            day_name = days[now.weekday()]
            time_str = now.strftime("%H:%M:%S")
            date_str = now.strftime("%d/%m/%Y")

            location = self.get_location()

            cpu_usage = psutil.cpu_percent(interval=0.1)
            ram = psutil.virtual_memory()
            ram_percent = ram.percent
            ram_used_gb = round(ram.used / (1024 ** 3), 1)
            ram_total_gb = round(ram.total / (1024 ** 3), 1)

            # Detectar disco principal dinámicamente según el sistema operativo
            system_drive = os.getenv("SystemDrive", "C:") + "\\" if os.name == 'nt' else "/"
            disk = psutil.disk_usage(system_drive)
            disk_percent = disk.percent
            disk_free_gb = round(disk.free / (1024 ** 3), 1)

            battery_str = "N/A (PC de Escritorio)"
            battery = psutil.sensors_battery()
            if battery:
                plugged = "Cargando" if battery.power_plugged else "En Batería"
                battery_str = f"{battery.percent}% ({plugged})"

            rec_app = self.detect_recording_software()
            rec_status = f"\n- Software de grabación/transmisión activo: {rec_app}" if rec_app else ""

            status_text = (
                f"INFORMACIÓN DEL SISTEMA ({platform.system()} {platform.release()}):\n"
                f"- Ubicación actual detectada: {location}\n"
                f"- Fecha y Hora actual: {day_name}, {date_str} a las {time_str}\n"
                f"- Uso de CPU: {cpu_usage}%\n"
                f"- Memoria RAM: {ram_percent}% en uso ({ram_used_gb} GB de {ram_total_gb} GB)\n"
                f"- Disco C:: {disk_percent}% en uso ({disk_free_gb} GB libres)\n"
                f"- Batería: {battery_str}"
                f"{rec_status}"
            )
            return status_text

        except Exception as e:
            return f"Error al leer métricas del sistema: {e}"