from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    AdminUser, User, MedicalCheckup, Attestation, ShiftWish, Shift,
    Notice, ShiftVisit, ShiftHistory, ShiftSwapRequest,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    def get_queryset(self, request):
        return super().get_queryset(request).filter(role__isnull=False)

    list_display = ('fam', 'name', 'otch', 'phonenumber', 'login', 'role', 'is_active')
    list_filter = ('role', 'is_active')
    search_fields = ('fam', 'name', 'otch', 'login', 'phonenumber')
    ordering = ('fam', 'name')
    readonly_fields = ('dbegin', 'token')  # ← эти поля только для чтения

    fieldsets = (
        (None, {'fields': ('login', 'password')}),
        ('Персональные данные', {'fields': ('fam', 'name', 'otch', 'birthday', 'phonenumber')}),
        ('Работа', {'fields': ('dbegin', 'dend', 'role', 'token')}),
        ('Права', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('login', 'fam', 'name', 'otch', 'phonenumber', 'role', 'password1', 'password2'),
        }),
    )


@admin.register(AdminUser)
class AdminAccountAdmin(BaseUserAdmin):
    list_display = ('login', 'is_active', 'is_superuser')
    list_filter = ('is_active', 'is_superuser')
    ordering = ('login',)
    search_fields = ('login',)
    fieldsets = (
        (None, {'fields': ('login', 'password')}),
        ('Права', {'fields': ('is_active', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = ((None, {'fields': ('login', 'password1', 'password2')}),)


@admin.register(MedicalCheckup)
class MedicalCheckupAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_med', 'status')
    search_fields = ('user__fam', 'user__name')


@admin.register(Attestation)
class AttestationAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_attest', 'status')
    search_fields = ('user__fam', 'user__name')


@admin.register(ShiftWish)
class ShiftWishAdmin(admin.ModelAdmin):
    list_display = ('user', 'leave_date', 'period', 'check_manager', 'created_at')
    search_fields = ('user__fam', 'user__name')
    readonly_fields = ('created_at',)


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_shift', 'dbegin', 'dend', 'check_user', 'is_published', 'created_at')
    search_fields = ('user__fam', 'user__name')
    readonly_fields = ('created_at',)


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('heading', 'user', 'create_user', 'status', 'created_at')
    search_fields = ('heading', 'user__fam')
    readonly_fields = ('created_at',)


@admin.register(ShiftVisit)
class ShiftVisitAdmin(admin.ModelAdmin):
    list_display = ('user', 'shift', 'dbegin', 'dend')
    readonly_fields = ('dbegin',)


@admin.register(ShiftHistory)
class ShiftHistoryAdmin(admin.ModelAdmin):
    list_display = ('shift', 'action', 'changed_by', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(ShiftSwapRequest)
class ShiftSwapRequestAdmin(admin.ModelAdmin):
    list_display = ('shift', 'requested_by', 'offered_to', 'status', 'created_at')
    readonly_fields = ('created_at',)