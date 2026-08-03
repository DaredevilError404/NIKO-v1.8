try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS
import urllib.request
import urllib.parse
import json

class NikoSearch:
    def __init__(self):
        pass

    def _search_ddg(self, query: str, max_results: int = 3) -> str:
        """Búsqueda web general en DuckDuckGo."""
        try:
            results = []
            with DDGS() as ddgs:
                ddg_gen = ddgs.text(query, max_results=max_results)
                for r in ddg_gen:
                    results.append(f"• [Web]: {r['title']} - {r['body']}")
            return "\n".join(results)
        except Exception as e:
            return f"Error en DuckDuckGo: {e}"

    def _search_wikipedia(self, query: str) -> str:
        """Búsqueda directa en Wikipedia en español para datos conceptuales."""
        try:
            # Petición limpia a la API pública de Wikipedia ES
            url = f"https://es.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3) as response:
                data = json.loads(response.read().decode())
                search_hits = data.get('query', {}).get('search', [])
                if search_hits:
                    # Toma el primer resultado más relevante
                    first_hit = search_hits[0]
                    title = first_hit['title']
                    snippet = first_hit['snippet'].replace('<span class="searchmatch">', '').replace('</span>', '')
                    return f"• [Wikipedia]: {title} - {snippet}..."
        except Exception:
            pass
        return ""

    def search_web(self, query: str) -> str:
        """Consolida la búsqueda de múltiples fuentes (DuckDuckGo + Wikipedia)."""
        print(f"🔍 [NIKO Search] Analizando múltiples fuentes para: '{query}'...")
        
        # 1. Búsqueda en DuckDuckGo
        ddg_results = self._search_ddg(query, max_results=2)
        
        # 2. Búsqueda en Wikipedia (paralela/complementaria)
        wiki_results = self._search_wikipedia(query)

        # 3. Consolidación de datos
        combined = []
        if ddg_results:
            combined.append(ddg_results)
        if wiki_results:
            combined.append(wiki_results)

        if not combined:
            return "No se encontraron resultados relevantes en la web."

        return "\n".join(combined)