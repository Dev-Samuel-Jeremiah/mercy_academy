from django.urls import path

from . import views_school as v

app_name = 'school_tools'

urlpatterns = [
    path('account/branding/', v.branding, name='branding'),
    path('account/data/', v.data, name='data'),
    path('account/data/<int:pk>/download/', v.export_file, name='export_file'),
    path('account/campuses/', v.campuses, name='campuses'),
    path('account/campus/', v.pick_campus, name='pick_campus'),
    path('help/', v.help_home, name='help'),
    path('help/<slug:slug>/', v.help_article, name='help_article'),
    path('help/tours/<int:pk>/seen/', v.tour_seen, name='tour_seen'),
]
