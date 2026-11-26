import base64
import binascii

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.datastructures import MultiValueDict
from rest_framework import serializers

from .forms import MAX_FILE_SIZE, UploadForm


class StrictStringField(serializers.CharField):
    def to_internal_value(self, data):
        # DRF иначе принимает числа как строки, нарушая контракт JSON.
        if not isinstance(data, str):
            self.fail('invalid')
        return super().to_internal_value(data)


class ImageUploadSerializer(serializers.Serializer):
    image = StrictStringField(
        # Ограничиваем Base64 до декодирования, чтобы не выделять лишнюю память.
        trim_whitespace=False, max_length=4 * ((MAX_FILE_SIZE + 2) // 3),
        help_text='Base64 без префикса data:. JPEG, PNG, GIF или WebP до 10 МиБ и 25 миллионов пикселей.',
    )
    description = StrictStringField(required=False, allow_blank=True, max_length=255, default='')

    def validate(self, attrs):
        try:
            decoded = base64.b64decode(attrs['image'], validate=True)
        except (ValueError, binascii.Error):
            raise serializers.ValidationError({'image': 'Некорректная строка Base64. Передайте только Base64 без префикса data:.'})
        # Общая проверка файла сохраняет одинаковые ограничения формы и API.
        form = UploadForm({'description': attrs['description']},
                          MultiValueDict({'image': [SimpleUploadedFile('image', decoded)]}))
        if not form.is_valid():
            raise serializers.ValidationError({key: list(errors) for key, errors in form.errors.items()})
        self.upload_form = form
        return attrs


class ImageResponseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    description = serializers.CharField(allow_blank=True)
    view_url = serializers.URLField()
    file_url = serializers.URLField()
    size = serializers.IntegerField()
    width = serializers.IntegerField()
    height = serializers.IntegerField()
    format = serializers.ChoiceField(choices=['JPEG', 'PNG', 'GIF', 'WEBP'])


class ErrorSerializer(serializers.Serializer):
    errors = serializers.DictField(child=serializers.CharField())
