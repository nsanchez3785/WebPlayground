from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivatePageStorage(FileSystemStorage):
    """These files are served only by the authenticated page_image view."""

    def url(self, name):
        raise NotImplementedError('Las imagenes de paginas no tienen una URL publica.')


def private_page_storage():
    return PrivatePageStorage(location=Path(settings.BASE_DIR) / 'private_page_images')
