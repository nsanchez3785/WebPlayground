from django.contrib import admin

from .forms import CategoryForm, PageForm
from .models import Page, PageCategory


@admin.register(PageCategory)
class PageCategoryAdmin(admin.ModelAdmin):
    form = CategoryForm
    list_display = ('name', 'owner', 'created')
    search_fields = ('name', 'owner__username', 'owner__email')


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    form = PageForm
    list_display = ('title', 'owner', 'category', 'updated')
    search_fields = ('title', 'content', 'owner__username', 'category__name')
    readonly_fields = ('created', 'updated')

    def get_fields(self, request, obj=None):
        fields = ['title', 'category', 'image', 'content', 'order', 'created', 'updated']
        if request.user.is_superuser:
            fields.insert(0, 'owner')
        return fields

    def get_form(self, request, obj=None, **kwargs):
        form_class = super().get_form(request, obj, **kwargs)
        owner = obj.owner if obj and obj.owner_id else (request.user if not request.user.is_superuser else None)

        class BoundPageForm(form_class):
            def __init__(self2, *args, **inner_kwargs):
                inner_kwargs.setdefault('owner', owner)
                super().__init__(*args, **inner_kwargs)

        return BoundPageForm

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(owner=request.user)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
