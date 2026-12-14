"""Índice de la bóveda: búsqueda por palabras (BM25) + el grafo de enlaces de Obsidian.

1. BM25 encuentra los fragmentos que mejor casan con la pregunta.
2. El grafo amplía la búsqueda: las notas enlazadas (en los dos sentidos) con
   las mejores reciben una parte de su puntuación, como cuando sigues los
   enlaces en la vista de grafo. Así, preguntar por un fallo del variador
   también trae la nota del motor al que alimenta, aunque no use las mismas palabras.
Todo es local y gratis: no hace falta ningún modelo de embeddings.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

from .boveda import Fragmento, Nota

PALABRAS_VACIAS = set("""
a al algo como con cual cuando de del desde donde el ella en entre es esa ese eso esta este esto ha hay la las le lo los
mas me mi mis muy no o para pero por que se si sin sobre su sus te tiene tu un una unas uno unos y ya the of and to in is
""".split())


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def tokens(texto: str) -> list[str]:
    salida = []
    for p in re.findall(r"[a-z0-9]+", normalizar(texto)):
        if p in PALABRAS_VACIAS or len(p) < 2:
            continue
        # Plurales sencillos del español: "rodamientos" → "rodamiento", "motores" → "motor"
        if len(p) > 4 and p.endswith("es") and not p.endswith("ies"):
            p = p[:-2] if p[-3] in "rlnd" else p[:-1]
        elif len(p) > 3 and p.endswith("s"):
            p = p[:-1]
        salida.append(p)
    return salida


@dataclass
class Resultado:
    fragmento: Fragmento
    puntuacion: float
    via: str | None = None      # None = encontrado directamente; si no, la nota desde la que se llegó


class Indice:
    K1, B = 1.5, 0.75
    PESO_GRAFO = 0.35            # cuánto de su puntuación pasa una nota a sus vecinas

    def __init__(self, notas: dict[str, Nota]):
        self.notas = notas
        self.fragmentos: list[Fragmento] = [f for n in notas.values() for f in n.fragmentos]
        self._pos = {id(f): i for i, f in enumerate(self.fragmentos)}
        # el título y la sección cuentan: "Compresor de tornillo" es la mejor pista de qué trata la nota
        self._docs = [tokens(f"{f.nota} {f.nota} {f.seccion} {f.texto}") for f in self.fragmentos]
        self._tf = [Counter(d) for d in self._docs]
        self._long_media = sum(map(len, self._docs)) / max(len(self._docs), 1)
        df = Counter(t for d in self._docs for t in set(d))
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        # grafo no dirigido entre notas existentes (enlaces + enlaces entrantes)
        self.vecinos: dict[str, set[str]] = defaultdict(set)
        for nota in notas.values():
            for destino in nota.enlaces:
                if destino in notas:
                    self.vecinos[nota.titulo].add(destino)
                    self.vecinos[destino].add(nota.titulo)

    def _bm25(self, consulta: list[str], i: int) -> float:
        tf, largo = self._tf[i], len(self._docs[i])
        s = 0.0
        for t in consulta:
            if t in tf:
                f = tf[t]
                s += self._idf[t] * f * (self.K1 + 1) / (f + self.K1 * (1 - self.B + self.B * largo / self._long_media))
        return s

    def buscar(self, pregunta: str, k: int = 5) -> list[Resultado]:
        consulta = tokens(pregunta)
        if not consulta or not self.fragmentos:
            return []
        directos = [(self._bm25(consulta, i), i) for i in range(len(self.fragmentos))]
        directos = [(s, i) for s, i in directos if s > 0]
        directos.sort(reverse=True)
        if not directos:
            return []

        mejor_por_nota: dict[str, float] = {}
        for s, i in directos:
            nota = self.fragmentos[i].nota
            mejor_por_nota[nota] = max(mejor_por_nota.get(nota, 0.0), s)

        resultados = [Resultado(self.fragmentos[i], s) for s, i in directos[: k * 2]]
        vistos = {id(r.fragmento) for r in resultados}

        # Expansión por el grafo: las vecinas de las notas mejor puntuadas
        for origen, s in sorted(mejor_por_nota.items(), key=lambda x: -x[1])[:3]:
            for vecina in self.vecinos.get(origen, ()):
                if vecina in mejor_por_nota:      # ya aparece por sí misma
                    continue
                frags = self.notas[vecina].fragmentos
                if not frags:
                    continue
                # el fragmento de la vecina que mejor casa con la pregunta (o el primero)
                idx = [self._pos[id(f)] for f in frags]
                elegido = max(idx, key=lambda i: self._bm25(consulta, i))
                f = self.fragmentos[elegido]
                if id(f) in vistos:
                    continue
                vistos.add(id(f))
                resultados.append(Resultado(f, s * self.PESO_GRAFO, via=origen))

        resultados.sort(key=lambda r: -r.puntuacion)
        return resultados[:k]

    def grafo(self) -> dict:
        """Nodos y aristas para dibujar la red en el frontend."""
        nodos = [{"id": t, "enlaces": len(self.vecinos.get(t, ()))} for t in sorted(self.notas)]
        aristas = sorted({tuple(sorted((a, b))) for a, bs in self.vecinos.items() for b in bs})
        return {"nodos": nodos, "aristas": [{"a": a, "b": b} for a, b in aristas]}
