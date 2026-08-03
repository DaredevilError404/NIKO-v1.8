import sqlite3

class NikoMemory:
    def __init__(self, db_path="niko_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """Crea las tablas necesarias si no existen"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Tabla de Perfil/Configuración (Clave -> Valor)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS profile (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            
            # Tabla de Historial de Conversación
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    sender TEXT,
                    message TEXT
                )
            """)
            
            # Insertar datos base por defecto si la base de datos está nueva
            cursor.execute("INSERT OR IGNORE INTO profile (key, value) VALUES ('user_name', 'Creador')")
            cursor.execute("INSERT OR IGNORE INTO profile (key, value) VALUES ('sister', 'AURA')")
            conn.commit()

    def save_message(self, sender: str, message: str):
        """Guarda un mensaje en la base de datos"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO history (sender, message) VALUES (?, ?)", (sender, message))
            conn.commit()

    def get_recent_history(self, limit=10) -> list:
        """Obtiene las últimas N interacciones para mantener la conversación"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT sender, message FROM (
                    SELECT id, sender, message FROM history ORDER BY id DESC LIMIT ?
                ) ORDER BY id ASC
            """, (limit,))
            rows = cursor.fetchall()
            
            formatted_history = []
            for sender, message in rows:
                role = "user" if sender == "user" else "assistant"
                formatted_history.append({"role": role, "content": message})
            return formatted_history

    def get_profile_data(self) -> dict:
        """Lee el perfil del usuario y reglas fijos"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM profile")
            return dict(cursor.fetchall())

    def reset_memory(self):
        """Borra todo el historial de conversación y restaura el perfil a sus valores por defecto."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM history")
            cursor.execute("DELETE FROM profile")
            cursor.execute("INSERT OR IGNORE INTO profile (key, value) VALUES ('user_name', 'Creador')")
            cursor.execute("INSERT OR IGNORE INTO profile (key, value) VALUES ('sister', 'AURA')")
            conn.commit()