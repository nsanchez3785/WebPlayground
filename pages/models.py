import logging
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .storage import private_page_storage

logger = logging.getLogger(__name__)



def page_image_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f'pages/{uuid4().hex}{extension}'


class PageCategory(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='page_categories',
        verbose_name='Usuario',
    )
    name = models.CharField('Nombre', max_length=80)
    created = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')

    class Meta:
        verbose_name = 'categoría'
        verbose_name_plural = 'categorías'
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'name'], name='pages_unique_category_per_owner'),
        ]

    def __str__(self):
        return self.name


class Page(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='personal_pages',
        verbose_name='Usuario',
    )
    category = models.ForeignKey(
        PageCategory,
        on_delete=models.SET_NULL,
        related_name='pages',
        verbose_name='Categoría',
        null=True,
        blank=True,
    )
    title = models.CharField(verbose_name='Título', max_length=200)
    image = models.ImageField(
        verbose_name='Imagen', upload_to=page_image_path, storage=private_page_storage,
    )
    content = models.TextField(verbose_name='Descripción')
    order = models.SmallIntegerField(verbose_name='Orden', default=0)
    created = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')
    updated = models.DateTimeField(auto_now=True, verbose_name='Fecha de actualización')

    class Meta:
        verbose_name = 'página'
        verbose_name_plural = 'páginas'
        ordering = ['-updated', '-pk']

    def __str__(self):
        return self.title



def delete_image_after_commit(storage, name, using):
    if not name:
        return

    def cleanup():
        try:
            if not Page.objects.using(using).filter(image=name).exists():
                storage.delete(name)
        except Exception:
            logger.exception('No se pudo eliminar una imagen de paginas.')

    transaction.on_commit(cleanup, using=using)


@receiver(pre_save, sender=Page)
def remember_old_image(sender, instance, using, raw=False, **kwargs):
    instance._old_image_name = ''
    if not raw and instance.pk:
        instance._old_image_name = (
            sender.objects.using(using).filter(pk=instance.pk)
            .values_list('image', flat=True).first() or ''
        )


@receiver(post_save, sender=Page)
def delete_replaced_image(sender, instance, using, raw=False, update_fields=None, **kwargs):
    if raw or (update_fields is not None and 'image' not in update_fields):
        return
    old_name = getattr(instance, '_old_image_name', '')
    if old_name and old_name != instance.image.name:
        delete_image_after_commit(instance.image.storage, old_name, using)


@receiver(post_delete, sender=Page)
def delete_removed_image(sender, instance, using, **kwargs):
    delete_image_after_commit(instance.image.storage, instance.image.name, using)
