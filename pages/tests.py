from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Page


def sample_image():
    buffer = BytesIO()
    Image.new('RGB', (20, 20), 'blue').save(buffer, format='PNG')
    return SimpleUploadedFile('sample.png', buffer.getvalue(), content_type='image/png')


class PersonalPagesTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.storage = FileSystemStorage(location=self.directory.name)
        field = Page._meta.get_field('image')
        patcher = patch.object(field, 'storage', self.storage)
        patcher.start()
        self.addCleanup(patcher.stop)
        User = get_user_model()
        self.alice = User.objects.create_user(username='alice', email='alice@example.com', password='safe-password-a1')
        self.bob = User.objects.create_user(username='bob', email='bob@example.com', password='safe-password-b2')
        self.own = Page.objects.create(owner=self.alice, title='Pagina de Alice', content='Descripcion de Alice', image=sample_image())
        self.other = Page.objects.create(owner=self.bob, title='Pagina de Bob', content='Descripcion de Bob', image=sample_image())

    def test_login_required(self):
        for url in [reverse('pages'), reverse('page_create')] + [reverse(name, args=[self.own.pk]) for name in ['page', 'page_update', 'page_delete', 'page_image']]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse('iniciar_sesion'), response.url)

    def test_list_is_private(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse('pages'))
        self.assertContains(response, self.own.title)
        self.assertNotContains(response, self.other.title)

    def test_empty_list(self):
        self.own.delete()
        self.client.force_login(self.alice)
        response = self.client.get(reverse('pages'))
        self.assertContains(response, 'Aún no tienes páginas')

    def test_create_assigns_current_user(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse('page_create'), {
            'title': 'Nueva pagina', 'content': 'Mi descripcion',
            'image': sample_image(), 'owner': self.bob.pk,
        })
        self.assertRedirects(response, reverse('pages'))
        page = Page.objects.get(title='Nueva pagina')
        self.assertEqual(page.owner_id, self.alice.pk)
        self.assertTrue(self.storage.exists(page.image.name))
        self.assertIsNotNone(page.updated)

    def test_required_image_and_description(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse('page_create'), {'title': 'Incompleta'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('image', response.context['form'].errors)
        self.assertIn('content', response.context['form'].errors)
        self.assertFalse(Page.objects.filter(title='Incompleta').exists())

    def test_invalid_image(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse('page_create'), {
            'title': 'No es imagen', 'content': 'Texto',
            'image': SimpleUploadedFile('fake.png', b'not an image', content_type='image/png'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('image', response.context['form'].errors)
        self.assertFalse(Page.objects.filter(title='No es imagen').exists())

    def test_update_retains_image_and_changes_date(self):
        self.client.force_login(self.alice)
        earlier = timezone.now() - timedelta(days=1)
        Page.objects.filter(pk=self.own.pk).update(updated=earlier)
        original_name = self.own.image.name
        response = self.client.post(reverse('page_update', args=[self.own.pk]), {
            'title': 'Editada', 'content': 'Editada descripcion',
        })
        self.assertRedirects(response, reverse('pages'))
        self.own.refresh_from_db()
        self.assertEqual(self.own.title, 'Editada')
        self.assertEqual(self.own.image.name, original_name)
        self.assertGreater(self.own.updated, earlier)

    def test_update_replaces_image(self):
        self.client.force_login(self.alice)
        old_name = self.own.image.name
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse('page_update', args=[self.own.pk]), {
                'title': 'Editada', 'content': 'Texto', 'image': sample_image(),
            })
        self.assertRedirects(response, reverse('pages'))
        self.own.refresh_from_db()
        self.assertNotEqual(self.own.image.name, old_name)
        self.assertFalse(self.storage.exists(old_name))
        self.assertTrue(self.storage.exists(self.own.image.name))

    def test_detail_escapes_user_html(self):
        self.client.force_login(self.alice)
        Page.objects.filter(pk=self.own.pk).update(content='<script>alert(1)</script>')
        response = self.client.get(reverse('page', args=[self.own.pk]))
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')

    def test_other_users_pages_are_inaccessible(self):
        self.client.force_login(self.alice)
        for name in ['page', 'page_update', 'page_delete', 'page_image']:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=[self.other.pk])).status_code, 404)
        for name in ['page_update', 'page_delete']:
            self.assertEqual(self.client.post(reverse(name, args=[self.other.pk]), {'title': 'changed'}).status_code, 404)
        self.other.refresh_from_db()
        self.assertEqual(self.other.title, 'Pagina de Bob')

    def test_image_is_served_to_owner(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse('page_image', args=[self.own.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertTrue(b''.join(response.streaming_content).startswith(b'\x89PNG'))
        response.close()

    def test_delete_requires_post(self):
        self.client.force_login(self.alice)
        url = reverse('page_delete', args=[self.own.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Page.objects.filter(pk=self.own.pk).exists())
        name = self.own.image.name
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url)
        self.assertRedirects(response, reverse('pages'))
        self.assertFalse(Page.objects.filter(pk=self.own.pk).exists())
        self.assertFalse(self.storage.exists(name))
