from django.conf import settings


def notification_unread_count(request):
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"notification_unread_count": 0}
    return {
        "notification_unread_count": request.user.notifications.filter(
            read_at__isnull=True
        ).count()
    }


def whatsapp_support(request):
    return {
        "whatsapp_support_number": settings.WHATSAPP_SUPPORT_NUMBER,
        "whatsapp_support_message": settings.WHATSAPP_SUPPORT_MESSAGE,
    }
