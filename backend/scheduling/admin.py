from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .shift_changes import record_shift_change
from .models import (
    AdminUser, User, MedicalCheckup, Attestation, ShiftWish, Shift,
    Notice, ShiftVisit, ShiftHistory, ShiftSwapRequest, Branch, AuditLog,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    def get_queryset(self, request):
        return super().get_queryset(request).filter(role__isnull=False)

    list_display = ('fam', 'name', 'otch', 'phonenumber', 'login', 'role', 'position', 'branch', 'on_vacation', 'is_active')
    list_filter = ('role', 'position', 'branch', 'on_vacation', 'is_active')
    search_fields = ('fam', 'name', 'otch', 'login', 'phonenumber')
    ordering = ('fam', 'name')
    readonly_fields = ('dbegin', 'token')

    fieldsets = (
        (None, {'fields': ('login', 'password')}),
        ('Персональные данные', {'fields': ('fam', 'name', 'otch', 'birthday', 'phonenumber')}),
        ('Работа', {'fields': ('dbegin', 'dend', 'role', 'position', 'branch', 'on_vacation', 'token')}),
        ('Права', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('login', 'fam', 'name', 'otch', 'phonenumber', 'role', 'position', 'branch', 'password1', 'password2'),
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


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'address', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'address')


@admin.register(MedicalCheckup)
class MedicalCheckupAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_med', 'status')
    list_filter = ('status',)
    search_fields = ('user__fam', 'user__name')


@admin.register(Attestation)
class AttestationAdmin(admin.ModelAdmin):
    list_display = ('user', 'date_attest', 'status')
    list_filter = ('status',)
    search_fields = ('user__fam', 'user__name')


@admin.register(ShiftWish)
class ShiftWishAdmin(admin.ModelAdmin):
    list_display = ('user', 'leave_date', 'period', 'check_manager', 'created_at')
    list_filter = ('check_manager',)
    search_fields = ('user__fam', 'user__name')
    readonly_fields = ('created_at',)


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = (
        'user', 'branch', 'date_shift', 'dbegin', 'dend',
        'is_published', 'modified_after_publish', 'check_user', 'created_at',
    )
    list_filter = ('is_published', 'branch', 'modified_after_publish')
    search_fields = ('user__fam', 'user__name')
    readonly_fields = ('created_at', 'updated_at', 'published_at', 'version', 'check_user', 'modified_after_publish')

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or not obj.visits.exists())

    def get_object(self, request, object_id, from_field=None):
        obj = super().get_object(request, object_id, from_field)
        if obj and request.method == "POST":
            # The admin change form is atomic. Serialize edits with employee confirmations.
            return Shift.objects.select_for_update().get(pk=obj.pk)
        return obj

    def save_model(self, request, obj, form, change):
        previous = Shift.objects.get(pk=obj.pk) if change else None
        super().save_model(request, obj, form, change)
        record_shift_change(obj, request.user, previous)


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('heading', 'user', 'create_user', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('heading', 'user__fam')
    readonly_fields = ('created_at',)


@admin.register(ShiftVisit)
class ShiftVisitAdmin(admin.ModelAdmin):
    list_display = ('user', 'shift', 'dbegin', 'dend', 'status', 'late_minutes')
    list_filter = ('status',)
    readonly_fields = ('dbegin',)


@admin.register(ShiftHistory)
class ShiftHistoryAdmin(admin.ModelAdmin):
    list_display = ('shift', 'action', 'changed_by', 'created_at')
    list_filter = ('action',)
    readonly_fields = ('created_at',)


@admin.register(ShiftSwapRequest)
class ShiftSwapRequestAdmin(admin.ModelAdmin):
    list_display = ('shift', 'requested_by', 'offered_to', 'status', 'colleague_accepted', 'created_at')
    list_filter = ('status', 'colleague_accepted')
    readonly_fields = ('created_at',)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'action', 'entity_type', 'entity_id')
    list_filter = ('action', 'entity_type')
    readonly_fields = ('created_at',)
