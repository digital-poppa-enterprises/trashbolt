from django.contrib.auth.decorators import user_passes_test
from django.urls import reverse_lazy


def customer_login_required(view_func):
    def is_customer(user):
        return (
            user.is_authenticated
            and not user.is_staff
            and not user.is_superuser
        )

    return user_passes_test(
        is_customer,
        login_url=reverse_lazy("accounts:login"),
    )(view_func)
