"""Configuración: claves en .env y agentes en agentes.toml (los dos fuera de Git)."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]


@dataclass
class Agente:
    clave: str                         # comando de Telegram: /clave
    nombre: str
    rol: str = ""                      # instrucciones; si está vacío se leen de la nota de agentes
    contexto: list[str] = field(default_factory=list)   # rutas o patrones glob dentro de la bóveda
    ultimas: int = 3                   # para patrones glob: cuántos ficheros recientes leer
    mensaje_inicial: str = "Hola."
    seccion_rol: str | None = None     # encabezado de su rol en la nota de agentes, si no es «## clave»


@dataclass
class Config:
    telegram_token: str
    usuario_permitido: int
    boveda: Path
    modelo: str
    agentes: dict[str, Agente]
    agente_por_defecto: str
    nota_agentes: str | None           # nota de la bóveda con los roles (para editarlos desde Obsidian)
    seccion_compartida: str            # encabezado del contexto común a todos los agentes
    carpeta_diario: str
    rutas_guardado: dict[str, str]     # tipo → ruta sugerida al modelo
    elevenlabs_key: str | None
    elevenlabs_voz: str
    responder_con_voz: bool
    fichero_recordatorios: Path


def cargar(ruta_toml: Path | None = None) -> Config:
    load_dotenv(RAIZ / ".env")
    ruta_toml = ruta_toml or Path(os.getenv("AGENTES", RAIZ / "agentes.toml"))
    if not ruta_toml.exists():
        ruta_toml = RAIZ / "agentes.example.toml"
    with open(ruta_toml, "rb") as f:
        t = tomllib.load(f)

    agentes = {a["clave"]: Agente(**a) for a in t.get("agentes", [])}
    if not agentes:
        raise ValueError(f"{ruta_toml} no define ningún agente")
    general = t.get("general", {})
    por_defecto = general.get("agente_por_defecto", next(iter(agentes)))

    usuario = os.getenv("TELEGRAM_USER_ID", "").strip()
    return Config(
        telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        usuario_permitido=int(usuario) if usuario.isdigit() else 0,
        boveda=Path(os.getenv("VAULT_PATH") or RAIZ / "boveda-ejemplo"),
        modelo=os.getenv("MODELO_CLAUDE", general.get("modelo", "claude-sonnet-5-5")),
        agentes=agentes,
        agente_por_defecto=por_defecto,
        nota_agentes=general.get("nota_agentes"),
        seccion_compartida=general.get("seccion_compartida", "compartido"),
        carpeta_diario=general.get("carpeta_diario", "40 - Diario"),
        rutas_guardado=t.get("rutas_guardado", {}),
        elevenlabs_key=os.getenv("ELEVENLABS_API_KEY") or None,
        elevenlabs_voz=os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"),
        responder_con_voz=general.get("responder_con_voz", True),
        fichero_recordatorios=RAIZ / "recordatorios.json",
    )
