from django.contrib.auth.hashers import make_password
from django.test import override_settings

PASSWORD = 'correct horse battery staple'


def users_settings():
    """
    Return a settings override decorator defining test users.
    """
    password = make_password(PASSWORD)
    return override_settings(AUTHENTICATION_USERS={
        'admin': {'is_active': True, 'is_staff': True, 'is_superuser': True, 'password': password},
        'user': {'is_active': True, 'is_staff': False, 'is_superuser': False, 'password': password},
        'nopassword': {'is_active': True},
    })
