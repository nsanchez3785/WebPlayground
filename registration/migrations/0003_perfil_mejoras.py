from django.db import migrations, models
import registration.models
import registration.profile_storage


class Migration(migrations.Migration):
    dependencies = [
        ('registration', '0002_perfil'),
    ]

    operations = [
        migrations.AddField(
            model_name='perfil',
            name='banner',
            field=models.ImageField(blank=True, storage=registration.profile_storage.private_profile_storage, upload_to=registration.models.profile_banner_path, verbose_name='Banner del perfil'),
        ),
        migrations.AddField(
            model_name='perfil',
            name='biografia',
            field=models.TextField(blank=True, max_length=600, verbose_name='Biografía'),
        ),
    ]
