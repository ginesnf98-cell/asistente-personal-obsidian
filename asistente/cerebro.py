"""Monta el contexto de cada mensaje y llama a Claude.

Contexto = rol del agente + sus notas fijas + las notas de la bóveda que el índice
(búsqueda + grafo de enlaces) encuentra para ESTE mensaje.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import marcadores, memoria
from .boveda import leer_boveda
from .config import Config
from .indice import Indice

INSTRUCCIONES = """
RECORDATORIOS: si queda algo con seguimiento pendiente, añade al final:
[RECORDAR:{{"when":"YYYY-MM-DDTHH:MM","msg":"texto"}}]
Fecha y hora actuales: {ahora}

GUARDAR EN LA BÓVEDA: para guardar algo importante, añade al final (puedes poner varios):
[GUARDAR:{{"path":"carpeta/nota.md","content":"texto","mode":"append"}}]
mode "append" añade al final de la nota; "create" crea una nota nueva.
{rutas}
Estos marcadores no se le muestran a la persona.

NOTAS DE LA BÓVEDA: más abajo van las notas que el buscador ha encontrado para este mensaje.
Si las usas, cítalas como [[Título]]. Si no cubren lo que te preguntan, dilo; no inventes.
"""


class IndiceVivo:
    """El índice se rehace solo si han pasado unos minutos: la bóveda cambia mientras hablas."""

    def __init__(self, boveda: Path, caduca_en: float = 300):
        self.boveda, self.caduca_en = boveda, caduca_en
        self._indice: Indice | None = None
        self._hecho = 0.0

    def get(self) -> Indice:
        if self._indice is None or time.monotonic() - self._hecho > self.caduca_en:
            self._indice = Indice(leer_boveda(self.boveda))
            self._hecho = time.monotonic()
        return self._indice

    def invalidar(self) -> None:
        self._indice = None


@dataclass
class Turno:
    respuesta: str
    recordatorios: list[dict] = field(default_factory=list)
    guardados: list[dict] = field(default_factory=list)
    fuentes: list[str] = field(default_factory=list)


def sistema(cfg: Config, clave_agente: str, mensaje: str, indice: Indice,
            ahora: datetime | None = None) -> tuple[str, list[str]]:
    agente = cfg.agentes[clave_agente]
    secciones = memoria.secciones_de_nota(cfg.boveda, cfg.nota_agentes)
    compartido = memoria.buscar_seccion(secciones, cfg.seccion_compartida)
    rol = (memoria.buscar_seccion(secciones, agente.seccion_rol, clave_agente) or agente.rol
           or f"Eres {agente.nombre}, un asistente personal.")

    rutas = "\n".join(f"- {tipo}: {ruta}" for tipo, ruta in cfg.rutas_guardado.items())
    if rutas:
        rutas = "Rutas habituales:\n" + rutas
    partes = []
    if compartido:
        partes.append(f"CONTEXTO COMPARTIDO:\n{compartido}")
    partes += [f"TU ROL:\n{rol}",
               INSTRUCCIONES.format(ahora=(ahora or datetime.now()).strftime("%Y-%m-%d %H:%M"), rutas=rutas)]

    fijo = memoria.contexto_agente(cfg.boveda, agente)
    if fijo:
        partes.append(f"NOTAS FIJAS DE TU ÁREA:\n{fijo}")

    encontrados = indice.buscar(mensaje, k=5)
    fuentes = []
    if encontrados:
        bloques = []
        for r in encontrados:
            f = r.fragmento
            via = f" (enlazada desde [[{r.via}]])" if r.via else ""
            bloques.append(f"[[{f.nota}]]{' › ' + f.seccion if f.seccion else ''}{via}\n{f.texto}")
            if f.nota not in fuentes:
                fuentes.append(f.nota)
        partes.append("NOTAS ENCONTRADAS PARA ESTE MENSAJE:\n\n" + "\n\n---\n\n".join(bloques))
    return "\n\n".join(partes), fuentes


def pensar(cfg: Config, cliente, clave_agente: str, historial: list[dict], indice: Indice) -> Turno:
    mensaje = historial[-1]["content"]
    prompt, fuentes = sistema(cfg, clave_agente, mensaje, indice)
    r = cliente.messages.create(model=cfg.modelo, max_tokens=1024, system=prompt, messages=historial[-12:])
    bruto = "".join(b.text for b in r.content if getattr(b, "type", "text") == "text")
    texto, recordar, guardar = marcadores.extraer(bruto)
    return Turno(texto, recordar, guardar, fuentes)
