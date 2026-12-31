from django.db import models


class Service(models.Model):
    class Code(models.TextChoices):
        INSTANT = "instant", "Instant Pickup"
        SCHEDULED = "scheduled", "Scheduled Pickup"
        MONTHLY = "monthly", "Monthly Collection"

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField()
    icon_class = models.CharField(max_length=64)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("display_order", "name")

    def __str__(self):
        return self.name
