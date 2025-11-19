from django.core.cache import cache
from django.utils import timezone
from nutrition_app.models import UserWeeklyMenu, Recipe, UserProfile
from asgiref.sync import sync_to_async


@sync_to_async
def get_user_meal_plan_for_date_async(user, target_date):
    """Асинхронная версия получения плана питания ИЗ БАЗЫ ДАННЫХ"""
    return get_user_meal_plan_for_date(user, target_date)


def get_user_meal_plan_for_date(user, target_date):
    """Получаем план питания пользователя ИЗ БАЗЫ ДАННЫХ (UserWeeklyMenu)"""
    try:
        # Определяем начало недели для target_date
        current_week_start = target_date - timezone.timedelta(days=target_date.weekday())

        # 🔥 ПОЛУЧАЕМ МЕНЮ ИЗ БАЗЫ ДАННЫХ
        try:
            weekly_menu = UserWeeklyMenu.objects.get(
                user=user,
                week_start_date=current_week_start
            )
            weekly_meal_plan = weekly_menu.menu_data
            print(f"✅ Найден план в базе данных для недели {current_week_start}")
        except UserWeeklyMenu.DoesNotExist:
            print(f"❌ План не найден в базе данных для недели {current_week_start}")
            return [], 0, 0, 0, 0

        # Определяем день недели для target_date
        weekday = target_date.weekday()
        days_mapping = {
            0: 'monday', 1: 'tuesday', 2: 'wednesday', 3: 'thursday',
            4: 'friday', 5: 'saturday', 6: 'sunday'
        }

        day_key = days_mapping.get(weekday)
        if not day_key or day_key not in weekly_meal_plan:
            return [], 0, 0, 0, 0

        # Получаем данные дня
        day_data = weekly_meal_plan[day_key]

        result = []
        total_calories = 0
        total_protein = 0
        total_fat = 0
        total_carbs = 0

        # Обрабатываем каждый прием пищи
        meal_types = [
            ('breakfast', 'breakfast_id', 'breakfast_multiplier'),
            ('lunch', 'lunch_id', 'lunch_multiplier'),
            ('snack', 'snack_id', 'snack_multiplier'),
            ('dinner', 'dinner_id', 'dinner_multiplier')
        ]

        for meal_type, id_key, multiplier_key in meal_types:
            recipe_id = day_data.get(id_key)
            multiplier = day_data.get(multiplier_key, 1.0)

            if recipe_id:
                try:
                    recipe = Recipe.objects.get(id=recipe_id)

                    calories = int(recipe.calories * float(multiplier))
                    protein = float(recipe.protein) * float(multiplier)
                    fat = float(recipe.fat) * float(multiplier)
                    carbs = float(recipe.carbs) * float(multiplier)

                    description = recipe.name
                    if multiplier != 1.0:
                        description = f"{recipe.name} ({multiplier} порц.)"

                    result.append({
                        'meal_type': meal_type,
                        'description': description,
                        'calories': calories,
                        'protein': protein,
                        'fat': fat,
                        'carbs': carbs,
                    })

                    total_calories += calories
                    total_protein += protein
                    total_fat += fat
                    total_carbs += carbs

                except Recipe.DoesNotExist:
                    continue

        print(f"✅ Получено {len(result)} приемов пищи из базы данных")
        return result, total_calories, total_protein, total_fat, total_carbs

    except Exception as e:
        print(f"❌ Ошибка получения меню из базы данных: {e}")
        return [], 0, 0, 0, 0


async def generate_simple_menu_message_async(user, target_date):
    """Асинхронная версия генерации упрощенного меню"""
    meal_entries, total_calories, total_protein, total_fat, total_carbs = await get_user_meal_plan_for_date_async(user, target_date)

    if not meal_entries:
        return None

    message = ""

    # Словарь для перевода типов приемов пищи
    meal_translations = {
        'breakfast': 'Завтрак',
        'lunch': 'Обед',
        'dinner': 'Ужин',
        'snack': 'Перекус'
    }

    # Группируем блюда по приемам пищи
    meals_by_type = {}
    for entry in meal_entries:
        meal_type = entry['meal_type']
        if meal_type not in meals_by_type:
            meals_by_type[meal_type] = []
        meals_by_type[meal_type].append(entry)

    # Формируем сообщение в правильном порядке приемов пищи
    for meal_type in ['breakfast', 'lunch', 'snack', 'dinner']:
        if meal_type in meals_by_type:
            meal_name = meal_translations.get(meal_type, meal_type)
            message += f"*{meal_name}:*\n"

            for entry in meals_by_type[meal_type]:
                message += f"• {entry['description']} - {entry['calories']} ккал\n"

            message += "\n"

    # Добавляем общее количество калорий
    message += f"*Общее число калорий:* {total_calories} ккал"

    return message


def generate_simple_menu_message(user, target_date):
    """Генерирует упрощенное сообщение с меню из UserWeeklyMenu"""
    try:
        meal_entries, total_calories, total_protein, total_fat, total_carbs = get_user_meal_plan_for_date(
            user, target_date)

        if not meal_entries:
            return None

        message = ""

        # Словарь для перевода типов приемов пищи
        meal_translations = {
            'breakfast': 'Завтрак',
            'lunch': 'Обед',
            'dinner': 'Ужин',
            'snack': 'Перекус'
        }

        # Группируем блюда по приемам пищи
        meals_by_type = {}
        for entry in meal_entries:
            meal_type = entry['meal_type']
            if meal_type not in meals_by_type:
                meals_by_type[meal_type] = []
            meals_by_type[meal_type].append(entry)

        # Формируем сообщение в правильном порядке приемов пищи
        for meal_type in ['breakfast', 'lunch', 'snack', 'dinner']:
            if meal_type in meals_by_type:
                meal_name = meal_translations.get(meal_type, meal_type)
                message += f"*{meal_name}:*\n"

                for entry in meals_by_type[meal_type]:
                    message += f"• {entry['description']} - {entry['calories']} ккал\n"

                message += "\n"

        # Добавляем общее количество калорий
        message += f"*Общее число калорий:* {total_calories} ккал"

        return message

    except Exception as e:
        print(f"❌ Ошибка в generate_simple_menu_message: {e}")
        return None


@sync_to_async
def get_or_create_user_menu(user, target_date):
    """Получает или создает меню пользователя"""
    try:
        from nutrition_app.views.utils import get_or_generate_weekly_menu
        
        # Получаем профиль пользователя для daily_calories
        profile = UserProfile.objects.get(user=user)
        daily_calories = profile.daily_calories
        
        # 🔥 ИСПОЛЬЗУЕМ ТУ ЖЕ ФУНКЦИЮ ЧТО И НА САЙТЕ
        weekly_meal_plan = get_or_generate_weekly_menu(user, daily_calories)
        
        # Определяем день недели для target_date
        weekday = target_date.weekday()
        days_mapping = {
            0: 'monday', 1: 'tuesday', 2: 'wednesday', 3: 'thursday',
            4: 'friday', 5: 'saturday', 6: 'sunday'
        }

        day_key = days_mapping.get(weekday)
        if not day_key or day_key not in weekly_meal_plan:
            return None
            
        return weekly_meal_plan[day_key]
        
    except Exception as e:
        print(f"❌ Ошибка в get_or_create_user_menu: {e}")
        return None


@sync_to_async
def refresh_user_menu_async(user):
    """Асинхронная версия обновления меню пользователя"""
    try:
        from nutrition_app.views.utils import refresh_weekly_menu
        
        profile = UserProfile.objects.get(user=user)
        daily_calories = profile.daily_calories
        
        weekly_meal_plan = refresh_weekly_menu(user, daily_calories)
        return weekly_meal_plan is not None
    except Exception as e:
        print(f"❌ Ошибка обновления меню: {e}")
        return False


