from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import registration.models
import registration.profile_storage


class Migration(migrations.Migration):
    dependencies = [
        ('registration', '0001_unique_user_email'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='Perfil',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('direccion', models.CharField(blank=True, max_length=250, verbose_name='Dirección')),
                ('celular', models.CharField(blank=True, max_length=25, verbose_name='Número de celular')),
                ('foto', models.ImageField(blank=True, storage=registration.profile_storage.private_profile_storage,
                                         upload_to=registration.models.profile_image_path, verbose_name='Foto de perfil')),
                ('avatar_modo', models.CharField(choices=[('icono', 'Icono de usuario'), ('foto', 'Mi foto de perfil')], default='icono', max_length=5, verbose_name='Imagen de perfil')),
                ('avatar_color', models.CharField(choices=[('rosa', 'Rosa'), ('morado', 'Morado'), ('celeste', 'Celeste'), ('verde', 'Verde'), ('amarillo', 'Amarillo'), ('azul', 'Azul'), ('gris', 'Gris')], default='gris', max_length=8, verbose_name='Color del icono')),
                ('tema', models.CharField(choices=[('rosa', 'Rosa'), ('morado', 'Morado'), ('celeste', 'Celeste'), ('verde', 'Verde'), ('amarillo', 'Amarillo'), ('azul', 'Azul'), ('gris', 'Gris')], default='gris', max_length=8, verbose_name='Color de la interfaz')),
                ('correo_pendiente', models.EmailField(blank=True, max_length=254)),
                ('correo_token', models.CharField(blank=True, max_length=64)),
                ('correo_estado', models.CharField(blank=True, max_length=64)),
                ('correo_solicitado', models.DateTimeField(blank=True, null=True)),
                ('usuario', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='perfil_personal', to=settings.AUTH_USER_MODEL, verbose_name='Usuario')),
            ],
            options={'verbose_name': 'perfil', 'verbose_name_plural': 'perfiles'},
        ),
    ]
