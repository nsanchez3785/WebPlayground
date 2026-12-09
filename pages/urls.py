from django.urls import path

from . import views

urlpatterns = [
    path('', views.pages, name='pages'),
    path('categorias/', views.categories, name='page_categories'),
    path('categorias/<int:category_id>/eliminar/', views.category_delete, name='page_category_delete'),
    path('nueva/', views.page_create, name='page_create'),
    path('<int:page_id>/editar/', views.page_update, name='page_update'),
    path('<int:page_id>/eliminar/', views.page_delete, name='page_delete'),
    path('<int:page_id>/imagen/', views.page_image, name='page_image'),
    path('<int:page_id>/', views.page, name='page'),
    path('<int:page_id>/<slug:page_slug>/', views.page, name='page'),
]
