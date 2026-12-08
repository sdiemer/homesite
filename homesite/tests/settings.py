"""
Settings for unit tests.

A temporary data dir is used instead of /opt/homesite/data.
Usage: django-manage test homesite --settings=homesite.tests.settings
"""
import atexit
import os
from pathlib import Path
import shutil
import tempfile

from django.core.management.utils import get_random_secret_key

_DATA_DIR = Path(tempfile.mkdtemp(prefix='homesite-tests-'))
atexit.register(shutil.rmtree, _DATA_DIR, ignore_errors=True)
(_DATA_DIR / 'private').mkdir()
(_DATA_DIR / 'private' / 'settings_override.py').write_text(f'SECRET_KEY = {get_random_secret_key()!r}\n')
os.environ['HOMESITE_DATA_DIR'] = str(_DATA_DIR)

from homesite.settings import *  # noqa: E402,F403

# The static dir of the deployment contains links to installed packages
STATICFILES_DIRS = []
# Faster password hashing for tests
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
