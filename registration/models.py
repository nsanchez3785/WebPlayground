import logging
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver

from .profile_storage import private_profile_storage

logger = logging.getLogger(__name__)
COLORES = [
    ('rosa', 'Rosa'), ('morado', 'Morado'), ('celeste', 'Celeste'),
    ('verde', 'Verde'), ('amarillo', 'Amarillo'), ('azul', 'Azul'), ('gris', 'Gris'),
]
MODOS_AVATAR = [('icono', 'Icono de usuario'), ('foto', 'Mi foto de perfil')]


def profile_image_path(instance, filename):
    return f'avatars/{uuid4().hex}{Path(filename).suffix.lower()}'


def profile_banner_path(instance, filename):
    return f'banners/{uuid4().hex}{Path(filename).suffix.lower()}'


class Perfil(models.Model):
    id = models.BigAutoField(primary_key=True)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil_personal',
        verbose_name='Usuario',
    )
    direccion = models.CharField('Dirección', max_length=250, blank=True)
    celular = models.CharField('Número de celular', max_length=25, blank=True)
    biografia = models.TextField('Biografía', max_length=600, blank=True)
    foto = models.ImageField(
        'Foto de perfil', upload_to=profile_image_path,
        storage=private_profile_storage, blank=True,
    )
    banner = models.ImageField(
        'Banner del perfil', upload_to=profile_banner_path,
        storage=private_profile_storage, blank=True,
    )
    avatar_modo = models.CharField('Imagen de perfil', max_length=5, choices=MODOS_AVATAR, default='icono')
    avatar_color = models.CharField('Color del icono', max_length=8, choices=COLORES, default='gris')
    tema = models.CharField('Color de la interfaz', max_length=8, choices=COLORES, default='gris')
    correo_pendiente = models.EmailField(max_length=254, blank=True)
    correo_token = models.CharField(max_length=64, blank=True)
    correo_estado = models.CharField(max_length=64, blank=True)
    correo_solicitado = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'perfil'
        verbose_name_plural = 'perfiles'

    def __str__(self):
        return self.usuario.get_username()



def _delete_file_after_commit(storage, name, using, field_name):
    if not name:
        return

    def cleanup():
        try:
            if not Perfil.objects.using(using).filter(**{field_name: name}).exists():
                storage.delete(name)
        except Exception:
            logger.exception('No se pudo eliminar un archivo anterior del perfil.')

    transaction.on_commit(cleanup, using=using)


@receiver(pre_save, sender=Perfil)
def remember_previous_files(sender, instance, using, raw=False, **kwargs):
    instance._old_photo = ''
    instance._old_banner = ''
    if not raw and instance.pk:
        values = sender.objects.using(using).filter(pk=instance.pk).values_list('foto', 'banner').first()
        if values:
            instance._old_photo = values[0] or ''
            instance._old_banner = values[1] or ''


@receiver(post_save, sender=Perfil)
def cleanup_replaced_files(sender, instance, using, raw=False, update_fields=None, **kwargs):
    if raw:
        return
    if update_fields is None or 'foto' in update_fields:
        old = getattr(instance, '_old_photo', '')
        if old and old != instance.foto.name:
            _delete_file_after_commit(instance.foto.storage, old, using, 'foto')
    if update_fields is None or 'banner' in update_fields:
        old_banner = getattr(instance, '_old_banner', '')
        if old_banner and old_banner != instance.banner.name:
            _delete_file_after_commit(instance.banner.storage, old_banner, using, 'banner')


@receiver(post_delete, sender=Perfil)
def cleanup_deleted_profile(sender, instance, using, **kwargs):
    _delete_file_after_commit(instance.foto.storage, instance.foto.name, using, 'foto')
    _delete_file_after_commit(instance.banner.storage, instance.banner.name, using, 'banner')
