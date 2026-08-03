import uuid
import chromadb

class NikoVectorMemory:
    def __init__(self, persist_directory="chroma_db"):
        # Inicializa una base de datos vectorial local en disco
        self.client = chromadb.PersistentClient(path=persist_directory)
        # Crear o cargar la colección de recuerdos de NIKO
        self.collection = self.client.get_or_create_collection(name="niko_memories")

    def add_memory(self, text: str, category: str = "general"):
        """Guarda un texto/hecho importante como vector en la base local"""
        if not text.strip():
            return
        
        # Generar un ID único (evita colisiones si en el futuro se borran recuerdos puntuales)
        memory_id = f"mem_{uuid.uuid4().hex}"
        
        self.collection.add(
            documents=[text],
            metadatas=[{"category": category}],
            ids=[memory_id]
        )
        print(f"🧠 [ChromaDB] Recuerdo guardado a largo plazo: '{text}'")

    def search_relevant_memories(self, query: str, limit: int = 3) -> list:
        """Busca recuerdos que se relacionen semánticamente con la consulta"""
        if self.collection.count() == 0:
            return []

        results = self.collection.query(
            query_texts=[query],
            n_results=min(limit, self.collection.count())
        )
        
        # Retorna la lista de textos encontrados
        documents = results.get("documents", [[]])[0]
        return documents

    def reset_memory(self):
        """Elimina todos los recuerdos guardados en la memoria vectorial y recrea la colección vacía."""
        try:
            self.client.delete_collection(name="niko_memories")
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name="niko_memories")