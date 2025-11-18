from django.urls import path
from .views import (
    register, user_login, user_logout, profile_setup, dashboard,
    calculate_calories, week_plan, day_plan, recipe_detail,
)
from nutrition_app.views.meal_views import refresh_weekly_plan, update_day_progress
from nutrition_app.views.telegram_views import telegram_link, telegram_unlink
from nutrition_app.views.stats_views import adherence_stats


urlpatterns = [
    path('', week_plan, name='index'), 
    path('register/', register, name='register'),
    path('login/', user_login, name='login'),
    path('logout/', user_logout, name='logout'),
    path('profile/setup/', profile_setup, name='profile_setup'),
    path('dashboard/', dashboard, name='dashboard'),
    path('calculate/', calculate_calories, name='calculate_calories'),
    path('week-plan/', week_plan, name='week_plan'),
    path('day/<str:day_key>/', day_plan, name='day_plan'),
    path('day/<str:day_key>/progress/', update_day_progress, name='update_day_progress'),
    path('recipe/<int:recipe_id>/', recipe_detail, name='recipe_detail'),
    path('telegram/link/', telegram_link, name='telegram_link'),
    path('telegram/unlink/', telegram_unlink, name='telegram_unlink'),
    path('refresh-plan/', refresh_weekly_plan, name='refresh_plan'),
    path('admin/adherence-stats/', adherence_stats, name='adherence_stats'),
]
