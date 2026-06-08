"""Web 页面路由。"""

from django.urls import path

from web import views

app_name = "web"

urlpatterns = [
    path("", views.index, name="index"),
    path("photo/<path:relative_path>", views.photo_file_view, name="photo-file"),
]
