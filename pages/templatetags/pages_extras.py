from django import template
from pages.models import Page

register = template.Library()


@register.simple_tag(takes_context=True)
def get_page_list(context):
    request = context.get('request')
    user = getattr(request, 'user', None) or context.get('user')
    if user is None or not user.is_authenticated:
        return Page.objects.none()
    return Page.objects.filter(owner=user)
