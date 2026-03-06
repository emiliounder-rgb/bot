import os
import requests
import anthropic
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# Configuracion
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
YOUR_TELEGRAM_ID = os.environ.get("YOUR_TELEGRAM_ID")
META_PAGE_TOKEN = os.environ.get("META_PAGE_TOKEN")
META_PAGE_ID = os.environ.get("META_PAGE_ID")
META_IG_ID = os.environ.get("META_IG_ID")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

HORARIOS = ["7:00", "9:00", "14:00", "16:00", "19:00"]

SYSTEM_PROMPT = """Eres un asistente experto en marketing digital especializado en turismo.
Trabajas para una agencia que maneja las redes sociales de Opermundo, una mayorista de turismo.

El estilo de copy para Opermundo es:
- Usa emojis relevantes al destino y viajes
- Estructura: gancho emocional, descripcion del destino, detalles del paquete con emojis, incluye, salidas disponibles, cierre con llamada a accion
- Tono: inspirador, cercano, profesional
- Siempre menciona que es un programa organizado por Opermundo, mayorista de turismo
- Cierra con "Solicítalo en tu agencia de viajes de confianza"
- Incluye hashtags relevantes al final
- El copy debe ser para Instagram y Facebook

Cuando el usuario te mande informacion de un paquete turistico, genera el copy completo listo para publicar.
Responde siempre en español."""

def publicar_facebook(mensaje):
    url = f"https://graph.facebook.com/v19.0/{META_PAGE_ID}/feed"
    payload = {
        "message": mensaje,
        "access_token": META_PAGE_TOKEN
    }
    response = requests.post(url, data=payload)
    return response.json()

def publicar_instagram_con_imagen(imagen_url, caption):
    url_container = f"https://graph.facebook.com/v19.0/{META_IG_ID}/media"
    payload_container = {
        "image_url": imagen_url,
        "caption": caption,
        "access_token": META_PAGE_TOKEN
    }
    response = requests.post(url_container, data=payload_container)
    data = response.json()

    if "id" not in data:
        return data

    container_id = data["id"]

    url_publish = f"https://graph.facebook.com/v19.0/{META_IG_ID}/media_publish"
    payload_publish = {
        "creation_id": container_id,
        "access_token": META_PAGE_TOKEN
    }
    response2 = requests.post(url_publish, data=payload_publish)
    return response2.json()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("No tienes acceso a este bot.")
        return
    await update.message.reply_text(
        "Hola! Soy tu asistente de marketing para Opermundo.\n\n"
        "Puedo ayudarte a:\n"
        "- Generar copies para redes sociales\n"
        "- Publicar en Facebook directamente\n"
        "- Publicar en Instagram (con imagen)\n\n"
        "Mandame la info del paquete y creo el copy."
    )

async def publicar_comando(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id != YOUR_TELEGRAM_ID:
        return

    if "ultimo_copy" not in context.user_data:
        await update.message.reply_text("Primero genera un copy. Mandame la info del paquete.")
        return

    copy = context.user_data["ultimo_copy"]
    keyboard = [
        [InlineKeyboardButton("Facebook ahora", callback_data="pub_fb_ahora")],
        [InlineKeyboardButton("Instagram (necesita imagen)", callback_data="pub_ig_info")],
        [InlineKeyboardButton("Ver horarios", callback_data="pub_programar")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        f"Copy listo:\n\n{copy}\n\n¿Dónde publico?",
        reply_markup=reply_markup
    )

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "pub_menu":
        keyboard = [
            [InlineKeyboardButton("Facebook ahora", callback_data="pub_fb_ahora")],
            [InlineKeyboardButton("Instagram (necesita imagen)", callback_data="pub_ig_info")],
            [InlineKeyboardButton("Ver horarios", callback_data="pub_programar")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_reply_markup(reply_markup=reply_markup)

    elif query.data == "pub_fb_ahora":
        copy = context.user_data.get("ultimo_copy", "")
        resultado = publicar_facebook(copy)
        if "id" in resultado:
            await query.edit_message_text("Publicado en Facebook exitosamente!")
        else:
            await query.edit_message_text(f"Error al publicar en Facebook: {resultado}")

    elif query.data == "pub_ig_info":
        await query.edit_message_text(
            "Para publicar en Instagram necesito una imagen.\n"
            "Mandame la imagen aqui y la publico con el copy generado."
        )
        context.user_data["esperando_imagen_ig"] = True

    elif query.data == "pub_programar":
        horarios_texto = "\n".join([f"{i+1}. {h}" for i, h in enumerate(HORARIOS)])
        await query.edit_message_text(
            f"Horarios disponibles:\n\n{horarios_texto}\n\n"
            "Responde con el numero del horario que quieres."
        )
        context.user_data["esperando_horario"] = True

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id != YOUR_TELEGRAM_ID:
        return

    # Si manda una foto
    if update.message.photo:
        if context.user_data.get("esperando_imagen_ig"):
            foto = update.message.photo[-1]
            file = await context.bot.get_file(foto.file_id)
            imagen_url = file.file_path
            copy = context.user_data.get("ultimo_copy", update.message.caption or "")
            resultado = publicar_instagram_con_imagen(imagen_url, copy)
            if "id" in resultado:
                await update.message.reply_text("Publicado en Instagram exitosamente!")
            else:
                await update.message.reply_text(f"Error en Instagram: {resultado}")
            context.user_data["esperando_imagen_ig"] = False
        else:
            await update.message.reply_text(
                "Imagen recibida. Escribe /publicar para publicarla en Instagram con el ultimo copy."
            )
        return

    user_message = update.message.text

    # Si esta esperando numero de horario
    if context.user_data.get("esperando_horario"):
        try:
            idx = int(user_message) - 1
            horario = HORARIOS[idx]
            await update.message.reply_text(
                f"Anotado. El post se publicara a las {horario}.\n"
                "(Funcion de programacion automatica proximamente)"
            )
            context.user_data["esperando_horario"] = False
        except:
            await update.message.reply_text("Responde con un numero del 1 al 5.")
        return

    await update.message.reply_text("Generando copy...")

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

    context.user_data["ultimo_copy"] = assistant_reply

    if len(context.user_data["history"]) > 20:
        context.user_data["history"] = context.user_data["history"][-20:]

    keyboard = [[InlineKeyboardButton("Publicar este copy", callback_data="pub_menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(assistant_reply, reply_markup=reply_markup)

if __name__ == "__main__":
    WEBHOOK_URL = os.environ.get("WEBHOOK_URL")
    PORT = int(os.environ.get("PORT", 8080))

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("publicar", publicar_comando))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.PHOTO, handle_message))
    print("Bot corriendo...")

    if WEBHOOK_URL:
        app.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            webhook_url=WEBHOOK_URL,
            drop_pending_updates=True
        )
    else:
        app.run_polling(drop_pending_updates=True)
