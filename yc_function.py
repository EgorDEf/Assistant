# Точка входа для Яндекс Cloud Functions (если деплоить навык Алисы туда).

from alice import handler as alice_handler


def handler(event, context):
    return alice_handler.handle(event)
