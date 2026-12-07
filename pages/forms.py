from django import forms
from django.core.files.uploadedfile import UploadedFile

from .models import Page

IMAGE_FORMATS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif'}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000


class PageForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = ['title', 'image', 'content']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'Escribe el título',
            }),
            'image': forms.FileInput(attrs={
                'class': 'form-control-file', 'accept': 'image/jpeg,image/png,image/webp,image/gif',
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 6, 'placeholder': 'Escribe la descripción de tu página',
            }),
        }
        help_texts = {'image': 'JPG, PNG, WEBP o GIF. Máximo 5 MB.'}

    def clean_image(self):
        image = self.cleaned_data['image']
        if not isinstance(image, UploadedFile):
            return image  # Keep the existing image when editing.
        if image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError('La imagen no puede pesar más de 5 MB.')
        # Django's ImageField has already checked the file with Pillow.
        decoded = getattr(image, 'image', None)
        extension = IMAGE_FORMATS.get(getattr(decoded, 'format', None))
        if not extension:
            raise forms.ValidationError('Selecciona una imagen JPG, PNG, WEBP o GIF.')
        if decoded.width * decoded.height > MAX_PIXELS:
            raise forms.ValidationError('La imagen es demasiado grande (máximo 16 megapíxeles).')
        image.name = 'imagen' + extension
        image.seek(0)
        return image
