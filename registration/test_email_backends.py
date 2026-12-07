from io import StringIO

from django.core.mail import EmailMessage
from django.test import SimpleTestCase

from .email_backends import ReadableConsoleEmailBackend


class ReadableConsoleEmailBackendTests(SimpleTestCase):
    def test_preserva_url_completa_y_acentos(self):
        stream = StringIO()
        backend = ReadableConsoleEmailBackend(stream=stream)
        url = 'http://127.0.0.1:8000/accounts/reset/Mw/abcdef-' + 'a' * 32 + '/'
        message = EmailMessage(
            subject='Recuperación de contraseña',
            body=f'Hola, cambia tu contraseña:\n\n{url}\n',
            from_email='web@example.com',
            to=['usuario@example.com'],
            connection=backend,
        )
        self.assertEqual(message.send(), 1)
        output = stream.getvalue()
        self.assertIn('Recuperación de contraseña', output)
        self.assertIn(url + '\n', output)
        self.assertNotIn('=C3=B1', output)
        self.assertNotIn('=\n', output)
