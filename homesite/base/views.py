import logging
import os
import subprocess
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.http import content_disposition_header, http_date
from django.views.static import serve
from django_web_utils.monitoring import sysinfo

import homesite

logger = logging.getLogger('homesite.base.views')


def get_ip(request):
    return HttpResponse(request.META.get('REMOTE_ADDR', '0.0.0.0'), content_type='text/plain; charset=utf-8')


def serve_path(request, root_dir, path, login_required=True):
    if login_required and not request.user.is_authenticated:
        raise PermissionDenied()
    # Ensure that the requested file is inside the root dir
    # ("path" can be absolute or contain ".." components).
    root_dir = root_dir.resolve()
    file_path = (root_dir / path).resolve()
    if not file_path.is_relative_to(root_dir) or file_path == root_dir:
        raise Http404()
    if not settings.DEBUG:
        # Use Nginx X-Accel feature:
        # https://www.nginx.com/resources/wiki/start/topics/examples/x-accel/
        response = HttpResponse()
        response['Content-Type'] = ''  # Let Nginx guess the content type
        response['Content-Disposition'] = content_disposition_header(as_attachment=True, filename=file_path.name)
        # The URI must be quoted (non ASCII characters are not allowed in headers)
        response['X-Accel-Redirect'] = quote(f'/{root_dir.name}-internal/{file_path.relative_to(root_dir).as_posix()}')
        return response
    if not file_path.is_file():
        raise Http404()
    return FileResponse(open(file_path, 'rb'), as_attachment=True)


@login_required
def info(request):
    # Server info
    tplt_args = sysinfo.get_system_info(module=homesite)

    tplt_args['section'] = 'info'
    return render(request, 'base/info.html', tplt_args)


@login_required
def munin(request):
    munin_url = reverse('munin_file', args=[settings.MUNIN_BASE])
    return render(request, 'base/munin.html', {
        'munin_url': munin_url,
        'section': 'munin',
    })


@login_required
def munin_file(request, path):
    if not path:
        path = 'index.html'
    if not path:
        path = 'index.html'
    if path.endswith('static/style-new.css'):
        # Patch CSS for black theme
        munin_css = os.path.join(settings.MUNIN_DIR, 'static/style-new.css')
        if os.path.exists(munin_css):
            if not os.path.exists(settings.MEDIA_ROOT):
                os.makedirs(settings.MEDIA_ROOT)
            local_css = os.path.join(settings.MEDIA_ROOT, 'munin-style-new-1.css')
            mtime = os.path.getmtime(munin_css)
            if not os.path.exists(local_css) or os.path.getmtime(local_css) != mtime:
                with open(munin_css, 'r') as fo:
                    content = fo.read()
                content += '''
html, body { background: #222; }
html, body, h1, h2, h3, p, span, div { color: #eee; }
a:link, a:visited, a:link:active, a:link:hover { color: #a2c1ff; }
#header, #footer { background: #111; }
#header, #footer, #content { border-color: #777; }
img, h1 .logo { filter: invert(100%); }
#legend th { border-color: #777; }
#legend .oddrow { background-color: #333333; }
#legend .oddrow td { border-color: #777; }
#legend .evenrow { background-color: #393939; }
#legend .evenrow td { border-color: #777; }
'''
                with open(local_css, 'w') as fo:
                    fo.write(content)
                os.utime(local_css, times=(mtime, mtime))
                logger.debug('Regenerated Munin style CSS.')
            response = FileResponse(open(local_css, 'rb'), content_type='text/css; charset=utf-8')
            response['Last-Modified'] = http_date(mtime)
            return response
    elif path == 'static/dynazoom.html':
        # Add missing CSS in dynazoom.html
        path = os.path.join(settings.MUNIN_DIR, 'static/dynazoom.html')
        if not os.path.exists(path):
            raise Http404()
        with open(path, 'r') as fo:
            content = fo.read()
        content = content.replace('<head>', '<head>\n<link rel="stylesheet" href="style-new.css" type="text/css" />')
        response = HttpResponse(content, content_type='text/html; charset=utf-8')
        response['Last-Modified'] = http_date(os.path.getmtime(path))
        return response
    return serve(request, path, document_root=settings.MUNIN_DIR, show_indexes=False)


@login_required
def munin_cgi(request, path):
    # Prepare args for CGI script
    full_path = request.get_full_path()
    splitted = path.split('/')
    if len(splitted) < 3 or '?' not in full_path:
        raise Http404()
    script = splitted[0]
    if script not in ('munin-cgi-html', 'munin-cgi-graph'):
        raise Http404()
    script = os.path.join(settings.MUNIN_SCRIPTS_DIR, script)
    # Allowed by the sudo rule in deployment/sudoers (non interactive: fail if not allowed)
    cmd = ['sudo', '-n', '-u', 'www-data', '-g', 'www-data', script]
    path_info = '/' + '/'.join(splitted[1:])
    query_string = full_path.split('?')[1].strip('&')
    # Run CGI script
    # http://www.ietf.org/rfc/rfc3875
    p = subprocess.Popen(
        cmd,
        env=dict(LANG='C', PATH_INFO=path_info, QUERY_STRING=query_string, REQUEST_METHOD='GET'),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False)
    out, err = p.communicate()
    if p.returncode != 0:
        msg = 'Munin CGI script returned code %s.\n%s' % (p.returncode, err)
        logger.error(msg)
        return HttpResponse(msg, content_type='text/plain; charset=utf-8', status=400)
    # Remove header
    if b'PNG' in out:
        index = out.index(b'PNG')
        lines = out[:index].count(b'\n')
        out = b'\n'.join(out.split(b'\n')[lines:])
        return HttpResponse(out, content_type='image/png; charset=utf-8')
    elif b'Status: 404 Not Found' in out:
        raise Http404()
    else:
        msg = 'Munin CGI script returned an unhandled response.'
        logger.error('%s\n%s', msg, out.decode('utf-8', 'ignore')[:200])
        return HttpResponse(msg, content_type='text/plain; charset=utf-8', status=400)
