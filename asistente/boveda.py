"""Lectura de una bóveda de Obsidian: notas, etiquetas y enlaces [[...]].

Cada nota se trocea por sus encabezados para que la búsqueda devuelva el
fragmento justo y no la nota entera.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ENLACE = re.compile(r"!?\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
ETIQUETA = re.compile(r"(?<![\w/#])#([\wáéíóúñü/-]+)", re.IGNORECASE)
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
CARPETAS_IGNORADAS = {".obsidian", ".trash", ".git"}


@dataclass
class Fragmento:
    nota: str            # título de la nota (nombre del fichero sin .md)
    seccion: str         # encabezado bajo el que está ("" = antes del primero)
    texto: str


@dataclass
class Nota:
    titulo: str
    ruta: str                                   # relativa a la raíz de la bóveda
    texto: str
    etiquetas: set[str] = field(default_factory=set)
    enlaces: set[str] = field(default_factory=set)   # títulos a los que enlaza
    fragmentos: list[Fragmento] = field(default_factory=list)


def _quitar_frontmatter(texto: str) -> tuple[str, set[str]]:
    """Devuelve el cuerpo y las etiquetas declaradas en el frontmatter (tags: [a, b] o lista)."""
    m = FRONTMATTER.match(texto)
    if not m:
        return texto, set()
    cabecera, cuerpo = m.group(1), texto[m.end():]
    etiquetas: set[str] = set()
    bloque = re.search(r"^tags:\s*(.*?)(?=^\w+:|\Z)", cabecera, flags=re.MULTILINE | re.DOTALL)
    if bloque:
        etiquetas = {t.strip(" -'\"#").lower() for t in re.split(r"[,\n\[\]]", bloque.group(1)) if t.strip(" -'\"#")}
    return cuerpo, etiquetas


def _trocear(titulo: str, cuerpo: str) -> list[Fragmento]:
    fragmentos, seccion, lineas = [], "", []

    def cerrar():
        texto = "\n".join(lineas).strip()
        if texto:
            fragmentos.append(Fragmento(titulo, seccion, texto))

    for linea in cuerpo.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)", linea)
        if m:
            cerrar()
            seccion, lineas = m.group(1).strip(), []
        else:
            lineas.append(linea)
    cerrar()
    return fragmentos or [Fragmento(titulo, "", cuerpo.strip())]


def leer_nota(ruta: Path, raiz: Path) -> Nota:
    bruto = ruta.read_text(encoding="utf-8", errors="replace")
    cuerpo, etiquetas = _quitar_frontmatter(bruto)
    titulo = ruta.stem
    etiquetas |= {e.lower() for e in ETIQUETA.findall(cuerpo)}
    enlaces = {e.strip() for e in ENLACE.findall(cuerpo)} - {titulo}
    return Nota(titulo=titulo, ruta=str(ruta.relative_to(raiz)), texto=cuerpo,
                etiquetas=etiquetas, enlaces=enlaces, fragmentos=_trocear(titulo, cuerpo))


def leer_boveda(raiz: str | Path) -> dict[str, Nota]:
    raiz = Path(raiz)
    if not raiz.is_dir():
        raise FileNotFoundError(f"No existe la bóveda: {raiz}")
    notas = {}
    for ruta in sorted(raiz.rglob("*.md")):
        if CARPETAS_IGNORADAS & set(ruta.relative_to(raiz).parts):
            continue
        nota = leer_nota(ruta, raiz)
        notas[nota.titulo] = nota
    return notas
