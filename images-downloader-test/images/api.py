from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import ErrorSerializer, ImageResponseSerializer, ImageUploadSerializer
from .views import _payload, _save_image


# DRF по умолчанию не проверяет CSRF у анонимных запросов.
@method_decorator(csrf_protect, name='dispatch')
class ImageUploadView(APIView):
    parser_classes = [JSONParser]

    @extend_schema(
        operation_id='upload_image', summary='Загрузить картинку',
        description='Передайте JSON с картинкой в Base64. Лимит JSON — 15 МиБ. '
                    'Нужны cookie csrftoken и заголовок X-CSRFToken; Swagger передаёт их автоматически. '
                    'Ссылки постоянные, публичное удаление не предусмотрено.',
        request=ImageUploadSerializer,
        responses={201: ImageResponseSerializer, **{code: OpenApiResponse(ErrorSerializer, description=text)
                   for code, text in [(400, 'Ошибка входных данных'), (403, 'Ошибка CSRF'),
                                      (405, 'Неверный метод'), (413, 'JSON больше 15 МиБ')]}},
        examples=[OpenApiExample('PNG 1 × 1', request_only=True, value={
            'image': 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC',
            'description': 'Пример картинки',
        })],
    )
    def post(self, request):
        # Чтение body применяет лимит Django, который потоковый парсер DRF обходит.
        request._request.body
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        image = _save_image(serializer.upload_form)
        return Response(_payload(request, image), status=201, headers={'Location': image.get_absolute_url()})
