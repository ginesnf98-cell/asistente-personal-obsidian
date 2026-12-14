"""Lectura y escritura en la bóveda de Obsidian, siempre dentro de ella."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .config import Agente


class RutaNoPermitida(ValueError):
    pass


def ruta_segura(boveda: Path, relativa: str) -> Path:
    """Resuelve una ruta que propone el modelo y comprueba que queda dentro de la bóveda.

    Bloquea «../», rutas absolutas y ficheros que no sean notas .md.
    """
    destino = (boveda / relativa).resolve()
    if not destino.is_relative_to(boveda.resolve()):
        raise RutaNoPermitida(f"Fuera de la bóveda: {relativa}")
    if destino.suffix.lower() != ".md":
        raise RutaNoPermitida(f"Solo se escriben notas .md: {relativa}")
    if any(p.startswith(".") for p in destino.relative_to(boveda.resolve()).parts):
        raise RutaNoPermitida(f"Carpeta oculta (p. ej. .obsidian): {relativa}")
    return destino


def leer(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def escribir(boveda: Path, relativa: str, contenido: str, modo: str = "append") -> Path:
    destino = ruta_segura(boveda, relativa)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if modo == "append" and destino.exists():
        contenido = leer(destino).rstrip("\n") + "\n\n" + contenido
    elif modo == "create" and destino.exists():
        # nunca machacar una nota: se crea una copia con la hora
        destino = destino.with_name(f"{destino.stem} {datetime.now():%H%M%S}.md")
    destino.write_text(contenido.rstrip("\n") + "\n", encoding="utf-8")
    return destino


def contexto_agente(boveda: Path, agente: Agente) -> str:
    """Las notas fijas de cada agente (estado de un proyecto, finanzas, últimos diarios...)."""
    partes = []
    for patron in agente.contexto:
        if any(c in patron for c in "*?["):
            ficheros = sorted(boveda.glob(patron), reverse=True)[: agente.ultimas]
        else:
            ficheros = [boveda / patron]
        for f in ficheros:
            texto = leer(f)
            if texto and f.resolve().is_relative_to(boveda.resolve()):
                partes.append(f"=== {f.relative_to(boveda).as_posix()} ===\n{texto}")
    return "\n\n".join(partes)


def secciones_de_nota(boveda: Path, nota: str | None) -> dict[str, str]:
    """Secciones «## Encabezado» seguidas de un bloque de código → {encabezado en minúsculas: bloque}."""
    if not nota:
        return {}
    texto = leer(boveda / nota)
    return {m.group(1).strip().lower(): m.group(2).strip()
            for m in re.finditer(r"^##\s+([^\n]+)\n```[^\n]*\n(.*?)```", texto, re.MULTILINE | re.DOTALL)}


def buscar_seccion(secciones: dict[str, str], *candidatos: str | None) -> str:
    """Primera sección cuyo encabezado es (o empieza por) alguno de los candidatos."""
    for c in filter(None, candidatos):
        c = c.lower()
        for encabezado, bloque in secciones.items():
            if encabezado == c or encabezado.startswith(c):
                return bloque
    return ""


def roles_desde_nota(boveda: Path, nota: str | None) -> dict[str, str]:
    """Atajo: {primera palabra del encabezado: bloque}. Sirve para el formato «## clave»."""
    return {enc.split()[0]: bloque for enc, bloque in secciones_de_nota(boveda, nota).items()}


def apuntar_en_diario(boveda: Path, carpeta: str, agente: str, usuario: str, respuesta: str,
                      ahora: datetime | None = None) -> Path:
    ahora = ahora or datetime.now()
    rel = f"{carpeta}/{ahora:%Y-%m-%d}.md"
    destino = ruta_segura(boveda, rel)
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(f"---\ndate: {ahora:%Y-%m-%d}\ntags: [diario]\n---\n\n# {ahora:%Y-%m-%d}\n\n## Registro\n",
                           encoding="utf-8")
    entrada = f"\n### {ahora:%H:%M} · {agente}\n**Yo:** {usuario}\n**{agente}:** {respuesta}\n"
    destino.write_text(leer(destino) + entrada, encoding="utf-8")
    return destino
