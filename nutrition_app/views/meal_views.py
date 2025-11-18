from datetime import timedelta
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from ..models import UserProfile, DailyMenuProgress, DailyReward
from .utils import generate_optimized_weekly_meal_plan, _get_recipe_from_session, _adjust_portion, optimize_daily_calories


def calculate_calories(request):
    """Страница расчета калорий - только для неавторизованных пользователей"""
    if request.user.is_authenticated:
        # Для авторизованных пользователей используем данные из профиля
        return redirect('week_plan')

    if request.method == 'POST':
        # Получаем данные из формы
        gender = request.POST.get('gender')
        age = int(request.POST.get('age', 0))
        weight = float(request.POST.get('weight', 0))
        height = float(request.POST.get('height', 0))
        activity = request.POST.get('activity')
        goal = request.POST.get('goal')

        if not all([gender, age, weight, height, activity, goal]):
            messages.error(
                request, "Пожалуйста, заполните все поля для расчета.")
            return redirect('calculate_calories')

        # Базовый расчет BMR (формула Миффлина-Сан Жеора)
        if gender == 'male':
            bmr = 88.36 + (13.4 * weight) + \
                (4.8 * height) - (5.7 * age)
        else:
            bmr = 447.6 + (9.2 * weight) + \
                (3.1 * height) - (4.3 * age)

        # Коэффициенты активности
        activity_factors = {
            'sedentary': 1.2,
            'light': 1.375,
            'moderate': 1.55,
            'active': 1.725,
            'very_active': 1.9,
        }

        daily_calories = bmr * activity_factors.get(activity, 1.2)

        # Корректировка под цель
        if goal == 'loss':
            daily_calories *= 0.8  # Дефицит 20%
        elif goal == 'gain':
            daily_calories *= 1.1  # Профицит 10%

        daily_calories = round(daily_calories)

        # Сохраняем данные в сессии
        request.session['daily_calories'] = daily_calories
        request.session['user_data'] = {
            'gender': gender,
            'age': age,
            'weight': weight,
            'height': height,
            'activity': activity,
            'goal': goal
        }

        # Генерируем рацион на неделю
        weekly_meal_plan = generate_optimized_weekly_meal_plan(daily_calories)
        request.session['weekly_meal_plan'] = weekly_meal_plan

        return redirect('week_plan')

    return render(request, 'nutrition_app/calculate_calories.html')


def week_plan(request):
    """Страница с планом на неделю"""
    if request.user.is_authenticated:
        # Для авторизованных пользователей используем данные из профиля
        profile = get_object_or_404(UserProfile, user=request.user)
        daily_calories = profile.daily_calories
        user_data = {
            'goal': request.user.goal,
            'age': request.user.age,
            'weight': request.user.weight,
            'height': request.user.height,
            'activity': request.user.activity_level,
            'gender': request.user.gender
        }

        # Определяем начало текущей недели (понедельник)
        today = timezone.now().date()
        current_week_start = today - timedelta(days=today.weekday())
        weekly_plan_key = f'weekly_plan_{current_week_start}_{request.user.id}'

        # Проверяем, есть ли сохраненный план на текущую неделю
        if weekly_plan_key not in request.session:
            # Генерируем НОВЫЙ оптимизированный рацион на неделю
            weekly_meal_plan = generate_optimized_weekly_meal_plan(
                daily_calories)
            request.session[weekly_plan_key] = weekly_meal_plan
            request.session['weekly_plan_generated'] = today.isoformat()
            plan_generated_new = True
        else:
            # Используем сохраненный план
            weekly_meal_plan = request.session[weekly_plan_key]
            plan_generated_new = False

    else:
        # Для неавторизованных используем сессию (старая логика)
        weekly_meal_plan = request.session.get('weekly_meal_plan')
        daily_calories = request.session.get('daily_calories', 2000)
        user_data = request.session.get('user_data')

        if not weekly_meal_plan or not user_data:
            messages.info(
                request, "Пожалуйста, сначала рассчитайте вашу норму калорий.")
            return redirect('calculate_calories')

        plan_generated_new = False

    if not weekly_meal_plan:
        messages.error(
            request, "План питания не найден. Пожалуйста, попробуйте заново.")
        return redirect('calculate_calories')

    # Расчет калорий по дням
    days_russian = {
        'monday': 'Понедельник',
        'tuesday': 'Вторник',
        'wednesday': 'Среда',
        'thursday': 'Четверг',
        'friday': 'Пятница',
        'saturday': 'Суббота',
        'sunday': 'Воскресенье'
    }

    # Восстанавливаем рецепты из ID с учетом скорректированных порций
    week_days = []
    for day_key, day_data in weekly_meal_plan.items():
        breakfast = _get_recipe_from_session(day_data.get('breakfast_id'))
        lunch = _get_recipe_from_session(day_data.get('lunch_id'))
        snack = _get_recipe_from_session(day_data.get('snack_id'))
        dinner = _get_recipe_from_session(day_data.get('dinner_id'))

        # Если рецепты были изменены через корректировку порций - используем новые значения
        breakfast_multiplier = day_data.get('breakfast_multiplier', 1.0)
        lunch_multiplier = day_data.get('lunch_multiplier', 1.0)
        snack_multiplier = day_data.get('snack_multiplier', 1.0)
        dinner_multiplier = day_data.get('dinner_multiplier', 1.0)

        # Пересчитываем калории с учетом множителей
        day_actual = 0
        if breakfast:
            day_actual += breakfast.calories * breakfast_multiplier
        if lunch:
            day_actual += lunch.calories * lunch_multiplier
        if snack:
            day_actual += snack.calories * snack_multiplier
        if dinner:
            day_actual += dinner.calories * dinner_multiplier

        day_target = daily_calories
        day_accuracy = (day_actual / day_target) * 100 if day_target > 0 else 0

        # Определяем статус точности
        tolerance = day_target * 0.05
        if abs(day_actual - day_target) <= tolerance:
            accuracy_status = 'success'
            accuracy_text = 'В норме (±5%)'
        elif day_actual < day_target:
            accuracy_status = 'warning'
            accuracy_text = 'Ниже нормы'
        else:
            accuracy_status = 'danger'
            accuracy_text = 'Выше нормы'

        week_days.append({
            'key': day_key,
            'name': days_russian[day_key],
            'breakfast': breakfast,
            'lunch': lunch,
            'snack': snack,
            'dinner': dinner,
            'total_calories': day_actual,
            'target_calories': day_target,
            'accuracy_percentage': day_accuracy,
            'accuracy_status': accuracy_status,
            'accuracy_text': accuracy_text
        })

    context = {
        'week_days': week_days,
        'daily_calories': daily_calories,
        'user_data': user_data,
        'plan_generated_new': plan_generated_new,
        'is_authenticated': request.user.is_authenticated,
    }

    return render(request, 'nutrition_app/week_plan.html', context)


def day_plan(request, day_key):
    """Детальный план на конкретный день"""
    if request.user.is_authenticated:
        # Для авторизованных пользователей
        profile = get_object_or_404(UserProfile, user=request.user)
        daily_calories = profile.daily_calories
        user_data = {
            'goal': request.user.goal,
        }

        # Определяем начало текущей недели (понедельник)
        today = timezone.now().date()
        current_week_start = today - timedelta(days=today.weekday())
        weekly_plan_key = f'weekly_plan_{current_week_start}_{request.user.id}'

        # Получаем план из сессии
        weekly_meal_plan = request.session.get(weekly_plan_key)
        if not weekly_meal_plan or day_key not in weekly_meal_plan:
            messages.error(request, f'План на выбранный день не найден')
            return redirect('week_plan')
    else:
        # Для неавторизованных пользователей
        weekly_meal_plan = request.session.get('weekly_meal_plan')
        daily_calories = request.session.get('daily_calories', 2000)
        user_data = request.session.get('user_data')

        if not weekly_meal_plan or day_key not in weekly_meal_plan:
            messages.error(
                request, "План на выбранный день не найден. Пожалуйста, вернитесь к плану недели.")
            return redirect('week_plan')

    # Русские названия дней недели
    days_russian = {
        'monday': 'Понедельник',
        'tuesday': 'Вторник',
        'wednesday': 'Среда',
        'thursday': 'Четверг',
        'friday': 'Пятница',
        'saturday': 'Суббота',
        'sunday': 'Воскресенье'
    }

    day_data = weekly_meal_plan[day_key]

    # Восстанавливаем рецепты из ID с учетом скорректированных порций
    breakfast = _get_recipe_from_session(day_data.get('breakfast_id'))
    lunch = _get_recipe_from_session(day_data.get('lunch_id'))
    snack = _get_recipe_from_session(day_data.get('snack_id'))
    dinner = _get_recipe_from_session(day_data.get('dinner_id'))

    # Применяем корректировку порций к рецептам
    if all([breakfast, lunch, snack, dinner]):
        breakfast, lunch, snack, dinner, optimized_calories = optimize_daily_calories(
            breakfast, lunch, snack, dinner, float(daily_calories)
        )
        total_calories = optimized_calories

        # 🔥 ВАЖНО: Берем множители ИЗ СКОРРЕКТИРОВАННЫХ РЕЦЕПТОВ
        breakfast_multiplier = getattr(breakfast, 'portion_multiplier', 1.0)
        lunch_multiplier = getattr(lunch, 'portion_multiplier', 1.0)
        snack_multiplier = getattr(snack, 'portion_multiplier', 1.0)
        dinner_multiplier = getattr(dinner, 'portion_multiplier', 1.0)

        # Обновляем данные дня
        day_data.update({
            'breakfast_multiplier': breakfast_multiplier,
            'lunch_multiplier': lunch_multiplier,
            'snack_multiplier': snack_multiplier,
            'dinner_multiplier': dinner_multiplier,
            'total_calories': total_calories
        })
    else:
        total_calories = day_data.get('total_calories', 0)
        # Используем множители из сохраненных данных
        breakfast_multiplier = day_data.get('breakfast_multiplier', 1.0)
        lunch_multiplier = day_data.get('lunch_multiplier', 1.0)
        snack_multiplier = day_data.get('snack_multiplier', 1.0)
        dinner_multiplier = day_data.get('dinner_multiplier', 1.0)

    # Вычисляем отклонение и процент выполнения
    deviation = total_calories - daily_calories
    if daily_calories > 0:
        percentage = (total_calories / daily_calories) * 100
    else:
        percentage = 0

    request.session['current_day'] = day_key
    # Подготовка данных прогресса по дню (для авторизованных пользователей)
    current_date = None
    completed_breakfast = False
    completed_lunch = False
    completed_snack = False
    completed_dinner = False

    if request.user.is_authenticated:
        # Определяем дату этого day_key в текущей неделе
        today = timezone.now().date()
        current_week_start = today - timedelta(days=today.weekday())
        days_of_week = ['monday', 'tuesday', 'wednesday',
                        'thursday', 'friday', 'saturday', 'sunday']
        try:
            day_index = days_of_week.index(day_key)
        except ValueError:
            messages.error(request, "Некорректный день недели.")
            return redirect('week_plan')

        current_date = current_week_start + timedelta(days=day_index)

        progress_qs = DailyMenuProgress.objects.filter(
            user=request.user,
            date=current_date
        )
        progress_map = {p.meal_type: p.is_completed for p in progress_qs}

        completed_breakfast = progress_map.get('breakfast', False)
        completed_lunch = progress_map.get('lunch', False)
        completed_snack = progress_map.get('snack', False)
        completed_dinner = progress_map.get('dinner', False)

    context = {
        'day_key': day_key,
        'day_name': days_russian[day_key],
        'breakfast': breakfast,
        'lunch': lunch,
        'snack': snack,
        'dinner': dinner,
        'total_calories': total_calories,
        'daily_calories': daily_calories,
        'deviation': deviation,
        'percentage': percentage,
        'user_data': user_data,
        'is_authenticated': request.user.is_authenticated,
        'breakfast_multiplier': breakfast_multiplier,
        'lunch_multiplier': lunch_multiplier,
        'snack_multiplier': snack_multiplier,
        'dinner_multiplier': dinner_multiplier,

        # Данные прогресса по дню
        'current_date': current_date,
        'completed_breakfast': completed_breakfast,
        'completed_lunch': completed_lunch,
        'completed_snack': completed_snack,
        'completed_dinner': completed_dinner,
        'profile': profile if request.user.is_authenticated else None,
    }

    return render(request, 'nutrition_app/day_plan.html', context)


@login_required
@require_POST
def update_day_progress(request, day_key):
    """Сохранение того, какие приёмы пищи пользователь выполнил за день"""
    user = request.user

    # Определяем дату этого day_key в текущей неделе
    today = timezone.now().date()
    current_week_start = today - timedelta(days=today.weekday())
    days_of_week = ['monday', 'tuesday', 'wednesday',
                    'thursday', 'friday', 'saturday', 'sunday']
    try:
        day_index = days_of_week.index(day_key)
    except ValueError:
        messages.error(request, "Некорректный день недели.")
        return redirect('week_plan')

    current_date = current_week_start + timedelta(days=day_index)

    # Ключ плана на неделю для авторизованного пользователя
    weekly_plan_key = f'weekly_plan_{current_week_start}_{user.id}'
    weekly_meal_plan = request.session.get(weekly_plan_key)

    if not weekly_meal_plan or day_key not in weekly_meal_plan:
        messages.error(request, "Не найден план питания на этот день.")
        return redirect('day_plan', day_key=day_key)

    day_data = weekly_meal_plan[day_key]

    # Восстанавливаем рецепты
    breakfast = _get_recipe_from_session(day_data.get('breakfast_id'))
    lunch = _get_recipe_from_session(day_data.get('lunch_id'))
    snack = _get_recipe_from_session(day_data.get('snack_id'))
    dinner = _get_recipe_from_session(day_data.get('dinner_id'))

    def _save_meal_progress(meal_type, recipe, field_name):
        """Внутренняя функция для сохранения одного приёма пищи"""
        completed = request.POST.get(field_name) == 'on'
        if not recipe:
            return

        obj, created = DailyMenuProgress.objects.get_or_create(
            user=user,
            date=current_date,
            meal_type=meal_type,
            defaults={'recipe': recipe}
        )

        obj.recipe = recipe
        obj.is_completed = completed
        obj.completed_at = timezone.now() if completed else None
        obj.save()

    # Сохраняем по каждому приёму
    _save_meal_progress('breakfast', breakfast, 'breakfast_completed')
    _save_meal_progress('lunch', lunch, 'lunch_completed')
    _save_meal_progress('snack', snack, 'snack_completed')
    _save_meal_progress('dinner', dinner, 'dinner_completed')

    # Проверяем, все ли 4 приёма выполнены
    completed_meals = DailyMenuProgress.objects.filter(
        user=user,
        date=current_date,
        is_completed=True
    ).values_list('meal_type', flat=True)

    completed_set = set(completed_meals)
    full_day = {'breakfast', 'lunch', 'snack', 'dinner'}.issubset(completed_set)

    if full_day:
        # Начисляем звёзды, если ещё не начисляли за этот день
        reward_value = 10  # Можно вынести в настройки

        reward, created = DailyReward.objects.get_or_create(
            user=user,
            date=current_date,
            defaults={'reward': reward_value}
        )

        if created:
            profile = get_object_or_404(UserProfile, user=user)
            profile.stars_balance = profile.stars_balance + reward_value
            profile.total_completed_days = profile.total_completed_days + 1
            profile.save()
            messages.success(
                request,
                f"Отлично! Вы полностью соблюдали меню за день и получили {reward_value}⭐"
            )
        else:
            messages.info(request, "Меню за этот день уже было зачтено ранее 🙂")
    else:
        messages.success(request, "Прогресс по дню сохранён.")

    return redirect('day_plan', day_key=day_key)


def refresh_weekly_plan(request):
    """Принудительное обновление плана на неделю"""
    # 🔥 ПРИНУДИТЕЛЬНАЯ ПЕРЕЗАГРУЗКА ВСЕХ МОДУЛЕЙ
    import sys
    import importlib

    # Удаляем все наши модули из кэша
    modules_to_reload = []
    for module_name in list(sys.modules.keys()):
        if 'nutrition_app' in module_name or 'utils' in module_name:
            modules_to_reload.append(module_name)

    for module_name in modules_to_reload:
        if module_name in sys.modules:
            del sys.modules[module_name]

    # 🔥 ПЕРЕИМПОРТИРУЕМ ВСЕ С НУЛЯ
    from nutrition_app.views.utils import generate_optimized_weekly_meal_plan, calculate_user_calories

    if request.user.is_authenticated:
        daily_calories = calculate_user_calories(request.user)

        today = timezone.now().date()
        current_week_start = today - timedelta(days=today.weekday())
        weekly_plan_key = f'weekly_plan_{current_week_start}_{request.user.id}'

        # Удаляем старый план
        if weekly_plan_key in request.session:
            del request.session[weekly_plan_key]

        # Генерируем новый план
        weekly_meal_plan = generate_optimized_weekly_meal_plan(daily_calories)
        request.session[weekly_plan_key] = weekly_meal_plan
        request.session.save()

        messages.success(request, 'Меню на неделю успешно обновлено!')

    return redirect('week_plan')
