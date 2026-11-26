from django.urls import path, re_path

from links import views

urlpatterns = [
    path("", views.home, name="home"),
    path("api/links/", views.create_link, name="create_link"),
    path("links/", views.link_list, name="link_list"),
    path("links/<uuid:link_id>/delete/", views.delete_link, name="delete_link"),
    path("<uuid:link_id>/", views.follow_link, name="follow_legacy_link"),
    re_path(r"^(?P<code>[A-Za-z0-9]{8})/$", views.follow_link, name="follow_link"),
]
