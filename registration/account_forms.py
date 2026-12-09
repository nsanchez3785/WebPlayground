import re

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.files.uploadedfile import UploadedFile
from django.db.models.functions import Lower, Trim

from .models import Perfil
from .forms import correo_en_uso, MENSAJE_EMAIL_DUPLICADO

User = get_user_model()
IMAGE_FORMATS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif'}
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000


class InicioSesionForm(AuthenticationForm):
    username = forms.CharField(
        label='Usuario o correo electrónico', max_length=254,
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autofocus': True,
                                      'maxlength': 254, 'placeholder': 'Usuario o correo electrónico'}),
    )
    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'El usuario, correo o contraseña no son correctos.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].max_length = 254
        self.fields['username'].widget.attrs['maxlength'] = 254
        self.fields['password'].widget.attrs.update({
            'placeholder': 'Contraseña', 'autocomplete': 'current-password',
        })

    def clean(self):
        identifier = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')
        if identifier and password:
            self.user_cache = authenticate(self.request, username=identifier, password=password)
            if self.user_cache is None and '@' in identifier:
                match = User.objects.annotate(correo_normalizado=Lower(Trim('email'))).filter(
                    correo_normalizado=identifier.strip().lower(),
                ).exclude(email='').values_list('username', flat=True).first()
                if match is not None and match != identifier:
                    self.user_cache = authenticate(self.request, username=match, password=password)
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data


class PerfilForm(forms.ModelForm):
    nombres = forms.CharField(
        label='Nombres', max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'given-name', 'placeholder': 'Tus nombres'}),
    )
    apellidos = forms.CharField(
        label='Apellidos', max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'family-name', 'placeholder': 'Tus apellidos'}),
    )
    quitar_foto = forms.BooleanField(label='Eliminar mi foto de perfil', required=False)
    quitar_banner = forms.BooleanField(label='Eliminar mi banner de perfil', required=False)

    class Meta:
        model = Perfil
        fields = ['direccion', 'celular', 'biografia', 'foto', 'banner']
        widgets = {
            'direccion': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Calle, sector o dirección', 'autocomplete': 'street-address'}),
            'celular': forms.TextInput(attrs={'class': 'form-control', 'type': 'tel', 'autocomplete': 'tel', 'placeholder': 'Ej. 0991234567'}),
            'biografia': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Cuéntanos algo sobre ti'}),
            'foto': forms.FileInput(attrs={'class': 'form-control-file', 'accept': 'image/jpeg,image/png,image/webp,image/gif'}),
            'banner': forms.FileInput(attrs={'class': 'form-control-file', 'accept': 'image/jpeg,image/png,image/webp,image/gif'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if self.user is not None:
            self.fields['nombres'].initial = self.user.first_name
            self.fields['apellidos'].initial = self.user.last_name

    def clean_celular(self):
        value = self.cleaned_data['celular'].strip()
        if value and (not re.fullmatch(r'\+?[0-9() .-]+', value) or not 7 <= len(re.sub(r'[^0-9]', '', value)) <= 15):
            raise forms.ValidationError('Ingresa un número de 7 a 15 dígitos; puedes incluir el código de país.')
        return value

    def _clean_image_field(self, field_name, label):
        image = self.cleaned_data[field_name]
        if not isinstance(image, UploadedFile):
            return image
        if image.size > MAX_IMAGE_SIZE:
            raise forms.ValidationError(f'La {label} no puede pesar más de 5 MB.')
        decoded = getattr(image, 'image', None)
        extension = IMAGE_FORMATS.get(getattr(decoded, 'format', None))
        if not extension:
            raise forms.ValidationError(f'Selecciona una {label} JPG, PNG, WEBP o GIF.')
        if decoded.width * decoded.height > MAX_PIXELS:
            raise forms.ValidationError(f'La {label} no puede superar 16 megapíxeles.')
        image.name = field_name + extension
        image.seek(0)
        return image

    def clean_foto(self):
        return self._clean_image_field('foto', 'foto')

    def clean_banner(self):
        return self._clean_image_field('banner', 'imagen de banner')

    def clean_biografia(self):
        return self.cleaned_data['biografia'].strip()

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('quitar_foto') and isinstance(cleaned.get('foto'), UploadedFile):
            self.add_error('quitar_foto', 'Elige entre cargar una foto nueva o eliminar la actual.')
        if cleaned.get('quitar_banner') and isinstance(cleaned.get('banner'), UploadedFile):
            self.add_error('quitar_banner', 'Elige entre cargar un banner nuevo o eliminar el actual.')
        return cleaned


class PersonalizacionForm(forms.ModelForm):
    class Meta:
        model = Perfil
        fields = ['avatar_modo', 'avatar_color', 'tema']
        widgets = {name: forms.RadioSelect for name in ('avatar_modo', 'avatar_color', 'tema')}

    def clean_avatar_modo(self):
        mode = self.cleaned_data['avatar_modo']
        if mode == 'foto' and not self.instance.foto:
            raise forms.ValidationError('Primero sube una foto desde Mi perfil.')
        return mode


class CambioCorreoForm(forms.Form):
    email = forms.EmailField(label='Nuevo correo electrónico', max_length=254,
                             widget=forms.EmailInput(attrs={'class': 'form-control', 'autocomplete': 'email'}))
    password = forms.CharField(label='Contraseña actual', strip=False,
                               widget=forms.PasswordInput(attrs={'class': 'form-control', 'autocomplete': 'current-password'}))

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if email == self.user.email.strip().lower():
            raise forms.ValidationError('Este ya es tu correo actual.')
        if correo_en_uso(email):
            raise forms.ValidationError(MENSAJE_EMAIL_DUPLICADO)
        return email

    def clean_password(self):
        password = self.cleaned_data['password']
        if not self.user.check_password(password):
            raise forms.ValidationError('La contraseña actual es incorrecta.')
        return password


class EliminarCuentaForm(forms.Form):
    password = forms.CharField(
        label='Contraseña actual', strip=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'autocomplete': 'current-password'}),
    )
    confirmacion = forms.CharField(
        label='Escribe ELIMINAR para confirmar',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ELIMINAR'}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        password = self.cleaned_data['password']
        if not self.user.check_password(password):
            raise forms.ValidationError('La contraseña actual es incorrecta.')
        return password

    def clean_confirmacion(self):
        value = self.cleaned_data['confirmacion'].strip().upper()
        if value != 'ELIMINAR':
            raise forms.ValidationError('Debes escribir exactamente ELIMINAR.')
        return value
