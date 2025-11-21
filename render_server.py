import os
from django.core.management import execute_from_command_line
import threading
from django.core.wsgi import get_wsgi_application
from whitenoise import WhiteNoise

if __name__ == "__main__":
    os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                          'nutrition_project.settings')

    # Запускаем бота
    execute_from_command_line(['manage.py', 'run_bot'])

# Настройка Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'nutrition_project.settings')


def run_bot():
    """Запускает бота в отдельном потоке"""
    try:
        execute_from_command_line(['manage.py', 'run_bot'])
    except Exception as e:
        print(f"Bot error: {e}")


if __name__ == "__main__":
    # Запускаем бота в фоне
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()

    # Запускаем веб-сервер для Render
    application = get_wsgi_application()
    application = WhiteNoise(application)

    # Простой HTTP сервер
    from wsgiref.simple_server import make_server
    port = int(os.environ.get('PORT', 8000))
    server = make_server('0.0.0.0', port, application)
    print(f"Server running on port {port}")
    server.serve_forever()
