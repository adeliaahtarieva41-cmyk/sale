from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.db.models import Q, Avg, Count
from django.core.paginator import Paginator
from django.http import JsonResponse
from .models import Product, Review, Category, Profile, Exchange
from .forms import ProductForm, ReviewForm, UserRegistrationForm, UserProfileForm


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