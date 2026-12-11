from django.urls import path

from . import views_console as v

app_name = 'console_security'

urlpatterns = [
    path('', v.home, name='home'),
    path('pentests/<int:pk>/report/', v.report_file, name='report_file'),
]
