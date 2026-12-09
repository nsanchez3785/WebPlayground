from django.urls import path

from . import email_change, views

urlpatterns = [
    path('personalizacion/', views.personalizacion, name='personalizacion'),
    path('perfil/foto/', views.foto_perfil, name='foto_perfil'),
    path('perfil/banner/', views.banner_perfil, name='banner_perfil'),
    path('perfil/correo/', email_change.cambiar_correo, name='cambiar_correo'),
    path('perfil/correo/verificar/<str:token>/', email_change.verificar_correo, name='verificar_correo'),
    path('perfil/eliminar/', views.eliminar_cuenta, name='eliminar_cuenta'),
]
