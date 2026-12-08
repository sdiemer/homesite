"""
URLs for tests: the project URLs and a view raising an error.
"""
from django.urls import path

from homesite.urls import urlpatterns as project_urlpatterns


def error_view(request):
    raise ValueError('Error for tests')


urlpatterns = [
    *project_urlpatterns,
    path('tests-error/', error_view),
]
