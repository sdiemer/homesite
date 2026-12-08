from pathlib import Path
import shutil
import tempfile
from unittest import mock

from django.conf import settings
from django.core import mail
from django.test import override_settings, SimpleTestCase

from homesite.tests.utils import PASSWORD, users_settings


@users_settings()
class AuthenticationTests(SimpleTestCase):
    def test_login_page(self):
        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)

    def test_login_valid(self):
        response = self.client.post('/login/', {'username': 'user', 'password': PASSWORD})
        self.assertRedirects(response, '/', fetch_redirect_response=False)

    def test_login_invalid(self):
        response = self.client.post('/login/', {'username': 'user', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_logout_requires_post(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/logout/')
        self.assertEqual(response.status_code, 405)

    def test_logout(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.post('/logout/')
        self.assertRedirects(response, '/login/', fetch_redirect_response=False)
        response = self.client.get('/info/')
        self.assertEqual(response.status_code, 302)

    def test_logout_form_in_menu(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/info/')
        self.assertContains(response, '<form method="post" action="/logout/">')

    def test_password_views_not_available(self):
        for url in ('/password_reset/', '/password_change/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_unknown_host_refused(self):
        response = self.client.get('/login/', headers={'host': 'evil.example'})
        self.assertEqual(response.status_code, 400)


@users_settings()
class AccessControlTests(SimpleTestCase):
    def test_anonymous_redirected_to_login(self):
        for url in ('/', '/info/', '/munin-src/index.html', '/munin-cgi/munin-cgi-graph/a/b.png?x=1'):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response['Location'].startswith('/login/?next='))

    def test_file_browser_requires_staff(self):
        self.client.login(username='user', password=PASSWORD)
        for url in ('/public-ui/', '/protected-ui/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)
        self.client.login(username='admin', password=PASSWORD)
        for url in ('/public-ui/', '/protected-ui/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_monitoring_requires_superuser(self):
        self.client.login(username='user', password=PASSWORD)
        self.assertNotEqual(self.client.get('/daemons/').status_code, 200)
        self.client.login(username='admin', password=PASSWORD)
        self.assertEqual(self.client.get('/daemons/').status_code, 200)

    def test_info(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/info/')
        self.assertEqual(response.status_code, 200)

    def test_get_ip(self):
        response = self.client.get('/get_ip/', REMOTE_ADDR='203.0.113.5')
        self.assertEqual(response.content, b'203.0.113.5')


@users_settings()
class ServePathTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Files in the data dir (temporary dir of the tests settings)
        cls.created = []
        for root, name, content in (
            (settings.FB_PUBLIC_ROOT, 'public.txt', 'public content'),
            (settings.FB_PROTECTED_ROOT, 'sub/été photo.txt', 'protected content'),
            (settings.PRIVATE_DIR, 'secret.txt', 'private content'),
        ):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
            cls.created.append(path)
        # Symbolic link to a file outside of the protected dir
        cls.link = settings.FB_PROTECTED_ROOT / 'link.txt'
        cls.link.symlink_to(settings.PRIVATE_DIR / 'secret.txt')
        cls.created.append(cls.link)

    @classmethod
    def tearDownClass(cls):
        for path in cls.created:
            path.unlink()
        super().tearDownClass()

    def test_protected_requires_login(self):
        response = self.client.get('/protected/sub/été photo.txt')
        self.assertEqual(response.status_code, 403)

    @override_settings(DEBUG=True)
    def test_public_debug(self):
        response = self.client.get('/public/public.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'public content')
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="public.txt"')

    @override_settings(DEBUG=True)
    def test_protected_debug(self):
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/protected/sub/été photo.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'protected content')

    def test_protected_nginx(self):
        # Without debug, the file is served by Nginx with X-Accel-Redirect
        self.client.login(username='user', password=PASSWORD)
        response = self.client.get('/protected/sub/été photo.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Accel-Redirect'], '/protected-internal/sub/%C3%A9t%C3%A9%20photo.txt')
        self.assertEqual(response['Content-Disposition'], "attachment; filename*=utf-8''%C3%A9t%C3%A9%20photo.txt")
        self.assertEqual(response.content, b'')

    def test_path_outside_of_root_dir(self):
        self.client.login(username='user', password=PASSWORD)
        for url in (
            '/protected//etc/passwd',
            f'/protected/{settings.PRIVATE_DIR}/secret.txt',
            '/protected/../private/secret.txt',
            '/protected/sub/%2e%2e/%2e%2e/private/secret.txt',
            '/protected/link.txt',
            '/protected/.',
            '/public//etc/passwd',
        ):
            for debug in (False, True):
                with self.subTest(url=url, debug=debug), self.settings(DEBUG=debug):
                    self.assertEqual(self.client.get(url).status_code, 404)

    @override_settings(DEBUG=True)
    def test_missing_file_debug(self):
        response = self.client.get('/public/missing.txt')
        self.assertEqual(response.status_code, 404)


@users_settings()
class MuninTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.munin_dir = Path(tempfile.mkdtemp(prefix='homesite-tests-munin-'))
        (cls.munin_dir / 'static').mkdir()
        (cls.munin_dir / 'index.html').write_text('<html>munin index</html>')
        (cls.munin_dir / 'static/dynazoom.html').write_text('<html><head></head></html>')
        (cls.munin_dir / 'static/style-new.css').write_text('body { color: black; }')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.munin_dir)
        super().tearDownClass()

    def setUp(self):
        self.client.login(username='user', password=PASSWORD)
        self.settings_override = self.settings(MUNIN_DIR=str(self.munin_dir), MUNIN_SCRIPTS_DIR='/munin/cgi')
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def test_munin_page(self):
        response = self.client.get('/')
        self.assertContains(response, '<iframe src="/munin-src/')

    def test_munin_file(self):
        response = self.client.get('/munin-src/index.html')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'<html>munin index</html>')

    def test_munin_file_outside_of_munin_dir(self):
        # Refused by the Django "serve" view (SuspiciousFileOperation)
        response = self.client.get('/munin-src/../../etc/passwd')
        self.assertEqual(response.status_code, 400)

    def test_munin_dynazoom(self):
        response = self.client.get('/munin-src/static/dynazoom.html')
        self.assertContains(response, '<link rel="stylesheet" href="style-new.css" type="text/css" />')

    def test_munin_css_dark_theme(self):
        response = self.client.get('/munin-src/static/style-new.css')
        content = b''.join(response.streaming_content)
        self.assertTrue(content.startswith(b'body { color: black; }'))
        self.assertIn(b'background: #222;', content)

    def _mock_popen(self, out, err=b'', returncode=0):
        process = mock.Mock(returncode=returncode)
        process.communicate.return_value = (out, err)
        return mock.patch('homesite.base.views.subprocess.Popen', return_value=process)

    def test_munin_cgi_graph(self):
        out = b'Status: 200\nContent-Type: image/png\n\n\x89PNG\r\n\x1a\nimage data'
        with self._mock_popen(out) as popen:
            response = self.client.get('/munin-cgi/munin-cgi-graph/localdomain/localhost/load-day.png?size_x=800&')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'].split(';')[0], 'image/png')
        self.assertEqual(response.content, b'\x89PNG\r\n\x1a\nimage data')
        # The script is run with the restricted sudo rule (see deployment/sudoers)
        args, kwargs = popen.call_args
        self.assertEqual(args[0], ['sudo', '-n', '-u', 'www-data', '-g', 'www-data', '/munin/cgi/munin-cgi-graph'])
        self.assertFalse(kwargs['shell'])
        self.assertEqual(kwargs['env']['PATH_INFO'], '/localdomain/localhost/load-day.png')
        self.assertEqual(kwargs['env']['QUERY_STRING'], 'size_x=800')
        self.assertEqual(kwargs['env']['REQUEST_METHOD'], 'GET')

    def test_munin_cgi_not_found(self):
        with self._mock_popen(b'Status: 404 Not Found\n\n'):
            response = self.client.get('/munin-cgi/munin-cgi-graph/localdomain/localhost/missing.png?x=1')
        self.assertEqual(response.status_code, 404)

    def test_munin_cgi_error(self):
        with self._mock_popen(b'', err=b'some error', returncode=1):
            response = self.client.get('/munin-cgi/munin-cgi-graph/localdomain/localhost/load-day.png?x=1')
        self.assertEqual(response.status_code, 400)

    def test_munin_cgi_invalid_requests(self):
        with self._mock_popen(b'') as popen:
            for url in (
                '/munin-cgi/other-script/localdomain/localhost/load-day.png?x=1',
                '/munin-cgi/munin-cgi-graph/localdomain/localhost/load-day.png',
                '/munin-cgi/munin-cgi-graph/load-day.png?x=1',
            ):
                with self.subTest(url=url):
                    self.assertEqual(self.client.get(url).status_code, 404)
        popen.assert_not_called()


@override_settings(ROOT_URLCONF='homesite.tests.urls')
class ErrorReportingTests(SimpleTestCase):
    def test_single_email_for_server_error(self):
        # The error is logged by "django.request" and propagated to the "django" logger
        # which sends the email (assertLogs is not used because it disables propagation).
        self.client.raise_request_exception = False
        response = self.client.get('/tests-error/')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, list(settings.ADMINS))

    def test_no_email_for_unknown_host(self):
        # Bots scanning IP addresses must not trigger an email for each request,
        # the error is only written in the log file.
        response = self.client.get('/login/', headers={'host': '203.0.113.1'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(mail.outbox, [])
        log_content = (settings.TMP_DIR / 'django.log').read_text()
        self.assertIn("Invalid HTTP_HOST header: '203.0.113.1'", log_content)
