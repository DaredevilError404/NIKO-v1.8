import asyncio
import edge_tts
import pygame
import os
import time
import threading
import queue

class NikoVoice:
    def __init__(self, voice_name: str = "es-MX-JorgeNeural"):
        self.voice_name = voice_name
        self.enabled = True

        # Inicializar Pygame mixer de forma segura solo si no está inicializado.
        # Si no hay dispositivo de audio disponible, no debe tumbar toda la app:
        # simplemente deshabilitamos la voz y NIKO sigue funcionando sin sonido.
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except Exception as e:
            print(f"⚠️ [NIKO Voice] No se pudo inicializar el audio, la voz quedará desactivada: {e}")
            self.enabled = False

        self.speech_queue = queue.Queue()
        self.worker_thread = threading.Thread(target=self._process_queue, daemon=True)
        self.worker_thread.start()

    def speak(self, text: str):
        """Encola el texto para reproducción secuencial sin congelar la UI."""
        if self.enabled and text and text.strip():
            self.speech_queue.put(text.strip())

    def clear(self):
        """Limpia la cola de respuestas y detiene la voz si NIKO está hablando."""
        with self.speech_queue.mutex:
            self.speech_queue.queue.clear()
        if self.enabled and pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()

    def _process_queue(self):
        """Hilo dedicado a procesar y reproducir los audios en orden sin colisiones."""
        while True:
            text = self.speech_queue.get()
            try:
                self._speak_text(text)
            except Exception as e:
                print(f"❌ Error procesando cola de voz: {e}")
            finally:
                self.speech_queue.task_done()

    def _speak_text(self, text: str):
        temp_filename = f"temp_response_{int(time.time() * 1000)}.mp3"
        try:
            # Generar audio con Edge-TTS
            asyncio.run(self._generate_audio(text, temp_filename))
            
            # Reproducir audio con Pygame
            if os.path.exists(temp_filename):
                pygame.mixer.music.load(temp_filename)
                pygame.mixer.music.play()
                
                clock = pygame.time.Clock()
                while pygame.mixer.music.get_busy():
                    clock.tick(10)
        except Exception as e:
            print(f"❌ Error al reproducir voz: {e}")
        finally:
            # Garantizar la liberación de Pygame y el borrado del archivo temporal
            try:
                if pygame.mixer.get_init():
                    pygame.mixer.music.unload()
                if os.path.exists(temp_filename):
                    os.remove(temp_filename)
            except Exception as cleanup_error:
                print(f"⚠️ Error al limpiar archivo temporal: {cleanup_error}")

    async def _generate_audio(self, text: str, output_file: str):
        communicate = edge_tts.Communicate(text, self.voice_name)
        await communicate.save(output_file)