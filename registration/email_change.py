"""A pending email never replaces the account address until explicit verification."""
import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .account_forms import CambioCorreoForm
from .forms import MENSAJE_EMAIL_DUPLICADO, correo_en_uso
from .models import Perfil

logger = logging.getLogger(__name__)
User = get_user_model()
VALIDITY = timedelta(hours=24)
COOLDOWN = timedelta(seconds=60)
PENDING_FIELDS = ['correo_pendiente', 'correo_token', 'correo_estado', 'correo_solicitado']


def token_digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()



def account_state(user):
    return salted_hmac(
        'registration.email-change.v1',
        f'{user.pk}:{user.email}:{user.password}', algorithm='sha256',
    ).hexdigest()



def valid_token(profile, user, token):
    return bool(
        profile and profile.correo_pendiente and profile.correo_solicitado
        and timezone.now() < profile.correo_solicitado + VALIDITY
        and constant_time_compare(profile.correo_token, token_digest(token))
        and constant_time_compare(profile.correo_estado, account_state(user))
    )


class EmailDeliveryFailed(Exception):
    pass


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def cambiar_correo(request):
    profile, _ = Perfil.objects.get_or_create(usuario=request.user)
    form = CambioCorreoForm(request.user, request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email']
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                profile = Perfil.objects.select_for_update().get(usuario=user)
                if not user.check_password(form.cleaned_data['password']):
                    form.add_error('password', 'La contraseña actual es incorrecta.')
                elif email == user.email.strip().lower() or correo_en_uso(email):
                    form.add_error('email', MENSAJE_EMAIL_DUPLICADO)
                elif profile.correo_solicitado and timezone.now() < profile.correo_solicitado + COOLDOWN:
                    form.add_error(None, 'Espera un minuto antes de solicitar otro enlace.')
                else:
                    token = secrets.token_urlsafe(32)
                    profile.correo_pendiente = email
                    profile.correo_token = token_digest(token)
                    profile.correo_estado = account_state(user)
                    profile.correo_solicitado = timezone.now()
                    profile.save(update_fields=PENDING_FIELDS)
                    url = request.build_absolute_uri(reverse('verificar_correo', args=[token]))
                    body = (
                        f'Hola {user.get_username()},\n\n'
                        'Recibimos una solicitud para cambiar el correo de tu cuenta de Web Playground.\n\n'
                        'Inicia sesión en la misma cuenta y confirma el cambio en este enlace:\n\n'
                        f'{url}\n\n'
                        'El enlace vence en 24 horas y solo se puede usar una vez. '
                        'Tu correo anterior seguirá activo hasta la confirmación.\n\n'
                        'Si no solicitaste este cambio, ignora el mensaje.\n\nEquipo de Web Playground'
                    )
                    try:
                        if send_mail(
                            'Verifica tu nuevo correo - Web Playground', body,
                            settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False,
                        ) != 1:
                            raise EmailDeliveryFailed()
                    except Exception as exc:
                        raise EmailDeliveryFailed() from exc
                    messages.success(request, 'Enviamos un enlace al nuevo correo. Tu correo anterior sigue activo hasta que lo confirmes.')
                    return redirect('perfil')
        except EmailDeliveryFailed:
            logger.warning('No se pudo enviar la verificación del cambio de correo (usuario %s).', request.user.pk)
            form.add_error(None, 'No pudimos enviar el correo. Tu dirección actual no cambió. Intenta más tarde.')
            profile.refresh_from_db()
    return render(request, 'registration/cambiar_correo.html', {'form': form, 'perfil': profile})


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def verificar_correo(request, token):
    profile = Perfil.objects.filter(usuario=request.user).first()
    valid = valid_token(profile, request.user, token)
    error = ''
    if request.method == 'POST' and valid:
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                profile = Perfil.objects.select_for_update().filter(usuario=user).first()
                valid = valid_token(profile, user, token)
                if valid:
                    email = profile.correo_pendiente
                    if correo_en_uso(email):
                        error = 'El nuevo correo ya está registrado. Tu correo actual no cambió.'
                        valid = False
                    else:
                        user.email = email
                        user.save(update_fields=['email'])
                        profile.correo_pendiente = ''
                        profile.correo_token = ''
                        profile.correo_estado = ''
                        profile.correo_solicitado = None
                        profile.save(update_fields=PENDING_FIELDS)
                        messages.success(request, '¡Correo verificado y actualizado correctamente! Ya puedes iniciar sesión con tu nuevo correo.')
                        response = redirect('perfil')
                        response['Referrer-Policy'] = 'strict-origin'
                        return response
        except IntegrityError:
            error = 'El nuevo correo ya está registrado. Tu correo actual no cambió.'
            valid = False
    response = render(request, 'registration/verificar_correo.html', {
        'validlink': valid, 'nuevo_correo': profile.correo_pendiente if valid else '', 'error': error,
    })
    response['Referrer-Policy'] = 'strict-origin'
    return response
