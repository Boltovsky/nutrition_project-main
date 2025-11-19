from datetime import timedelta
import math
from django.utils import timezone
import random
import re
from ..models import Recipe, UserWeeklyMenu
import logging
logger = logging.getLogger(__name__)


def get_motivational_message(user):
    messages = [
        f"Привет, {user.first_name}! Ты на правильном пути к здоровому образу жизни! 🚀",
        f"{user.first_name}, каждый твой шаг к правильному питанию - это инвестиция в твое здоровье! 💪",
        f"Отличный день для здоровых привычек, {user.first_name}! Ты молодец! 🌟",
        f"{user.first_name}, помни: маленькие шаги каждый день приводят к большим результатам! 📈",
        f"Ты становишься лучше с каждым днем, {user.first_name}! Гордимся тобой! 🏆",
        f"{user.first_name}, твое упорство вдохновляет! Продолжай в том же духе! 🔥",
        f"Здоровое питание - это твой суперсил, {user.first_name}! Используй его мудро! 🦸‍♂️",
    ]
    return random.choice(messages)


def calculate_user_calories(user):
    """Расчет калорий для пользователя на основе его данных"""
    if user.age and user.weight and user.height:
        # Расчет BMR (базового метаболизма)
        if user.gender == 'male':
            bmr = (10 * user.weight) + \
                (6.25 * user.height) - (5 * user.age) + 5
        else:
            bmr = (10 * user.weight) + \
                (6.25 * user.height) - (5 * user.age) - 161

        # Коэффициенты активности
        activity_multipliers = {
            'sedentary': 1.2,
            'light': 1.375,
            'moderate': 1.55,
            'high': 1.725,
            'extreme': 1.9
        }

        # Расчет суточной калорийности
        daily_calories = bmr * \
            activity_multipliers.get(user.activity_level, 1.2)

        # Корректировка по цели
        if user.goal == 'loss':
            daily_calories *= 0.8  # Дефицит 20%
        elif user.goal == 'gain':
            daily_calories *= 1.1  # Профицит 10%

        return round(daily_calories)

    return 2000  # Значение по умолчанию


def _parse_ingredient_amount(ingredient_text):
    """Парсит количество ингредиента из текста"""
    # Паттерны для поиска чисел с единицами измерения
    patterns = [
        r'(\d+\.?\d*)\s*(г|кг|мл|л|шт|ч\.л|ст\.л|зубч|пучок|щепотка)',
        r'(\d+\.?\d*)\s*гр',
        r'(\d+\.?\d*)\s*грамм',
        r'(\d+\.?\d*)\s*миллилитр',
    ]

    for pattern in patterns:
        match = re.search(pattern, ingredient_text, re.IGNORECASE)
        if match:
            amount = float(match.group(1))
            unit = match.group(2)
            return amount, unit, match.start(), match.end()

    return None, None, None, None


def _adjust_ingredient_amount(ingredient_text, multiplier):
    """Корректирует количество ингредиента согласно множителю порции (ЦЕЛЫЕ ЧИСЛА)"""
    amount, unit, start, end = _parse_ingredient_amount(ingredient_text)

    if amount is not None:
        # 🔥 УМНОЖАЕМ НА ЦЕЛОЕ ЧИСЛО
        new_amount = amount * multiplier

        # 🔥 ОКРУГЛЯЕМ В ЗАВИСИМОСТИ ОТ ВЕЛИЧИНЫ
        if new_amount < 1:
            new_amount = round(new_amount, 2)  # Для очень маленьких количеств
        elif new_amount < 10:
            new_amount = round(new_amount, 1)  # Для средних количеств
        else:
            # Для больших количеств - целое число
            new_amount = round(new_amount)

        # 🔥 ЕСЛИ ПОЛУЧИЛОСЬ ДРОБНОЕ, ПРОВЕРЯЕМ ОКРУГЛЕНИЕ
        if isinstance(new_amount, float) and new_amount % 1 != 0:
            # Если дробная часть больше 0.7 - округляем вверх, иначе вниз
            if new_amount % 1 >= 0.7:
                new_amount = math.ceil(new_amount)
            else:
                new_amount = math.floor(new_amount)

        # Форматируем вывод - убираем .0 если целое число
        if new_amount == int(new_amount):
            new_amount = int(new_amount)

        # Заменяем старое количество на новое
        adjusted_text = (ingredient_text[:start] +
                         f"{new_amount}{unit}" +
                         ingredient_text[end:])
        return adjusted_text

    return ingredient_text


def _adjust_recipe_ingredients(ingredients_text, multiplier):
    """Корректирует все ингредиенты рецепта согласно множителю порции"""
    if multiplier == 1:
        return ingredients_text

    ingredients_list = ingredients_text.split('\n')
    adjusted_ingredients = []

    for ingredient in ingredients_list:
        ingredient = ingredient.strip()
        if ingredient:
            adjusted_ingredient = _adjust_ingredient_amount(
                ingredient, multiplier)
            adjusted_ingredients.append(adjusted_ingredient)

    return '\n'.join(adjusted_ingredients)


def _adjust_portion(recipe, new_multiplier):
    """Создает копию рецепта с увеличенной/уменьшенной порцией (ТОЛЬКО ЦЕЛЫЕ ЧИСЛА)"""
    # 🔥 ОКРУГЛЯЕМ ДО БЛИЖАЙШЕГО ЦЕЛОГО ЧИСЛА
    if new_multiplier >= 1.25:
        total_multiplier = round(new_multiplier)
    else:
        total_multiplier = 1
    total_multiplier = int(total_multiplier)
    # Всегда получаем ОРИГИНАЛЬНЫЙ рецепт из базы данных
    try:
        original_recipe = Recipe.objects.get(id=recipe.id)
        base_calories = original_recipe.calories
        base_protein = original_recipe.protein
        base_fat = original_recipe.fat
        base_carbs = original_recipe.carbs
    except Recipe.DoesNotExist:
        base_calories = recipe.calories
        base_protein = recipe.protein
        base_fat = recipe.fat
        base_carbs = recipe.carbs

    # Корректируем ингредиенты на ОБЩИЙ множитель
    adjusted_ingredients = _adjust_recipe_ingredients(
        recipe.ingredients, total_multiplier
    )

    adjusted_recipe = Recipe(
        id=recipe.id,
        name=recipe.name,
        meal_type=recipe.meal_type,
        calories=int(float(base_calories) * total_multiplier),
        protein=round(float(base_protein) * total_multiplier, 1),
        fat=round(float(base_fat) * total_multiplier, 1),
        carbs=round(float(base_carbs) * total_multiplier, 1),
        ingredients=adjusted_ingredients,
        instructions=recipe.instructions,
        image=recipe.image,
        cooking_time=recipe.cooking_time,
        difficulty=recipe.difficulty,
        base_portion=f"{total_multiplier} порции" if total_multiplier != 1 else "1 порция"
    )

    # 🔥 Сохраняем ОБЩИЙ множитель (целое число)
    adjusted_recipe.portion_multiplier = total_multiplier
    adjusted_recipe.original_calories = base_calories

    # 🔥 ДОБАВИМ ЛОГИРОВАНИЕ
    logger.info(
        f"🍽️ Корректировка порции: {recipe.name} ×{total_multiplier} = {adjusted_recipe.calories} ккал")

    return adjusted_recipe

def _select_recipe_for_meal_weekly(meal_type, target_calories, used_recipe_ids, day_variation_seed):
    """Выбирает рецепт БЕЗ фиксированного seed"""
    # Создаем локальную копию для безопасности
    current_used_ids = used_recipe_ids.copy()

    # Ищем рецепты этого типа, которые еще не использовались
    available_recipes = list(Recipe.objects.filter(
        meal_type=meal_type
    ).exclude(id__in=current_used_ids))

    if not available_recipes:
        # Если все рецепты этого типа уже использованы, берем из всех рецептов этого типа
        available_recipes = list(Recipe.objects.filter(meal_type=meal_type))
        if not available_recipes:
            return None, used_recipe_ids

    # 🔥 УБИРАЕМ ФИКСИРОВАННЫЙ SEED - используем настоящую случайность
    # Сначала ищем рецепты, которые подходят по калориям (±20% для большего выбора)
    good_matches = [
        recipe for recipe in available_recipes
        if abs(recipe.calories - target_calories) <= target_calories * 0.2
    ]

    if good_matches:
        selected_recipe = random.choice(good_matches)
    else:
        # Если нет хороших совпадений, берем случайный из доступных
        selected_recipe = random.choice(available_recipes)

    # 🔥 УБИРАЕМ random.seed() - не сбрасываем глобальный random

    if selected_recipe:
        # Добавляем выбранный рецепт в использованные
        current_used_ids.add(selected_recipe.id)

    return selected_recipe, current_used_ids


def _optimize_day_with_portions_weekly(breakfast_target, lunch_target, snack_target, dinner_target, used_recipe_ids, day_number, max_attempts=15):
    """Оптимизирует подбор рецептов БЕЗ фиксированных seed"""
    total_target = breakfast_target + lunch_target + snack_target + dinner_target

    best_combination = None
    best_calorie_diff = float('inf')

    for attempt in range(max_attempts):
        current_used_ids = used_recipe_ids.copy()

        # 🔥 УБИРАЕМ ФИКСИРОВАННЫЙ SEED - используем настоящую случайность

        # Подбираем рецепты
        breakfast, used_after_breakfast = _select_recipe_for_meal_weekly(
            # ⬅️ передаем attempt вместо seed
            'breakfast', breakfast_target, current_used_ids, attempt)
        lunch, used_after_lunch = _select_recipe_for_meal_weekly(
            'lunch', lunch_target, used_after_breakfast, attempt)
        snack, used_after_snack = _select_recipe_for_meal_weekly(
            'snack', snack_target, used_after_lunch, attempt)
        dinner, used_after_dinner = _select_recipe_for_meal_weekly(
            'dinner', dinner_target, used_after_snack, attempt)

        if not all([breakfast, lunch, snack, dinner]):
            continue

        # Рассчитываем калорийность
        current_calories = sum(float(meal.calories)
                               for meal in [breakfast, lunch, snack, dinner])
        calorie_diff = abs(current_calories - total_target)

        # Отдаем предпочтение комбинациям, которые ближе к цели
        if calorie_diff < best_calorie_diff:
            best_combination = (breakfast, lunch, snack,
                                dinner, current_calories, used_after_dinner)
            best_calorie_diff = calorie_diff

        # Если нашли хорошее сочетание (±15%), выходим раньше
        if calorie_diff <= total_target * 0.15:
            break

    if best_combination:
        breakfast, lunch, snack, dinner, current_calories, final_used_ids = best_combination

        # 🔥 СРАЗУ ОПТИМИЗИРУЕМ КАЛОРИЙНОСТЬ ПРИ СОЗДАНИИ ПЛАНА
        if abs(current_calories - total_target) > total_target * 0.05:
            breakfast, lunch, snack, dinner, current_calories = optimize_daily_calories(
                breakfast, lunch, snack, dinner, total_target
            )

        return breakfast, lunch, snack, dinner, current_calories, final_used_ids

    return _get_fallback_recipes(breakfast_target, lunch_target, snack_target, dinner_target, used_recipe_ids)


def _get_fallback_recipes(breakfast_target, lunch_target, snack_target, dinner_target, used_recipe_ids):
    """Резервный метод подбора рецептов"""
    current_used_ids = used_recipe_ids.copy()

    # Просто берем первые доступные рецепты каждого типа
    breakfast = Recipe.objects.filter(meal_type='breakfast').exclude(
        id__in=current_used_ids).first()
    if not breakfast:
        breakfast = Recipe.objects.filter(meal_type='breakfast').first()
    if breakfast:
        current_used_ids.add(breakfast.id)

    lunch = Recipe.objects.filter(meal_type='lunch').exclude(
        id__in=current_used_ids).first()
    if not lunch:
        lunch = Recipe.objects.filter(meal_type='lunch').first()
    if lunch:
        current_used_ids.add(lunch.id)

    snack = Recipe.objects.filter(meal_type='snack').exclude(
        id__in=current_used_ids).first()
    if not snack:
        snack = Recipe.objects.filter(meal_type='snack').first()
    if snack:
        current_used_ids.add(snack.id)

    dinner = Recipe.objects.filter(meal_type='dinner').exclude(
        id__in=current_used_ids).first()
    if not dinner:
        dinner = Recipe.objects.filter(meal_type='dinner').first()
    if dinner:
        current_used_ids.add(dinner.id)

    if all([breakfast, lunch, snack, dinner]):
        current_calories = sum(float(meal.calories)
                               for meal in [breakfast, lunch, snack, dinner])
        return breakfast, lunch, snack, dinner, current_calories, current_used_ids

    return None, None, None, None, 0, used_recipe_ids


def generate_optimized_weekly_meal_plan(daily_calories):
    """Генерирует оптимизированный рацион на неделю с УНИКАЛЬНЫМИ рецептами каждый раз"""

    # 🔥 ДОБАВЛЯЕМ ПРИНУДИТЕЛЬНУЮ РАНДОМИЗАЦИЮ
    import random
    import time
    random.seed(time.time())  # Разный seed каждый раз

    days_of_week = ['monday', 'tuesday', 'wednesday',
                    'thursday', 'friday', 'saturday', 'sunday']
    weekly_plan = {}

    # Разные распределения калорий для каждого дня
    distributions = [
        (0.25, 0.35, 0.15, 0.25),  # Понедельник
        (0.30, 0.30, 0.15, 0.25),  # Вторник
        (0.25, 0.40, 0.10, 0.25),  # Среда
        (0.20, 0.35, 0.20, 0.25),  # Четверг
        (0.28, 0.32, 0.18, 0.22),  # Пятница
        (0.22, 0.38, 0.12, 0.28),  # Суббота
        (0.26, 0.34, 0.16, 0.24),  # Воскресенье
    ]

    # 🔥 ПРИНУДИТЕЛЬНО ОЧИЩАЕМ ИСПОЛЬЗОВАННЫЕ РЕЦЕПТЫ
    weekly_used_recipe_ids = set()

    for i, day in enumerate(days_of_week):
        distribution = distributions[i]

        breakfast_target = int(daily_calories * distribution[0])
        lunch_target = int(daily_calories * distribution[1])
        snack_target = int(daily_calories * distribution[2])
        dinner_target = int(daily_calories * distribution[3])

        # Подбираем рецепты для дня
        breakfast, lunch, snack, dinner, total_calories, daily_used_ids = _optimize_day_with_portions_weekly(
            breakfast_target, lunch_target, snack_target, dinner_target,
            weekly_used_recipe_ids, i + 1
        )

        # ОБНОВЛЯЕМ глобальный список использованных рецептов
        weekly_used_recipe_ids.update(daily_used_ids)

        if all([breakfast, lunch, snack, dinner]):
            weekly_plan[day] = {
                'breakfast_id': breakfast.id,
                'lunch_id': lunch.id,
                'snack_id': snack.id,
                'dinner_id': dinner.id,
                'total_calories': total_calories,
                'target_calories': daily_calories,
                'breakfast_multiplier': getattr(breakfast, 'portion_multiplier', 1.0),
                'lunch_multiplier': getattr(lunch, 'portion_multiplier', 1.0),
                'snack_multiplier': getattr(snack, 'portion_multiplier', 1.0),
                'dinner_multiplier': getattr(dinner, 'portion_multiplier', 1.0),
                'day_name': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'][i]
            }
        else:
            # Запасной вариант
            weekly_plan[day] = _create_fallback_day_plan(daily_calories, i)

    return weekly_plan


def _create_fallback_day_plan(daily_calories, day_index):
    """Создает запасной план на день (сохраняет только ID)"""
    # Берем любые доступные рецепты
    breakfast = Recipe.objects.filter(meal_type='breakfast').first()
    lunch = Recipe.objects.filter(meal_type='lunch').first()
    snack = Recipe.objects.filter(meal_type='snack').first()
    dinner = Recipe.objects.filter(meal_type='dinner').first()

    return {
        'breakfast_id': breakfast.id if breakfast else None,
        'lunch_id': lunch.id if lunch else None,
        'snack_id': snack.id if snack else None,
        'dinner_id': dinner.id if dinner else None,
        'total_calories': daily_calories,
        'target_calories': daily_calories,
        'breakfast_multiplier': 1.0,
        'lunch_multiplier': 1.0,
        'snack_multiplier': 1.0,
        'dinner_multiplier': 1.0,
        'day_name': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'][day_index],
        'is_fallback': True
    }


def _get_recipe_from_session(recipe_id):
    """Получает рецепт по ID из базы данных"""
    if recipe_id is None:
        return _create_dummy_recipe("Рецепт временно недоступен")

    try:
        return Recipe.objects.get(id=recipe_id)
    except Recipe.DoesNotExist:
        return _create_dummy_recipe("Рецепт не найден")


def _create_dummy_recipe(name):
    """Создает заглушку для рецепта"""
    return Recipe(
        name=name,
        calories=0,
        protein=0,
        fat=0,
        carbs=0,
        cooking_time=0,
        difficulty='easy',
        ingredients="Рецепт временно недоступен",
        instructions="Ожидайте обновления базы рецептов",
        base_portion="1 порция"
    )

def optimize_daily_calories(breakfast, lunch, snack, dinner, total_target):
    """
    Оптимизирует калорийность дня: при недоборе >100 ккал увеличиваем перекус
    """
    recipes = [breakfast, lunch, snack, dinner]
    total_target = float(total_target)
    
    current_calories = sum(float(r.calories) for r in recipes)
    target_min = total_target * 0.95
    target_max = total_target * 1.05
    
    # Если уже в пределах 5% - не меняем
    if target_min <= current_calories <= target_max:
        return breakfast, lunch, snack, dinner, current_calories
    
    # 🔥 СОЗДАЕМ СПИСОК ВСЕХ БЛЮД С ИХ БАЗОВЫМИ ДАННЫМИ
    recipe_data = []
    for i, recipe in enumerate(recipes):
        current_multiplier = float(getattr(recipe, 'portion_multiplier', 1.0))
        base_calories = float(recipe.calories) / current_multiplier
        recipe_data.append({
            'index': i,
            'recipe': recipe,
            'current_multiplier': current_multiplier,
            'base_calories': base_calories,
            'current_calories': float(recipe.calories),
            'meal_type': recipe.meal_type  # 🔥 ДОБАВИЛИ ТИП ПРИЕМА ПИЩИ
        })
    
    logger.info(f"🔧 Начало оптимизации: {current_calories} ккал, цель: {total_target}")
    
    adjusted_recipes = recipes.copy()
    current_calories = sum(float(r.calories) for r in adjusted_recipes)
    
    # 🔥 ЭТАП 1: УВЕЛИЧЕНИЕ ПРИ ДЕФИЦИТЕ
    if current_calories < target_min:
        deficit_to_100 = total_target - current_calories
        logger.info(f"🔧 Дефицит до 100%: {deficit_to_100} ккал ({deficit_to_100/total_target*100:.1f}%)")
        
        # 🔥 ЕСЛИ ДЕФИЦИТ БОЛЬШОЙ (>20%) - УВЕЛИЧИВАЕМ НЕСКОЛЬКО БЛЮД
        if deficit_to_100 > total_target * 0.2:
            logger.info(f"🔧 БОЛЬШОЙ ДЕФИЦИТ! Увеличиваем несколько блюд...")
            
            # Сортируем блюда по калорийности (убывание) - начинаем с самых калорийных
            sorted_recipes = sorted(recipe_data, key=lambda x: x['base_calories'], reverse=True)
            
            for data in sorted_recipes:
                if current_calories >= target_min:
                    break
                    
                # Увеличиваем каждое блюдо до ×3 если нужно
                while data['current_multiplier'] < 3 and current_calories < target_min:
                    new_multiplier = int(data['current_multiplier'] + 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    
                    logger.info(f"🔧 Увеличили {data['recipe'].name}: ×{new_multiplier} = {current_calories} ккал")
                    
                    # Обновляем текущий множитель для этого блюда
                    data['current_multiplier'] = new_multiplier
                    
                    if current_calories >= target_min:
                        break
        
        else:
            # 🔥 МАЛЫЙ ДЕФИЦИТ - ПОЭТАПНОЕ УВЕЛИЧЕНИЕ
            sorted_recipes = sorted(recipe_data, key=lambda x: x['base_calories'])
            
            for data in sorted_recipes:
                if current_calories >= target_min:
                    break
                    
                if data['current_multiplier'] < 3:
                    new_multiplier = int(data['current_multiplier'] + 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    
                    logger.info(f"🔧 Увеличили {data['recipe'].name}: ×{new_multiplier} = {current_calories} ккал")
    
    # 🔥 ЭТАП 2: УМЕНЬШЕНИЕ ПРИ ПЕРЕБОРЕ
    elif current_calories > target_max:
        excess_from_100 = current_calories - total_target
        logger.info(f"🔧 Перебор от 100%: {excess_from_100} ккал ({excess_from_100/total_target*100:.1f}%)")
        
        # 🔥 ЕСЛИ ПЕРЕБОР БОЛЬШОЙ (>20%) - УМЕНЬШАЕМ НЕСКОЛЬКО БЛЮД
        if excess_from_100 > total_target * 0.2:
            logger.info(f"🔧 БОЛЬШОЙ ПЕРЕБОР! Уменьшаем несколько блюд...")
            
            # Сортируем блюда по множителю (убывание) - начинаем с самых увеличенных
            sorted_recipes = sorted(recipe_data, key=lambda x: x['current_multiplier'], reverse=True)
            
            for data in sorted_recipes:
                if current_calories <= target_max:
                    break
                    
                # Уменьшаем каждое блюдо до ×1 если нужно
                while data['current_multiplier'] > 1 and current_calories > target_max:
                    new_multiplier = int(data['current_multiplier'] - 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    
                    logger.info(f"🔧 Уменьшили {data['recipe'].name}: ×{new_multiplier} = {current_calories} ккал")
                    
                    # Обновляем текущий множитель для этого блюда
                    data['current_multiplier'] = new_multiplier
                    
                    if current_calories <= target_max:
                        break
        
        else:
            # 🔥 МАЛЫЙ ПЕРЕБОР - ПОЭТАПНОЕ УМЕНЬШЕНИЕ
            sorted_recipes = sorted(recipe_data, key=lambda x: x['base_calories'])
            
            for data in sorted_recipes:
                if current_calories <= target_max:
                    break
                    
                if data['current_multiplier'] > 1:
                    new_multiplier = int(data['current_multiplier'] - 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    
                    logger.info(f"🔧 Уменьшили {data['recipe'].name}: ×{new_multiplier} = {current_calories} ккал")
    
    # 🔥 ЭТАП 3: ТОЧНАЯ НАСТРОЙКА (если все еще не в диапазоне)
    current_calories = sum(float(r.calories) for r in adjusted_recipes)
    
    if not (target_min <= current_calories <= target_max):
        logger.info(f"🔧 ТОЧНАЯ НАСТРОЙКА: {current_calories} ккал (цель: {total_target})")
        
        # Обновляем данные для скорректированных рецептов
        adjusted_recipe_data = []
        for i, recipe in enumerate(adjusted_recipes):
            current_multiplier = float(getattr(recipe, 'portion_multiplier', 1.0))
            base_calories = float(recipe.calories) / current_multiplier
            adjusted_recipe_data.append({
                'index': i,
                'recipe': recipe,
                'current_multiplier': current_multiplier,
                'base_calories': base_calories,
                'current_calories': float(recipe.calories),
                'meal_type': recipe.meal_type
            })
        
        if current_calories < target_min:
            deficit = total_target - current_calories
            logger.info(f"🔧 Финальный дефицит: {deficit} ккал")
            
            # Ищем блюдо для точного увеличения
            for data in sorted(adjusted_recipe_data, key=lambda x: x['base_calories'], reverse=True):
                if data['current_multiplier'] < 3 and data['base_calories'] >= deficit * 0.5:
                    new_multiplier = int(data['current_multiplier'] + 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    logger.info(f"🔧 Финальное увеличение: {data['recipe'].name} до ×{new_multiplier}")
                    break
        
        elif current_calories > target_max:
            excess = current_calories - total_target
            logger.info(f"🔧 Финальный перебор: {excess} ккал")
            
            # Ищем блюдо для точного уменьшения
            for data in sorted(adjusted_recipe_data, key=lambda x: x['current_multiplier'], reverse=True):
                if data['current_multiplier'] > 1 and data['base_calories'] >= excess * 0.5:
                    new_multiplier = int(data['current_multiplier'] - 1)
                    adjusted_recipe = _adjust_portion(data['recipe'], new_multiplier)
                    adjusted_recipes[data['index']] = adjusted_recipe
                    current_calories = sum(float(r.calories) for r in adjusted_recipes)
                    logger.info(f"🔧 Финальное уменьшение: {data['recipe'].name} до ×{new_multiplier}")
                    break
    
    # 🔥🔥🔥 КОСТЫЛЬ В САМОМ КОНЦЕ: ЕСЛИ ВСЕ ЕЩЕ НЕДОБОР >100 ККАЛ - УВЕЛИЧИВАЕМ ПЕРЕКУС
    current_calories = sum(float(r.calories) for r in adjusted_recipes)
    
    if current_calories < target_min:
        final_deficit = total_target - current_calories
        
        if final_deficit > 100:
            # Ищем перекус в рецептах
            snack_data = None
            for data in recipe_data:
                if data['meal_type'] == 'snack' and data['current_multiplier'] < 3:
                    snack_data = data
                    break
            
            if snack_data:
                new_multiplier = int(snack_data['current_multiplier'] + 1)
                adjusted_recipe = _adjust_portion(snack_data['recipe'], new_multiplier)
                adjusted_recipes[snack_data['index']] = adjusted_recipe
                current_calories = sum(float(r.calories) for r in adjusted_recipes)
                
                logger.info(f"🔧🔥  увеличили перекус '{snack_data['recipe'].name}' до ×{new_multiplier} = {current_calories} ккал")
    
    # 🔥 ФИНАЛЬНАЯ ПРОВЕРКА
    final_calories = sum(float(r.calories) for r in adjusted_recipes)
    final_percentage = (final_calories / total_target) * 100
    
    if target_min <= final_calories <= target_max:
        logger.info(f"🎯 ИДЕАЛЬНЫЙ РЕЗУЛЬТАТ: {final_calories} ккал ({final_percentage:.1f}%)")
    else:
        logger.info(f"🎯 ФИНАЛЬНЫЙ РЕЗУЛЬТАТ: {final_calories} ккал ({final_percentage:.1f}%)")
    
    return adjusted_recipes[0], adjusted_recipes[1], adjusted_recipes[2], adjusted_recipes[3], final_calories


def get_or_generate_weekly_menu(user, daily_calories):
    """Получает существующее меню или генерирует новое на текущую неделю"""
    today = timezone.now().date()
    current_week_start = today - timedelta(days=today.weekday())

    try:
        # Пытаемся найти существующее меню на эту неделю
        weekly_menu = UserWeeklyMenu.objects.get(
            user=user,
            week_start_date=current_week_start
        )
        return weekly_menu.menu_data
    except UserWeeklyMenu.DoesNotExist:
        # Генерируем новое меню
        weekly_meal_plan = generate_optimized_weekly_meal_plan(daily_calories)

        # Сохраняем в базу
        UserWeeklyMenu.objects.create(
            user=user,
            week_start_date=current_week_start,
            menu_data=weekly_meal_plan
        )

        return weekly_meal_plan


def refresh_weekly_menu(user, daily_calories):
    """Принудительное обновление меню на текущую неделю"""
    today = timezone.now().date()
    current_week_start = today - timedelta(days=today.weekday())

    # Генерируем новое меню
    weekly_meal_plan = generate_optimized_weekly_meal_plan(daily_calories)

    # Обновляем или создаем запись
    UserWeeklyMenu.objects.update_or_create(
        user=user,
        week_start_date=current_week_start,
        defaults={'menu_data': weekly_meal_plan}
    )

    return weekly_meal_plan


def get_current_week_menu(user, daily_calories):
    """Автоматически обновляет меню в понедельник"""
    today = timezone.now().date()
    current_week_start = today - timedelta(days=today.weekday())

    try:
        weekly_menu = UserWeeklyMenu.objects.get(
            user=user,
            week_start_date=current_week_start
        )

        # Если сегодня понедельник и меню старое (создано до сегодняшнего дня)
        if today.weekday() == 0 and weekly_menu.created_at.date() < today:
            # Автоматически генерируем новое меню
            return refresh_weekly_menu(user, daily_calories)

        return weekly_menu.menu_data

    except UserWeeklyMenu.DoesNotExist:
        return get_or_generate_weekly_menu(user, daily_calories)
