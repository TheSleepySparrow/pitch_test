import warnings
from io import BytesIO

from django import forms
from PIL import Image as PillowImage, UnidentifiedImageError

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000
FORMATS = {'JPEG': ('jpg', 'image/jpeg'), 'PNG': ('png', 'image/png'),
           'GIF': ('gif', 'image/gif'), 'WEBP': ('webp', 'image/webp')}


class UploadForm(forms.Form):
    image = forms.FileField(error_messages={
        'required': 'Выберите картинку.', 'empty': 'Файл пуст. Выберите другую картинку.',
        'max_length': 'Имя файла должно содержать не более 255 символов.',
    }, max_length=255)
    description = forms.CharField(required=False, max_length=255, error_messages={
        'max_length': 'Введите описание длиной до 255 символов.',
    })

    def clean_image(self):
        upload = self.cleaned_data['image']
        if upload.size > MAX_FILE_SIZE:
            raise forms.ValidationError('Размер картинки не должен превышать 10 МБ.')
        # Отдельный буфер не даёт Pillow закрыть файл до сохранения.
        data = upload.read()
        upload.seek(0)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', PillowImage.DecompressionBombWarning)
                with PillowImage.open(BytesIO(data)) as picture:
                    # Заголовок и расширение клиента не гарантируют фактический формат.
                    fmt = picture.format
                    if fmt not in FORMATS:
                        raise forms.ValidationError('Поддерживаются только JPEG, PNG, GIF и WebP.')
                    width, height = picture.size
                    if width * height > MAX_PIXELS:
                        raise forms.ValidationError('Картинка должна содержать не более 25 миллионов пикселей.')
                    picture.verify()
                # Проверка структуры не гарантирует, что пиксели удастся декодировать.
                with PillowImage.open(BytesIO(data)) as picture:
                    picture.load()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
                PillowImage.DecompressionBombWarning, PillowImage.DecompressionBombError):
            raise forms.ValidationError('Файл повреждён или не является поддерживаемой картинкой.')
        self.image_metadata = {'format': fmt, 'width': width, 'height': height, 'size': upload.size}
        return upload

    def clean(self):
        data = super().clean()
        files = [file for name in self.files for file in self.files.getlist(name)]
        if len(files) > 1 or (files and 'image' not in self.files):
            self.add_error('image', 'Загружайте ровно одну картинку в поле image.')
        return data
