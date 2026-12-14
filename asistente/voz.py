"""Voz con ElevenLabs: voz → texto (Scribe) y texto → voz.

Llamadas HTTP directas a la API pública:
  POST /v1/speech-to-text            (multipart: model_id, file)
  POST /v1/text-to-speech/{voice_id} (JSON: text, model_id)
"""
from __future__ import annotations

import httpx

BASE = "https://api.elevenlabs.io"


class VozElevenLabs:
    def __init__(self, api_key: str, voice_id: str, modelo_tts: str = "eleven_multilingual_v2",
                 modelo_stt: str = "scribe_v2", cliente: httpx.Client | None = None):
        if not api_key:
            raise ValueError("Falta ELEVENLABS_API_KEY")
        self.voice_id, self.modelo_tts, self.modelo_stt = voice_id, modelo_tts, modelo_stt
        self.http = cliente or httpx.Client(base_url=BASE, timeout=60)
        self.cabeceras = {"xi-api-key": api_key}

    def transcribir(self, audio: bytes, nombre: str = "pregunta.webm", idioma: str | None = "es") -> str:
        datos = {"model_id": self.modelo_stt}
        if idioma:
            datos["language_code"] = idioma
        r = self.http.post("/v1/speech-to-text", headers=self.cabeceras, data=datos,
                           files={"file": (nombre, audio)})
        r.raise_for_status()
        return r.json().get("text", "").strip()

    def hablar(self, texto: str) -> bytes:
        r = self.http.post(f"/v1/text-to-speech/{self.voice_id}", headers=self.cabeceras,
                           params={"output_format": "mp3_44100_128"},
                           json={"text": texto, "model_id": self.modelo_tts})
        r.raise_for_status()
        return r.content
