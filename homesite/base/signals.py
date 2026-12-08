"""
Authentication events logging.

Failed logins are written to the "homesite.auth" logger, which is read by fail2ban
(see deployment/fail2ban). The client IP is placed before any user-controlled value
and the username is logged with repr() so that it cannot inject line breaks or
fake the IP matched by the fail2ban filter.
"""
import logging

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

logger = logging.getLogger('homesite.auth')


def _get_client_ip(request):
    if request is None:
        return 'unknown'
    # Nginx sets REMOTE_ADDR to the real client address (see uwsgi_params)
    return request.META.get('REMOTE_ADDR') or 'unknown'


@receiver(user_login_failed)
def log_login_failure(credentials, request=None, **kwargs):
    logger.warning(
        'Login failed from %s (username: %r)', _get_client_ip(request), credentials.get('username', '')
    )


@receiver(user_logged_in)
def log_login_success(request, user, **kwargs):
    logger.info('Login succeeded from %s (username: %r)', _get_client_ip(request), user.get_username())
