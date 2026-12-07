from django.contrib import admin

from .forms import PageForm
from .models import Page


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    form = PageForm
    list_display = ('title', 'owner', 'updated')
    search_fields = ('title', 'content', 'owner__username')
    readonly_fields = ('created', 'updated')

    def get_fields(self, request, obj=None):
        fields = ['title', 'image', 'content', 'order', 'created', 'updated']
        if request.user.is_superuser:
            fields.insert(0, 'owner')
        return fields

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(owner=request.user)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
