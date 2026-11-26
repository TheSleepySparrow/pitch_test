import base64
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from PIL import Image as PillowImage

from .forms import MAX_FILE_SIZE
from .models import Image


def picture(fmt='PNG', name='picture.png', size=(3, 2), animated=False):
    output = BytesIO()
    image = PillowImage.new('RGB', size, 'red')
    options = {}
    if animated:
        options = {'save_all': True, 'append_images': [PillowImage.new('RGB', size, 'blue')], 'duration': 100, 'loop': 0}
    image.save(output, format=fmt, **options)
    return SimpleUploadedFile(name, output.getvalue(), content_type='text/html')


class ImageTests(TestCase):
    def setUp(self):
        # Тестовые загрузки не должны затрагивать пользовательские файлы.
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def upload(self, **kwargs):
        return self.client.post('/upload/', {'image': picture(), **kwargs})


    def test_all_formats_original_bytes_and_detected_mime(self):
        for fmt, ext, mime in [('PNG', 'png', 'image/png'), ('JPEG', 'jpg', 'image/jpeg'),
                               ('GIF', 'gif', 'image/gif'), ('WEBP', 'webp', 'image/webp')]:
            with self.subTest(fmt=fmt):
                upload = picture(fmt, 'wrong.html', animated=fmt in ['GIF', 'WEBP'])
                expected = upload.read()
                upload.seek(0)
                response = self.upload(image=upload, description='  Пример  ')
                self.assertEqual(response.status_code, 201)
                data = response.json()
                self.assertEqual(data['format'], fmt)
                self.assertEqual(data['description'], 'Пример')
                self.assertEqual((data['width'], data['height']), (3, 2))
                image = Image.objects.get(pk=data['id'])
                self.assertTrue(image.file.name.endswith(f'.{ext}'))
                self.assertEqual(Path(image.file.path).read_bytes(), expected)
                original = self.client.get(data['file_url'])
                self.assertEqual(original['Content-Type'], mime)
                self.assertEqual(original['X-Content-Type-Options'], 'nosniff')
                self.assertIn('no-store', original['Cache-Control'])
                self.assertEqual(b''.join(original.streaming_content), expected)
                head = self.client.head(data['file_url'])
                self.assertEqual(head.status_code, 200)
                self.assertEqual(head['Content-Length'], str(len(expected)))
                head.close()
                detail = self.client.get(data['view_url'])
                self.assertContains(detail, 'Пример')
                self.assertIn('no-store', detail['Cache-Control'])


    def test_form_without_javascript_redirects_and_preserves_errors(self):
        response = self.client.post('/', {'image': picture(), 'description': 'Описание'})
        image = Image.objects.get()
        self.assertRedirects(response, image.get_absolute_url())
        self.client.get(response.url)
        self.assertEqual(Image.objects.count(), 1)
        response = self.client.post('/', {'description': 'Сохранённый ввод'})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'Сохранённый ввод', status_code=400)
        self.assertContains(response, 'Выберите картинку.', status_code=400)


    def test_api_docs_have_no_upload_form_and_issue_csrf_cookie(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get('/api/')
        self.assertNotContains(response, '<form')
        self.assertIn('csrftoken', client.cookies)
        self.assertContains(response, 'SwaggerUIBundle')
        schema = self.client.get('/api/schema/', HTTP_ACCEPT='application/json').json()
        self.assertEqual(list(schema['paths']), ['/api/images/'])
        self.assertIn('application/json', schema['paths']['/api/images/']['post']['requestBody']['content'])


    def test_cleanup_on_database_failure(self):
        with patch('images.models.Image.save', side_effect=OperationalError('test')):
            with self.assertRaises(OperationalError):
                self.upload()
        self.assertEqual(Image.objects.count(), 0)
        self.assertEqual(list(Path(self.directory.name).rglob('*.*')), [])


    def test_json_api_base64_upload_preserves_bytes(self):
        client = Client(enforce_csrf_checks=True)
        client.get('/api/')
        original = picture().read()
        response = client.post('/api/images/', {
            'image': base64.b64encode(original).decode('ascii'), 'description': 'JSON картинка',
        }, content_type='application/json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 201)
        image = Image.objects.get(pk=response.json()['id'])
        self.assertEqual(Path(image.file.path).read_bytes(), original)
        self.assertEqual(image.description, 'JSON картинка')
        self.assertEqual(response['Location'], image.get_absolute_url())

    def test_json_api_rejects_invalid_data(self):
        valid = base64.b64encode(picture().read()).decode('ascii')
        for data in [[], None, {}, {'image': 123}, {'image': 'bad!'},
                     {'image': 'data:image/png;base64,' + valid},
                     {'image': valid, 'description': []}, {'image': valid, 'description': 'x' * 256},
                     {'image': base64.b64encode(b'not an image').decode('ascii')}]:
            with self.subTest(data=str(data)[:60]):
                response = self.client.post('/api/images/', data=data if data is not None else 'null', content_type='application/json')
                self.assertEqual(response.status_code, 400)
                self.assertIn('errors', response.json())
        self.assertEqual(self.client.post('/api/images/', '{', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post('/api/images/', {'image': picture()}).status_code, 400)
        self.assertEqual(self.client.get('/api/images/').status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post('/api/images/', {}, content_type='application/json').status_code, 403)
        with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=10):
            self.assertEqual(self.client.post('/api/images/', {'image': valid}, content_type='application/json').status_code, 413)
        self.assertEqual(Image.objects.count(), 0)

    def test_json_api_file_size_boundary(self):
        raw = picture().read()
        raw += b'\0' * (MAX_FILE_SIZE - len(raw))
        for size, expected in [(MAX_FILE_SIZE, 201), (MAX_FILE_SIZE + 1, 400)]:
            data = raw if size == MAX_FILE_SIZE else raw + b'\0'
            response = self.client.post('/api/images/', {'image': base64.b64encode(data).decode('ascii')}, content_type='application/json')
            self.assertEqual(response.status_code, expected)
