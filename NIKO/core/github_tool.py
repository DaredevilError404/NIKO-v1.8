import os
import urllib.parse
import requests

class NikoGitHub:
    def __init__(self, token_env_var="GITHUB_TOKEN"):
        # Intenta obtener el token de las variables de entorno de Windows si existe
        self.token = os.getenv(token_env_var, "")
        self.api_base = "https://api.github.com"

    def _get_headers(self) -> dict:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Niko-AI-Assistant"
        }
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        return headers

    def search_repositories(self, query: str, limit: int = 3) -> str:
        """Busca repositorios públicos en GitHub."""
        try:
            url = f"{self.api_base}/search/repositories?q={urllib.parse.quote(query)}&per_page={limit}"
            res = requests.get(url, headers=self._get_headers(), timeout=5)
            
            if res.status_code == 200:
                data = res.json()
                items = data.get("items", [])
                if not items:
                    return f"No se encontraron repositorios en GitHub para '{query}'."
                
                results = []
                for item in items:
                    results.append(
                        f"• [{item['full_name']}]: {item.get('description', 'Sin descripción')} "
                        f"(⭐ {item['stargazers_count']}) - {item['html_url']}"
                    )
                return "\n".join(results)
            return f"Error en la API de GitHub (Código {res.status_code})."
        except Exception as e:
            return f"Error de conexión con GitHub: {e}"

    def get_user_repos(self, username: str, limit: int = 5) -> str:
        """Obtiene los repositorios públicos de un usuario específico."""
        try:
            url = f"{self.api_base}/users/{username}/repos?sort=updated&per_page={limit}"
            res = requests.get(url, headers=self._get_headers(), timeout=5)
            
            if res.status_code == 200:
                repos = res.json()
                if not repos:
                    return f"El usuario '{username}' no tiene repositorios públicos."
                
                results = [f"Repositorios más recientes de {username}:"]
                for r in repos:
                    results.append(f"• {r['name']} ({r.get('language', 'Sin lenguaje')}) - {r['html_url']}")
                return "\n".join(results)
            return f"No se pudo encontrar al usuario '{username}' en GitHub."
        except Exception as e:
            return f"Error al consultar usuario en GitHub: {e}"

    def create_repository(self, name: str, description: str = "", private: bool = False) -> str:
        """Crea un nuevo repositorio en la cuenta del usuario autenticado."""
        if not self.token:
            return "Error: No hay un token de GitHub configurado. Agrega 'GITHUB_TOKEN' en tus variables de entorno."
        
        try:
            url = f"{self.api_base}/user/repos"
            payload = {
                "name": name,
                "description": description,
                "private": private
            }
            res = requests.post(url, headers=self._get_headers(), json=payload, timeout=5)
            if res.status_code == 201:
                data = res.json()
                return f"¡Repositorio '{name}' creado exitosamente! Link: {data.get('html_url')}"
            else:
                msg = res.json().get('message', 'Error desconocido')
                return f"No se pudo crear el repositorio ({res.status_code}): {msg}"
        except Exception as e:
            return f"Error al intentar crear repositorio: {e}"