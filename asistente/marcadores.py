"""Acciones que Claude pide con marcadores al final de su respuesta.

    [RECORDAR:{"when":"2026-12-15T09:00","msg":"llamar al taller"}]
    [GUARDAR:{"path":"00 - Captura/idea.md","content":"...","mode":"append"}]

Se quitan del texto antes de enseñárselo a la persona.
"""
from __future__ import annotations

import json
import re

MARCADOR = re.compile(r"\[(RECORDAR|GUARDAR):\s*(\{.*?\})\s*\]", re.DOTALL)


def extraer(texto: str) -> tuple[str, list[dict], list[dict]]:
    recordar, guardar = [], []
    for tipo, cuerpo in MARCADOR.findall(texto):
        try:
            datos = json.loads(cuerpo)
        except json.JSONDecodeError:
            continue
        if tipo == "RECORDAR" and {"when", "msg"} <= datos.keys():
            recordar.append(datos)
        elif tipo == "GUARDAR" and {"path", "content"} <= datos.keys():
            guardar.append(datos)
    limpio = MARCADOR.sub("", texto)
    return re.sub(r"\n{3,}", "\n\n", limpio).strip(), recordar, guardar
