import os
import threading
from django.core.management import execute_from_command_line
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nutrition_project.settings')

def run_bot():
    """Запускает бота в отдельном потоке"""
    try:
        # Создаем/обновляем БД
        execute_from_command_line(['manage.py', 'migrate'])
        
        # Запускаем бота
        execute_from_command_line(['manage.py', 'run_bot'])
    except Exception as e:
        print(f"Bot error: {e}")

# Запускаем бота в фоне
bot_thread = threading.Thread(target=run_bot, daemon=True)
bot_thread.start()

# Создаем WSGI приложение для порта
application = get_wsgi_application()