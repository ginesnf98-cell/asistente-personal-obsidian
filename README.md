<p align="center"><img src="docs/portada.png" width="100%" alt="Asistente personal con memoria en Obsidian: un chat en el móvil con notas de voz y la nota del diario donde se apunta"></p>

# Asistente personal con memoria en Obsidian

**Un bot de Telegram con varios agentes, cada uno con su papel, que leen y escriben en tu bóveda de Obsidian.** Le escribes o le mandas una nota de voz desde el móvil. Para cada mensaje busca en tus notas lo relevante, siguiendo los enlaces `[[...]]` como en la vista de grafo, responde con Claude, guarda lo importante en la nota que toca, apunta la conversación en tu diario y te avisa de lo que hayas dejado pendiente.

*English summary: a personal Telegram assistant with an Obsidian vault as long-term memory. Multiple configurable agents (roles editable from an Obsidian note), per-message retrieval over the vault (BM25 + wikilink graph expansion), Claude replies, vault writes and reminders through structured markers, a daily-note log, and ElevenLabs voice notes (speech-to-text in, optional audio reply). Owner-only access and sandboxed vault writes.*

## Qué hace

- **Agentes con papel propio.** Cada comando (`/os`, `/proyecto`, `/finanzas`…) es un agente con su rol y sus notas fijas: el estado de un proyecto, las finanzas o los tres últimos diarios. Los roles viven en una nota de Obsidian, así que los cambias desde Obsidian y el bot los usa en el siguiente mensaje.
- **Tus notas como memoria.** Además de sus notas fijas, en cada mensaje el bot busca en toda la bóveda las cinco secciones más relevantes. Usa BM25 en español y, después, el grafo de enlaces: si hablas de clientes, también trae la nota del proyecto con la que están enlazados.
- **Escribe en tu bóveda.** Claude puede pedir guardar (`[GUARDAR:{…}]`) o recordar (`[RECORDAR:{…}]`) con marcadores que el bot ejecuta y oculta. Cada conversación queda apuntada en la nota del día.
- **Notas de voz.** Mandas un audio por Telegram, ElevenLabs lo transcribe y el bot te contesta por escrito y con voz.
- **`/buscar`** enseña qué notas encuentra el índice, sin gastar en la API.

## Seguridad

- Solo responde a tu usuario de Telegram. Sin `TELEGRAM_USER_ID` configurado no arranca, para que nadie más pueda usarlo.
- Las rutas que propone el modelo se comprueban: solo notas `.md`, dentro de la bóveda y fuera de carpetas ocultas como `.obsidian`. `../` y las rutas absolutas se rechazan.
- El modo «create» nunca sobrescribe una nota existente: crea una copia con la hora.
- Si la API falla, el bot avisa y sigue en marcha.

## Puesta en marcha

Necesitas Python 3.11+, un bot de Telegram (créalo con @BotFather), tu id numérico de Telegram y una clave de Anthropic. La clave de ElevenLabs es opcional, para las notas de voz.

```bash
git clone https://github.com/ginesnf98-cell/asistente-personal-obsidian.git
cd asistente-personal-obsidian
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                    # claves y ruta a tu bóveda
cp agentes.example.toml agentes.toml    # tus agentes, sus notas y tus rutas

python -m asistente                     # o arrancar.bat en Windows, que lo reinicia si se cae
python -m pytest                        # 12 tests, sin red ni claves
```

`.env`, `agentes.toml` y `recordatorios.json` no se suben al repositorio.

## Configurar los agentes

En `agentes.toml`, cada agente tiene:

| Campo | Para qué |
|---|---|
| `clave` | El comando de Telegram (`/clave`) |
| `nombre` | Cómo firma en el diario |
| `contexto` | Notas fijas que siempre lee: rutas o patrones como `40 - Diario/*.md` |
| `ultimas` | Con patrones, cuántos ficheros recientes lee |
| `rol` o `seccion_rol` | Su papel, escrito aquí o tomado de la nota de agentes de la bóveda |

La nota de agentes (`_Sistema/Agentes.md` en el ejemplo) tiene una sección por agente con el rol en un bloque de código, más una sección común opcional. Mira `boveda-ejemplo/`.

## Estructura

| Fichero | Qué hace |
|---|---|
| `asistente/bot.py` | Telegram: comandos, texto, notas de voz y recordatorios |
| `asistente/cerebro.py` | Arma el contexto de cada mensaje y llama a Claude |
| `asistente/boveda.py`, `asistente/indice.py` | Lectura de la bóveda y búsqueda con grafo (compartido con [asistente-mantenimiento-voz](https://github.com/ginesnf98-cell/asistente-mantenimiento-voz)) |
| `asistente/memoria.py` | Lectura y escritura seguras en la bóveda, notas fijas y diario |
| `asistente/marcadores.py` | Extrae `[GUARDAR]` y `[RECORDAR]` de la respuesta |
| `asistente/recordatorios.py` | Recordatorios en un JSON local |
| `asistente/voz.py` | ElevenLabs: voz a texto y texto a voz |

## Historia

La primera versión era un único script con las rutas de mi bóveda escritas en el código. Esta versión separa la configuración, añade la búsqueda con grafo en cada mensaje y las notas de voz, cierra el acceso a terceros y limita dónde puede escribir el modelo.

## Autor

Ginés Navarro Falomir · [LinkedIn](https://www.linkedin.com/in/ginés-navarro-falomir-39b912292)
