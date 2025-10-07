from django import forms
from django.forms import BaseModelFormSet
from django.core.exceptions import ValidationError
from datetime import datetime, timedelta
from django.forms import ModelForm, HiddenInput
from .models import Service, Visitation, Therapist, Client, User, Service_Catalogue
from django.utils.translation import gettext_lazy as _

# -------------------------
# Login Form
# -------------------------
class LoginForm(forms.Form):
    username = forms.CharField(label="Lietotājvārds", required=True)
    password = forms.CharField(widget=forms.PasswordInput, required=True)

# -------------------------
# Client Search Form
# -------------------------
class SearchForm(forms.Form):
    name = forms.CharField(label="Klienta vārds", required=False)
    surname = forms.CharField(label="Klienta uzvārds", required=False)
    phone = forms.CharField(label="Klienta tālruņa numurs", required=False)

# -------------------------
# New Client Form
# -------------------------
class NewClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = [
            'name',
            'surname',
            'phone',
            'birthyear',
            'personal_code',
            'diagnosis',
            'assigned_therapist',
            'assigned_extra_therapist',
            'description'
        ]
        labels = {
            'name': "Vārds",
            'surname': "Uzvārds",
            'phone': "Tālruņa numurs",
            'birthyear': "Dzimšanas gads",
            'personal_code': "Personas kods",
            'diagnosis': "Diagnoze",
            'assigned_therapist': "Fizioterapeits",
            'assigned_extra_therapist': "Aizvietojošais fizioterapeits",
            'description': "Apraksts",
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'diagnosis': forms.Select(attrs={'class': 'form-select'}),
            'assigned_therapist': forms.Select(attrs={'class': 'form-select'}),
            'assigned_extra_therapist': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # check if user is a therapist
        if user and hasattr(user, 'therapist') and user.is_staff == False:
            therapist = user.therapist
            self.fields['assigned_therapist'].initial = therapist
            self.fields['assigned_therapist'].disabled = True
        else:
            self.fields['assigned_therapist'].queryset = Therapist.objects.filter(active=True)
            self.fields['assigned_extra_therapist'].queryset = Therapist.objects.filter(active=True)

        #set the max for birthyear to current year
        current_year = datetime.now().year
        if 'birthyear' in self.fields:
            self.fields['birthyear'].widget.attrs.update({'max': current_year})

    def clean(self):
        cleaned_data = super().clean()
        #main and extra therapist cannot be the same person
        assigned_therapist = cleaned_data.get('assigned_therapist')
        assigned_extra_therapist = cleaned_data.get('assigned_extra_therapist')
        if assigned_therapist and assigned_extra_therapist and assigned_therapist == assigned_extra_therapist:
            raise ValidationError("Galvenais fizioterapeits un aizvietojošais fizioterapeits nevar būt viena un tā pati persona.")

        #no duplicate clients
        name = cleaned_data.get('name')
        surname = cleaned_data.get('surname')
        phone = cleaned_data.get('phone')
        if name is None or surname is None or phone is None:
            raise ValidationError("Lūdzu aizpildiet visus obligatus laukumus (vārds, uzvārds, tālruņa numurs).")

        if name and surname and phone:
            existing_clients = Client.objects.filter(name=name, surname=surname, phone=phone)
            if self.instance and self.instance.pk:
                existing_clients = existing_clients.exclude(pk=self.instance.pk)
            if existing_clients.exists():
                raise ValidationError(
                    "Klients ar šādu vārdu, uzvārdu un tālruņa numuru jau eksistē sistēmā."
                )

        birthyear = cleaned_data.get('birthyear')
        if birthyear:
            current_year = datetime.now().year
            if birthyear > current_year:
                raise ValidationError(f"Dzimšanas gads nevar būt lielāks par pašreizējo gadu ({current_year}).")
        return cleaned_data

# -------------------------
# Visitation Form
# -------------------------
class VisitationForm(forms.ModelForm):
    STATUS_CHOICES = [
        ('ieplānots', 'Ieplānots'),
        ('izpildīts', 'Izpildīts'),
        ('apmaksāts', 'Apmaksāts'),
        ('atcelts', 'Atcelts'),
        ('pārtraukums','Pārtraukums')
    ]
    PAYMENT_CHOICES = [
        (' ', 'Izvēlēties no saraksta'),
        ('cits', 'Cits'),
        ('cash', 'Skaidra nauda'),
        ('card', 'Karšu maksājums'),
        ('transfer', 'Bankas pārskaitījums'),
        ('check', 'Rēķins'),
    ]

    status = forms.ChoiceField(
        label='Statuss',
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    payment_type = forms.ChoiceField(
        label='Apmaksas veids',
        choices=PAYMENT_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Visitation
        fields = ['client', 'status', 'payment_type', 'comments']
        widgets = {
            'client': forms.Select(attrs={'class': 'form-control'}),
            'comments': forms.Textarea(attrs={'class': 'form-control'}),
        }
        labels = {
            'client': 'Reģistrētais klients',
            'status': 'Statuss',
            'comments': 'Komentāri',
        }

    def __init__(self, *args, is_create=False, **kwargs):
        super(VisitationForm, self).__init__(*args, **kwargs)
        instance = kwargs.get('instance', None)

        if instance is None or instance.status != 'pārtraukums':
            filtered_choices = [choice for choice in self.STATUS_CHOICES if choice[0] != 'pārtraukums']
        else:
            filtered_choices = self.STATUS_CHOICES

        self.fields['status'].choices = filtered_choices

        self.fields['client'].queryset = Client.objects.exclude(name='Pārtraukums')
        if is_create:
            self.fields['status'].initial = 'ieplānots'
            self.fields['status'].disabled = True
        else:
            self.fields['status'].disabled = False

        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})


# -------------------------
# Service Form
# -------------------------
class ServiceForm(forms.ModelForm):
    duration = forms.CharField(
        label='Ilgums',
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        help_text="Ilgums"
    )

    class Meta:
        model = Service
        exclude = ['id', 'visitation']
        widgets = {
            'service_catalogue': forms.Select(attrs={'class': 'form-control'}),
            'therapist': forms.Select(attrs={'class': 'form-control'}),
            'date_time': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_date_time'}),
            'service_price': forms.NumberInput(attrs={'class': 'form-control'}),
            'service_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'sequence_id': HiddenInput(),
        }
        labels = {
            'service_catalogue': 'Pakalpojums',
            'therapist': 'Terapeits',
            'date_time': 'Datums un laiks',
            'service_price': 'Cena',
            'service_cost': 'Izmaksas',
        }

    def __init__(self, *args, user=None, client=None, visitation=None, is_break=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.client = client
        self.visitation = visitation
        self.user = user

        #always show duration as disabled and initial
        self.fields['duration'].widget = forms.TextInput(attrs={'class': 'form-control'})
        self.fields['duration'].disabled = True
        if self.instance.pk and self.instance.service_catalogue:
            duration_val = self.instance.service_catalogue.duration
            self.fields['duration'].initial = str(duration_val)
        elif 'service_catalogue' in self.data:
            try:
                cat_id = self.data.get('service_catalogue')
                cat = Service_Catalogue.objects.get(id=cat_id)
                self.fields['duration'].initial = str(cat.duration)
            except Exception:
                self.fields['duration'].initial = ''
        else:
            self.fields['duration'].initial = ''

        if user and hasattr(user, 'therapist') and not user.is_staff:
            therapist = user.therapist
            # creation/new form (no pk)
            if not self.instance.pk:
                self.fields['service_catalogue'].queryset = Service_Catalogue.objects.filter(
                    assigned_therapists=therapist
                ).exclude(name__icontains='Pārtraukums')
                self.fields['therapist'].queryset = Therapist.objects.filter(id=therapist.id)
                self.fields['therapist'].initial = therapist
                self.fields['therapist'].disabled = True
                self.fields['therapist'].widget.attrs['style'] = 'cursor: not-allowed;'
                self.instance.therapist = therapist
            else:
                #edit form (existing service row)
                #if user's own row - editable (except therapist/duration)
                #if another therapist - all fields disabled
                if self.instance.therapist and self.instance.therapist == therapist:
                    self.fields['service_catalogue'].queryset = Service_Catalogue.objects.filter(
                        assigned_therapists=therapist
                    ).exclude(name__icontains='Pārtraukums')
                    self.fields['therapist'].queryset = Therapist.objects.filter(id=therapist.id)
                    self.fields['therapist'].initial = therapist
                    self.fields['therapist'].disabled = True
                    self.fields['therapist'].widget.attrs['style'] = 'background-color: #f8f9fa; cursor: not-allowed;'
                    self.instance.therapist = therapist
                else:
                    #other therapist's row - disable everything
                    self.fields['service_catalogue'].queryset = Service_Catalogue.objects.all().exclude(
                        name__icontains='Pārtraukums')
                    self.fields['therapist'].queryset = Therapist.objects.filter(active=True)
                    for fname, field in self.fields.items():
                        field.disabled = True
        else:
            self.fields['service_catalogue'].queryset = Service_Catalogue.objects.all().exclude(
                name__icontains='Pārtraukums')
            self.fields['therapist'].queryset = Therapist.objects.filter(active=True)
            self.fields['therapist'].disabled = False

    def clean(self):
        cleaned_data = super().clean()
        therapist = cleaned_data.get("therapist")
        date_time = cleaned_data.get("date_time")
        service_catalogue = cleaned_data.get("service_catalogue")

        has_errors = False

        #only restrict for non-staff therapists
        if (self.user and hasattr(self.user, 'therapist') and not self.user.is_staff and
                service_catalogue and therapist):
            user_therapist = self.user.therapist

            #only for user's own rows
            if self.instance.pk and self.instance.therapist and self.instance.therapist == user_therapist:
                #check if the selected service is assigned to the user's therapist
                if not service_catalogue.assigned_therapists.filter(id=user_therapist.id).exists():
                    self.add_error('service_catalogue',
                                   "Jūs nevarat izvēlēties pakalpojumu, kas nav jums piešķirts.")
                    has_errors = True

                #ensure the therapist matches the logged-in user's therapist
                if therapist != user_therapist:
                    self.add_error('therapist',
                                   "Jūs nevarat izvēlēties citu terapeitu.")
                    has_errors = True

            #force therapist to be the logged-in user's therapist for non-staff users
            cleaned_data['therapist'] = user_therapist

        #price cannot be lower than cost
        price = cleaned_data.get("service_price")
        cost = cleaned_data.get("service_cost")
        if price is not None and cost is not None and cost > price:
            self.add_error('service_cost', "Izmaksas nedrīkst būt lielākas par pakalpojuma cenu.")
            has_errors = True

        #break detection
        if therapist and date_time and service_catalogue:
            #check if this is a break service
            is_break_service = (service_catalogue.category and
                                'pārtraukums' in service_catalogue.category.lower())

            #check if this is a group service
            is_group_service = (service_catalogue.name and
                                'grup' in service_catalogue.name.lower()) or \
                               (service_catalogue.category and
                                'grup' in service_catalogue.category.lower())

            if not is_break_service:
                duration = service_catalogue.duration
                end_time = date_time + duration

                #check if the appointment overlaps with any breaks
                overlapping_breaks = Service.objects.filter(
                    therapist=therapist,
                    service_catalogue__category__icontains='Pārtraukums'
                ).exclude(
                    visitation__status='atcelts'
                )

                #check each break individually for overlap
                for break_service in overlapping_breaks:
                    break_start = break_service.date_time
                    break_end = break_start + break_service.service_catalogue.duration

                    #check if appointment overlaps with this break
                    if date_time < break_end and end_time > break_start:
                        #exclude self if editing existing service
                        if self.instance.pk and break_service.pk == self.instance.pk:
                            continue

                        from django.utils import timezone as django_timezone
                        local_break_start = django_timezone.localtime(break_start)
                        local_break_end = django_timezone.localtime(break_end)
                        break_start_str = local_break_start.strftime('%H:%M')
                        break_end_str = local_break_end.strftime('%H:%M')

                        self.add_error('date_time',
                                       f"Terapeitam ir pārtraukums no {break_start_str} līdz {break_end_str}. Nevar ieplānot vizīti pārtraukuma laikā.")
                        has_errors = True
                        break  #stop checking other breaks

                #check for conflicts with other regular services (if no break conflict)
                if not has_errors:
                    if not is_group_service:
                        overlapping = Service.objects.filter(
                            therapist=therapist
                        ).exclude(
                            visitation__status='atcelts'
                        ).exclude(
                            service_catalogue__category__icontains='Pārtraukums'
                        )

                        for existing_service in overlapping:
                            existing_start = existing_service.date_time
                            existing_end = existing_start + existing_service.service_catalogue.duration

                            if date_time < existing_end and end_time > existing_start:
                                if self.instance.pk and existing_service.pk == self.instance.pk:
                                    continue

                                self.add_error('date_time', "Šim terapeitam jau ir pieraksts šajā laikā.")
                                has_errors = True
                                break
                    else:
                        overlapping_individual = Service.objects.filter(
                            therapist=therapist
                        ).exclude(
                            visitation__status='atcelts'
                        ).exclude(
                            service_catalogue__category__icontains='Pārtraukums'
                        ).exclude(
                            service_catalogue__name__icontains='grup'
                        ).exclude(
                            service_catalogue__category__icontains='grup'
                        )

                        for existing_service in overlapping_individual:
                            existing_start = existing_service.date_time
                            existing_end = existing_start + existing_service.service_catalogue.duration

                            if date_time < existing_end and end_time > existing_start:
                                if self.instance.pk and existing_service.pk == self.instance.pk:
                                    continue

                                self.add_error('date_time',
                                               "Šim terapeitam jau ir individuāls pieraksts šajā laikā. Grupveida pakalpojums nevar pārklāties ar individuālo.")
                                has_errors = True
                                break

        #client conflict checking with group service support
        if self.client and date_time and service_catalogue and not has_errors:
            is_break_service = (service_catalogue.category and
                                'pārtraukums' in service_catalogue.category.lower())
            is_break_client = (self.client.name and
                               'pārtraukums' in self.client.name.lower())

            is_group_service = (service_catalogue.name and
                                'grup' in service_catalogue.name.lower()) or \
                               (service_catalogue.category and
                                'grup' in service_catalogue.category.lower())

            if not is_break_service and not is_break_client:
                duration = service_catalogue.duration
                end_time = date_time + duration

                if not is_group_service:
                    overlapping_client_services = Service.objects.filter(
                        visitation__client=self.client
                    ).exclude(
                        visitation__status='atcelts'
                    ).exclude(
                        service_catalogue__category__icontains='Pārtraukums'
                    )

                    for existing_service in overlapping_client_services:
                        existing_start = existing_service.date_time
                        existing_end = existing_start + existing_service.service_catalogue.duration

                        if date_time < existing_end and end_time > existing_start:
                            if self.instance.pk and existing_service.pk == self.instance.pk:
                                continue

                            self.add_error('date_time', "Šim klientam jau ir pieraksts izvēlētajā laikā.")
                            has_errors = True
                            break
                else:
                    overlapping_individual_client = Service.objects.filter(
                        visitation__client=self.client
                    ).exclude(
                        visitation__status='atcelts'
                    ).exclude(
                        service_catalogue__category__icontains='Pārtraukums'
                    ).exclude(
                        service_catalogue__name__icontains='grup'
                    ).exclude(
                        service_catalogue__category__icontains='grup'
                    )

                    for existing_service in overlapping_individual_client:
                        existing_start = existing_service.date_time
                        existing_end = existing_start + existing_service.service_catalogue.duration

                        if date_time < existing_end and end_time > existing_start:
                            if self.instance.pk and existing_service.pk == self.instance.pk:
                                continue

                            self.add_error('date_time',
                                           "Šim klientam jau ir individuāls pieraksts šajā laikā. Grupveida pakalpojums nevar pārklāties ar individuālo.")
                            has_errors = True
                            break

        if hasattr(self, '_errors') and '__all__' in self._errors:
            del self._errors['__all__']
        return cleaned_data


class BaseServiceFormSet(BaseModelFormSet):
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        self.client = kwargs.pop('client', None)
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs['user'] = self.user
        kwargs['client'] = self.client
        return kwargs


ServiceFormSet = forms.modelformset_factory(
    Service,
    form=ServiceForm,
    formset=BaseServiceFormSet,
    extra=0,  # Start with 1 form
    min_num=1,
    validate_min=True,
    can_delete=False,
    exclude=('sequence_id', 'visitation')
)

# -------------------------
# Work Time Form
# -------------------------
class WorkTimeForm(forms.Form):
    service_catalogue = forms.IntegerField(widget=forms.HiddenInput())
    client_id = forms.IntegerField(widget=forms.HiddenInput())
    therapist = forms.ModelChoiceField(
        queryset=None,
        label="Fizioterapeits",
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=True
    )
    date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control flatpickr-date', 'autocomplete': 'off'}),
        label="Datums",
        required=True
    )
    start_time = forms.TimeField(
        widget=forms.TimeInput(attrs={'class': 'form-control flatpickr-time', 'autocomplete': 'off'}),
        label="Sākuma laiks",
        required=True
    )
    end_time = forms.TimeField(
        widget=forms.TimeInput(attrs={'class': 'form-control flatpickr-time', 'autocomplete': 'off'}),
        label="Beigu laiks",
        required=True
    )
    repeat_unit = forms.ChoiceField(
        label='Atkārtot',
        choices=[('katru dienu', 'Katru dienu'), ('katru nedēļu', 'Katru nedēļu')],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    repeat_until = forms.DateField(
        required=False,
        label="Atkārtot līdz datumam",
        widget=forms.DateInput(attrs={'class': 'form-control flatpickr-date', 'autocomplete': 'off'})
    )
    service_price = forms.DecimalField(
        widget=forms.HiddenInput(),
        required=False
    )
    service_cost = forms.DecimalField(
        widget=forms.HiddenInput(),
        required=False
    )
    repeat = forms.BooleanField(
        required=False,
        label="Atkārtot pārtraukumu",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    def __init__(self, *args, **kwargs):
        #set up different views depending on the user role
        therapists = kwargs.pop('therapists', None)
        user_is_staff = kwargs.pop('user_is_staff', False)
        user_therapist = kwargs.pop('user_therapist', None)
        break_service = kwargs.pop('break_service', None)
        super().__init__(*args, **kwargs)
        if therapists is not None:
            self.fields['therapist'].queryset = therapists
        if not user_is_staff and user_therapist:
            self.fields['therapist'].initial = user_therapist.id
            self.fields['therapist'].disabled = True
        if break_service:
            self.fields['service_catalogue'].initial = break_service.id
            self.fields['service_price'].initial = break_service.price
            self.fields['service_cost'].initial = break_service.cost

    def clean(self):
        from django.utils import timezone as django_timezone

        cleaned_data = super().clean()
        date = cleaned_data.get('date')
        repeat = cleaned_data.get('repeat')
        repeat_unit = cleaned_data.get('repeat_unit')
        repeat_until = cleaned_data.get('repeat_until')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        therapist = cleaned_data.get('therapist')

        #repeat until date later than start date check
        if repeat and repeat_until and date:
            if repeat_until < date:
                self.add_error('repeat_until', "Atkārtot līdz datumam nevar būt agrāks par sākuma datumu.")

        #start earlier than end time check
        if start_time and end_time:
            if end_time <= start_time:
                self.add_error('end_time', "Beigu laiks nevar būt pirms vai vienāds ar sākuma laiku!")

        #function to check overlap between two time periods
        def check_overlap(new_start, new_end, existing_start, existing_end):
            return new_start < existing_end and new_end > existing_start

        #overlapping checks
        if therapist and date and start_time and end_time:
            #timezone-aware datetime objects
            naive_start_datetime = datetime.combine(date, start_time)
            naive_end_datetime = datetime.combine(date, end_time)

            start_datetime = django_timezone.make_aware(naive_start_datetime)
            end_datetime = django_timezone.make_aware(naive_end_datetime)

            #check for overlapping breaks
            existing_breaks = Service.objects.filter(
                therapist=therapist,
                service_catalogue__category__icontains='Pārtraukums'
            ).exclude(
                visitation__status='atcelts'
            )

            for existing_break in existing_breaks:
                existing_break_start = existing_break.date_time
                existing_break_end = existing_break_start + existing_break.service_catalogue.duration

                if check_overlap(start_datetime, end_datetime, existing_break_start, existing_break_end):
                    #convert back to local time for display
                    local_conflict_start = django_timezone.localtime(existing_break_start)
                    local_conflict_end = django_timezone.localtime(existing_break_end)
                    conflict_start_str = local_conflict_start.strftime('%H:%M')
                    conflict_end_str = local_conflict_end.strftime('%H:%M')
                    conflict_date_str = local_conflict_start.strftime('%d.%m.%Y')

                    self.add_error('start_time',
                                   f"Šim terapeitam jau ir pārtraukums {conflict_date_str} no {conflict_start_str} līdz {conflict_end_str}. Pārtraukumi nedrīkst pārklāties.")
                    break

            #check for overlapping regular appointments
            existing_appointments = Service.objects.filter(
                therapist=therapist
            ).exclude(
                visitation__status='atcelts'
            ).exclude(
                service_catalogue__category__icontains='Pārtraukums'  #exclude breaks
            )

            for existing_appointment in existing_appointments:
                existing_app_start = existing_appointment.date_time
                existing_app_end = existing_app_start + existing_appointment.service_catalogue.duration

                if check_overlap(start_datetime, end_datetime, existing_app_start, existing_app_end):
                    #convert back to local time for display
                    local_conflict_start = django_timezone.localtime(existing_app_start)
                    local_conflict_end = django_timezone.localtime(existing_app_end)
                    conflict_start_str = local_conflict_start.strftime('%H:%M')
                    conflict_end_str = local_conflict_end.strftime('%H:%M')
                    conflict_date_str = local_conflict_start.strftime('%d.%m.%Y')

                    self.add_error('start_time',
                                   f"Šim terapeitam jau ir pieraksts {conflict_date_str} no {conflict_start_str} līdz {conflict_end_str}. Nevar izveidot pārtraukumu, kad ir ieplānots pieraksts.")
                    break

            # if repeat is enabled, check future dates
            if repeat and repeat_unit and repeat_until:
                step = 7 if repeat_unit == 'katru nedēļu' else 1
                current_date = date + timedelta(days=step)

                while current_date <= repeat_until:
                    #timezone-aware datetime objects for future dates
                    naive_check_start = datetime.combine(current_date, start_time)
                    naive_check_end = datetime.combine(current_date, end_time)

                    check_start_datetime = django_timezone.make_aware(naive_check_start)
                    check_end_datetime = django_timezone.make_aware(naive_check_end)

                    #check for overlapping breaks on future dates
                    for existing_break in existing_breaks:
                        existing_break_start = existing_break.date_time
                        existing_break_end = existing_break_start + existing_break.service_catalogue.duration

                        if check_overlap(check_start_datetime, check_end_datetime, existing_break_start,
                                         existing_break_end):
                            #convert back to local time for display
                            local_conflict_start = django_timezone.localtime(existing_break_start)
                            local_conflict_end = django_timezone.localtime(existing_break_end)
                            conflict_start_str = local_conflict_start.strftime('%H:%M')
                            conflict_end_str = local_conflict_end.strftime('%H:%M')
                            conflict_date_str = local_conflict_start.strftime('%d.%m.%Y')

                            self.add_error('start_time',
                                           f"Šim terapeitam jau ir pārtraukums {conflict_date_str} no {conflict_start_str} līdz {conflict_end_str}. Pārtraukumi nedrīkst pārklāties.")
                            return cleaned_data  #return early if conflict found

                    #check for overlapping regular appointments on future dates
                    for existing_appointment in existing_appointments:
                        existing_app_start = existing_appointment.date_time
                        existing_app_end = existing_app_start + existing_appointment.service_catalogue.duration

                        if check_overlap(check_start_datetime, check_end_datetime, existing_app_start,
                                         existing_app_end):
                            #convert back to local time for display
                            local_conflict_start = django_timezone.localtime(existing_app_start)
                            local_conflict_end = django_timezone.localtime(existing_app_end)
                            conflict_start_str = local_conflict_start.strftime('%H:%M')
                            conflict_end_str = local_conflict_end.strftime('%H:%M')
                            conflict_date_str = local_conflict_start.strftime('%d.%m.%Y')

                            self.add_error('start_time',
                                           f"Šim terapeitam jau ir pieraksts {conflict_date_str} no {conflict_start_str} līdz {conflict_end_str}. Nevar izveidot pārtraukumu, kad ir ieplānots pieraksts.")
                            return cleaned_data  #return early if conflict found

                    current_date += timedelta(days=step)

        return cleaned_data


class ReportForm(forms.Form):
    # This field will be used for staff-only (non-superuser) users
    single_date = forms.DateField(
        label=_("Datums"),
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control flatpickr-date',
            'id': 'single_date',
        }),
        required=False  # Will be required conditionally
    )

    # These fields will be used for superusers and regular users
    start_date = forms.DateField(
        label=_("Sākuma datums"),
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control flatpickr-date',
            'id': 'start_date',
        }),
        required=False  # Will be required conditionally
    )

    end_date = forms.DateField(
        label=_("Beigu datums"),
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control flatpickr-date',
            'id': 'end_date',
        }),
        required=False  # Will be required conditionally
    )

    REPORT_VIEW_CHOICES = [
        ('', _('Izvēlieties atskaites veidu')),
        ('therapist_view', _('Terapeitu atskaite')),
    ]

    report_view = forms.ChoiceField(
        label=_("Atskaites veids"),
        choices=REPORT_VIEW_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-control',
            'id': 'report_view',
        }),
        required=True
    )

    def __init__(self, *args, **kwargs):
        is_staff = kwargs.pop('is_staff', False)
        is_superuser = kwargs.pop('is_superuser', False)
        user = kwargs.pop('user', None)

        # Check if user is both staff and a therapist
        user_is_therapist = False
        if user:
            try:
                from .models import Therapist
                user_therapist = Therapist.objects.get(user=user)
                user_is_therapist = True
            except:
                user_is_therapist = False

        super().__init__(*args, **kwargs)

        # For staff-only (non-superuser, non-therapist) users, we only show single date
        if is_staff and not user_is_therapist and not is_superuser:
            self.fields['single_date'].required = True
            self.fields['start_date'].widget = forms.HiddenInput()
            self.fields['end_date'].widget = forms.HiddenInput()
            # Only show visitation report for these users
            self.fields['report_view'].choices = [
                ('visitation_view', _('Vizītu atskaite'))
            ]
            self.fields['report_view'].initial = 'visitation_view'
            self.fields['report_view'].widget = forms.HiddenInput()
        else:
            # For superusers and regular users (including therapist+staff), keep the range selection
            self.fields['start_date'].required = True
            self.fields['end_date'].required = True
            self.fields['single_date'].widget = forms.HiddenInput()

            # Add additional options for superusers
            if is_superuser:
                self.fields['report_view'].choices += [
                    ('admin_view', _('Administrācijas atskaite')),
                    ('salary_view', _('Finanšu atskaite')),
                    ('invoice_clients', _('Klienti ar rēķiniem')),
                ]
            # For regular users or therapists, set default
            elif user_is_therapist or not is_staff:
                # Keep only the therapist_view option
                self.fields['report_view'].choices = [
                    ('therapist_view', _('Terapeitu atskaite'))
                ]
                self.fields['report_view'].initial = 'therapist_view'

                # Option 1: Disable the field but keep it visible
                self.fields['report_view'].widget.attrs['disabled'] = True

    def clean(self):
        cleaned_data = super().clean()

        # Handle validation differently based on which fields are used
        if 'single_date' in cleaned_data and cleaned_data.get('single_date'):
            # For staff-only users, copy the single date to both start and end date
            single_date = cleaned_data.get('single_date')
            cleaned_data['start_date'] = single_date
            cleaned_data['end_date'] = single_date
        else:
            # For other users, validate the date range
            start_date = cleaned_data.get('start_date')
            end_date = cleaned_data.get('end_date')
            if start_date and end_date and end_date < start_date:
                raise ValidationError("Beigu datums nevar būt pirms sākuma datuma!")

        # For non-staff, non-superuser users, make sure report_view is therapist_view
        if not hasattr(self, 'is_staff') or not self.is_staff:
            cleaned_data['report_view'] = 'therapist_view'

        return cleaned_data