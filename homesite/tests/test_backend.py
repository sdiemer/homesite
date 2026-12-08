from unittest import mock

from django.test import SimpleTestCase

from homesite.backend import SettingsBackend
from homesite.tests.utils import PASSWORD, users_settings


@users_settings()
class SettingsBackendTests(SimpleTestCase):
    def setUp(self):
        self.backend = SettingsBackend()

    def test_authenticate_valid(self):
        user = self.backend.authenticate(None, username='user', password=PASSWORD)
        self.assertIsNotNone(user)
        self.assertEqual(user.username, 'user')
        self.assertEqual(user.id, 2)
        self.assertFalse(user.is_staff)

    def test_authenticate_invalid_password(self):
        self.assertIsNone(self.backend.authenticate(None, username='user', password='wrong'))

    def test_authenticate_unknown_user(self):
        self.assertIsNone(self.backend.authenticate(None, username='unknown', password=PASSWORD))

    def test_authenticate_unknown_user_hashes_password(self):
        # A password hash is computed even for unknown users to avoid users enumeration by timing
        with mock.patch('homesite.backend.make_password') as make_password:
            self.backend.authenticate(None, username='unknown', password=PASSWORD)
        make_password.assert_called_once_with(PASSWORD)

    def test_authenticate_user_without_password(self):
        self.assertIsNone(self.backend.authenticate(None, username='nopassword', password=''))

    def test_get_user(self):
        user = self.backend.get_user(1)
        self.assertEqual(user.username, 'admin')
        self.assertTrue(user.is_superuser)

    def test_get_user_invalid_ids(self):
        for user_id in (0, -1, 4, 100):
            with self.subTest(user_id=user_id):
                self.assertIsNone(self.backend.get_user(user_id))

    def test_user_save_and_delete_do_nothing(self):
        user = self.backend.get_user(1)
        user.save()
        user.delete()
