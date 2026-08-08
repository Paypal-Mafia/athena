from django.contrib import admin

from .models import ClassOffering


@admin.register(ClassOffering)
class ClassOfferingAdmin(admin.ModelAdmin):
    list_display = ("year", "semester", "course_code", "section", "dept", "name", "professor")
    search_fields = ("course_code", "name", "dept", "professor")
    list_filter = ("year", "semester")
