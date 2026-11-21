from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

class User(models.Model):

    class Role(models.IntegerChoices):
        VIEWER    = 0, "Просмотр"
        EMPLOYEE  = 1, "Сотрудник"
        MANAGER   = 2, "Управляющий"

    fam      = models.CharField("Фамилия", max_length=50)
    name     = models.CharField("Имя", max_length=50)
    otch     = models.CharField("Отчество", max_length=50, blank=True)
    login    = models.CharField("Логин", max_length=50, unique=True)
    password = models.CharField("Пароль", max_length=128)  # в проде — хеш
    birthday = models.DateField("Дата рождения", null=True, blank=True)
    dbegin   = models.DateTimeField("Дата начала работы", auto_now_add=True)
    dend     = models.DateTimeField("Дата окончания работы", auto_now_add=True)
    role     = models.IntegerField("Роль", choices=Role.choices, default=Role.EMPLOYEE)
    phonenumber = models.CharField("Телефон", max_length=12, blank=True)

    token = models.CharField("Токен", max_length=64, blank=True, null=True, unique=True)

    def __str__(self):
        return f"{self.fam} {self.name} {self.otch}"

class MedicalCheckup(models.Model):

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланирован"
        PASSED    = "passed",    "Пройден"
        FAILED    = "failed",    "Не пройден"
        EXPIRED   = "expired",   "Просрочен"

    user     = models.ForeignKey(User, on_delete=models.CASCADE,
                                 related_name="medical_checkups",
                                 verbose_name="Сотрудник")
    date_med = models.DateField("Дата медосмотра")
    status   = models.CharField("Статус", max_length=20,
                                choices=Status.choices,
                                default=Status.SCHEDULED)

    class Meta:
        verbose_name = "Медосмотр"
        verbose_name_plural = "Медосмотры"
        ordering = ["-date_med"]

    def __str__(self):
        return f"{self.user} — {self.date_med} ({self.get_status_display()})"

class Attestation(models.Model):

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланирована"
        PASSED    = "passed",    "Сдана"
        FAILED    = "failed",    "Не сдана"
        EXPIRED   = "expired",   "Просрочена"

    user        = models.ForeignKey(User, on_delete=models.CASCADE,
                                    related_name="attestations",
                                    verbose_name="Сотрудник")
    date_attest = models.DateField("Дата аттестации")
    status      = models.CharField("Статус", max_length=20,
                                   choices=Status.choices,
                                   default=Status.SCHEDULED)

    class Meta:
        verbose_name = "Аттестация"
        verbose_name_plural = "Аттестации"
        ordering = ["-date_attest"]

    def __str__(self):
        return f"{self.user} — {self.date_attest} ({self.get_status_display()})"

class ShiftWish(models.Model):

    user         = models.ForeignKey(User, on_delete=models.CASCADE,
                                     related_name="wishes",
                                     verbose_name="Сотрудник")
    leave_date   = models.DateField("Дата пожелания", null=True, blank=True,
                                    help_text="Конкретная дата, если указано")
    period       = models.DateField("Период (месяц)", null=True, blank=True,
                                    help_text="Месяц, к которому относится пожелание")
    comment      = models.CharField("Комментарий", max_length=100, blank=True)
    check_manager = models.BooleanField("Согласовано управляющим", default=False)
    created_at   = models.DateTimeField("Дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "Пожелание по смене"
        verbose_name_plural = "Пожелания по сменам"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} — {self.leave_date or self.period}"

class Shift(models.Model):

    class Status(models.IntegerChoices):
        DRAFT     = 0, "Черновик"
        PUBLISHED = 1, "Опубликовано"
        CANCELLED = 2, "Отменено"

    date_shift   = models.DateField("Дата смены")
    user         = models.ForeignKey(User, on_delete=models.CASCADE,
                                     related_name="shifts",
                                     verbose_name="Сотрудник")
    dbegin       = models.DateTimeField("Начало смены")
    dend         = models.DateTimeField("Конец смены")
    check_user   = models.BooleanField("Принято сотрудником", default=False)
    created_at   = models.DateTimeField("Дата создания", auto_now_add=True)
    create_user  = models.ForeignKey(User, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name="created_shifts",
                                     verbose_name="Кто создал")
    status       = models.BooleanField("Активно", default=True)

    class Meta:
        verbose_name = "Смена"
        verbose_name_plural = "Смены"
        ordering = ["date_shift", "dbegin"]
        indexes = [
            models.Index(fields=["user", "date_shift"]),
        ]

    def clean(self):
        if self.dend <= self.dbegin:
            raise ValidationError("Конец смены должен быть позже начала.")
        # Проверка пересечений
        if self.user_id and Shift.objects.filter(
            user=self.user,
            dbegin__lt=self.dend,
            dend__gt=self.dbegin
        ).exclude(pk=self.pk).exists():
            raise ValidationError("У сотрудника уже есть смена в это время.")

    def __str__(self):
        return f"{self.user} — {self.date_shift} {self.dbegin:%H:%M}–{self.dend:%H:%M}"

class Notice(models.Model):

    heading     = models.CharField("Заголовок", max_length=100)
    text        = models.TextField("Текст", max_length=1000)
    shift       = models.ForeignKey(Shift, on_delete=models.CASCADE,
                                    related_name="notices",
                                    verbose_name="Связанная смена",
                                    null=True, blank=True)
    user        = models.ForeignKey(User, on_delete=models.CASCADE,
                                    related_name="notices",
                                    verbose_name="Получатель")
    create_user = models.ForeignKey(User, on_delete=models.SET_NULL,
                                    null=True, blank=True,
                                    related_name="sent_notices",
                                    verbose_name="Отправитель")
    created_at  = models.DateTimeField("Дата создания", auto_now_add=True)
    status      = models.BooleanField("Прочитано", default=False)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.heading} → {self.user}"

class ShiftVisit(models.Model):

    shift = models.ForeignKey(Shift, on_delete=models.CASCADE,
                              related_name="visits",
                              verbose_name="Смена")
    user  = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name="visits",
                              verbose_name="Сотрудник")
    dbegin = models.DateTimeField("Фактическое начало", auto_now_add=True)
    dend   = models.DateTimeField("Фактическое окончание", null=True, blank=True)

    class Meta:
        verbose_name = "Отметка смены"
        verbose_name_plural = "Отметки смен"
        ordering = ["-dbegin"]

    def __str__(self):
        end_str = self.dend.strftime("%H:%M") if self.dend else "—"
        return f"{self.user} — {self.dbegin:%H:%M}–{end_str}"

    @property
    def worked_hours(self):
        if self.dend:
            delta = self.dend - self.dbegin
            return round(delta.total_seconds() / 3600, 2)
        return None

class ShiftHistory(models.Model):

    class ActionType(models.TextChoices):
        CREATED  = "created",  "Создано"
        UPDATED  = "updated",  "Изменено"
        DELETED  = "deleted",  "Удалено"
        SWAPPED  = "swapped",  "Замена"

    shift       = models.ForeignKey(Shift, on_delete=models.CASCADE,
                                    related_name="history",
                                    verbose_name="Смена")
    action      = models.CharField("Действие", max_length=20,
                                   choices=ActionType.choices)
    changed_by  = models.ForeignKey(User, on_delete=models.SET_NULL,
                                    null=True,
                                    related_name="shift_history_actions",
                                    verbose_name="Кто изменил")
    old_data    = models.JSONField("Старые данные", null=True, blank=True)
    new_data    = models.JSONField("Новые данные", null=True, blank=True)
    created_at  = models.DateTimeField("Дата изменения", auto_now_add=True)

    class Meta:
        verbose_name = "История изменения смены"
        verbose_name_plural = "Истории изменений смен"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.shift} — {self.get_action_display()} ({self.created_at})"

class ShiftSwapRequest(models.Model):

    class Status(models.TextChoices):
        PENDING   = "pending",   "Ожидает"
        APPROVED  = "approved",  "Согласовано"
        REJECTED  = "rejected",  "Отклонено"

    shift        = models.ForeignKey(Shift, on_delete=models.CASCADE,
                                     related_name="swap_requests",
                                     verbose_name="Исходная смена")
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE,
                                     related_name="swap_requests_initiated",
                                     verbose_name="Инициатор")
    offered_to   = models.ForeignKey(User, on_delete=models.CASCADE,
                                     related_name="swap_requests_received",
                                     verbose_name="Предложено")
    status       = models.CharField("Статус", max_length=20,
                                    choices=Status.choices,
                                    default=Status.PENDING)
    created_at   = models.DateTimeField("Дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "Запрос на замену смены"
        verbose_name_plural = "Запросы на замену смен"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.requested_by} → {self.offered_to} ({self.get_status_display()})"