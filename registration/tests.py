from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

User = get_user_model()


class RegistroTests(TestCase):
    def datos(self, **changes):
        data = {
            'username': 'nuevo_usuario',
            'email': 'Nueva.Cuenta@Example.com',
            'password1': 'Clave-Larga-2026-x9!',
            'password2': 'Clave-Larga-2026-x9!',
        }
        data.update(changes)
        return data

    def test_registro_guarda_correo_normalizado_e_inicia_sesion(self):
        response = self.client.post(reverse('registro'), self.datos())
        self.assertRedirects(response, reverse('home'))
        user = User.objects.get(username='nuevo_usuario')
        self.assertEqual(user.email, 'nueva.cuenta@example.com')
        self.assertEqual(str(user.pk), self.client.session['_auth_user_id'])
        self.assertTrue(user.check_password('Clave-Larga-2026-x9!'))

    def test_correo_obligatorio(self):
        data = self.datos()
        del data['email']
        response = self.client.post(reverse('registro'), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['form'].errors.as_data()['email'][0].code, 'required')
        self.assertFalse(User.objects.filter(username='nuevo_usuario').exists())

    def test_correo_mal_formado(self):
        response = self.client.post(reverse('registro'), self.datos(email='correo-invalido'))
        self.assertEqual(response.context['form'].errors.as_data()['email'][0].code, 'invalid')
        self.assertFalse(User.objects.filter(username='nuevo_usuario').exists())

    def test_correo_duplicado_sin_distinguir_mayusculas(self):
        User.objects.create_user('existente', 'Nueva.Cuenta@example.com', 'Otra-Clave-2026!')
        for correo in ('nueva.cuenta@example.com', '  NUEVA.CUENTA@EXAMPLE.COM  '):
            with self.subTest(correo=correo):
                response = self.client.post(reverse('registro'), self.datos(email=correo))
                self.assertEqual(response.context['form'].errors.as_data()['email'][0].code, 'duplicate_email')
                self.assertFalse(User.objects.filter(username='nuevo_usuario').exists())

    def test_base_de_datos_rechaza_correo_duplicado(self):
        User.objects.create_user('primero', 'uno@example.com', 'Clave-Larga-2026-x9!')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user('segundo', 'UNO@example.com', 'Clave-Larga-2026-x9!')
        self.assertFalse(User.objects.filter(username='segundo').exists())


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RecuperacionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            'recuperar', 'recuperar@example.com', 'Clave-Anterior-2026-x9!'
        )

    def enlace_original(self):
        response = self.client.post(reverse('password_reset'), {'email': self.user.email})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        url = next(line.strip() for line in mail.outbox[0].body.splitlines()
                   if line.strip().startswith(('http://', 'https://')))
        return urlsplit(url).path

    def test_recuperacion_completa_y_token_de_un_solo_uso(self):
        original = self.enlace_original()
        navegador = Client()
        response = navegador.get(original)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith('/set-password/'))
        # Abrir el enlace original no lo consume.
        self.assertEqual(Client().get(original).status_code, 302)
        confirm = navegador.get(response.url)
        self.assertTrue(confirm.context['validlink'])
        nueva = 'Nueva-Clave-Segura-2026-z8!'
        saved = navegador.post(response.url, {'new_password1': nueva, 'new_password2': nueva})
        self.assertRedirects(saved, reverse('password_reset_complete'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(nueva))
        self.assertFalse(Client().get(original).context['validlink'])
        self.assertTrue(Client().login(username=self.user.username, password=nueva))

    def test_url_set_password_requiere_la_misma_sesion(self):
        original = self.enlace_original()
        navegador = Client()
        redirect_url = navegador.get(original).url
        self.assertTrue(navegador.get(redirect_url).context['validlink'])
        self.assertFalse(Client().get(redirect_url).context['validlink'])
        self.assertTrue(Client().get(original, follow=True).context['validlink'])

    def test_inicio_de_sesion_posterior_invalida_el_token(self):
        original = self.enlace_original()
        self.assertTrue(Client().login(username=self.user.username, password='Clave-Anterior-2026-x9!'))
        self.assertFalse(Client().get(original).context['validlink'])

    def test_correo_no_registrado_no_revela_cuentas(self):
        response = self.client.post(reverse('password_reset'), {'email': 'no-existe@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)
