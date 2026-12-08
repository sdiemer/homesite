from django.conf import settings
from django.utils.translation import gettext_lazy as _


def CAN_ACCESS(request):  # noqa: N802 (name required by django-web-utils)
    return request.user.is_superuser


def CAN_CONTROL(request):  # noqa: N802 (name required by django-web-utils)
    return request.user.is_superuser


DAEMONS = [
    dict(
        group='base', name='django', label='Django', no_commands=True, only_log=True,
        log_path=settings.TMP_DIR / 'django.log',
        help_text=_('The main log file of the application.')
    ),
    dict(
        group='base', name='uwsgi', label='UWSGI', no_commands=True, only_log=True,
        log_path=settings.TMP_DIR / 'uwsgi.log',
        help_text=_('This daemon handles all basic requests.')
    ),
    dict(
        group='base', name='auth', label='Authentication', no_commands=True, only_log=True,
        log_path=settings.TMP_DIR / 'auth.log',
        help_text=_('Login attempts log (used by fail2ban).')
    ),
]
GROUPS = [
    dict(name='base', label=_('Base daemons')),
]
