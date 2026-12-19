from django.db import models
from django.utils import timezone
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.core.exceptions import ValidationError


class Branch(models.Model):
    name = models.CharField("Название", max_length=100)
    address = models.CharField("Адрес", max_length=200, blank=True)
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        verbose_name = "Кофейня"
        verbose_name_plural = "Кофейни"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CustomUserManager(BaseUserManager):
    def create_user(self, login, fam, name, password=None, **extra_fields):
        if not login:
            raise ValueError('Поле "Логин" обязательно для заполнения')

        user = self.model(login=login, fam=fam, name=name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, login, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Суперпользователь должен иметь is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Суперпользователь должен иметь is_superuser=True.')

        return AdminUser.objects.db_manager(self._db).create_user(login, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.IntegerChoices):
        VIEWER = 0, "Просмотр"
        EMPLOYEE = 1, "Сотрудник"
        MANAGER = 2, "Управляющий"
        BARISTA = 3, "Бариста"
        INTERN = 4, "Стажёр"
        COOK = 5, "Повар"

    class Position(models.TextChoices):
        BARISTA = "Бариста", "Бариста"
        SENIOR_BARISTA = "Старший бариста", "Старший бариста"
        COOK = "Повар", "Повар"
        MANAGER = "Управляющий", "Управляющий"
        INTERN = "Стажёр", "Стажёр"
        EMPLOYEE = "Сотрудник", "Сотрудник"

    position = models.CharField("Должность", max_length=50, choices=Position.choices, blank=True)
    on_vacation = models.BooleanField("В отпуске", default=False)
    fam = models.CharField("Фамилия", max_length=50)
    name = models.CharField("Имя", max_length=50)
    otch = models.CharField("Отчество", max_length=50, blank=True)
    login = models.CharField("Логин", max_length=50, unique=True)

    birthday = models.DateField("Дата рождения", null=True, blank=True)
    dbegin = models.DateTimeField("Дата начала работы", default=timezone.now, null=True, editable=False)
    dend = models.DateTimeField("Дата окончания работы", null=True, blank=True)
    role = models.IntegerField("Роль", choices=Role.choices, default=Role.EMPLOYEE, null=True)
    phonenumber = models.CharField("Телефон", max_length=12, blank=True)
    token = models.CharField("Токен", max_length=64, blank=True, null=True, unique=True)

    branch = models.ForeignKey(
        Branch,
        verbose_name="Кофейня",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )

    is_active = models.BooleanField("Активен", default=True)
    is_staff = models.BooleanField("Доступ в админку", default=False)

    objects = CustomUserManager()

    USERNAME_FIELD = 'login'
    REQUIRED_FIELDS = []

    def __str__(self):
        parts = [self.fam, self.name, self.otch]
        return " ".join(part for part in parts if part).strip() or self.login

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__isnull=False) | models.Q(is_staff=True),
                name="admin_only_account_requires_staff",
            ),
        ]

    def clean_fields(self, exclude=None):
        excluded = set(exclude or ())
        if self.role is None and self.is_staff:
            excluded.update(field for field in ("fam", "name", "role", "dbegin")
                            if getattr(self, field) in (None, ""))
        super().clean_fields(exclude=excluded)

    def get_full_name(self):
        return self.__str__()

    @property
    def available_for_shifts(self):
        return self.role is not None and self.is_active and not self.on_vacation


class AdminUserManager(CustomUserManager):
    def get_queryset(self):
        return super().get_queryset().filter(role__isnull=True)

    def create_user(self, login, password=None, **extra_fields):
        return super().create_user(
            login,
            password=password,
            fam=extra_fields.pop('fam', ''),
            name=extra_fields.pop('name', ''),
            **extra_fields,
        )


class AdminUser(User):
    objects = AdminUserManager()

    class Meta:
        proxy = True
        verbose_name = "Администратор"
        verbose_name_plural = "Администраторы"

    def __init__(self, *args, **kwargs):
        if not args:
            kwargs.update(role=None, is_staff=True, dbegin=None)
        super().__init__(*args, **kwargs)


class MedicalCheckup(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланирован"
        PASSED = "passed", "Пройден"
        FAILED = "failed", "Не пройден"
        EXPIRED = "expired", "Просрочен"

    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="medical_checkups",
        verbose_name="Сотрудник",
    )
    date_med = models.DateField("Дата медосмотра")
    status = models.CharField("Статус", max_length=20, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        verbose_name = "Медосмотр"
        verbose_name_plural = "Медосмотры"
        ordering = ["-date_med"]

    def __str__(self):
        return f"{self.user} — {self.date_med} ({self.get_status_display()})"


class Attestation(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланирована"
        PASSED = "passed", "Сдана"
        FAILED = "failed", "Не сдана"
        EXPIRED = "expired", "Просрочена"

    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="attestations",
        verbose_name="Сотрудник",
    )
    date_attest = models.DateField("Дата аттестации")
    status = models.CharField("Статус", max_length=20, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        verbose_name = "Аттестация"
        verbose_name_plural = "Аттестации"
        ordering = ["-date_attest"]

    def __str__(self):
        return f"{self.user} — {self.date_attest} ({self.get_status_display()})"


class ShiftWish(models.Model):
    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="wishes",
        verbose_name="Сотрудник",
    )
    shift = models.ForeignKey(
        'Shift',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wishes",
        verbose_name="Связанная смена",
    )
    leave_date = models.DateField("Дата пожелания", null=True, blank=True, help_text="Конкретная дата, если указано")
    period = models.DateField("Период (месяц)", null=True, blank=True, help_text="Месяц, к которому относится пожелание")
    comment = models.CharField("Комментарий", max_length=100, blank=True)
    check_manager = models.BooleanField("Согласовано управляющим", default=False)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "Пожелание по смене"
        verbose_name_plural = "Пожелания по сменам"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} — {self.leave_date or self.period}"


class Shift(models.Model):
    date_shift = models.DateField("Дата смены")
    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="shifts",
        verbose_name="Сотрудник",
    )
    branch = models.ForeignKey(
        Branch,
        verbose_name="Кофейня",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shifts",
    )
    dbegin = models.DateTimeField("Начало смены")
    dend = models.DateTimeField("Конец смены")
    check_user = models.BooleanField("Принято сотрудником", default=False)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    create_user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_shifts",
        verbose_name="Кто создал",
    )

    is_published = models.BooleanField("Опубликовано", default=False)
    published_at = models.DateTimeField("Дата публикации", null=True, blank=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)
    version = models.PositiveIntegerField("Версия", default=1)
    modified_after_publish = models.BooleanField("Изменено после публикации", default=False)

    class Meta:
        verbose_name = "Смена"
        verbose_name_plural = "Смены"
        ordering = ["date_shift", "dbegin"]
        indexes = [models.Index(fields=["user", "date_shift"])]

    def save(self, *args, **kwargs):
        if not self.branch_id and self.user_id:
            self.branch_id = self.user.branch_id
        super().save(*args, **kwargs)

    def clean(self):
        if self.user_id and not self.user.available_for_shifts:
            raise ValidationError("Сотрудник неактивен или в отпуске. Выберите другого сотрудника.")
        if self.dbegin is None or self.dend is None:
            return
        if self.dend <= self.dbegin:
            raise ValidationError("Конец смены должен быть позже начала.")
        if self.user_id and Shift.objects.filter(
            user_id=self.user_id,
            dbegin__lt=self.dend,
            dend__gt=self.dbegin,
        ).exclude(pk=self.pk).exists():
            raise ValidationError("У сотрудника уже есть смена в это время.")

    def __str__(self):
        return f"{self.user} — {self.date_shift} {self.dbegin:%H:%M}–{self.dend:%H:%M}"

    @property
    def has_started(self):
        now = timezone.now()
        return self.date_shift <= timezone.localdate(now) and self.dbegin <= now


class Notice(models.Model):
    heading = models.CharField("Заголовок", max_length=100)
    text = models.TextField("Текст", max_length=1000)
    shift = models.ForeignKey(
        Shift,
        on_delete=models.CASCADE,
        related_name="notices",
        verbose_name="Связанная смена",
        null=True,
        blank=True,
    )
    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="notices",
        verbose_name="Получатель",
    )
    create_user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notices",
        verbose_name="Отправитель",
    )
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    status = models.BooleanField("Прочитано", default=False)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.heading} → {self.user}"


class ShiftVisit(models.Model):
    class Status(models.TextChoices):
        ON_TIME = "on_time", "Пришёл вовремя"
        LATE = "late", "Опоздал"
        ABSENT = "absent", "Не пришёл"

    shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="visits", verbose_name="Смена")
    user = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="visits",
        verbose_name="Сотрудник",
    )
    dbegin = models.DateTimeField("Фактическое начало", default=timezone.now)
    dend = models.DateTimeField("Фактическое окончание", null=True, blank=True)
    status = models.CharField("Статус", max_length=20, choices=Status.choices, default=Status.ON_TIME)
    late_minutes = models.PositiveIntegerField("Опоздание, мин", default=0)

    class Meta:
        verbose_name = "Отметка смены"
        verbose_name_plural = "Отметки смен"
        ordering = ["-dbegin"]

    def clean(self):
        if self.shift_id and self.status == self.Status.ABSENT and not self.shift.has_started:
            raise ValidationError("Нельзя отметить неявку до начала смены.")

    def __str__(self):
        end_str = self.dend.strftime("%H:%M") if self.dend else "—"
        return f"{self.user} — {self.dbegin:%H:%M}–{end_str} ({self.get_status_display()})"

    @property
    def worked_hours(self):
        if self.dend:
            delta = self.dend - self.dbegin
            return round(delta.total_seconds() / 3600, 2)
        return None


class ShiftHistory(models.Model):
    class ActionType(models.TextChoices):
        CREATED = "created", "Создано"
        UPDATED = "updated", "Изменено"
        DELETED = "deleted", "Удалено"
        SWAPPED = "swapped", "Замена"

    shift = models.ForeignKey(
        Shift,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="history",
        verbose_name="Смена",
    )
    action = models.CharField("Действие", max_length=20, choices=ActionType.choices)
    changed_by = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.SET_NULL,
        null=True,
        related_name="shift_history_actions",
        verbose_name="Кто изменил",
    )
    old_data = models.JSONField("Старые данные", null=True, blank=True)
    new_data = models.JSONField("Новые данные", null=True, blank=True)
    created_at = models.DateTimeField("Дата изменения", auto_now_add=True)

    class Meta:
        verbose_name = "История изменения смены"
        verbose_name_plural = "Истории изменений смен"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.shift or 'удалённая смена'} — {self.get_action_display()} ({self.created_at})"


class ShiftSwapRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает"
        PENDING_COLLEAGUE = "pending_colleague", "Ожидает согласия коллеги"
        PENDING_MANAGER = "pending_manager", "Ожидает управляющего"
        APPROVED = "approved", "Согласовано"
        REJECTED = "rejected", "Отклонено"

    shift = models.ForeignKey(Shift, on_delete=models.CASCADE, related_name="swap_requests", verbose_name="Исходная смена")
    requested_by = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="swap_requests_initiated",
        verbose_name="Инициатор",
    )
    offered_to = models.ForeignKey(
        User,
        limit_choices_to={"role__isnull": False},
        on_delete=models.CASCADE,
        related_name="swap_requests_received",
        verbose_name="Предложено",
    )
    reason = models.CharField("Причина/комментарий", max_length=300, blank=True)
    colleague_accepted = models.BooleanField("Согласие коллеги", default=False)
    status = models.CharField("Статус", max_length=30, choices=Status.choices, default=Status.PENDING_COLLEAGUE)
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "Запрос на замену смены"
        verbose_name_plural = "Запросы на замену смен"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.requested_by} → {self.offered_to} ({self.get_status_display()})"


class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs")
    action = models.CharField("Действие", max_length=50)
    entity_type = models.CharField("Тип сущности", max_length=50)
    entity_id = models.IntegerField("ID сущности", null=True, blank=True)
    payload = models.JSONField("Данные", null=True, blank=True)
    created_at = models.DateTimeField("Дата", auto_now_add=True)

    class Meta:
        verbose_name = "Журнал действий"
        verbose_name_plural = "Журнал действий"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} {self.entity_type}#{self.entity_id}"
