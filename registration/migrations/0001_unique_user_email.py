from django.db import migrations


def comprobar_correos_existentes(apps, schema_editor):
    # No se borra ni se modifica ninguna cuenta existente. Si hay correos
    # duplicados, la migración se detiene para resolverlos antes de continuar.
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*) FROM (
                SELECT LOWER(TRIM(email))
                FROM auth_user
                WHERE TRIM(email) <> ''
                GROUP BY LOWER(TRIM(email))
                HAVING COUNT(*) > 1
            ) AS duplicados
        """)
        if cursor.fetchone()[0]:
            raise RuntimeError(
                'Existen correos duplicados. Corrige las cuentas afectadas '
                'antes de ejecutar la migración de correo único.'
            )


class Migration(migrations.Migration):
    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(comprobar_correos_existentes, migrations.RunPython.noop),
        # Índice de expresión parcial de SQLite. Los usuarios antiguos sin
        # correo pueden conservarse; el registro público sí lo exige.
        migrations.RunSQL(
            sql="""
                CREATE UNIQUE INDEX registration_auth_user_email_unique
                ON auth_user (LOWER(TRIM(email)))
                WHERE TRIM(email) <> ''
            """,
            reverse_sql='DROP INDEX registration_auth_user_email_unique',
        ),
    ]
