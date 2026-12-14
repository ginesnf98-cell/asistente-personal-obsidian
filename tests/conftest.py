import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class ClaudeFalso:
    def __init__(self, *respuestas):
        self.respuestas, self.llamadas, self.messages = list(respuestas), [], self

    def create(self, **kw):
        self.llamadas.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.respuestas.pop(0))])


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    """Configuración de ejemplo apuntando a una copia temporal de la bóveda."""
    boveda = tmp_path / "boveda"
    shutil.copytree(ROOT / "boveda-ejemplo", boveda)
    for k in ("TELEGRAM_USER_ID", "VAULT_PATH", "ELEVENLABS_API_KEY", "AGENTES", "MODELO_CLAUDE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("TELEGRAM_USER_ID", "42")
    monkeypatch.setenv("VAULT_PATH", str(boveda))
    from asistente import config
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    c = config.cargar(ROOT / "agentes.example.toml")
    c.fichero_recordatorios = tmp_path / "recordatorios.json"
    return c
