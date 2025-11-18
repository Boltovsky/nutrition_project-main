from datetime import timedelta

from django.utils import timezone
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.shortcuts import render

from ..models import DailyMenuProgress, DailyReward, Recipe, CustomUser


@staff_member_required
def adherence_stats(request):
    """Страница статистики соблюдения меню пользователями"""
    today = timezone.now().date()
    month_ago = today - timedelta(days=30)

    # TOP рецептов по количеству выполнений за последние 30 дней
    top_recipes = (
        DailyMenuProgress.objects
        .filter(is_completed=True, date__gte=month_ago)
        .values('recipe__id', 'recipe__name', 'meal_type')
        .annotate(times_completed=Count('id'))
        .order_by('-times_completed')[:10]
    )

    # Статистика по дням: сколько пользователей полностью соблюли меню
    daily_rewards = (
        DailyReward.objects
        .filter(date__gte=month_ago)
        .values('date')
        .annotate(users_completed=Count('user', distinct=True))
        .order_by('-date')
    )

    total_users = CustomUser.objects.count()
    total_days_with_rewards = DailyReward.objects.filter(date__gte=month_ago).count()

    context = {
        'top_recipes': top_recipes,
        'daily_rewards': daily_rewards,
        'total_users': total_users,
        'total_days_with_rewards': total_days_with_rewards,
        'from_date': month_ago,
        'to_date': today,
    }
    return render(request, 'nutrition_app/adherence_stats.html', context)
