from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .forms import FORMATS, UploadForm
from .models import Image


def _save_image(form):
    upload = form.cleaned_data['image']
    image = Image(description=form.cleaned_data['description'], original_name=upload.name,
                  **form.image_metadata)
    extension = FORMATS[image.format][0]
    try:
        image.file.save(f'{image.id}.{extension}', upload, save=False)
        with transaction.atomic():
            image.save(force_insert=True)
    except Exception:
        # Транзакция БД не откатывает файл, поэтому убираем его отдельно.
        if image.file.name:
            image.file.delete(save=False)
        raise
    return image


def _payload(request, image):
    return {'id': str(image.id), 'description': image.description,
            'view_url': request.build_absolute_uri(image.get_absolute_url()),
            'file_url': request.build_absolute_uri(image.get_file_url()),
            'size': image.size, 'width': image.width, 'height': image.height, 'format': image.format}


def csrf_failure(request, reason=''):
    if request.path in [reverse('image_api'), reverse('form_upload')]:
        return JsonResponse({'errors': {'request': 'Проверка CSRF не пройдена. Обновите страницу и повторите.'}}, status=403)
    return render(request, 'images/error.html', {
        'title': 'Проверка безопасности не пройдена',
        'message': 'Обновите страницу и повторите отправку формы.',
    }, status=403)


@require_http_methods(['GET', 'POST'])
def home(request):
    form = UploadForm(request.POST, request.FILES) if request.method == 'POST' else UploadForm()
    if request.method == 'POST' and form.is_valid():
        # Перенаправление защищает от повторной загрузки при обновлении страницы.
        return redirect(_save_image(form))
    return render(request, 'images/home.html', {'form': form},
                  status=400 if request.method == 'POST' else 200)


def form_upload(request):
    if request.method != 'POST':
        response = JsonResponse({'errors': {'request': 'Используйте POST с multipart/form-data.'}}, status=405)
        response['Allow'] = 'POST'
        return response
    if request.content_type != 'multipart/form-data':
        return JsonResponse({'errors': {'request': 'Ожидается multipart/form-data.'}}, status=400)
    form = UploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return JsonResponse({'errors': {name: ' '.join(errors) for name, errors in form.errors.items()}}, status=400)
    image = _save_image(form)
    response = JsonResponse(_payload(request, image), status=201)
    response['Location'] = image.get_absolute_url()
    return response


@require_GET
def image_list(request):
    query = request.GET.get('q', '').strip()
    images = Image.objects.all()
    if query:
        images = images.filter(description__icontains=query)
    page = Paginator(images, 20).get_page(request.GET.get('page'))
    for image in page:
        image.file_url = request.build_absolute_uri(image.get_file_url())
    return render(request, 'images/list.html', {'page': page, 'query': query})


@never_cache
@require_GET
def image_detail(request, image_id):
    image = get_object_or_404(Image, pk=image_id)
    return render(request, 'images/detail.html', {'image': image, **_payload(request, image)})


@never_cache
@require_http_methods(['GET', 'HEAD'])
def original(request, image_id):
    image = get_object_or_404(Image, pk=image_id)
    try:
        file = image.file.open('rb')
    except FileNotFoundError:
        raise Http404('Файл не найден.')
    # Проверенный формат не позволяет выдать загруженный HTML как активный документ.
    extension, mime = FORMATS[image.format]
    response = FileResponse(file, content_type=mime, filename=f'{image.id}.{extension}')
    response['X-Content-Type-Options'] = 'nosniff'
    return response

