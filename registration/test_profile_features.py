import io
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from PIL import Image
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Perfil

User = get_user_model()
PASSWORD = 'Clave-Segura-Web-2026!'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PerfilFeaturesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('primero', 'anterior@example.com', PASSWORD)
        self.other = User.objects.create_user('segundo', 'ocupado@example.com', PASSWORD)
        self.client.force_login(self.user)

    def solicitar(self, email='nuevo@example.com', password=PASSWORD):
        return self.client.post(reverse('cambiar_correo'), {'email': email, 'password': password})

    def enlace(self):
        url = next(line.strip() for line in mail.outbox[-1].body.splitlines() if line.startswith(('http://', 'https://')))
        return urlsplit(url).path

    def test_login_por_usuario_y_correo_sin_distinguir_mayusculas(self):
        for identifier in (self.user.username, self.user.email.upper()):
            client = Client()
            response = client.post(reverse('iniciar_sesion'), {'username': identifier, 'password': PASSWORD})
            self.assertRedirects(response, reverse('home'))
            self.assertEqual(client.session['_auth_user_id'], str(self.user.pk))

    def test_login_rechaza_clave_incorrecta(self):
        client = Client()
        response = client.post(reverse('iniciar_sesion'), {'username': self.user.email, 'password': 'incorrecta'})
        self.assertTrue(response.context['form'].errors)
        self.assertNotIn('_auth_user_id', client.session)

    def test_perfil_y_preferencias_independientes(self):
        self.assertRedirects(self.client.post(reverse('perfil'), {'direccion': 'Quito', 'celular': '+593 991234567'}), reverse('perfil'))
        self.assertRedirects(self.client.post(reverse('personalizacion'), {'avatar_modo': 'icono', 'avatar_color': 'rosa', 'tema': 'morado'}), reverse('personalizacion'))
        profile = Perfil.objects.get(usuario=self.user)
        self.assertEqual((profile.direccion, profile.celular, profile.avatar_color, profile.tema), ('Quito', '+593 991234567', 'rosa', 'morado'))
        self.assertContains(self.client.get(reverse('home')), 'theme-morado')
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse('home')), 'theme-gris')
        self.assertNotContains(self.client.get(reverse('perfil')), '+593 991234567')

    def test_anonimo_no_accede_a_perfil_ni_foto(self):
        client = Client()
        for name in ('perfil', 'personalizacion', 'foto_perfil', 'cambiar_correo'):
            self.assertEqual(client.get(reverse(name)).status_code, 302)

    def test_foto_privada_y_eliminacion(self):
        storage = Perfil._meta.get_field('foto').storage
        with tempfile.TemporaryDirectory() as directory, patch.object(storage, '_location', directory):
            # FileSystemStorage caches its derived paths; patch these explicitly.
            with patch.object(storage, 'base_location', directory), patch.object(storage, 'location', directory):
                data = io.BytesIO()
                Image.new('RGB', (32, 32), 'blue').save(data, format='PNG')
                upload = SimpleUploadedFile('foto.png', data.getvalue(), content_type='image/png')
                self.assertRedirects(self.client.post(reverse('perfil'), {'foto': upload, 'direccion': '', 'celular': ''}), reverse('perfil'))
                profile = Perfil.objects.get(usuario=self.user)
                self.assertEqual(profile.avatar_modo, 'foto')
                name = profile.foto.name
                response = self.client.get(reverse('foto_perfil'))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'image/png')
                response.close()
                self.client.force_login(self.other)
                self.assertEqual(self.client.get(reverse('foto_perfil')).status_code, 404)
                self.client.force_login(self.user)
                with self.captureOnCommitCallbacks(execute=True):
                    self.assertRedirects(self.client.post(reverse('perfil'), {'quitar_foto': 'on', 'direccion': '', 'celular': ''}), reverse('perfil'))
                profile.refresh_from_db()
                self.assertFalse(profile.foto)
                self.assertEqual(profile.avatar_modo, 'icono')
                self.assertFalse(Path(directory, name).exists())

    def test_cambio_correo_requiere_password_y_correo_unico(self):
        self.assertTrue(self.solicitar(password='incorrecta').context['form'].errors)
        self.assertTrue(self.solicitar(email='OCUPADO@example.com').context['form'].errors)
        self.assertEqual(len(mail.outbox), 0)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')

    def test_cambio_correo_solo_despues_de_confirmacion_y_una_vez(self):
        self.assertRedirects(self.solicitar(email='NUEVO@example.com'), reverse('perfil'))
        self.assertEqual(mail.outbox[-1].to, ['nuevo@example.com'])
        link = self.enlace()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')
        self.assertTrue(self.client.get(link).context['validlink'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')
        self.assertRedirects(self.client.post(link), reverse('perfil'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'nuevo@example.com')
        self.assertFalse(self.client.get(link).context['validlink'])
        self.assertEqual(Perfil.objects.get(usuario=self.user).correo_pendiente, '')
        self.assertRedirects(Client().post(reverse('iniciar_sesion'), {'username': 'nuevo@example.com', 'password': PASSWORD}), reverse('home'))
        self.assertTrue(Client().post(reverse('iniciar_sesion'), {'username': 'anterior@example.com', 'password': PASSWORD}).context['form'].errors)

    def test_otro_usuario_no_puede_confirmar(self):
        self.solicitar()
        link = self.enlace()
        self.client.force_login(self.other)
        self.assertFalse(self.client.post(link).context['validlink'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')

    def test_enlace_expirado(self):
        self.solicitar()
        link = self.enlace()
        Perfil.objects.filter(usuario=self.user).update(correo_solicitado=timezone.now()-timedelta(hours=25))
        self.assertFalse(self.client.post(link).context['validlink'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')

    def test_correo_ocupado_despues_de_solicitud(self):
        self.solicitar()
        link = self.enlace()
        User.objects.create_user('tercero', 'nuevo@example.com', PASSWORD)
        self.assertFalse(self.client.post(link).context['validlink'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')

    def test_enlace_anterior_no_funciona_despues_de_reenviar(self):
        self.solicitar()
        old = self.enlace()
        Perfil.objects.filter(usuario=self.user).update(correo_solicitado=timezone.now()-timedelta(minutes=2))
        self.solicitar(email='otro@example.com')
        self.assertFalse(self.client.get(old).context['validlink'])
        self.assertTrue(self.client.get(self.enlace()).context['validlink'])

    def test_fallo_de_envio_no_cambia_email_ni_guarda_solicitud(self):
        with patch('registration.email_change.send_mail', side_effect=OSError('fallo simulado')):
            response = self.solicitar()
        self.assertTrue(response.context['form'].non_field_errors())
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'anterior@example.com')
        self.assertEqual(Perfil.objects.get(usuario=self.user).correo_pendiente, '')
