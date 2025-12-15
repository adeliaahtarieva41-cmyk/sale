from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User  # Добавьте этот импорт
from django.contrib import messages
from django.db.models import Q, Avg, Count
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.utils import timezone  # Добавьте этот импорт
from .models import Product, Review, Category, Profile, Exchange
from .forms import ProductForm, ReviewForm, UserRegistrationForm, UserProfileForm
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie
from django.core.cache import cache


@cache_page(60 * 15)  # Кэширование на 15 минут
@vary_on_cookie
def home(request):
    # Получаем все доступные товары
    products = Product.objects.filter(status='available')

    # Фильтрация по категории
    category_id = request.GET.get('category')
    if category_id:
        products = products.filter(category_id=category_id)

    # Поиск
    search_query = request.GET.get('q')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(article__icontains=search_query)
        )

    # Сортировка
    sort_by = request.GET.get('sort', 'newest')
    if sort_by == 'price_low':
        products = products.order_by('price')
    elif sort_by == 'price_high':
        products = products.order_by('-price')
    elif sort_by == 'popular':
        products = products.annotate(
            review_count=Count('reviews')
        ).order_by('-review_count')
    else:  # newest
        products = products.order_by('-created_at')

    # Пагинация
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = Category.objects.all()

    context = {
        'products': page_obj,
        'categories': categories,
        'page_obj': page_obj,
    }
    return render(request, 'game/home.html', context)


def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Увеличиваем счетчик просмотров
    product.views += 1
    product.save(update_fields=['views'])

    # Похожие товары
    similar_products = Product.objects.filter(
        category=product.category,
        status='available'
    ).exclude(id=product.id)[:4]

    context = {
        'product': product,
        'similar_products': similar_products,
    }
    return render(request, 'game/product_detail.html', context)


def product_reviews(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    reviews = Review.objects.filter(product=product).order_by('-created_at')

    # Пагинация отзывов
    paginator = Paginator(reviews, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Распределение оценок для статистики
    rating_distribution = {}
    for i in range(1, 6):
        rating_distribution[str(i)] = reviews.filter(rating=i).count()

    context = {
        'product': product,
        'reviews': page_obj,
        'rating_distribution': rating_distribution,
        'page_obj': page_obj,
    }
    return render(request, 'game/product_reviews.html', context)


@login_required
def add_review(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Проверяем, не оставлял ли уже пользователь отзыв на этот товар
    if Review.objects.filter(product=product, author=request.user).exists():
        messages.warning(request, 'Вы уже оставляли отзыв на этот товар!')
        return redirect('product_reviews', product_id=product.id)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.author = request.user
            review.save()
            messages.success(request, 'Ваш отзыв успешно добавлен!')
            return redirect('product_reviews', product_id=product.id)
    else:
        form = ReviewForm()

    context = {
        'form': form,
        'product': product,
    }
    return render(request, 'game/add_review.html', context)


@login_required
def profile(request):
    user = request.user
    user_products = Product.objects.filter(user=user, status='available')
    user_reviews = Review.objects.filter(author=user)

    # Получаем или создаем профиль
    profile, created = Profile.objects.get_or_create(user=user)

    # Статистика
    user_products_count = user_products.count()
    user_reviews_count = user_reviews.count()
    user_exchanges_count = Exchange.objects.filter(
        Q(product1__user=user) | Q(product2__user=user)
    ).count()

    context = {
        'user': user,
        'profile': profile,
        'user_products': user_products[:4],
        'user_products_count': user_products_count,
        'user_reviews_count': user_reviews_count,
        'user_exchanges_count': user_exchanges_count,
    }
    return render(request, 'game/profile.html', context)


@login_required
def update_profile(request):
    user = request.user
    profile, created = Profile.objects.get_or_create(user=user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=profile, user=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль успешно обновлен!')
            return redirect('profile')
    else:
        form = UserProfileForm(instance=profile, user=user)

    context = {
        'form': form,
        'profile': profile,
    }
    return render(request, 'game/update_profile.html', context)


@login_required
def add_product(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.user = request.user
            product.save()
            messages.success(request, 'Товар успешно добавлен!')
            return redirect('product_detail', product_id=product.id)
    else:
        form = ProductForm()

    context = {
        'form': form,
    }
    return render(request, 'game/add_product.html', context)


@login_required
def my_products(request):
    products = Product.objects.filter(user=request.user).order_by('-created_at')

    # Пагинация
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'products': page_obj,
        'page_obj': page_obj,
    }
    return render(request, 'game/my_products.html', context)


def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно!')
            return redirect('home')
    else:
        form = UserRegistrationForm()

    context = {
        'form': form,
    }
    return render(request, 'game/register.html', context)


def custom_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, 'Вы успешно вошли в систему!')
            return redirect('home')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')

    return render(request, 'game/login.html')


@login_required
def custom_logout(request):
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы!')
    return redirect('home')


@login_required
def initiate_exchange(request, product_id):
    product = get_object_or_404(Product, id=product_id, status='available')
    my_products = Product.objects.filter(
        user=request.user,
        status='available'
    ).exclude(id=product_id)

    if request.method == 'POST':
        my_product_id = request.POST.get('my_product')
        my_product = get_object_or_404(Product, id=my_product_id, user=request.user)

        exchange = Exchange.objects.create(
            product1=my_product,
            product2=product,
            status='pending'
        )

        # Отправка уведомления владельцу товара
        messages.success(request, f'Предложение обмена отправлено владельцу {product.name}')
        return redirect('my_exchanges')

    context = {
        'product': product,
        'my_products': my_products,
    }
    return render(request, 'game/initiate_exchange.html', context)


@login_required
def my_exchanges(request):
    exchanges = Exchange.objects.filter(
        Q(product1__user=request.user) | Q(product2__user=request.user)
    ).order_by('-created_at')

    context = {
        'exchanges': exchanges,
    }
    return render(request, 'game/my_exchanges.html', context)


# API endpoint для получения статистики
def api_stats(request):
    if request.method == 'GET':
        total_products = Product.objects.count()
        total_users = User.objects.count()
        total_exchanges = Exchange.objects.count()
        avg_rating = Review.objects.aggregate(Avg('rating'))['rating__avg'] or 0

        return JsonResponse({
            'total_products': total_products,
            'total_users': total_users,
            'total_exchanges': total_exchanges,
            'average_rating': round(avg_rating, 2),
            'timestamp': timezone.now().isoformat(),
        })


# Поиск с автодополнением
def autocomplete_search(request):
    if 'term' in request.GET:
        qs = Product.objects.filter(
            Q(name__icontains=request.GET.get('term')) |
            Q(article__icontains=request.GET.get('term'))
        ).filter(status='available')[:10]

        titles = list(qs.values_list('name', flat=True))
        return JsonResponse(titles, safe=False)

    return JsonResponse([], safe=False)


# Функция для управления обменом
@login_required
def manage_exchange(request, exchange_id, action):
    exchange = get_object_or_404(Exchange, id=exchange_id)

    # Проверяем, что пользователь является владельцем одного из товаров
    if exchange.product1.user != request.user and exchange.product2.user != request.user:
        messages.error(request, 'У вас нет прав для управления этим обменом.')
        return redirect('my_exchanges')

    if action == 'accept':
        # Проверяем, что товары все еще доступны
        if exchange.product1.status == 'available' and exchange.product2.status == 'available':
            exchange.status = 'approved'
            exchange.save()

            # Меняем статус товаров
            exchange.product1.status = 'reserved'
            exchange.product2.status = 'reserved'
            exchange.product1.save()
            exchange.product2.save()

            messages.success(request, 'Обмен подтвержден! Товары зарезервированы.')
        else:
            messages.error(request, 'Один из товаров больше не доступен для обмена.')

    elif action == 'complete':
        if exchange.status == 'approved':
            exchange.status = 'completed'
            exchange.completed_at = timezone.now()
            exchange.save()

            # Меняем владельцев товаров
            product1_user = exchange.product1.user
            product2_user = exchange.product2.user

            exchange.product1.user = product2_user
            exchange.product2.user = product1_user
            exchange.product1.status = 'exchanged'
            exchange.product2.status = 'exchanged'
            exchange.product1.save()
            exchange.product2.save()

            messages.success(request, 'Обмен успешно завершен!')

    elif action == 'reject':
        exchange.status = 'cancelled'
        exchange.save()

        # Возвращаем товарам статус доступности, если они были зарезервированы
        if exchange.product1.status == 'reserved':
            exchange.product1.status = 'available'
            exchange.product1.save()
        if exchange.product2.status == 'reserved':
            exchange.product2.status = 'available'
            exchange.product2.save()

        messages.info(request, 'Обмен отменен.')

    return redirect('my_exchanges')


# Функция для получения товаров пользователя в формате JSON
@login_required
def get_user_products_json(request):
    products = Product.objects.filter(user=request.user, status='available')
    data = [
        {
            'id': product.id,
            'name': product.name,
            'price': str(product.price),
            'category': product.category.name if product.category else 'Без категории',
            'image_url': product.image.url if product.image else ''
        }
        for product in products
    ]
    return JsonResponse(data, safe=False)


# Функция для добавления товара в избранное
@login_required
def toggle_favorite(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Использовать модель Favorite вместо Profile
    favorite, created = Favorite.objects.get_or_create(
        user=request.user,
        product=product
    )

    if not created:
        # Если уже существует - удаляем (снимаем лайк)
        favorite.delete()
        is_favorite = False
        message = 'Товар удален из избранного'
    else:
        is_favorite = True
        message = 'Товар добавлен в избранное'

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'is_favorite': is_favorite,
            'message': message
        })

    messages.info(request, message)
    return redirect('product_detail', product_id=product_id)


@login_required
def favorites(request):
    # Получаем избранные товары через модель Favorite
    favorites = Favorite.objects.filter(user=request.user).select_related('product')

    context = {
        'favorites': favorites
    }
    return render(request, 'game/favorites.html', context)