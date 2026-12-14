from datetime import datetime

from asistente.marcadores import extraer
from asistente.recordatorios import Recordatorios


def test_extrae_y_limpia():
    texto = ('Hecho.\n[RECORDAR:{"when":"2026-12-15T09:00","msg":"llamar al taller"}]\n'
             '[GUARDAR:{"path":"00 - Captura/x.md","content":"idea","mode":"create"}]\n'
             '[GUARDAR:{roto}]')
    limpio, rec, guar = extraer(texto)
    assert limpio == "Hecho."
    assert rec == [{"when": "2026-12-15T09:00", "msg": "llamar al taller"}]
    assert guar[0]["path"] == "00 - Captura/x.md"


def test_recordatorios(tmp_path):
    r = Recordatorios(tmp_path / "r.json")
    r.añadir(datetime(2026, 12, 15, 9), "taller")
    r.añadir(datetime(2026, 12, 20, 9), "dentista")
    vencidos = r.vencidos(ahora=datetime(2026, 12, 16))
    assert [x["msg"] for x in vencidos] == ["taller"]
    r.marcar_enviado(vencidos[0])
    assert [x["msg"] for x in r.pendientes()] == ["dentista"]
    assert r.vencidos(ahora=datetime(2026, 12, 16)) == []
