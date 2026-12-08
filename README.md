# Homesite

Simple web site for my home server.

Features:

* Munin graphs of the server (home page).
* Public file browser: files of `/opt/homesite/data/public` are served by Nginx at `/public/` without authentication.
* Protected file browser: files of `/opt/homesite/data/protected` are served at `/protected/` to logged in users only.
* Monitoring of the server daemons and of their log files.
* Server information page.

The site does not use a database: user accounts are defined in the settings file (see below).

## OS dependencies

The site is designed for Debian 13 (Trixie) or later (Python 3.13 or later is required).

* git
* nginx
* ssl-cert (self-signed certificate used by default)
* python3
* python3-venv
* uwsgi
* uwsgi-plugin-python3
* munin
* munin-node
* libcgi-fast-perl (used by the Munin CGI scripts)
* sudo (used to run Munin CGI scripts)
* fail2ban (recommended, protects the login form against brute force)
* logrotate (recommended, rotates the log files)

``` bash
apt install --no-install-recommends git nginx ssl-cert python3 python3-venv uwsgi uwsgi-plugin-python3 munin munin-node libcgi-fast-perl sudo fail2ban logrotate
```

## Installation on Debian/Ubuntu

### First initialization

``` bash
mkdir -p /opt/homesite
cd /opt/homesite
git clone --recursive https://github.com/sdiemer/homesite.git repo
bash /opt/homesite/repo/deployment/setup.sh
```

The setup script must be run as root. It:

* creates the `homesite` system user;
* installs the Python package in a virtual env (`/opt/homesite/venv`);
* generates the settings file `/opt/homesite/data/private/settings_override.py` with a random `SECRET_KEY` (if not already defined);
* configures Nginx, the Munin CGI scripts (sudo rule), fail2ban and logrotate;
* installs and starts the `homesite` systemd service.

### Update

``` bash
homesite-control update
```

This runs the setup script again (`bash /opt/homesite/repo/deployment/setup.sh` can also be used): the repository is reset to `origin/main`, the Python dependencies are upgraded and the service is restarted.

## Configuration

The settings are defined in `/opt/homesite/data/private/settings_override.py` (Python file, overriding the defaults of `homesite/settings.py`). The service reloads automatically when this file is modified.

### Domain

``` python
SITE_DOMAIN = 'home.example.com'
```

This domain is used as Nginx `server_name` and as Django `ALLOWED_HOSTS` (requests with another host are refused). The setup script adds `SITE_DOMAIN = 'homesite'` if it is not defined. Run the setup script again after changing the domain to update the Nginx configuration.

### User accounts

Users are defined in the `AUTHENTICATION_USERS` setting, with a password hash:

``` python
AUTHENTICATION_USERS = {
    'admin': {'is_active': True, 'is_staff': True, 'is_superuser': True, 'password': 'pbkdf2_sha256$...'},
    'guest': {'is_active': True, 'is_staff': False, 'is_superuser': False, 'password': 'pbkdf2_sha256$...'},
}
```

To generate a password hash (the password is asked interactively):

``` bash
homesite-control manage shell -c "from getpass import getpass; from django.contrib.auth.hashers import make_password; print(make_password(getpass()))"
```

Permissions:

* all logged in users can see the Munin graphs, the server information and download protected files;
* staff users (`is_staff`) can also manage files with the file browsers;
* superusers (`is_superuser`) can also access the daemons monitoring.

Users must not be reordered or removed from the dict when sessions are active: the session refers to the position of the user in the dict.

### Emails

Errors are sent to the addresses of the `ADMINS` setting, using the SMTP server on `localhost:25` by default:

``` python
ADMINS = ['admin@example.com']
DEFAULT_FROM_EMAIL = 'homesite@example.com'
```

To use another SMTP server, define the `MAILERS` setting (see the example in `homesite/settings.py`).

### TLS certificate

The self-signed certificate of the `ssl-cert` package is used by default (configured in `/etc/nginx/conf.d/ssl.conf`, which is created by the setup script only if it does not exist). To use another certificate, edit this file. For Let's Encrypt, the HTTP server serves `/.well-known/acme-challenge` from `/var/www/letsencrypt` (webroot mode).

HSTS is disabled by default because browsers do not allow to bypass certificate errors on HSTS sites. With a valid certificate, it can be enabled with:

``` python
SECURE_HSTS_SECONDS = 365 * 24 * 3600
```

## Administration

The service can be managed with systemd (`systemctl start|stop|restart|reload homesite`) or with the control script (as root):

``` bash
homesite-control start|stop|restart|reload
homesite-control update
homesite-control manage <django command>  # For example: homesite-control manage check --deploy
```

### Log files

The log files are in `/opt/homesite/data/tmp` and can be viewed in the daemons monitoring page:

* `uwsgi.log`: uWSGI server;
* `django.log`: Django messages and errors;
* `auth.log`: login attempts (read by fail2ban).

They are rotated weekly by logrotate (8 archives kept).

### Brute force protection

Fail2ban bans for 1 hour the IP addresses with 5 failed logins within 10 minutes. To see the banned addresses:

``` bash
fail2ban-client status homesite
```

## Development

Docker and make are required. The source code is mounted in the container.

``` bash
make build           # Build the Docker image
make run             # Run the site on https://localhost:8500 (a development settings file is created in data/private)
make test            # Run unit tests
make lint            # Check code style (ruff)
make deadcode        # Search unused code (vulture)
make check_deploy    # Run the Django deployment checks
make audit           # Check dependencies for known vulnerabilities (pip-audit)
make shell           # Open a shell in the container
make django_shell    # Open a Django shell in the container
```

## License

This project is licensed under the terms of the GNU Lesser General Public License v3.0 (see `LICENSE`).
