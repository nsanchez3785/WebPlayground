from django import forms
from django.core.files.uploadedfile import UploadedFile

from .models import Page, PageCategory

IMAGE_FORMATS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif'}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000


class CategoryForm(forms.ModelForm):
    class Meta:
        model = PageCategory
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'Ej. Universidad, Personal, Trabajo',
            }),
        }

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    def clean_name(self):
        value = self.cleaned_data['name'].strip()
        if self.owner and PageCategory.objects.filter(owner=self.owner, name__iexact=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ya tienes una categoría con ese nombre.')
        return value


class PageForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = ['title', 'category', 'image', 'content']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Escribe el título'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control-file', 'accept': 'image/jpeg,image/png,image/webp,image/gif'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 6, 'placeholder': 'Escribe la descripción de tu página'}),
        }
        help_texts = {'image': 'JPG, PNG, WEBP o GIF. Máximo 5 MB.'}

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)
        self.fields['category'].required = False
        self.fields['category'].empty_label = 'Sin categoría'
        if owner is not None:
            self.fields['category'].queryset = PageCategory.objects.filter(owner=owner).order_by('name')
        else:
            self.fields['category'].queryset = PageCategory.objects.none()

    def clean_category(self):
        category = self.cleaned_data['category']
        if category and self.owner and category.owner_id != self.owner.pk:
            raise forms.ValidationError('Selecciona una categoría válida.')
        return category

    def clean_image(self):
        image = self.cleaned_data['image']
        if not isinstance(image, UploadedFile):
            return image
        if image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError('La imagen no puede pesar más de 5 MB.')
        decoded = getattr(image, 'image', None)
        extension = IMAGE_FORMATS.get(getattr(decoded, 'format', None))
        if not extension:
            raise forms.ValidationError('Selecciona una imagen JPG, PNG, WEBP o GIF.')
        if decoded.width * decoded.height > MAX_PIXELS:
            raise forms.ValidationError('La imagen es demasiado grande (máximo 16 megapíxeles).')
        image.name = 'imagen' + extension
        image.seek(0)
        return image
