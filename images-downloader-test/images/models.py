from uuid import uuid4

from django.db import models
from django.urls import reverse


class Image(models.Model):
    # UUID даёт постоянный адрес без зависимости от имени загруженного файла.
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    file = models.FileField(upload_to='images', max_length=255)
    original_name = models.CharField(max_length=255)
    format = models.CharField(max_length=4)
    size = models.PositiveIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', 'id']

    def get_absolute_url(self):
        return reverse('image_detail', args=[self.id])

    def get_file_url(self):
        return reverse('image_original', args=[self.id])

    def __str__(self):
        return self.original_name
