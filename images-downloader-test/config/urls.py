from django.urls import path
from images import views
from images.api import ImageUploadView
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('', views.home, name='home'),
    path('upload/', views.form_upload, name='form_upload'),
    path('api/', ensure_csrf_cookie(SpectacularSwaggerView.as_view(url_name='schema')), name='api_docs'),
    path('api/images/', ImageUploadView.as_view(), name='image_api'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('images/', views.image_list, name='image_list'),
    path('images/<uuid:image_id>/', views.image_detail, name='image_detail'),
    path('images/<uuid:image_id>/file/', views.original, name='image_original'),
]
