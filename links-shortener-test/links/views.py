import json
import re
from urllib.parse import urlsplit
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import F, Q
from django.http import Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .models import Link

validate_url = URLValidator(schemes=["http", "https"])
uuid_pattern = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")


@require_http_methods(["GET", "POST"])
def home(request):
    if request.method == "POST":
        return _create_link(request, json_request=False)
    return render(request, "links/home.html")


@require_POST
def create_link(request):
    return _create_link(request, json_request=True)


def _create_link(request, *, json_request):
    # Общая валидация исключает расхождения между JSON API и формой без JavaScript.
    if json_request and request.content_type != "application/json":
        return JsonResponse({"errors": {"request": "Ожидается JSON."}}, status=400)
    if json_request:
        try:
            data = json.loads(request.body)
        except (UnicodeDecodeError, ValueError, RecursionError):
            data = None
    else:
        data = request.POST.dict()
        data["one_time"] = "one_time" in request.POST
    if not isinstance(data, dict):
        return JsonResponse({"errors": {"request": "Ожидается объект JSON."}}, status=400)

    errors = {}
    url = data.get("url")
    description = data.get("description", "")
    if not isinstance(url, str) or not url.strip():
        errors["url"] = "Введите исходный адрес."
    else:
        url = url.strip()
        if "://" not in url:
            errors["url"] = "Укажите полный адрес, начиная с http:// или https://."
        else:
            try:
                validate_url(url)
                # URLValidator не отсекает все недопустимые порты, поэтому проверяем диапазон отдельно.
                urlsplit(url).port
            except (ValidationError, ValueError):
                errors["url"] = "Введите корректный HTTP или HTTPS адрес."

    if not isinstance(description, str) or len(description.strip()) > 255:
        errors["description"] = "Введите описание длиной до 255 символов."
    one_time = data.get("one_time", False)
    if not isinstance(one_time, bool):
        errors["one_time"] = "Укажите, является ли ссылка одноразовой."
    if errors and not json_request:
        return render(request, "links/home.html", {"errors": errors, "values": data}, status=400)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    link = Link.objects.create(
        url=url, description=description.strip(), is_one_time=one_time
    )
    if not json_request:
        # Редирект не даёт обновлению страницы повторно отправить форму.
        return redirect(f"{reverse('link_list')}?q={link.code}")
    short_path = reverse("follow_link", args=[link.code])
    return JsonResponse(
        {"id": str(link.id), "code": link.code, "short_path": short_path,
         "short_url": request.build_absolute_uri(short_path)},
        status=201,
    )


@require_GET
def follow_link(request, code=None, link_id=None):
    with transaction.atomic():
        lookup = {"pk": link_id} if link_id is not None else {"code": code}
        link = Link.objects.filter(**lookup, is_deleted=False)
        eligible = link.filter(Q(is_one_time=False) | Q(visits=0))
        # Условие и инкремент в одном UPDATE не дают двум запросам использовать одноразовую ссылку.
        if not eligible.update(visits=F("visits") + 1):
            raise Http404
        response = HttpResponseRedirect(link.values_list("url", flat=True).get())
    # Кэшированный редирект обошёл бы счётчик и проверку одноразовости.
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def link_list(request):
    query = request.GET.get("q", "").strip()
    links = Link.objects.filter(is_deleted=False)
    if uuid_pattern.fullmatch(query):
        links = links.filter(pk=UUID(query))
    elif query:
        links = links.filter(Q(code__exact=query) | Q(url__exact=query) | Q(description__icontains=query))

    page = Paginator(links, 20).get_page(request.GET.get("page"))
    for link in page:
        link.short_url = request.build_absolute_uri(reverse("follow_link", args=[link.code]))
    return render(request, "links/list.html", {"page": page, "query": query})


@require_POST
def delete_link(request, link_id):
    # Сохраняем запись, чтобы выданный код не достался другой ссылке.
    if not Link.objects.filter(pk=link_id).update(is_deleted=True):
        raise Http404
    return redirect("link_list")
