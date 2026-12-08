import contextlib
import io
from unittest import mock

from django.test import SimpleTestCase

from homesite.scripts import control


class ControlScriptTests(SimpleTestCase):
    def _run_main(self, *args, uid=0, run_rc=0, execl_side_effect=None):
        """
        Run the control script with mocked system calls.
        Return the exit code and the mocks of subprocess.run and os.execl.
        """
        process = mock.Mock(returncode=run_rc)
        with (
            mock.patch.object(control.sys, 'argv', ['homesite-control', *args]),
            mock.patch.object(control.os, 'getuid', return_value=uid),
            mock.patch.object(control.subprocess, 'run', return_value=process) as run,
            mock.patch.object(control.os, 'execl', side_effect=execl_side_effect) as execl,
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as exit_cm,
        ):
            control.main()
        return exit_cm.exception.code, run, execl

    def test_root_required(self):
        code, run, execl = self._run_main('start', uid=1000)
        self.assertEqual(code, 1)
        run.assert_not_called()
        execl.assert_not_called()

    def test_reload(self):
        code, run, execl = self._run_main('reload')
        self.assertEqual(code, 0)
        run.assert_called_once()
        self.assertEqual(
            run.call_args.args[0],
            ('runuser', '-u', 'homesite', '--', 'uwsgi', '--reload', '/opt/homesite/data/tmp/uwsgi.pid'))
        execl.assert_not_called()

    def test_reload_failure(self):
        code, _run, _execl = self._run_main('reload', run_rc=1)
        self.assertEqual(code, 1)

    def test_update(self):
        _code, _run, execl = self._run_main('update')
        execl.assert_called_once_with('/bin/bash', 'bash', '/opt/homesite/repo/deployment/setup.sh')

    def test_start(self):
        _code, run, execl = self._run_main('start')
        # Stop of previous processes, creation of the tmp dir and start
        self.assertEqual(run.call_args_list[0].args[0][0], 'pkill')
        self.assertEqual(execl.call_args.args, (
            '/usr/sbin/runuser', 'runuser', '-u', 'homesite', '--',
            'uwsgi', '--ini', '/opt/homesite/repo/deployment/uwsgi.ini'))

    def test_manage(self):
        env_at_exec = {}
        # An existing value in the environment must be replaced
        with mock.patch.dict(control.os.environ, {'DJANGO_SETTINGS_MODULE': 'other.settings'}):
            _code, _run, execl = self._run_main(
                'manage', 'check', '--deploy',
                execl_side_effect=lambda *args: env_at_exec.update(control.os.environ))
        self.assertEqual(execl.call_args.args, (
            '/usr/sbin/runuser', 'runuser', '-u', 'homesite', '--',
            '/opt/homesite/venv/bin/django-admin', 'check', '--deploy'))
        # The settings module is always set by the control script
        self.assertEqual(env_at_exec['DJANGO_SETTINGS_MODULE'], 'homesite.settings')
