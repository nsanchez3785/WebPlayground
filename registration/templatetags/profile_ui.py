from django import template
from registration.models import Perfil

register = template.Library()


@register.simple_tag
def perfil_actual(user):
    # No profile rows are created when merely rendering other pages.
    if not getattr(user, 'is_authenticated', False):
        return None
    return Perfil.objects.filter(usuario_id=user.pk).first()
