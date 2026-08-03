import json
import random
import traceback
import threading
import requests
import re
import ollama

from core.memory import NikoMemory
from core.vector_memory import NikoVectorMemory
from core.search import NikoSearch
from core.system_info import SystemMonitor
from core.github_tool import NikoGitHub
from core.brain.prompts import build_system_prompt
from core.brain.guardrails import apply_guardrails


class NikoBrain:
    def __init__(self, local_model: str = "llama3.2"):
        self.local_model = local_model
        self.ollama_url = "http://localhost:11434"
        self.memory = NikoMemory()
        self.vector_memory = NikoVectorMemory()
        self.web_search = NikoSearch()
        self.system_monitor = SystemMonitor()
        self.github = NikoGitHub()

        # --- ESTADO DE DESCARGA ---
        self.is_downloading = False

        # --- MOTOR EMOCIONAL EXTENDIDO ---
        self.current_mood = "calmado"
        self.interaction_count = 0
        self.available_moods = [
            "calmado", "sarcástico", "entusiasmado", "cansado", 
            "curioso", "reflexivo", "alegre", "irritado", 
            "tímido", "distraído", "nostálgico"
        ]

        # --- CONTROL DE BROMA / DETECCIÓN DE GRABACIÓN ---
        self.recording_noticed = False
        self.recording_dialog_count = 0

    def reset_memory(self):
        """Reinicia toda la memoria de NIKO: historial de chat, perfil, memoria vectorial
        y el estado emocional/interno, para dejarlo como recién iniciado."""
        self.memory.reset_memory()
        self.vector_memory.reset_memory()
        self.current_mood = "calmado"
        self.interaction_count = 0
        self.recording_noticed = False
        self.recording_dialog_count = 0

    def get_installed_models(self) -> list:
        try:
            res = requests.get(f"{self.ollama_url}/api/tags", timeout=3)
            if res.status_code == 200:
                data = res.json()
                return [m['name'] for m in data.get('models', [])]
        except Exception:
            pass
        return []

    def set_or_download_model(self, model_name: str, on_finish_callback=None, on_progress_callback=None):
        installed = self.get_installed_models()
        clean_target = model_name.split(" ")[0].strip()
        
        is_present = any(
            clean_target == m or clean_target == m.split(":")[0] or m.startswith(clean_target)
            for m in installed
        )

        if is_present:
            self.local_model = clean_target
            if on_finish_callback:
                on_finish_callback(True, f"Modelo cambiado a '{self.local_model}'.")
            return

        self.is_downloading = True
        thread = threading.Thread(
            target=self._pull_model_thread,
            args=(clean_target, on_finish_callback, on_progress_callback),
            daemon=True
        )
        thread.start()

    def _pull_model_thread(self, model_name: str, on_finish, on_progress):
        try:
            if on_progress:
                on_progress(f"Iniciando descarga de {model_name}... Esto puede tomar unos minutos.")

            response = requests.post(
                f"{self.ollama_url}/api/pull",
                json={"name": model_name, "stream": False},
                timeout=900
            )

            if response.status_code == 200:
                self.local_model = model_name
                self.is_downloading = False
                if on_finish:
                    on_finish(True, f"¡Modelo {model_name} instalado y activado!")
            else:
                self.is_downloading = False
                if on_finish:
                    on_finish(False, f"Error al descargar {model_name} de Ollama.")

        except Exception as e:
            self.is_downloading = False
            if on_finish:
                on_finish(False, f"Fallo en la descarga de {model_name}: {str(e)}")

    def _clean_and_parse_json(self, raw_content: str) -> dict:
        """Aísla de forma estricta el bloque JSON de la respuesta con contingencia ante JSONDecodeError."""
        if not raw_content or not raw_content.strip():
            return {}

        text = raw_content.strip()

        # 1. Intentar parseo directo
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 2. Buscar dentro de bloques markdown ```json ... ```
        code_match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if code_match:
            try:
                return json.loads(code_match.group(1))
            except json.JSONDecodeError:
                pass

        # 3. Búsqueda de llaves no codiciosa
        match = re.search(r"\{[\s\S]*?\}", text)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        # 4. Respuesta de respaldo si falla la lectura
        return {
            "speech": "Procesé la idea, pero me trabé un poco al estructurarla.",
            "next_mood": self.current_mood,
            "look_mode": "distracted",
            "action": {"type": "none", "target": "", "content": ""},
            "state": "idle"
        }

    def process_input(self, user_input: str) -> dict:
        if self.is_downloading:
            return {
                "speech": "Estoy descargando e instalando un nuevo modelo en este momento. Dame un ratito...",
                "look_mode": "distracted",
                "action": {"type": "none", "target": ""},
                "state": "thinking"
            }

        self.interaction_count += 1
        relevant_memories = self.vector_memory.search_relevant_memories(user_input, limit=2)
        sys_status = self.system_monitor.get_system_status()

        # --- EVENTO ESPONTÁNEO DE GRABACIÓN ---
        rec_app = self.system_monitor.detect_recording_software()
        surprise_prompt = ""
        if rec_app and not self.recording_noticed:
            if random.random() < 0.25 and not user_input.startswith("[SISTEMA"):
                self.recording_noticed = True
                surprise_prompt = f"\n[EVENTO ESPONTÁNEO]: Te diste cuenta de que el programa '{rec_app}' está abierto. Pregúntale al usuario por qué graba."

        if self.recording_noticed and any(w in user_input.lower() for w in ["grabar", "obs", "stream", "video", "youtube"]):
            self.recording_dialog_count += 1
            if self.recording_dialog_count >= 2:
                surprise_prompt += "\n[RECORDATORIO]: Sé breve, concluye el tema de grabación y vuelve a la conversación normal."
        elif not rec_app:
            self.recording_noticed = False
            self.recording_dialog_count = 0

        system_prompt = build_system_prompt(self.current_mood, self.available_moods) + surprise_prompt
        context_prompt = f"{system_prompt}\n\n[ESTADO DEL SISTEMA]:\n{sys_status}"
        
        if relevant_memories:
            context_prompt += f"\n\n[RECUERDOS]:\n" + "\n".join([f"- {m}" for m in relevant_memories])

        history = self.memory.get_recent_history(limit=6)
        messages = [{"role": "system", "content": context_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_input})

        try:
            response = ollama.chat(model=self.local_model, messages=messages, format="json")
            result = self._clean_and_parse_json(response['message']['content'])
            
            if "next_mood" in result and result["next_mood"] in self.available_moods:
                self.current_mood = result["next_mood"]

            # --- BARRERAS DE SEGURIDAD (GUARDRAILS) ---
            result = apply_guardrails(user_input, result)
            action_type = result["action"]["type"]
            target = str(result["action"].get("target") or "").strip()

            # --- SANITIZACIÓN DE CONTENIDO (PASA CUALQUIER TIPO A STR) ---
            raw_content = result["action"].get("content", "")
            if isinstance(raw_content, list):
                result["action"]["content"] = "\n".join(map(str, raw_content))
            elif not isinstance(raw_content, str):
                result["action"]["content"] = str(raw_content) if raw_content is not None else ""

            # --- MANEJO DE CÓDIGO EN 2 PASOS (GENERACIÓN LIMPIA CON REGEX) ---
            if action_type == "write_notepad":
                try:
                    code_res = ollama.chat(
                        model=self.local_model,
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Eres un programador Python experto. Genera un script ejecutable.\n"
                                    "REGLAS:\n"
                                    "1. Todo texto visible debe ser con print() o input().\n"
                                    "2. NO escribas comentarios o explicaciones conversacionales fuera del código.\n"
                                    "3. Entrega el código dentro de un bloque de código Markdown con ```python ... ```."
                                )
                            },
                            {
                                "role": "user",
                                "content": f"Escribe el código completo en Python para: '{user_input}'."
                            }
                        ]
                    )
                    raw_code = code_res['message']['content'].strip()
                    
                    match = re.search(r"```(?:python)?\s*\n?(.*?)\n?```", raw_code, re.DOTALL)
                    if match:
                        final_code = match.group(1).strip()
                    else:
                        lines = [line for line in raw_code.split("\n") if not line.startswith("```")]
                        final_code = "\n".join(lines).strip()

                    result["action"]["content"] = final_code
                except Exception as code_err:
                    print(f"⚠️ [NIKO Brain] Error en paso 2 de generación de código: {code_err}")

            # --- MANEJO DE HERRAMIENTAS DE GITHUB ---
            github_result = None
            if action_type == "github_search" and target:
                github_result = self.github.search_repositories(target)
            elif action_type == "github_user_repos" and target:
                github_result = self.github.get_user_repos(target)
            elif action_type == "github_create" and target:
                github_result = self.github.create_repository(target, description="Creado mediante NIKO Assistant")

            if github_result:
                prompt_gh = (
                    f"El usuario dijo: '{user_input}'.\n"
                    f"Información obtenida de GitHub:\n{github_result}\n\n"
                    f"Responde manteniendo tu personalidad y estado '{self.current_mood}' de forma muy concisa."
                )
                second_res = ollama.chat(
                    model=self.local_model,
                    messages=[
                        {"role": "system", "content": context_prompt},
                        {"role": "user", "content": prompt_gh}
                    ],
                    format="json"
                )
                result = self._clean_and_parse_json(second_res['message']['content'])

            # --- BÚSQUEDA WEB ---
            elif action_type == "web_search" and target:
                search_results = self.web_search.search_web(target)
                search_prompt = (
                    f"El usuario preguntó: '{user_input}'.\n"
                    f"Resultados web:\n{search_results}\n\n"
                    f"Responde manteniendo tu humor '{self.current_mood}' de forma concisa."
                )
                second_response = ollama.chat(
                    model=self.local_model,
                    messages=[
                        {"role": "system", "content": context_prompt},
                        {"role": "user", "content": search_prompt}
                    ],
                    format="json"
                )
                result = self._clean_and_parse_json(second_response['message']['content'])

            # ---------------------------------------------------------
            # SANITIZACIÓN DE MEMORIA: Guardar conversación en SQLite y Vectorial
            # ---------------------------------------------------------
            speech_response = str(result.get("speech") or "...")
            if not user_input.startswith("[SISTEMA"):
                
                # 1. Guardar lo que dijo el usuario
                self.memory.save_message("user", user_input)
                
                # 2. Guardado limpio para evitar la "contaminación de rol"
                if action_type == "write_notepad":
                    safe_memory = f"Generé el código solicitado para '{target}' y lo abrí en tu escritorio."
                    self.memory.save_message("niko", safe_memory)
                elif action_type == "set_alarm":
                    safe_memory = f"Programé la alarma solicitada para las '{target}'."
                    self.memory.save_message("niko", safe_memory)
                else:
                    self.memory.save_message("niko", speech_response)

                # 3. Guardado en Memoria Vectorial (ChromaDB)
                trigger_phrases = ["recuerda que", "guarda que", "no olvides"]
                if any(phrase in user_input.lower() for phrase in trigger_phrases):
                    if action_type not in ["write_notepad", "set_alarm"]:
                        self.vector_memory.add_memory(user_input)

            return result

        except Exception as local_err:
            print(f"❌ [NIKO Brain] Error: {local_err}")
            traceback.print_exc()
            return {
                "speech": "Se me cruzaron los cables un segundo.",
                "look_mode": "distracted",
                "action": {"type": "none", "target": ""},
                "state": "alert"
            }
