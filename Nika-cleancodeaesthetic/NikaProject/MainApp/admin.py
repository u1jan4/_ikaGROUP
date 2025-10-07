from django.contrib import admin
from django.contrib.auth.models import User
from .models import Therapist, Client, Visitation, Service_Catalogue, Service, Diagnosis, Education
from django import forms
from django.utils import timezone
import pytz
admin.site.site_header = "Nika Administration Panel"
admin.site.site_title = "Nika Administration Panel"
# -------------------------
# Therapist Inline for User
# -------------------------
class TherapistInline(admin.StackedInline):
    model = Therapist
    can_delete = False
    verbose_name_plural = 'Therapist'

# -------------------------
# Therapist Admin
# -------------------------
@admin.register(Therapist)
class TherapistAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'surname', 'phone', 'education', 'skills', 'active')
    search_fields = ('user__username', 'name', 'surname', 'phone', 'education', 'skills')
    list_filter = ('education', 'active')

# -------------------------
# Client Admin
# -------------------------
class ClientAdminForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_therapist'].queryset = Therapist.objects.filter(active=True)
        self.fields['assigned_extra_therapist'].queryset = Therapist.objects.filter(active=True)

# -------------------------
# Therapist Admin
# -------------------------
@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    form = ClientAdminForm
    list_display = ('name', 'surname', 'phone', 'birthyear', 'assigned_therapist', 'assigned_extra_therapist')
    search_fields = ('name', 'surname', 'phone', 'personal_code', 'diagnosis')
    list_filter = ('assigned_therapist', 'assigned_extra_therapist')
    autocomplete_fields = ['assigned_therapist', 'assigned_extra_therapist']

# -------------------------
# Visitation Admin
# -------------------------
@admin.register(Visitation)
class VisitationAdmin(admin.ModelAdmin):
    list_display = ('id', 'client', 'status', 'payment_type')
    search_fields = ('client__name', 'client__surname', 'status')
    list_filter = ('status', 'payment_type')

# -------------------------
# Service Admin
# -------------------------
@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('visitation', 'therapist', 'service_catalogue', 'date_time', 'service_price', 'service_cost')
    search_fields = ('therapist__user__username', 'service_catalogue__name')
    list_filter = ('date_time', 'therapist')
    autocomplete_fields = ['therapist', 'service_catalogue', 'visitation']

# -------------------------
# Diagnosis Admin
# -------------------------
@admin.register(Diagnosis)
class DiagnosisAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    search_fields = ('name',)
    list_filter = ('name',)

# -------------------------
# Education Admin
# -------------------------
@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)
    list_filter = ('name',)

# -------------------------
# Service Catalogue Admin
# -------------------------
@admin.register(Service_Catalogue)
class ServiceCatalogueAdmin(admin.ModelAdmin):
    list_display = ('category', 'name', 'duration', 'price', 'cost', 'room_choice')
    search_fields = ('name', 'category')
    list_filter = ('category', 'room_choice')
    filter_vertical = ('assigned_therapists',)

admin.site.has_permission = lambda request: request.user.is_active and request.user.is_staff