"""Recordatorios guardados en un JSON local."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


class Recordatorios:
    def __init__(self, fichero: Path):
        self.fichero = Path(fichero)

    def todos(self) -> list[dict]:
        try:
            return json.loads(self.fichero.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _guardar(self, lista: list[dict]) -> None:
        self.fichero.write_text(json.dumps(lista, ensure_ascii=False, indent=2), encoding="utf-8")

    def añadir(self, cuando: datetime, mensaje: str) -> None:
        lista = self.todos()
        lista.append({"when": cuando.isoformat(timespec="minutes"), "msg": mensaje, "sent": False})
        self._guardar(lista)

    def pendientes(self) -> list[dict]:
        return sorted((r for r in self.todos() if not r.get("sent")), key=lambda r: r["when"])

    def vencidos(self, ahora: datetime | None = None) -> list[dict]:
        """Los que toca enviar. Se marcan como enviados con marcar_enviado(), tras enviarlos."""
        ahora = ahora or datetime.now()
        return [r for r in self.pendientes() if datetime.fromisoformat(r["when"]) <= ahora]

    def marcar_enviado(self, recordatorio: dict) -> None:
        lista = self.todos()
        for r in lista:
            if r["when"] == recordatorio["when"] and r["msg"] == recordatorio["msg"] and not r.get("sent"):
                r["sent"] = True
                break
        self._guardar(lista)
