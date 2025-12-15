# game/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Основные маршруты
    path('', views.home, name='home'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),
    path('product/<int:product_id>/reviews/', views.product_reviews, name='product_reviews'),
    path('product/<int:product_id>/add-review/', views.add_review, name='add_review'),
    path('product/<int:product_id>/exchange/', views.initiate_exchange, name='initiate_exchange'),
    path('product/<int:product_id>/toggle-favorite/', views.toggle_favorite, name='toggle_favorite'),

    # Профиль
    path('profile/', views.profile, name='profile'),
    path('profile/update/', views.update_profile, name='update_profile'),
    path('profile/favorites/', views.favorites, name='favorites'),

    # Товары
    path('add-product/', views.add_product, name='add_product'),
    path('my-products/', views.my_products, name='my_products'),

    # Обмены
    path('my-exchanges/', views.my_exchanges, name='my_exchanges'),
    path('exchange/<int:exchange_id>/<str:action>/', views.manage_exchange, name='manage_exchange'),

    # Аутентификация
    path('register/', views.register, name='register'),
    path('login/', views.custom_login, name='login'),
    path('logout/', views.custom_logout, name='logout'),

    # API эндпоинты
    path('api/stats/', views.api_stats, name='api_stats'),
    path('api/autocomplete/', views.autocomplete_search, name='autocomplete_search'),
    path('api/user-products/', views.get_user_products_json, name='get_user_products_json'),

    # Allauth URLs (для социальной авторизации)
    path('accounts/', include('allauth.urls')),
]