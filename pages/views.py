from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import CategoryForm, PageForm
from .models import Page, PageCategory

IMAGE_TYPES = {
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
    '.webp': 'image/webp', '.gif': 'image/gif',
}



def owned_page(request, page_id):
    return get_object_or_404(Page, pk=page_id, owner=request.user)



def owned_category(request, category_id):
    return get_object_or_404(PageCategory, pk=category_id, owner=request.user)


@login_required
@never_cache
@require_safe
def pages(request):
    personal_pages = Page.objects.filter(owner=request.user).select_related('category')
    categories = PageCategory.objects.filter(owner=request.user).order_by('name')

    q = request.GET.get('q', '').strip()
    categoria = request.GET.get('categoria', '').strip()
    orden = request.GET.get('orden', 'az').strip()

    if q:
        personal_pages = personal_pages.filter(
            Q(title__icontains=q) | Q(content__icontains=q) | Q(category__name__icontains=q)
        )
    selected_category = None
    if categoria.isdigit():
        selected_category = categories.filter(pk=int(categoria)).first()
        if selected_category:
            personal_pages = personal_pages.filter(category=selected_category)

    ordering_map = {
        'az': ('title',),
        'za': ('-title',),
        'recientes': ('-updated', '-pk'),
        'antiguas': ('updated', 'pk'),
    }
    personal_pages = personal_pages.order_by(*ordering_map.get(orden, ('title',)))

    return render(request, 'pages/pages.html', {
        'pages': personal_pages,
        'categories': categories,
        'q': q,
        'selected_category': selected_category,
        'selected_category_id': str(selected_category.pk) if selected_category else '',
        'orden': orden if orden in ordering_map else 'az',
    })


@login_required
@never_cache
@require_safe
def page(request, page_id, page_slug=None):
    return render(request, 'pages/page.html', {'page': owned_page(request, page_id)})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def page_create(request):
    if request.method == 'POST':
        form = PageForm(request.POST, request.FILES, owner=request.user)
        if form.is_valid():
            new_page = form.save(commit=False)
            new_page.owner = request.user
            new_page.save()
            messages.success(request, '¡Página creada correctamente!')
            return redirect('pages')
    else:
        form = PageForm(owner=request.user)
    return render(request, 'pages/page_form.html', {'form': form, 'editing': False})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def page_update(request, page_id):
    current_page = owned_page(request, page_id)
    if request.method == 'POST':
        form = PageForm(request.POST, request.FILES, instance=current_page, owner=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Página actualizada correctamente!')
            return redirect('pages')
    else:
        form = PageForm(instance=current_page, owner=request.user)
    return render(request, 'pages/page_form.html', {'form': form, 'page': current_page, 'editing': True})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def page_delete(request, page_id):
    current_page = owned_page(request, page_id)
    if request.method == 'POST':
        current_page.delete()
        messages.success(request, 'Página eliminada correctamente.')
        return redirect('pages')
    return render(request, 'pages/page_confirm_delete.html', {'page': current_page})


@login_required
@never_cache
@require_safe
def page_image(request, page_id):
    current_page = owned_page(request, page_id)
    if not current_page.image:
        raise Http404('Imagen no disponible.')
    content_type = IMAGE_TYPES.get(Path(current_page.image.name).suffix.lower())
    if not content_type:
        raise Http404('Formato de imagen no disponible.')
    try:
        image_file = current_page.image.open('rb')
    except (FileNotFoundError, OSError) as exc:
        raise Http404('Imagen no disponible.') from exc
    response = FileResponse(image_file, content_type=content_type)
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def categories(request):
    category_list = PageCategory.objects.filter(owner=request.user).order_by('name')
    form = CategoryForm(request.POST if request.method == 'POST' else None, owner=request.user)
    if request.method == 'POST' and form.is_valid():
        category = form.save(commit=False)
        category.owner = request.user
        category.save()
        messages.success(request, 'Categoría creada correctamente.')
        return redirect('page_categories')
    return render(request, 'pages/categories.html', {'categories': category_list, 'form': form})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def category_delete(request, category_id):
    category = owned_category(request, category_id)
    if request.method == 'POST':
        category.delete()
        messages.success(request, 'Categoría eliminada correctamente.')
        return redirect('page_categories')
    return render(request, 'pages/category_confirm_delete.html', {'category': category})
