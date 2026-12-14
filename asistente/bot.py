"""Bot de Telegram: varios agentes con su papel, memoria en Obsidian, recordatorios y voz.

Arranque:  python -m asistente
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta

import anthropic
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from . import memoria
from .cerebro import IndiceVivo, pensar
from .config import Config, cargar
from .recordatorios import Recordatorios
from .voz import VozElevenLabs

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
log = logging.getLogger("asistente")


class Asistente:
    def __init__(self, cfg: Config, cliente=None, voz=None):
        self.cfg = cfg
        self.cliente = cliente or anthropic.Anthropic()
        self.voz = voz or (VozElevenLabs(cfg.elevenlabs_key, cfg.elevenlabs_voz) if cfg.elevenlabs_key else None)
        self.indice = IndiceVivo(cfg.boveda)
        self.recordatorios = Recordatorios(cfg.fichero_recordatorios)
        self.sesiones: dict[int, dict] = {}

    # Solo responde a su dueño. Sin TELEGRAM_USER_ID configurado no responde a nadie.
    def permitido(self, update: Update) -> bool:
        return bool(self.cfg.usuario_permitido) and update.effective_user.id == self.cfg.usuario_permitido

    def procesar(self, usuario: int, agente: str, texto: str) -> str:
        """Lógica de un turno, sin Telegram (así se puede probar)."""
        sesion = self.sesiones.setdefault(usuario, {"agente": agente, "mensajes": []})
        if sesion["agente"] != agente:
            sesion.update(agente=agente, mensajes=[])
        sesion["mensajes"].append({"role": "user", "content": texto})

        try:
            turno = pensar(self.cfg, self.cliente, agente, sesion["mensajes"], self.indice.get())
        except Exception as e:  # la API puede fallar; el bot no debe caerse
            log.exception("Error con Claude")
            sesion["mensajes"].pop()
            return f"No he podido conectar con Claude ({type(e).__name__}). Prueba de nuevo."

        avisos = []
        for r in turno.recordatorios:
            try:
                cuando = datetime.fromisoformat(r["when"])
                self.recordatorios.añadir(cuando, r["msg"])
                avisos.append(f"⏰ Te lo recuerdo el {cuando:%d/%m a las %H:%M}.")
            except ValueError:
                log.warning("Recordatorio con fecha inválida: %s", r)
        for g in turno.guardados:
            try:
                destino = memoria.escribir(self.cfg.boveda, g["path"], g["content"], g.get("mode", "append"))
                avisos.append(f"💾 Guardado en {destino.relative_to(self.cfg.boveda).as_posix()}")
                self.indice.invalidar()
            except memoria.RutaNoPermitida as e:
                log.warning("Guardado rechazado: %s", e)

        respuesta = turno.respuesta + ("\n\n" + "\n".join(avisos) if avisos else "")
        sesion["mensajes"].append({"role": "assistant", "content": respuesta})
        nombre = self.cfg.agentes[agente].nombre
        memoria.apuntar_en_diario(self.cfg.boveda, self.cfg.carpeta_diario, nombre, texto, respuesta)
        return respuesta

    # ── Telegram ──────────────────────────────────────────────────────────────

    def _agente_actual(self, usuario: int) -> str:
        return self.sesiones.get(usuario, {}).get("agente", self.cfg.agente_por_defecto)

    async def _contestar(self, update: Update, agente: str, texto: str, con_voz: bool = False):
        await update.message.chat.send_action("typing")
        respuesta = self.procesar(update.effective_user.id, agente, texto)
        await update.message.reply_text(respuesta)
        if con_voz and self.voz and self.cfg.responder_con_voz:
            try:
                audio = self.voz.hablar(respuesta.split("\n\n⏰")[0].split("\n\n💾")[0])
                await update.message.reply_audio(audio, title=self.cfg.agentes[agente].nombre)
            except Exception:
                log.exception("Error generando la voz")

    def comando_agente(self, clave: str):
        async def manejar(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if self.permitido(update):
                texto = " ".join(context.args) or self.cfg.agentes[clave].mensaje_inicial
                await self._contestar(update, clave, texto)
        return manejar

    async def texto(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if self.permitido(update):
            await self._contestar(update, self._agente_actual(update.effective_user.id), update.message.text)

    async def nota_de_voz(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.permitido(update):
            return
        if not self.voz:
            await update.message.reply_text("Para notas de voz falta ELEVENLABS_API_KEY en .env.")
            return
        fichero = await update.message.voice.get_file()
        audio = bytes(await fichero.download_as_bytearray())
        texto = self.voz.transcribir(audio, "nota.ogg", idioma=None)
        if not texto:
            await update.message.reply_text("No he entendido el audio.")
            return
        await update.message.reply_text(f"🎙️ {texto}")
        await self._contestar(update, self._agente_actual(update.effective_user.id), texto, con_voz=True)

    async def buscar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.permitido(update):
            return
        consulta = " ".join(context.args)
        resultados = self.indice.get().buscar(consulta, k=6) if consulta else []
        if not resultados:
            await update.message.reply_text("Uso: /buscar <texto>. Sin resultados." if consulta else "Uso: /buscar <texto>")
            return
        lineas = [f"• {r.fragmento.nota}" + (f" › {r.fragmento.seccion}" if r.fragmento.seccion else "")
                  + (f"  (vía {r.via})" if r.via else "") for r in resultados]
        await update.message.reply_text("\n".join(lineas))

    async def recordar(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.permitido(update):
            return
        texto = " ".join(context.args)
        if not texto:
            await update.message.reply_text("Uso: /recordar mañana a las 9 llamar al taller")
            return
        try:
            r = self.cliente.messages.create(
                model=self.cfg.modelo, max_tokens=120,
                system=(f"Hoy es {datetime.now():%Y-%m-%d %H:%M}. Extrae fecha, hora y mensaje. Responde SOLO con JSON "
                        '{"when":"YYYY-MM-DDTHH:MM","msg":"texto"}. Si no hay hora, 09:00.'),
                messages=[{"role": "user", "content": texto}])
            datos = json.loads(r.content[0].text.strip())
            cuando, mensaje = datetime.fromisoformat(datos["when"]), datos["msg"]
        except Exception:
            cuando = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
            mensaje = texto
        self.recordatorios.añadir(cuando, mensaje)
        await update.message.reply_text(f"⏰ {mensaje}\n📅 {cuando:%d/%m/%Y a las %H:%M}")

    async def lista_recordatorios(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.permitido(update):
            return
        pendientes = self.recordatorios.pendientes()
        texto = "\n".join(f"⏰ {datetime.fromisoformat(r['when']):%d/%m %H:%M} · {r['msg']}" for r in pendientes)
        await update.message.reply_text(texto or "No tienes recordatorios pendientes.")

    async def reset(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if self.permitido(update):
            self.sesiones.pop(update.effective_user.id, None)
            await update.message.reply_text("Conversación reiniciada.")

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.permitido(update):
            return
        agentes = " ".join(f"/{c}" for c in self.cfg.agentes)
        await update.message.reply_text(
            f"Agentes: {agentes}\n\n/buscar <texto> · buscar en tus notas\n/recordar <mensaje> · /recordatorios\n"
            "/reset · nueva conversación\n\nPuedes escribir o mandar notas de voz. Todo queda en tu Obsidian.")

    async def enviar_recordatorios(self, context: ContextTypes.DEFAULT_TYPE):
        for r in self.recordatorios.vencidos():
            try:
                await context.bot.send_message(chat_id=self.cfg.usuario_permitido, text=f"🔔 {r['msg']}")
                self.recordatorios.marcar_enviado(r)
            except Exception:
                log.exception("No se pudo enviar el recordatorio")


def main() -> None:
    cfg = cargar()
    if not cfg.telegram_token:
        raise SystemExit("Falta TELEGRAM_BOT_TOKEN en .env")
    if not cfg.usuario_permitido:
        raise SystemExit("Falta TELEGRAM_USER_ID en .env: sin él el bot no responde a nadie")
    asistente = Asistente(cfg)
    app = Application.builder().token(cfg.telegram_token).build()
    for clave in cfg.agentes:
        app.add_handler(CommandHandler(clave, asistente.comando_agente(clave)))
    for nombre, funcion in [("start", asistente.start), ("buscar", asistente.buscar), ("recordar", asistente.recordar),
                            ("recordatorios", asistente.lista_recordatorios), ("reset", asistente.reset)]:
        app.add_handler(CommandHandler(nombre, funcion))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, asistente.texto))
    app.add_handler(MessageHandler(filters.VOICE, asistente.nota_de_voz))
    app.job_queue.run_repeating(asistente.enviar_recordatorios, interval=60, first=10)
    log.info("Bot en marcha. Bóveda: %s · %d agentes", cfg.boveda, len(cfg.agentes))
    app.run_polling(drop_pending_updates=True)
