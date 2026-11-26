from django.core.exceptions import RequestDataTooBig
from rest_framework.exceptions import UnsupportedMediaType
from rest_framework.response import Response
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    if isinstance(exc, RequestDataTooBig):
        return Response({'errors': {'request': 'JSON-запрос не должен превышать 15 МиБ.'}}, status=413)
    response = exception_handler(exc, context)
    if response is not None:
        # Сохраняем прежний контракт ошибок для клиентов JSON API.
        if isinstance(exc, UnsupportedMediaType):
            response.status_code = 400
        data = response.data
        if not isinstance(data, dict) or 'detail' in data:
            data = {'request': data.get('detail') if isinstance(data, dict) else data}
        response.data = {'errors': {key: ' '.join(map(str, value)) if isinstance(value, list) else str(value)
                                    for key, value in data.items()}}
    return response
