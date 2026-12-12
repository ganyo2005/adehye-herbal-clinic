from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Product

SORT_OPTIONS = {
    "newest": ("-created_at", "Newest"),
    "price_asc": ("price", "Price: low to high"),
    "price_desc": ("-price", "Price: high to low"),
    "name": ("name", "Name A–Z"),
}


def product_list(request):
    products = Product.objects.visible().select_related("category")
    categories = Category.objects.filter(is_active=True)

    query = request.GET.get("q", "").strip()[:100]
    if query:
        products = products.filter(Q(name__icontains=query) | Q(short_description__icontains=query))

    active_category = None
    category_slug = request.GET.get("category", "").strip()
    if category_slug:
        active_category = categories.filter(slug=category_slug).first()
        if active_category:
            products = products.filter(category=active_category)

    if request.GET.get("in_stock") == "1":
        products = products.filter(stock__gt=0)

    sort = request.GET.get("sort", "newest")
    if sort not in SORT_OPTIONS:
        sort = "newest"
    products = products.order_by(SORT_OPTIONS[sort][0])

    page = Paginator(products, 12).get_page(request.GET.get("page"))

    # Keep current filters when moving between pages.
    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "products/product_list.html", {
        "page_obj": page,
        "products": page.object_list,
        "categories": categories,
        "active_category": active_category,
        "query": query,
        "sort": sort,
        "sort_options": {k: v[1] for k, v in SORT_OPTIONS.items()},
        "in_stock_only": request.GET.get("in_stock") == "1",
        "querystring": params.urlencode(),
    })


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.visible().select_related("category"), slug=slug)
    related = (
        Product.objects.visible()
        .filter(category=product.category)
        .exclude(pk=product.pk)[:4]
    )
    return render(request, "products/product_detail.html", {
        "product": product,
        "extra_images": product.images.all(),
        "related_products": related,
    })
