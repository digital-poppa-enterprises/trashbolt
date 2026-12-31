from django.conf import settings
from django.db import models


class SavedAddress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_addresses",
    )
    label = models.CharField(max_length=50, blank=True)
    street = models.CharField(max_length=255)
    area = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        label = f"{self.label}: " if self.label else ""
        return f"{label}{self.street}, {self.area}"

    @property
    def display_address(self):
        return f"{self.street}, {self.area}"
