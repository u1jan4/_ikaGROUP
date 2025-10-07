"""
URL configuration for NikaApp project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from MainApp import views
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns
from django.urls import path, include
from django.contrib import admin

urlpatterns = [
    path('', views.calendar, name='kalendars'),
    path('i18n/', include('django.conf.urls.i18n')),
    path('kalendars/pieraksti/', views.calendar_events, name='kalendars_pieraksti'),
    path('admin/', admin.site.urls),
    path('atskaites/', views.reports_view, name='reports_view'),
    path('atskaites/generate/', views.generate_report, name='generate_report'),
    path('reports/preview/', views.live_preview_report, name='live_preview_report'),
    path('login/', views.login_page, name='login'),
    path('vizites/', views.visitation, name='vizites'),
    path('api/check-room-availability/', views.check_room_availability, name='check_room_availability'),
    path('api/client/<int:pk>/json/', views.client_json, name='client_json'),
    path('ajax/delete-service/', views.ajax_delete_service, name='ajax_delete_service'),
    path('klientu_parvalde/', views.client_manag, name='klientu_parvalde'),
    path('vizite/<int:id>/', views.visitation_detail, name='vizite_detala'),
    path('jauns_klients/', views.new_client, name='jauns_klients'),
    path('darba_laiki/', views.worktime, name='darba_laiki'),
    path('api/services-info/', views.services_info, name='services_info'),
    path('darba_laiki/nodzest/<int:break_id>/', views.delete_grafik, name='darba_laiki_nodzest'),
    path('api/break_client/', views.break_client, name='break_client'),
    path('api/client/autocomplete/', views.client_autocomplete, name='client_autocomplete'),
    path('api/service/<int:pk>/json/', views.service_json, name='service_json'),
    path('api/therapist/<int:pk>/services/', views.therapist_services_json, name='therapist_services_json'),
    path('service_json/<int:pk>/', views.service_json, name='service_json'),
    path('klientu_parvalde/ind_klients_info/<int:id>', views.ind_client_info, name='ind_klients_info'),
    path('klientu_parvalde/ind_klients_mainit/<int:id>', views.ind_client_edit, name='ind_klients_mainit'),
    path('logout/', views.logout_view, name='logout'),
    path('api/all-services/', views.all_services_json, name='all_services_json'),
    path('api/all-therapists/', views.all_therapists_json, name='all_therapists_json'),
    path('api/service/<int:pk>/therapists/', views.service_therapists_json, name='service_therapists_json'),
    path('api/all-services/', views.all_services_json, name='all_services_json'),
    path('darba_laiki_nodzest_seriju/', views.delete_break_sequence, name='darba_laiki_nodzest_seriju'),
    path('api/client/<int:client_id>/last_visitation/', views.client_last_visitation, name='client_last_visitation'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)