import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from django.test import SimpleTestCase
from django.utils.log import AdminEmailHandler


class SettingsTests(SimpleTestCase):
    def _load_settings(self, override, code='pass'):
        """
        Import the project settings in a new process with a temporary data dir.
        """
        with tempfile.TemporaryDirectory(prefix='homesite-tests-') as data_dir:
            if override is not None:
                (Path(data_dir) / 'private').mkdir()
                (Path(data_dir) / 'private/settings_override.py').write_text(override)
            env = dict(os.environ, HOMESITE_DATA_DIR=data_dir)
            env.pop('DEBUG', None)
            return subprocess.run(
                [sys.executable, '-c', f'from homesite import settings\n{code}'],
                env=env, capture_output=True, text=True, timeout=60, check=False,
            )

    def test_secret_key_required(self):
        for override in (None, "SITE_DOMAIN = 'example.org'\n"):
            with self.subTest(override=override):
                result = self._load_settings(override)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('ImproperlyConfigured: The SECRET_KEY setting must be defined', result.stderr)

    def test_allowed_hosts_from_site_domain(self):
        result = self._load_settings(
            "SECRET_KEY = 'x'\nSITE_DOMAIN = 'example.org'\n", 'print(settings.ALLOWED_HOSTS)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "['example.org']")

    def test_allowed_hosts_override(self):
        result = self._load_settings(
            "SECRET_KEY = 'x'\nSITE_DOMAIN = 'example.org'\nALLOWED_HOSTS = ['a.example', 'b.example']\n",
            'print(settings.ALLOWED_HOSTS)')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "['a.example', 'b.example']")

    def test_django_logger_handlers(self):
        # The handlers of the Django default logging config are replaced (no duplicated emails)
        handlers = logging.getLogger('django').handlers
        self.assertEqual([type(handler) for handler in handlers], [AdminEmailHandler])
        self.assertEqual(logging.getLogger('django.request').handlers, [])
