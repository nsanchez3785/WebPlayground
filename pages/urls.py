from django.urls import path

from . import views

urlpatterns = [
    path('', views.pages, name='pages'),
    path('nueva/', views.page_create, name='page_create'),
    path('<int:page_id>/editar/', views.page_update, name='page_update'),
    path('<int:page_id>/eliminar/', views.page_delete, name='page_delete'),
    path('<int:page_id>/imagen/', views.page_image, name='page_image'),
    path('<int:page_id>/', views.page, name='page'),
    # Keep the old detail route working for existing links.
    path('<int:page_id>/<slug:page_slug>/', views.page, name='page'),
]
