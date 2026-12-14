from types import SimpleNamespace

from asistente.bot import Asistente
from asistente.cerebro import sistema
from conftest import ClaudeFalso


def test_el_prompt_incluye_rol_notas_fijas_y_notas_encontradas(cfg):
    a = Asistente(cfg, cliente=ClaudeFalso())
    prompt, fuentes = sistema(cfg, "proyecto", "¿qué dijeron los clientes piloto de la demo?", a.indice.get())
    assert "responsable de producto" in prompt                      # rol desde la nota de Obsidian
    assert "Hablas con Alex" in prompt                              # contexto compartido
    assert "NOTAS FIJAS" in prompt and "Prototipo funcionando" in prompt
    assert "Clientes piloto" in fuentes                             # encontrada por el índice


def test_un_turno_completo_guarda_recuerda_y_apunta_en_el_diario(cfg):
    claude = ClaudeFalso('Apuntado [[Finanzas]].\n'
                         '[GUARDAR:{"path":"30 - Personal/Finanzas.md","content":"| 2026-12-14 | Café | -2 € |","mode":"append"}]\n'
                         '[RECORDAR:{"when":"2026-12-31T10:00","msg":"cerrar el mes"}]\n'
                         '[GUARDAR:{"path":"../../fuera.md","content":"x"}]')
    a = Asistente(cfg, cliente=claude)
    r = a.procesar(42, "finanzas", "he gastado 2 euros en un café")
    assert r.startswith("Apuntado [[Finanzas]].")
    assert "💾 Guardado en 30 - Personal/Finanzas.md" in r and "⏰" in r
    assert "Café" in (cfg.boveda / "30 - Personal" / "Finanzas.md").read_text(encoding="utf-8")
    assert not (cfg.boveda.parent.parent / "fuera.md").exists()
    assert a.recordatorios.pendientes()[0]["msg"] == "cerrar el mes"
    diarios = list((cfg.boveda / "40 - Diario").glob("*.md"))
    assert any("café" in d.read_text(encoding="utf-8") for d in diarios)


def test_si_claude_falla_el_bot_no_se_cae(cfg):
    class Roto:
        messages = SimpleNamespace(create=lambda **kw: (_ for _ in ()).throw(RuntimeError("sin red")))
    a = Asistente(cfg, cliente=Roto())
    assert "No he podido conectar" in a.procesar(42, "os", "hola")
    assert a.sesiones[42]["mensajes"] == []


def test_solo_responde_a_su_dueno(cfg):
    a = Asistente(cfg, cliente=ClaudeFalso())
    upd = lambda uid: SimpleNamespace(effective_user=SimpleNamespace(id=uid))
    assert a.permitido(upd(42)) and not a.permitido(upd(7))
    cfg.usuario_permitido = 0
    assert not a.permitido(upd(42))
