from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.db.models.functions import Lower, Trim

User = get_user_model()

MENSAJE_EMAIL_DUPLICADO = 'Ya existe una cuenta registrada con este correo electrónico.'


def correo_en_uso(email):
    # Misma normalización que el índice único de SQLite.
    return User.objects.annotate(
        correo_normalizado=Lower(Trim('email'))
    ).filter(correo_normalizado=email.strip().lower()).exists()


class RegistroForm(UserCreationForm):
    email = forms.EmailField(
        label='Correo electrónico',
        required=True,
        max_length=254,
        widget=forms.EmailInput(attrs={'autocomplete': 'email'}),
        help_text='Introduce un correo al que tengas acceso para recuperar tu cuenta.',
        error_messages={
            'required': 'El correo electrónico es obligatorio.',
            'invalid': 'Introduce un correo electrónico válido.',
        },
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if correo_en_uso(email):
            raise ValidationError(MENSAJE_EMAIL_DUPLICADO, code='duplicate_email')
        return email
