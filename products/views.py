from django.core.paginator import Paginator
from django.db.models import Case, DecimalField, F, Q, When
from django.shortcuts import get_object_or_404, redirect, render
from .models import Category, Product


def home(request):
    active_products = Product.objects.filter(is_active=True).select_related('category')
    featured_products = active_products.filter(is_featured=True)[:4]
    if not featured_products.exists():
        featured_products = active_products[:4]

    new_arrivals = active_products.order_by('-created_at')[:4]
    categories = Category.objects.all()[:6]

    context = {
        'featured_products': featured_products,
        'new_arrivals': new_arrivals,
        'categories': categories,
    }
    return render(request, 'home.html', context)


def product_list(request):
    products = Product.objects.filter(is_active=True).select_related('category').annotate(
        computed_price=Case(
            When(
                discount_price__isnull=False,
                discount_price__lt=F('price'),
                then=F('discount_price'),
            ),
            default=F('price'),
            output_field=DecimalField(max_digits=10, decimal_places=2),
        )
    )

    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    in_stock_only = request.GET.get('in_stock', '').strip() in ('1', 'true', 'on')
    featured_only = request.GET.get('featured', '').strip() in ('1', 'true', 'on')
    sort_by = request.GET.get('sort', 'newest').strip()

    selected_category = None
    if category_slug:
        selected_category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=selected_category)

    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
        )

    if min_price:
        try:
            products = products.filter(computed_price__gte=float(min_price))
        except ValueError:
            min_price = ''

    if max_price:
        try:
            products = products.filter(computed_price__lte=float(max_price))
        except ValueError:
            max_price = ''

    if in_stock_only:
        products = products.filter(stock_quantity__gt=0)

    if featured_only:
        products = products.filter(is_featured=True)

    sort_map = {
        'newest': ('-created_at', '-id'),
        'price_asc': ('computed_price', '-created_at'),
        'price_desc': ('-computed_price', '-created_at'),
        'popular': ('-sales_count', '-review_count', '-created_at'),
        'highest_rated': ('-rating', '-review_count', '-created_at'),
    }
    if sort_by not in sort_map:
        sort_by = 'newest'
    products = products.order_by(*sort_map[sort_by])

    paginator = Paginator(products, 8)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Preserve active filter parameters across pagination links
    filter_params = request.GET.copy()
    filter_params.pop('page', None)
    query_string = filter_params.urlencode()

    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'categories': Category.objects.all(),
        'selected_category': selected_category,
        'query': query,
        'min_price': min_price,
        'max_price': max_price,
        'in_stock_only': in_stock_only,
        'featured_only': featured_only,
        'sort_by': sort_by,
        'total_results': paginator.count,
        'query_string': query_string,
    }
    return render(request, 'product_list.html', context)


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('gallery_images'),
        pk=pk,
        is_active=True,
    )
    related_products = (
        Product.objects.filter(category=product.category, is_active=True)
        .exclude(pk=product.pk)
        .select_related('category')[:4]
    )

    context = {
        'product': product,
        'related_products': related_products,
    }
    return render(request, 'product_detail.html', context)


def product_detail_by_slug(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    return redirect('products:product_detail', pk=product.pk)


def support_view(request):
    return render(request, 'pages/support.html')


def privacy_policy_view(request):
    return render(request, 'pages/privacy.html')


def terms_view(request):
    return render(request, 'pages/terms.html')
