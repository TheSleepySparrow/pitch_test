import secrets
import string
from uuid import uuid4

from django.db import IntegrityError, models, router, transaction


def generate_code():
    # Восемь символов Base62 дают короткий адрес и запас в 218 трлн комбинаций.
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8))


class Link(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    # Отдельный код позволяет сокращать адрес без смены первичного ключа.
    code = models.CharField(max_length=8, unique=True, editable=False)
    url = models.URLField(max_length=2048)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    visits = models.PositiveIntegerField(default=0)
    is_deleted = models.BooleanField(default=False)
    is_one_time = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at", "id"]

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        if self.code or not self._state.adding:
            return super().save(*args, **kwargs)
        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        for _ in range(10):
            self.code = generate_code()
            try:
                # Savepoint сохраняет внешнюю транзакцию рабочей после коллизии кода.
                with transaction.atomic(using=using):
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if not type(self).objects.using(using).filter(code=self.code).exists():
                    raise
                self.code = ""
        raise RuntimeError("Не удалось подобрать уникальный короткий код.")
