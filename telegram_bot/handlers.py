from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from django.utils import timezone
from datetime import date
from asgiref.sync import sync_to_async
import logging
logger = logging.getLogger(__name__)

# ===== ОСНОВНЫЕ КОМАНДЫ =====


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главное меню с кнопками"""
    keyboard = [
        [InlineKeyboardButton("📅 Меню на сегодня",
                              callback_data="today_menu")],
        [InlineKeyboardButton("📋 Меню на завтра",
                              callback_data="tomorrow_menu")],
        [InlineKeyboardButton("🔗 Перейти на сайт",
                              callback_data="go_to_site")],
        [InlineKeyboardButton("⚙️ Настройки уведомлений",
                              callback_data="settings")],
        [InlineKeyboardButton("🔗 Привязать аккаунт",
                              callback_data="connect_account")]
    ]

    message = (
        f"Привет, {update.effective_user.first_name}! 🍏\n\n"
        "Я твой помощник по правильному питанию!\n\n"
        "📋 *Что я умею:*\n"
        "• Показывать твое меню на сегодня\n"
        "• Показывать твое меню на завтра\n"
        "• Напоминать о приемах пищи\n"
        "• Помогать следить за питанием\n\n"
        "Выбери действие ниже 👇"
    )

    await update.message.reply_text(message, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')


# ===== ГЛАВНОЕ МЕНЮ =====


async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Показывает главное меню с кнопками"""
    keyboard = [
        [InlineKeyboardButton("📅 Меню на сегодня",
                              callback_data="today_menu")],
        [InlineKeyboardButton("📋 Меню на завтра",
                              callback_data="tomorrow_menu")],
        [InlineKeyboardButton("🔗 Перейти на сайт",
                              callback_data="go_to_site")],
        [InlineKeyboardButton("⚙️ Настройки уведомлений",
                              callback_data="settings")],
        [InlineKeyboardButton("🔗 Привязать аккаунт",
                              callback_data="connect_account")],
        [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")]
    ]

    message = "🍏 *Главное меню*\n\nВыберите действие:"

    await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')

# ===== МЕНЮ ПИТАНИЯ =====


async def show_today_menu(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Показывает меню на сегодня"""
    today = timezone.now().date()
    await _show_menu_for_date(update, today, "Сегодня")


async def show_tomorrow_menu(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Показывает меню на завтра"""
    tomorrow = timezone.now().date() + timezone.timedelta(days=1)
    await _show_menu_for_date(update, tomorrow, "Завтра")


async def _show_menu_for_date(update: Update, target_date: date, date_label: str):
    """Показывает меню на указанную дату в упрощенном формате"""
    try:
        # Получаем данные меню с передачей telegram_id
        telegram_id = update.effective_user.id
        menu_data = await _get_menu_data(telegram_id, target_date)

        if menu_data and not menu_data.startswith("❌"):
            message = f"🍽️ *Меню на {date_label}* ({target_date.strftime('%d.%m.%Y')})\n\n{menu_data}"
        else:
            if menu_data and menu_data.startswith("❌"):
                message = menu_data
            else:
                message = f"📝 *На {date_label} ({target_date.strftime('%d.%m.%Y')}) меню не составлено*"

    except Exception as e:
        logger.error(f"Ошибка получения меню: {e}")
        message = "❌ Не удалось загрузить меню. Попробуйте позже."

    # Формируем URL для перехода на страницу плана дня
    from django.conf import settings
    site_url = settings.SITE_URL

    # Получаем day_key для URL (например, 'monday', 'tuesday')
    days_english = {
        0: 'monday',
        1: 'tuesday',
        2: 'wednesday',
        3: 'thursday',
        4: 'friday',
        5: 'saturday',
        6: 'sunday'
    }
    day_key = days_english.get(target_date.weekday(), 'monday')

    # Формируем полный URL
    plan_day_url = f"{site_url}/day/{day_key}/"

    # Получаем русское название дня недели для кнопки
    days_russian = {
        0: 'понедельник',
        1: 'вторник',
        2: 'среду',
        3: 'четверг',
        4: 'пятницу',
        5: 'субботу',
        6: 'воскресенье'
    }
    day_russian = days_russian.get(target_date.weekday(), 'день')

    keyboard = [
        [InlineKeyboardButton(
            f"📅 Подробное меню на {day_russian}", url=plan_day_url)],
        [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")]
    ]

    await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')


@sync_to_async
def _get_menu_data(telegram_id: int, target_date: date) -> str:
    """Получает данные меню в упрощенном формате"""
    try:
        from nutrition_app.models import TelegramUser
        from telegram_bot.utils import generate_simple_menu_message

        telegram_user = TelegramUser.objects.select_related(
            'user').get(telegram_id=telegram_id)
        message = generate_simple_menu_message(telegram_user.user, target_date)
        return message

    except TelegramUser.DoesNotExist:
        return "❌ Сначала привяжите аккаунт с помощью /connect"
    except Exception as e:
        logger.error(f"Ошибка получения меню: {e}")
        return None
# ===== ПЕРЕХОД НА САЙТ =====


async def go_to_site(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переход на реальный сайт"""
    from django.conf import settings

    site_url = settings.SITE_URL

    message = (
        "🌐 *Переход на сайт*\n\n"
        f"📍 Ваш персональный сайт питания:\n{site_url}\n\n"
        "На сайте вы можете:\n"
        "• 📅 Составить план питания\n"
        "• 🍽️ Просмотреть свои рецепты\n"
        "• ⚙️ Настроить уведомления\n"
        "• 📊 Следить за прогрессом"
    )

    keyboard = [
        [InlineKeyboardButton("🌐 Открыть сайт", url=site_url)],
        [InlineKeyboardButton("📅 Меню на сегодня",
                              callback_data="today_menu")],
        [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")]
    ]

    await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')

# ===== ПРИВЯЗКА АККАУНТА =====


async def connect_account(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Привязка аккаунта через токен"""
    message = (
        "🔗 *Привязка аккаунта*\n\n"
        "Чтобы привязать Telegram к вашей учетной записи:\n\n"
        "1. Зайдите в личный кабинет на сайте\n"
        "2. В разделе 'Привязка Telegram' получите токен\n"
        "3. Отправьте команду:\n"
        "`/connect ВАШ_ТОКЕН`\n\n"
        "Пример: `/connect abc123def456`\n\n"
        "После привязки вы сможете получать персональные уведомления!"
    )

    keyboard = [
        [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")],
        [InlineKeyboardButton("🌐 Перейти на сайт", callback_data="go_to_site")]
    ]

    await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')

# ===== НАСТРОЙКИ УВЕДОМЛЕНИЙ =====


async def show_settings(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Настройки уведомлений с динамическими кнопками"""
    try:
        from nutrition_app.models import TelegramUser, UserNotificationSettings
        from asgiref.sync import sync_to_async

        # Получаем текущие настройки пользователя
        telegram_user = await sync_to_async(
            TelegramUser.objects.select_related('user').get
        )(telegram_id=update.effective_user.id)

        settings, created = await sync_to_async(
            UserNotificationSettings.objects.get_or_create
        )(user=telegram_user.user)

        # Формируем текст кнопок в зависимости от статуса
        breakfast_text = "🔔 Завтрак" if settings.send_breakfast_reminder else "🔕 Завтрак"
        lunch_text = "🔔 Обед" if settings.send_lunch_reminder else "🔕 Обед"
        snack_text = "🔔 Перекус" if settings.send_snack_reminder else "🔕 Перекус"
        dinner_text = "🔔 Ужин" if settings.send_dinner_reminder else "🔕 Ужин"

        # Проверяем статус всех уведомлений
        all_enabled = (settings.send_breakfast_reminder and
                       settings.send_lunch_reminder and
                       settings.send_snack_reminder and
                       settings.send_dinner_reminder)
        all_text = "🔔 Включить все уведомления" if not all_enabled else "🔕 Выключить все уведомления"

        keyboard = [
            [
                InlineKeyboardButton(
                    breakfast_text, callback_data="toggle_breakfast"),
                InlineKeyboardButton(lunch_text, callback_data="toggle_lunch")
            ],
            [
                InlineKeyboardButton(snack_text, callback_data="toggle_snack"),
                InlineKeyboardButton(
                    dinner_text, callback_data="toggle_dinner")
            ],
            [InlineKeyboardButton(all_text, callback_data="toggle_all")],
            [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")]
        ]

        # Формируем информационное сообщение
        status_breakfast = "включены" if settings.send_breakfast_reminder else "выключены"
        status_lunch = "включены" if settings.send_lunch_reminder else "выключены"
        status_snack = "включены" if settings.send_snack_reminder else "выключены"
        status_dinner = "включены" if settings.send_dinner_reminder else "выключены"

        message = (
            "⚙️ *Настройки уведомлений*\n\n"
            "Текущий статус уведомлений:\n"
            f"• 🍳 Завтрак (09:00) - {status_breakfast}\n"
            f"• 🍗 Обед (12:00) - {status_lunch}\n"
            f"• 🍎 Перекус (16:00) - {status_snack}\n"
            f"• 🐟 Ужин (19:00) - {status_dinner}\n\n"
            "Используйте кнопки ниже для управления уведомлениями:"
        )

        await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')

    except TelegramUser.DoesNotExist:
        message = "❌ Сначала привяжите ваш аккаунт с помощью /connect"
        keyboard = [[InlineKeyboardButton(
            "🔗 Привязать аккаунт", callback_data="connect_account")]]
        await _send_or_edit_message(update, message, keyboard)
    except Exception as e:
        message = f"❌ Ошибка загрузки настроек: {str(e)}"
        keyboard = [[InlineKeyboardButton(
            "📋 Главное меню", callback_data="main_menu")]]
        await _send_or_edit_message(update, message, keyboard)

# ===== ПОМОЩЬ =====


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Справка по боту"""
    message = (
        "ℹ️ *Помощь по боту*\n\n"
        "📋 *Основные команды:*\n"
        "/start - Главное меню\n"
        "/menu - Показать меню\n"
        "/connect - Привязать аккаунт\n\n"

        "🍽️ *Функционал:*\n"
        "• Просмотр меню питания\n"
        "• Напоминания о приемах пищи\n"
        "• Персональные рекомендации\n\n"

        "⚙️ *Настройки:*\n"
        "Вы можете настроить уведомления для каждого приема пищи отдельно.\n\n"

        "Для навигации используйте кнопки меню!"
    )

    keyboard = [
        [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")],
        [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
    ]

    await _send_or_edit_message(update, message, keyboard, parse_mode='Markdown')

# ===== ОБРАБОТЧИК КНОПОК =====


async def handle_all_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик всех callback кнопок"""
    query = update.callback_query

    # Сразу отвечаем на callback чтобы Telegram не думал что запрос потерян
    await query.answer()

    # Быстро обрабатываем простые запросы
    fast_handlers = {
        "main_menu": show_main_menu,
        "go_to_site": go_to_site,
        "settings": show_settings,
        "connect_account": connect_account,
        "help": show_help,
    }

    if query.data in fast_handlers:
        await fast_handlers[query.data](update, context)
        return

    # Для медленных запросов показываем "загрузка"
    if query.data in ["today_menu", "tomorrow_menu"]:
        await query.edit_message_text("🔄 Загружаем меню...")

    handlers = {
        "today_menu": show_today_menu,
        "tomorrow_menu": show_tomorrow_menu,
        "toggle_breakfast": _toggle_breakfast,
        "toggle_lunch": _toggle_lunch,
        "toggle_snack": _toggle_snack,
        "toggle_dinner": _toggle_dinner,
        "toggle_all": _toggle_all,
    }

    handler = handlers.get(query.data)
    if handler:
        await handler(update, context)
    else:
        await query.edit_message_text("❌ Эта функция временно недоступна")
        await show_main_menu(update, context)

# ===== ФУНКЦИИ ПЕРЕКЛЮЧЕНИЯ НАСТРОЕК =====


async def _toggle_breakfast(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переключение уведомлений завтрака"""
    await _toggle_setting(update, context, "Завтрак")


async def _toggle_lunch(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переключение уведомлений обеда"""
    await _toggle_setting(update, context, "Обед")


async def _toggle_snack(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переключение уведомлений перекуса"""
    await _toggle_setting(update, context, "Перекус")


async def _toggle_dinner(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переключение уведомлений ужина"""
    await _toggle_setting(update, context, "Ужин")


async def _toggle_all(update: Update, context: ContextTypes.DEFAULT_TYPE = None):
    """Переключение всех уведомлений"""
    await _toggle_setting(update, context, "все уведомления")


async def _toggle_setting(update: Update, context: ContextTypes.DEFAULT_TYPE = None, setting_name: str = None):
    """Логика переключения настроек уведомлений"""
    try:
        from nutrition_app.models import TelegramUser, UserNotificationSettings
        from asgiref.sync import sync_to_async

        # Получаем пользователя Telegram с помощью sync_to_async
        telegram_user = await sync_to_async(
            TelegramUser.objects.select_related('user').get
        )(telegram_id=update.effective_user.id)

        # Получаем или создаем настройки с помощью sync_to_async
        settings, created = await sync_to_async(
            UserNotificationSettings.objects.get_or_create
        )(user=telegram_user.user)

        # Инициализируем переменные
        new_status = ""
        message = ""

        # Переключаем настройку в зависимости от setting_name
        if setting_name == "Завтрак":
            settings.send_breakfast_reminder = not settings.send_breakfast_reminder
            new_status = "включены" if settings.send_breakfast_reminder else "выключены"
            message = f"⚙️ Уведомления для '{setting_name}' {new_status}!"

        elif setting_name == "Обед":
            settings.send_lunch_reminder = not settings.send_lunch_reminder
            new_status = "включены" if settings.send_lunch_reminder else "выключены"
            message = f"⚙️ Уведомления для '{setting_name}' {new_status}!"

        elif setting_name == "Перекус":
            settings.send_snack_reminder = not settings.send_snack_reminder
            new_status = "включены" if settings.send_snack_reminder else "выключены"
            message = f"⚙️ Уведомления для '{setting_name}' {new_status}!"

        elif setting_name == "Ужин":
            settings.send_dinner_reminder = not settings.send_dinner_reminder
            new_status = "включены" if settings.send_dinner_reminder else "выключены"
            message = f"⚙️ Уведомления для '{setting_name}' {new_status}!"

        elif setting_name == "все уведомления":
            # Определяем новое состояние (включаем все, если хоть одно выключено, и наоборот)
            any_enabled = (settings.send_breakfast_reminder or
                           settings.send_lunch_reminder or
                           settings.send_snack_reminder or
                           settings.send_dinner_reminder)

            new_state = not any_enabled

            settings.send_breakfast_reminder = new_state
            settings.send_lunch_reminder = new_state
            settings.send_snack_reminder = new_state
            settings.send_dinner_reminder = new_state

            new_status = "включены" if new_state else "выключены"
            message = f"⚙️ {new_status.capitalize()}!"

        # Сохраняем настройки с помощью sync_to_async
        await sync_to_async(settings.save)()

    except TelegramUser.DoesNotExist:
        message = "❌ Сначала привяжите ваш аккаунт с помощью /connect"
    except Exception as e:
        message = f"❌ Ошибка настройки: {str(e)}"

    keyboard = [
        [InlineKeyboardButton("📋 Главное меню", callback_data="main_menu")],
        [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
    ]

    await _send_or_edit_message(update, message, keyboard)
# ===== СЕРВИСНЫЕ ФУНКЦИИ =====


async def _send_or_edit_message(update, message, keyboard=None, **kwargs):
    """Универсальная отправка/редактирование сообщения"""
    reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None

    if update.callback_query:
        try:
            # Быстрая попытка редактирования
            await update.callback_query.edit_message_text(
                message,
                reply_markup=reply_markup,
                **kwargs
            )
        except Exception as e:
            error_msg = str(e)
            if "Message is not modified" in error_msg:
                await update.callback_query.answer()
                return
            elif "Query is too old" in error_msg or "query id is invalid" in error_msg:
                # Если запрос устарел, отправляем новое сообщение
                logger.warning("Callback query expired, sending new message")
                await update.callback_query.message.reply_text(
                    message,
                    reply_markup=reply_markup,
                    **kwargs
                )
            else:
                # Другие ошибки
                logger.error(f"Ошибка редактирования сообщения: {e}")
                await update.callback_query.message.reply_text(
                    message,
                    reply_markup=reply_markup,
                    **kwargs
                )
    else:
        await update.message.reply_text(
            message,
            reply_markup=reply_markup,
            **kwargs
        )
# ===== КОМАНДА CONNECT =====


async def connect_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /connect для привязки аккаунта"""
    if not context.args:
        # Если токен не указан, показываем инструкцию
        await connect_account(update)
        return

    token = context.args[0]
    await _process_telegram_link(update, token)


async def _process_telegram_link(update: Update, token: str):
    """Обработка привязки Telegram аккаунта"""
    from nutrition_app.models import TelegramLinkToken, TelegramUser

    @sync_to_async
    def link_telegram_account(telegram_id, token_str):
        try:
            # Ищем валидный токен
            link_token = TelegramLinkToken.objects.filter(
                token=token_str,
                is_used=False,
                expires_at__gt=timezone.now()
            ).first()

            if not link_token:
                return None, "❌ Токен не найден или просрочен"

            # Проверяем, не привязан ли уже этот Telegram
            if TelegramUser.objects.filter(telegram_id=telegram_id).exists():
                return None, "❌ Этот Telegram аккаунт уже привязан"

            # Создаем привязку
            TelegramUser.objects.create(
                user=link_token.user,
                telegram_id=telegram_id,
                chat_id=update.effective_chat.id,
                username=update.effective_user.username,
                first_name=update.effective_user.first_name,
                last_name=update.effective_user.last_name,
                is_subscribed=True
            )

            # Помечаем токен как использованный
            link_token.is_used = True
            link_token.save()

            return link_token.user, "✅ Аккаунт успешно привязан!"

        except Exception as e:
            return None, f"❌ Ошибка привязки: {str(e)}"

    user, result_message = await link_telegram_account(update.effective_user.id, token)

    if user:
        success_message = (
            f"{result_message}\n\n"
            f"👋 Привет, {user.first_name}!\n\n"
            f"Теперь вы будете получать:\n"
            f"• 📅 Уведомления о меню питания\n"
            f"• 🔔 Напоминания о приемах пищи\n"
            f"• 📊 Статистику и советы\n\n"
            f"Настройте уведомления в разделе 'Настройки'!"
        )
        await update.message.reply_text(success_message, parse_mode='Markdown')

        # Показываем главное меню после успешной привязки
        await show_main_menu(update)
    else:
        await update.message.reply_text(result_message)
        await show_main_menu(update)


async def show_my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает ID пользователя в Telegram"""
    user_id = update.effective_user.id
    await update.message.reply_text(f"🆔 Ваш Telegram ID: `{user_id}`", parse_mode='Markdown')
