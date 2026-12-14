from datetime import datetime

import pytest

from asistente import memoria


def test_no_se_escribe_fuera_de_la_boveda(cfg):
    for mala in ("../fuera.md", "/etc/passwd.md", "notas/../../x.md", "nota.py", ".obsidian/app.md"):
        with pytest.raises(memoria.RutaNoPermitida):
            memoria.escribir(cfg.boveda, mala, "x")


def test_append_y_create_no_machaca(cfg):
    p = memoria.escribir(cfg.boveda, "00 - Captura/idea.md", "uno", "append")
    memoria.escribir(cfg.boveda, "00 - Captura/idea.md", "dos", "append")
    assert p.read_text(encoding="utf-8") == "uno\n\ndos\n"
    otra = memoria.escribir(cfg.boveda, "00 - Captura/idea.md", "tres", "create")
    assert otra != p and p.read_text(encoding="utf-8").startswith("uno")


def test_contexto_del_agente_con_patrones(cfg):
    ctx = memoria.contexto_agente(cfg.boveda, cfg.agentes["diario"])
    assert "40 - Diario/2026-12-13.md" in ctx


def test_roles_editables_desde_obsidian(cfg):
    roles = memoria.roles_desde_nota(cfg.boveda, cfg.nota_agentes)
    assert {"compartido", "os", "proyecto", "diario", "finanzas"} <= roles.keys()
    assert "Alex" in roles["compartido"]


def test_diario(cfg):
    p = memoria.apuntar_en_diario(cfg.boveda, cfg.carpeta_diario, "OS", "hola", "buenas",
                                  ahora=datetime(2026, 12, 14, 10, 30))
    texto = p.read_text(encoding="utf-8")
    assert "# 2026-12-14" in texto and "### 10:30 · OS" in texto and "**Yo:** hola" in texto


def test_formato_antiguo_de_la_nota_de_agentes(tmp_path):
    (tmp_path / "A.md").write_text("## CONTEXTO COMPARTIDO\n```\nsoy yo\n```\n## AGENTE 1: Ginés OS\n```\nrol os\n```\n"
                                   "## AGENTE 2: Hilo\n```\nrol hilo\n```\n", encoding="utf-8")
    s = memoria.secciones_de_nota(tmp_path, "A.md")
    assert memoria.buscar_seccion(s, "CONTEXTO COMPARTIDO") == "soy yo"
    assert memoria.buscar_seccion(s, "AGENTE 2") == "rol hilo"
    assert memoria.buscar_seccion(s, None, "os") == ""
