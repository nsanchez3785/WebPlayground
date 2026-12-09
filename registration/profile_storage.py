from pathlib import Path
from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateProfileStorage(FileSystemStorage):
    def url(self, name):
        raise NotImplementedError('Las fotos de perfil no tienen una URL publica.')


def private_profile_storage():
    return PrivateProfileStorage(location=Path(settings.BASE_DIR) / 'private_profile_images')
