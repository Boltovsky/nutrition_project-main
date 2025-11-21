import os
import django
from telegram.ext import Application, CommandHandler, CallbackQueryHandler
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nutrition_project.settings')
django.setup()

TELEGRAM_BOT_TOKEN = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)

if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN not found in environment variables")

application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()


def setup_handlers():
    from . import handlers

    # Основные команды
    application.add_handler(CommandHandler("start", handlers.start))
    application.add_handler(CommandHandler("menu", handlers.show_main_menu))
    application.add_handler(CommandHandler("help", handlers.show_help))
    application.add_handler(CommandHandler(
        "connect", handlers.connect_command))
    application.add_handler(CommandHandler("id", handlers.show_my_id))
    application.add_handler(CommandHandler("today", handlers.show_today_menu))
    application.add_handler(CommandHandler(
        "tomorrow", handlers.show_tomorrow_menu))
    # Обработчик кнопок
    application.add_handler(CallbackQueryHandler(handlers.handle_all_buttons))

    print("✅ Обработчики бота настроены!")


# Настраиваем обработчики
setup_handlers()

if __name__ == '__main__':
    application.run_polling()
