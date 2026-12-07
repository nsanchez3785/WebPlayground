from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import PageForm
from .models import Page

IMAGE_TYPES = {
    '.jpg': 'image/jpeg', '.png': 'image/png',
    '.webp': 'image/webp', '.gif': 'image/gif',
}


def owned_page(request, page_id):
    return get_object_or_404(Page, pk=page_id, owner=request.user)


@login_required
@never_cache
@require_safe
def pages(request):
    personal_pages = Page.objects.filter(owner=request.user)
    return render(request, 'pages/pages.html', {'pages': personal_pages})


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
        form = PageForm(request.POST, request.FILES)
        if form.is_valid():
            new_page = form.save(commit=False)
            new_page.owner = request.user
            new_page.save()
            messages.success(request, '¡Página creada correctamente!')
            return redirect('pages')
    else:
        form = PageForm()
    return render(request, 'pages/page_form.html', {'form': form, 'editing': False})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def page_update(request, page_id):
    current_page = owned_page(request, page_id)
    if request.method == 'POST':
        form = PageForm(request.POST, request.FILES, instance=current_page)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Página actualizada correctamente!')
            return redirect('pages')
    else:
        form = PageForm(instance=current_page)
    return render(request, 'pages/page_form.html', {
        'form': form, 'page': current_page, 'editing': True,
    })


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
