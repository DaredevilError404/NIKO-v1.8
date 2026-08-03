import re


def apply_guardrails(user_input: str, result: dict) -> dict:
    """Aplica las reglas de seguridad (guardrails) sobre la respuesta cruda del modelo:
    evita acciones fantasma en saludos, intercepta correctamente los pedidos de alarma,
    y bloquea la generación de código sin una orden explícita.

    Devuelve el mismo dict `result` recibido, ya con result['action']['type']
    normalizado y corregido según estas reglas.
    """
    action = result.get("action")
    if not isinstance(action, dict):
        action = {}
        result["action"] = action

    action_type = str(action.get("type") or "none")
    target = str(action.get("target") or "").strip()

    # 1. Saludos casuales: Forzar acción 'none' y estado 'idle'
    casual_greetings = ["hola", "buenas", "que tal", "qué tal", "buenos dias", "buenas noches", "buenas tardes", "hey"]
    clean_input = re.sub(r'[^\w\s]', '', user_input.strip().lower())
    if clean_input in casual_greetings or any(clean_input.startswith(g) for g in casual_greetings if len(clean_input) < 20):
        if not any(tech_w in clean_input for tech_w in ["codigo", "código", "script", "crea", "haz", "escribe", "alarma"]):
            action_type = "none"
            result["action"] = {"type": "none", "target": "", "content": ""}
            result["state"] = "idle"

    # 2. Interceptor de Alarmas: Evitar que 'write_notepad' cree código
    alarm_keywords = ["alarma", "temporizador", "despiértame", "recuérdame a las", "pon una alarma"]
    if any(kw in user_input.lower() for kw in alarm_keywords):
        action_type = "set_alarm"
        time_match = re.search(r"\b(\d{1,2}:\d{2}(?:\s*[ap]\.?m\.?)?)\b", user_input, re.IGNORECASE)
        if time_match:
            target = time_match.group(1)
        result["action"] = {"type": "set_alarm", "target": target or user_input, "content": ""}

    # 3. Filtro de Preguntas sobre Programación (Solo abre Bloc de notas con ORDEN EXPLÍCITA)
    explicit_code_commands = [
        "escribe", "crea", "hazme", "genera", "programa un", 
        "dame un codigo", "dame un código", "haz un script", 
        "crea un script", "escribe un script", "haz un programa"
    ]
    user_has_explicit_command = any(cmd in user_input.lower() for cmd in explicit_code_commands)

    if action_type == "write_notepad" and not user_has_explicit_command:
        action_type = "none"
        result["action"] = {"type": "none", "target": "", "content": ""}
        result["state"] = "idle"

    # 4. Normalización de estado cuando no hay acción
    if action_type == "none":
        result["state"] = "idle"

    result["action"]["type"] = action_type
    return result
