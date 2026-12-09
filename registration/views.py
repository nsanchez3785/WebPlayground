from pathlib import Path

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .account_forms import (
    CambioCorreoForm,
    EliminarCuentaForm,
    InicioSesionForm,
    PerfilForm,
    PersonalizacionForm,
)
from .forms import MENSAJE_EMAIL_DUPLICADO, RegistroForm, correo_en_uso
from .models import Perfil

IMAGE_TYPES = {
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
    '.webp': 'image/webp', '.gif': 'image/gif',
}


@never_cache
@require_http_methods(['GET', 'POST'])
def inicio(request):
    if request.method == 'POST':
        form = InicioSesionForm(request, data=request.POST)
        if form.is_valid():
            usuario = form.get_user()
            login(request, usuario)
            destino = request.POST.get('next', '')
            if destino and url_has_allowed_host_and_scheme(
                destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(destino)
            return redirect('home')
    else:
        form = InicioSesionForm(request)

    response = render(request, 'registration/login.html', {
        'form': form,
        'next': request.POST.get('next', '') if request.method == 'POST' else request.GET.get('next', ''),
    })
    response['Referrer-Policy'] = 'strict-origin'
    return response



def registro(request):
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    usuario = form.save()
            except IntegrityError:
                if correo_en_uso(form.cleaned_data['email']):
                    form.add_error('email', MENSAJE_EMAIL_DUPLICADO)
                else:
                    raise
            else:
                login(request, usuario)
                return redirect('home')
    else:
        form = RegistroForm()

    return render(request, 'registration/registro.html', {'form': form})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def perfil(request):
    actual, _ = Perfil.objects.get_or_create(usuario=request.user)
    if request.method == 'POST':
        form = PerfilForm(request.POST, request.FILES, instance=actual, user=request.user)
        if form.is_valid():
            profile = form.save(commit=False)
            user_fields = []
            nombres = form.cleaned_data['nombres'].strip()
            apellidos = form.cleaned_data['apellidos'].strip()
            if request.user.first_name != nombres:
                request.user.first_name = nombres
                user_fields.append('first_name')
            if request.user.last_name != apellidos:
                request.user.last_name = apellidos
                user_fields.append('last_name')
            if user_fields:
                request.user.save(update_fields=user_fields)

            fields = ['direccion', 'celular', 'biografia']
            if form.cleaned_data.get('quitar_foto'):
                profile.foto = ''
                profile.avatar_modo = 'icono'
                fields.extend(['foto', 'avatar_modo'])
            elif isinstance(form.cleaned_data.get('foto'), UploadedFile):
                profile.avatar_modo = 'foto'
                fields.extend(['foto', 'avatar_modo'])
            if form.cleaned_data.get('quitar_banner'):
                profile.banner = ''
                fields.append('banner')
            elif isinstance(form.cleaned_data.get('banner'), UploadedFile):
                fields.append('banner')
            profile.save(update_fields=fields)
            messages.success(request, '¡Perfil actualizado correctamente!')
            return redirect('perfil')
    else:
        form = PerfilForm(instance=actual, user=request.user)
    return render(request, 'registration/perfil.html', {'form': form, 'perfil': actual})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def personalizacion(request):
    actual, _ = Perfil.objects.get_or_create(usuario=request.user)
    if request.method == 'POST':
        form = PersonalizacionForm(request.POST, instance=actual)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.save(update_fields=['avatar_modo', 'avatar_color', 'tema'])
            messages.success(request, '¡Personalización guardada!')
            return redirect('personalizacion')
    else:
        form = PersonalizacionForm(instance=actual)
    return render(request, 'registration/personalizacion.html', {'form': form})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def eliminar_cuenta(request):
    request.session['confirmar_eliminacion_iniciada'] = True
    form = EliminarCuentaForm(request.user, request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        username = request.user.get_username()
        user = request.user
        logout(request)
        user.delete()
        request.session['confirmar_eliminacion_iniciada'] = False
        messages.success(request, f'La cuenta {username} fue eliminada correctamente.')
        return redirect('home')
    return render(request, 'registration/eliminar_cuenta.html', {'form': form})


@login_required
@never_cache
@require_safe
def foto_perfil(request):
    actual = Perfil.objects.filter(usuario=request.user).first()
    if not actual or not actual.foto:
        raise Http404('Foto no disponible.')
    content_type = IMAGE_TYPES.get(Path(actual.foto.name).suffix.lower())
    if not content_type:
        raise Http404('Foto no disponible.')
    try:
        file = actual.foto.open('rb')
    except (OSError, FileNotFoundError) as exc:
        raise Http404('Foto no disponible.') from exc
    response = FileResponse(file, content_type=content_type)
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@login_required
@never_cache
@require_safe
def banner_perfil(request):
    actual = Perfil.objects.filter(usuario=request.user).first()
    if not actual or not actual.banner:
        raise Http404('Banner no disponible.')
    content_type = IMAGE_TYPES.get(Path(actual.banner.name).suffix.lower())
    if not content_type:
        raise Http404('Banner no disponible.')
    try:
        file = actual.banner.open('rb')
    except (OSError, FileNotFoundError) as exc:
        raise Http404('Banner no disponible.') from exc
    response = FileResponse(file, content_type=content_type)
    response['X-Content-Type-Options'] = 'nosniff'
    return response
