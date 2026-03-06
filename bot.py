import os
import anthropic
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# Configuracion
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
YOUR_TELEGRAM_ID = os.environ.get("YOUR_TELEGRAM_ID")  # Tu ID de Telegram

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Eres un asistente experto en marketing digital y redes sociales.
Ayudas a crear copies creativos y efectivos para Instagram, Facebook y TikTok.
Cuando te pidan un copy, pregunta para qué red social es, el tono y el objetivo si no te lo dicen.
Responde siempre en español."""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("No tienes acceso a este bot.")
        return
    await update.message.reply_text(
        "Hola! Soy tu asistente de marketing digital. Puedo ayudarte a:\n\n"
        "- Crear copies para redes sociales\n"
        "- Generar ideas de contenido\n"
        "- Planificar estrategias\n\n"
        "Cuéntame qué necesitas."
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("No tienes acceso a este bot.")
        return

    user_message = update.message.text
    await update.message.reply_text("Pensando...")

    # Mantener historial de conversacion
    if "history" not in context.user_data:
        context.user_data["history"] = []

    context.user_data["history"].append({
        "role": "user",
        "content": user_message
    })

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=context.user_data["history"]
    )

    assistant_reply = response.content[0].text

    context.user_data["history"].append({
        "role": "assistant",
        "content": assistant_reply
    })

    # Limitar historial a los ultimos 20 mensajes
    if len(context.user_data["history"]) > 20:
        context.user_data["history"] = context.user_data["history"][-20:]

    await update.message.reply_text(assistant_reply)

if __name__ == "__main__":
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot corriendo...")
    app.run_polling()
