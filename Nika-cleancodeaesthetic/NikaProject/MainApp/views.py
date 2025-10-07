import json

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.views.decorators.http import require_POST
from .models import Service, Visitation, Client, Therapist, Service_Catalogue
from .forms import (
    LoginForm,
    SearchForm,
    NewClientForm,
    VisitationForm,
    ServiceFormSet,
    WorkTimeForm,
    ReportForm
)
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from datetime import datetime, timedelta, time
import os
import xlsxwriter
from io import BytesIO
import pandas as pd
from django.http import HttpResponse
from django.urls import reverse
import uuid
import re

field_names = {'service_cost':'Pakalpojuma izmaksas','service_price':'Pakalpojuma cena','date_time':'Laiks','therapist':'Terapeits','service_catalogue':'Pakalpojums'}

# -------------------------
# Calendar Events Page
# -------------------------
@login_required
def calendar_events(request):
    therapist_param = request.GET.get('therapist_id')
    services = Service.objects.select_related(
        'service_catalogue', 'visitation__client', 'therapist'
    )
    if therapist_param and therapist_param != 'all':
        if ',' in therapist_param:
            try:
                therapist_ids = [int(id.strip()) for id in therapist_param.split(',') if id.strip()]
                services = services.filter(therapist_id__in=therapist_ids)
            except (ValueError, TypeError):
                pass
        else:
            try:
                therapist_id = int(therapist_param)
                services = services.filter(therapist_id=therapist_id)
            except (ValueError, TypeError):
                pass

    if hasattr(request.user, 'therapist') and not (request.user.is_staff or request.user.is_superuser):
        services = services.filter(therapist=request.user.therapist)

    events = []
    for s in services:
        duration = s.service_catalogue.duration
        end_time = s.date_time + duration


        #set border color based on status (for the dot)
        status = s.visitation.status
        border_color = '#6c757d'
        bg_color = '#6c757d'


        events.append({
            'title': f"{s.visitation.client.name} {s.visitation.client.surname} – {s.service_catalogue.category} {s.service_catalogue.name}",
            'start': s.date_time.isoformat(),
            'end': end_time.isoformat(),
            'url': f"/vizite/{s.visitation.id}/",
            'backgroundColor': bg_color,  #therapist color for background
            'borderColor': border_color,  #status color for dot
            'extendedProps': {
                'therapist': s.therapist.name + ' ' + s.therapist.surname if s.therapist else 'N/A',
                'therapist_id': s.therapist.id if s.therapist else None,
                'status': status
            }
        })

    return JsonResponse(events, safe=False)

# -------------------------
# Calendar Page
# -------------------------
@login_required
def calendar(request):
    services = Service.objects.select_related(
        'therapist__user',
        'visitation__client',
        'service_catalogue'
    ).order_by('date_time')
    therapists = Therapist.objects.filter(active=True).order_by('name', 'surname')
    is_admin = request.user.is_staff or request.user.is_superuser
    selected_therapist = request.GET.get('therapist_id', 'all')
    therapist_filter_disabled = False

    if hasattr(request.user, 'therapist') and not is_admin:
        selected_therapist = str(request.user.therapist.id)
        therapist_filter_disabled = True
        therapists = therapists.filter(id=request.user.therapist.id)

    context = {
        'services': services,
        'therapists': therapists,
        'is_admin': is_admin,
        'selected_therapist': selected_therapist,
        'therapist_filter_disabled': therapist_filter_disabled
    }

    return render(request, 'calendar.html', context)



# -------------------------
# Client Management Page
# -------------------------
@login_required
def client_manag(request):
    results = None
    form = SearchForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            name = form.cleaned_data.get('name')
            surname = form.cleaned_data.get('surname')
            phone = form.cleaned_data.get('phone')
            query = Client.objects.all().exclude(name="Pārtraukums")
            if name:
                query = query.filter(name=name)
            if surname:
                query = query.filter(surname=surname)
            if phone:
                query = query.filter(phone=phone)
            results = query
    return render(request, 'client_manag.html', {'form': form, 'results': results})

# -------------------------
# New Client Page
# -------------------------
@login_required
def new_client(request):
    form = NewClientForm(request.POST or None, user=request.user)
    if form.is_valid():
        form.save()
        messages.success(request, "Jaunais klients tika veiksmīgi izveidots!")
        return redirect('klientu_parvalde')
    return render(request, 'new_client.html', {'form': form})

# -------------------------
# Visitation Page
# -------------------------
@login_required
def visitation(request):
    # get datetime and therapist parameters from URL if available
    initial_datetime = request.GET.get('datetime')
    initial_therapist_id = request.GET.get('therapist_id')
    client_instance = None

    if request.method == 'POST':
        visitation_form = VisitationForm(request.POST, is_create=True)
        formset = ServiceFormSet(request.POST, queryset=Service.objects.none(), user=request.user, client=None)

        client_selected = visitation_form.data.get('client')
        name = request.POST.get('name', '').strip()
        surname = request.POST.get('surname', '').strip()
        phone = request.POST.get('phone', '').strip()
        birthyear = request.POST.get('birthyear', '').strip()

        # validate birthyear if provided
        if birthyear:
            try:
                birthyear = int(birthyear)
                current_year = datetime.now().year
                if birthyear > current_year:
                    messages.error(request, f"Dzimšanas gads nevar būt lielāks par pašreizējo gadu ({current_year}).")
                    return render(request, 'visitation.html', {
                        'visitation_form': visitation_form,
                        'formset': formset,
                        'empty_form_html': formset.empty_form.as_p(),
                        'manual_client': {'name': name, 'surname': surname, 'phone': phone}
                    })
            except ValueError:
                messages.error(request, "Nederīgs dzimšanas gads.")
                return render(request, 'visitation.html', {
                    'visitation_form': visitation_form,
                    'formset': formset,
                    'empty_form_html': formset.empty_form.as_p(),
                    'manual_client': {'name': name, 'surname': surname, 'phone': phone}
                })

        client_instance = None
        client_ok = False
        success_messages = []

        # try selected client
        if client_selected:
            try:
                client_instance = Client.objects.get(pk=client_selected)
                client_ok = True
            except Client.DoesNotExist:
                client_ok = False

        # try manual client fields
        elif name and surname and phone:
            # check if client already exists with the same name, surname and phone
            client_instance = Client.objects.filter(
                name=name, surname=surname, phone=phone
            ).first()

            if client_instance:
                # use existing client
                success_messages.append(
                    f"Klients ar vārdu {name} {surname} un tālruņa numuru {phone} jau eksistē. Izmantojam esošo klienta ierakstu.")
                client_ok = True
            else:
                # UPDATED: Find assigned therapist from service forms
                assigned_therapist = None
                service_therapist_id = None

                # First check if we're a non-staff user with our own therapist
                if hasattr(request.user, 'therapist') and not request.user.is_staff:
                    assigned_therapist = request.user.therapist
                else:
                    # For staff users or users without therapist, find therapist from service forms
                    for key in request.POST:
                        if key.endswith('-therapist') and request.POST[key]:
                            service_therapist_id = request.POST[key]
                            try:
                                assigned_therapist = Therapist.objects.get(id=service_therapist_id)
                                break  # Use the first therapist found
                            except (Therapist.DoesNotExist, ValueError):
                                pass

                # If still no therapist found, fall back to first active therapist
                if not assigned_therapist:
                    assigned_therapist = Therapist.objects.filter(active=True).first()

                if not assigned_therapist:
                    messages.error(request, "Nav pieejams neviens fizioterapeits, nevar izveidot jaunu klientu!")
                    return render(request, 'visitation.html', {
                        'visitation_form': visitation_form,
                        'formset': formset,
                        'empty_form_html': formset.empty_form.as_p(),
                        'manual_client': {'name': name, 'surname': surname, 'phone': phone}
                    })

                # get secondary therapist if provided
                assigned_extra_therapist_id = request.POST.get('assigned_extra_therapist', '')
                assigned_extra_therapist = None

                if assigned_extra_therapist_id:
                    try:
                        assigned_extra_therapist = Therapist.objects.get(id=assigned_extra_therapist_id)

                        # check that main and secondary therapists are different
                        if assigned_therapist == assigned_extra_therapist:
                            messages.error(request,
                                           "Galvenais fizioterapeits un aizvietojošais fizioterapeits nevar būt viena un tā pati persona.")
                            return render(request, 'visitation.html', {
                                'visitation_form': visitation_form,
                                'formset': formset,
                                'empty_form_html': formset.empty_form.as_p(),
                                'manual_client': {'name': name, 'surname': surname, 'phone': phone}
                            })
                    except (Therapist.DoesNotExist, ValueError):
                        assigned_extra_therapist = None

                # create the client
                client_data = {
                    'name': name,
                    'surname': surname,
                    'phone': phone,
                    'assigned_therapist': assigned_therapist
                }

                # add optional fields if provided
                if birthyear:
                    client_data['birthyear'] = birthyear
                if assigned_extra_therapist:
                    client_data['assigned_extra_therapist'] = assigned_extra_therapist

                client_instance = Client.objects.create(**client_data)
                client_ok = True
                success_messages.append(
                    f"Izveidots jauns klients: {name} {surname}. Piešķirts terapeitam: {assigned_therapist.name} {assigned_therapist.surname}.")

        if not client_ok:
            messages.error(request, "Izvēlies klientu vai ievadi visus jauna klienta datus!")
            formset = ServiceFormSet(request.POST, queryset=Service.objects.none(), user=request.user,
                                     client=client_instance)
        else:
            # rebind the form with the new client ID
            post_data = request.POST.copy()
            post_data['client'] = client_instance.id
            visitation_form = VisitationForm(post_data, is_create=True)
            formset = ServiceFormSet(request.POST, queryset=Service.objects.none(), user=request.user,
                                     client=client_instance)

            if visitation_form.is_valid() and formset.is_valid():
                visitation = visitation_form.save(commit=False)
                visitation.client = client_instance
                visitation.save()

                for service_form in formset:
                    if service_form.cleaned_data:
                        service = service_form.save(commit=False)
                        service.visitation = visitation
                        if hasattr(request.user, 'therapist') and not request.user.is_staff:
                            service.therapist = request.user.therapist
                        service.save()

                success_messages.append("Vizīte tika veiksmīgi saglabāta!")

                # combine all success messages into one
                combined_message = " ".join(success_messages)
                messages.success(request, combined_message)
                return redirect('kalendars')

            else:
                for f in [visitation_form] + list(formset):
                    for field, errors in f.errors.items():
                        for err in errors:
                            if err == 'This field is required.':
                                messages.error(request, f"{field_names[field]}: šīs laukums ir obligāts.")
                            else:
                                messages.error(request, f"{field_names[field]}: {err}")

    else:
        # GET request - initialize forms
        visitation_form = VisitationForm(is_create=True)

        # create an initial form for the service with the datetime and therapist if provided
        initial_data = {}
        if initial_datetime:
            # parse the date explicitly to avoid timezone issues
            try:
                # check if datetime has timezone info and strip it if present
                tz_pattern = r'([+-]\d{2}:\d{2})$'
                if re.search(tz_pattern, initial_datetime):
                    initial_datetime = re.sub(tz_pattern, '', initial_datetime)

                # ensure the datetime is in the correct format for Django
                initial_data['date_time'] = initial_datetime
            except Exception as e:
                initial_data['date_time'] = initial_datetime

        if initial_therapist_id and initial_therapist_id.isdigit():
            try:
                therapist = Therapist.objects.get(id=int(initial_therapist_id))
                initial_data['therapist'] = therapist.id
            except (Therapist.DoesNotExist, ValueError):
                pass

        # initialize the formset with initial data if available
        if initial_data:
            formset = ServiceFormSet(
                queryset=Service.objects.none(),
                user=request.user,
                client=client_instance,
                initial=[initial_data]
            )
        else:
            formset = ServiceFormSet(queryset=Service.objects.none(), user=request.user, client=client_instance)

    empty_form_html = formset.empty_form.as_p()
    manual_client = {
        'name': request.POST.get('name', '') if request.method == 'POST' else '',
        'surname': request.POST.get('surname', '') if request.method == 'POST' else '',
        'phone': request.POST.get('phone', '') if request.method == 'POST' else ''
    }

    # set therapist_id for the template
    therapist_id = None
    if hasattr(request.user, 'therapist') and not request.user.is_staff:
        therapist_id = request.user.therapist.id
    elif initial_therapist_id and initial_therapist_id.isdigit():
        therapist_id = initial_therapist_id

    return render(request, 'visitation.html', {
        'visitation_form': visitation_form,
        'formset': formset,
        'empty_form_html': empty_form_html,
        'manual_client': manual_client,
        'therapist_id': therapist_id,
        'initial_datetime': initial_datetime
    })

# -------------------------
# Visitation Detail Page
# -------------------------
@login_required
def visitation_detail(request, id):
    visitation = get_object_or_404(Visitation, id=id)

    #check if this is a break visitation
    is_break = False
    if visitation.client.name == 'Pārtraukums' or any(
            service.service_catalogue.category == 'Pārtraukums'
            for service in visitation.service_set.all()
    ):
        is_break = True

    price_warnings = []
    cost_warnings = []

    for service in visitation.service_set.all():
        if service.service_price != service.service_catalogue.price:
            warning = f"Pakalpojuma '{service.service_catalogue.name}' cena ({service.service_price} €) atšķiras no kataloga cenas ({service.service_catalogue.price} €)."
            price_warnings.append(warning)
        if service.service_cost != service.service_catalogue.cost:
            warning = f"Pakalpojuma '{service.service_catalogue.name}' izmaksas ({service.service_cost} €) atšķiras no kataloga izmaksām ({service.service_catalogue.cost} €)."
            price_warnings.append(warning)


    if request.method == 'POST':
        #don't allow POST for break visitations
        if is_break:
            messages.error(request, "Pārtraukumu detaļas nevar tikt mainītas.")
            return redirect('kalendars')

        form = VisitationForm(request.POST, instance=visitation, is_create=False)
        client_instance = visitation.client
        formset = ServiceFormSet(request.POST, queryset=Service.objects.filter(visitation=visitation),
                                 user=request.user, client=client_instance)
        form.fields['status'].disabled = False

        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, "Vizīte tika veiksmīgi atjaunināta!")
            return redirect('kalendars')
        else:
            #better error handling
            for f in [form] + list(formset):
                for field, errors in f.errors.items():
                    for err in errors:
                        if err == 'This field is required.':
                            messages.error(request, f"{field_names[field]}: šīs laukums ir obligāts.")
                        else:
                            messages.error(request, f"{field_names[field]}: {err}")
    else:
        form = VisitationForm(instance=visitation, is_create=False)
        client_instance = visitation.client
        formset = ServiceFormSet(queryset=Service.objects.filter(visitation=visitation), user=request.user,
                                 client=client_instance)

    return render(request, 'visitation_detail.html', {
        'form': form,
        'formset': formset,
        'visitation': visitation,
        'is_break': is_break,  # Pass this to template
        'price_warnings': price_warnings,
    })

@require_POST
@login_required
def ajax_delete_service(request):
    service_id = request.POST.get('service_id')
    if not service_id:
        return JsonResponse({'success': False, 'error': 'No service id provided'}, status=400)
    try:
        service = Service.objects.get(pk=service_id)
        service.delete()
        return JsonResponse({'success': True})
    except Service.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Service does not exist'}, status=404)


@login_required
def client_json(request, pk):
    try:
        client = Client.objects.get(pk=pk)
        return JsonResponse({
            'name': client.name,
            'surname': client.surname,
            'phone': client.phone,
        })
    except Client.DoesNotExist:
        return JsonResponse({}, status=404)


# -------------------------
# Individual Client Page
# -------------------------
@login_required
def ind_client_info(request, id):
    client = get_object_or_404(Client, id=id)

    #get visitation count in the last 30 days
    thirty_days_ago = timezone.now() - timedelta(days=30)

    visitations_count = Service.objects.filter(
        visitation__client_id=client,
        date_time__gte=thirty_days_ago
    ).values('visitation_id').distinct().count()

    #get latest visitation info
    latest_service = Service.objects.filter(
        visitation__client_id=client
    ).order_by('-date_time').first()

    if not latest_service:
        # Return a response with empty visitation data instead of None
        return render(request, 'ind_client_info.html', {
            'client': client,
            'visitations_month': visitations_count,
            'latest_visitation': None,
            'no_visitations': True  # Flag to indicate no visitations
        })

    last_visitation = latest_service.visitation

    #get all services for that visitation
    services = Service.objects.filter(visitation=last_visitation)

    latest_visitation_info = {
        "status": last_visitation.status,
        "date_time": latest_service.date_time.date().strftime('%d.%m.%Y'),
        "services": [
            {
                "service_catalogue": s.service_catalogue.category +" "+ s.service_catalogue.name,
                "therapist": Therapist.objects.filter(id=s.therapist_id).first(),
                "price": s.service_price,
                "cost": s.service_cost,
                "time": s.date_time.strftime('%H:%M'),
            }
            for s in services
        ],
    }

    return render(request, 'ind_client_info.html', {
        'client': client,
        'visitations_month': visitations_count,
        'latest_visitation': latest_visitation_info,
        'no_visitations': False  # Flag to indicate visitations exist
    })

# -------------------------
# Individual Client Edit Page
# -------------------------
@login_required
def ind_client_edit(request, id):
    client = get_object_or_404(Client, id=id)
    if request.method == 'POST':
        form = NewClientForm(request.POST, instance=client, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Klienta dati veiksmīgi atjaunināti!")
            return redirect('ind_klients_info', id=client.id)
    else:
        form = NewClientForm(instance=client, user=request.user)

    return render(request, 'ind_client_edit.html', {'form': form, 'client': client})

# -------------------------
# Log in Page
# -------------------------
def login_page(request):
    next_url = request.GET.get('next') or request.POST.get('next')
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect(next_url or 'calendar')
            else:
                messages.error(request, "Nepareiza lietotājvārda un paroles kombinācija")
    else:
        form = LoginForm()
    return render(request, 'login.html', {'form': form, 'next': next_url})



@login_required
def service_json(request, pk):
    try:
        service = Service_Catalogue.objects.get(pk=pk)
        therapists = service.assigned_therapists.filter(active=True)
        return JsonResponse({
            'price': service.price,
            'cost': service.cost,
            'duration': str(service.duration),
            'therapists': [
                {'id': t.id, 'name': f'{t.name} {t.surname}, {t.phone}'}
                for t in therapists
            ]
        })
    except Service_Catalogue.DoesNotExist:
        return JsonResponse({'price': '', 'cost': '', 'therapists': []})

# -------------------------
# Log Out Page
# -------------------------
def logout_view(request):
    username = user_loggedin(request)
    if username is not None:
        logout(request)
        return redirect('kalendars')

def user_loggedin(request):
    return request.user.username if request.user.is_authenticated else None

# -------------------------
# Report Page
# -------------------------
@login_required
def generate_report(request):
    if request.method == 'POST':
        # Check if the user is both staff and a therapist
        user_is_therapist = False
        user_therapist = None
        try:
            user_therapist = Therapist.objects.get(user=request.user)
            user_is_therapist = True
        except Therapist.DoesNotExist:
            user_is_therapist = False

        form = ReportForm(
            request.POST,
            is_staff=request.user.is_staff and not user_is_therapist,  # Only true for staff-only users
            is_superuser=request.user.is_superuser
        )

        if not form.is_valid():
            messages.error(request, "Nederīgi dati formā!")
            return redirect('reports_view')

        start_date = form.cleaned_data['start_date']
        end_date = form.cleaned_data['end_date']
        report_view = form.cleaned_data['report_view']

        # Format dates for display in report headers
        start_date_display = start_date.strftime('%d.%m.%Y')
        end_date_display = end_date.strftime('%d.%m.%Y')

        # For staff users who aren't superusers AND don't have therapist account
        if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
            date_range = start_date_display  # Just the single date
        else:
            date_range = f"{start_date_display} - {end_date_display}"

        # Check permissions for report types
        if not request.user.is_superuser and report_view in ['admin_view', 'salary_view', 'invoice_clients']:
            messages.error(request, "Nav atļaujas šim atskaites tipam.")
            return redirect('reports_view')

        try:
            start_datetime = timezone.make_aware(datetime.combine(start_date, time.min))
            end_datetime = timezone.make_aware(datetime.combine(end_date, time.max))

            # Query services - use only needed fields to avoid the database error
            services = Service.objects.filter(
                date_time__gte=start_datetime,
                date_time__lte=end_datetime
            ).exclude(
                service_catalogue__name='Pārtraukums'
            ).exclude(
                service_catalogue__category='Pārtraukums'
            ).exclude(
                visitation__client__name='Pārtraukums'
            ).select_related(
                'therapist',
                'visitation',
                'visitation__client',
                'service_catalogue',
                'visitation__client__diagnosis'
            ).only(
                'id', 'date_time', 'service_price', 'service_cost',
                'therapist__name', 'therapist__surname', 'therapist__id',
                'visitation__client__name', 'visitation__client__surname',
                'visitation__client__phone', 'visitation__client__id',
                'visitation__status', 'visitation__payment_type',
                'service_catalogue__name', 'service_catalogue__category',
                'visitation__client__diagnosis__name'
            )

            # Filter services for non-staff users or therapist users to only their data
            if not request.user.is_staff or user_is_therapist:
                if user_therapist:
                    services = services.filter(therapist=user_therapist)
                else:
                    services = services.none()

            manipulation_mapping = {
                'Fizioterapeita konsultācija': 'K',
                'Ārstnieciskā masāža': 'M',
                'Ārstnieciskā masāža bērniem līdz 16 g.v.': 'M',
                'Ārstnieciskā vingrošana': 'V',
                'TRX nodarbība': 'T',
                'Zīdaiņu vingrošana': 'V',
                'Trenažieri': 'T',
                'Iegurņa pamatnes muskulatūras': 'V'
            }

            data = []
            for service in services:
                try:
                    if not service.visitation or not service.visitation.client:
                        continue
                    client = service.visitation.client
                    category = service.service_catalogue.category
                    manipulation_code = manipulation_mapping.get(category, 'V')
                    date_formatted = service.date_time.strftime('%d.%m')

                    # Format client data
                    client_data = f"{client.name} {client.surname} - {client.phone}"

                    # Format therapist data
                    therapist_full_name = f"{service.therapist.name} {service.therapist.surname}" if service.therapist else 'Nav norādīts'

                    # Use the appropriate field based on report type and user role
                    amount_field = service.service_price
                    if not request.user.is_staff or user_is_therapist or report_view == 'salary_view':
                        amount_field = service.service_cost

                    # Ensure values are floats
                    cost_value = float(service.service_cost)
                    price_value = float(service.service_price)

                    data.append({
                        'Fizioteirapeits': therapist_full_name,
                        'Datums': date_formatted,
                        'Manipulācija': manipulation_code,
                        'Ieņēmumi no klienta': cost_value,  # Always use service_cost
                        'Klienta dati': client_data,
                        'Summa, no': price_value,  # Always use service_price
                        'Vizītes status': service.visitation.status,
                        'Apmaksas veids': service.visitation.payment_type,
                        'klienta diagnoze': client.diagnosis.name if client.diagnosis else '',
                        'full_date': service.date_time.strftime('%Y-%m-%d'),
                        'therapist_id': service.therapist.id if service.therapist else 0,
                        'client_id': client.id,
                    })
                except Exception:
                    continue

            if not data:
                messages.error(request, "Nav datu par šo periodu.")
                return redirect('reports_view')

            # Create the dataframe
            df = pd.DataFrame(data)

            # Excel export block
            output = BytesIO()
            workbook = xlsxwriter.Workbook(output, {
                'nan_inf_to_errors': True,
                'default_date_format': 'dd/mm/yy',
                'strings_to_formulas': False,
                'strings_to_urls': False
            })

            header_format = workbook.add_format({
                'bold': True,
                'bg_color': '#D3E0F1',
                'border': 1
            })
            blue_format = workbook.add_format({
                'bg_color': '#E4EFFC',
            })
            red_bold_format = workbook.add_format({
                'bold': True,
                'color': 'red',
            })
            total_format = workbook.add_format({
                'bold': True,
                'bg_color': '#D3E0F1',
                'border': 1
            })
            table_header_format = workbook.add_format({
                'bold': True,
                'bg_color': '#95B3D7',
                'border': 1,
                'align': 'center'
            })

            # For staff users who aren't superusers AND aren't therapists, generate simplified report
            if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
                generate_visitation_report(workbook, df, header_format, table_header_format,
                                          total_format, start_date_display)
            else:
                # For superusers and regular users (including therapist+staff), use existing report types
                if report_view == 'therapist_view' or user_is_therapist:
                    generate_therapist_sheets(workbook, df, request.user, user_therapist,
                                            header_format, blue_format, total_format,
                                            table_header_format, date_range)
                    generate_client_sheet(workbook, request.user, header_format, date_range)
                elif report_view == 'admin_view' and request.user.is_superuser:
                    generate_admin_sheets(workbook, df, red_bold_format, table_header_format,
                                        total_format, date_range)
                    generate_client_sheet(workbook, request.user, header_format, date_range)
                elif report_view == 'salary_view' and request.user.is_superuser:
                    generate_salary_sheets(workbook, df, red_bold_format, table_header_format,
                                          total_format, date_range)
                elif report_view == 'invoice_clients' and request.user.is_superuser:
                    generate_invoice_client_sheet(workbook, df, header_format, table_header_format,
                                                total_format, date_range)
                elif report_view == 'visitation_view':
                    generate_visitation_report(workbook, df, header_format, table_header_format,
                                              total_format, date_range)
                else:
                    messages.error(request, "Nav atļaujas šim atskaites tipam.")
                    return redirect('reports_view')

                # Always add data sheet for full reports (except for staff-only visitation report)
                generate_data_sheet(workbook, df, header_format, date_range)

            workbook.close()
            output.seek(0)

            # Create filename based on report type and date
            if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
                filename = f"vizitu_atskaite_{start_date.strftime('%Y-%m-%d')}.xlsx"
            else:
                report_type_names = {
                    'therapist_view': 'terapeitu',
                    'admin_view': 'admin',
                    'salary_view': 'algu',
                    'invoice_clients': 'rekinu_klienti',
                    'visitation_view': 'vizitu'
                }
                report_name = report_type_names.get(report_view, 'atskaite')
                if user_is_therapist:
                    report_name = 'terapeitu'  # Force therapist report name for therapist users
                filename = f"{report_name}_atskaite_{start_date.strftime('%Y-%m-%d')}_lidz_{end_date.strftime('%Y-%m-%d')}.xlsx"

            # Create HTTP response for download
            response = HttpResponse(
                output.getvalue(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = f'attachment; filename="{filename}"'

            return response

        except Exception as e:
            import traceback
            print(f"Error generating report: {e}")
            print(traceback.format_exc())
            messages.error(request, f"Kļūda atskaites izveidošanā: {str(e)}")

    return redirect('reports_view')


def generate_client_sheet(workbook, user, header_format, date_range):
    """Generate client list sheet - filtered by therapist for non-staff users"""
    try:
        ws = workbook.add_worksheet('Klienti')
        ws.set_column('A:A', 30)
        ws.set_column('B:B', 15)
        ws.set_column('C:C', 25)
        ws.set_column('D:E', 25)
        ws.set_column('F:F', 15)  # Add column width for total visitations

        row = 0
        ws.write(row, 0, f'Klientu saraksts ({date_range})', workbook.add_format({
            'bold': True,
            'color': 'red',
        }))

        row += 2
        header_row = row
        ws.write(header_row, 0, 'Vārds, Uzvārds', header_format)
        ws.write(header_row, 1, 'Tālrunis', header_format)
        ws.write(header_row, 2, 'Diagnoze', header_format)
        ws.write(header_row, 3, 'Piešķirtais terapeits', header_format)
        ws.write(header_row, 4, 'Papildu terapeits', header_format)
        ws.write(header_row, 5, 'Kopā vizītes', header_format)  # New column header

        data_row = header_row + 1

        from django.db.models import Count, Q

        # Get clients based on user role with prefetched relationships for efficiency
        base_query = Client.objects.select_related(
            'diagnosis',
            'assigned_therapist',
            'assigned_extra_therapist'
        ).exclude(
            name='Pārtraukums'
        )

        if user.is_staff:
            # Staff can see all clients
            clients_with_counts = base_query.annotate(
                visit_count=Count('visitation')
            ).order_by('surname', 'name')
        else:
            # Non-staff (therapists) can only see their assigned clients
            try:
                therapist = Therapist.objects.get(user=user)
                clients_with_counts = base_query.filter(
                    Q(assigned_therapist=therapist) |
                    Q(assigned_extra_therapist=therapist)
                ).annotate(
                    visit_count=Count('visitation')
                ).order_by('surname', 'name')
            except Therapist.DoesNotExist:
                clients_with_counts = Client.objects.none()

        for client in clients_with_counts:
            ws.write(data_row, 0, f"{client.name} {client.surname}")
            ws.write(data_row, 1, client.phone or "-")
            ws.write(data_row, 2, client.diagnosis.name if client.diagnosis else "-")

            if client.assigned_therapist:
                ws.write(data_row, 3, f"{client.assigned_therapist.name} {client.assigned_therapist.surname}")
            else:
                ws.write(data_row, 3, "-")

            if client.assigned_extra_therapist:
                ws.write(data_row, 4,
                         f"{client.assigned_extra_therapist.name} {client.assigned_extra_therapist.surname}")
            else:
                ws.write(data_row, 4, "-")

            # Add total visitations count
            ws.write(data_row, 5, client.visit_count)

            data_row += 1

        if data_row == header_row + 1:
            # No data case
            ws.write(data_row, 0, "Nav atrasti klienti.")

        ws.autofilter(header_row, 0, data_row - 1, 5)  # Updated to include new column

    except xlsxwriter.exceptions.DuplicateWorksheetName:
        # Sheet already exists, we can skip creating it again
        print("Klienti sheet already exists, skipping duplicate creation")
        return


def generate_visitation_report(workbook, df, header_format, table_header_format, total_format, date_str):
    """Generate simple visitation report for staff users (non-superusers) including planned visits and status"""
    ws = workbook.add_worksheet('Vizītu atskaite')
    ws.set_column('A:A', 30)  # Client
    ws.set_column('B:B', 30)  # Therapist
    ws.set_column('C:C', 15)  # Amount
    ws.set_column('D:D', 15)  # Payment type
    ws.set_column('E:E', 15)  # Status - new column

    # Add title with date
    row = 0
    ws.write(row, 0, f'Vizītu atskaite ({date_str})', workbook.add_format({
        'bold': True,
        'color': 'red',
    }))

    row += 2
    header_row = row
    ws.write(header_row, 0, 'Klients', table_header_format)
    ws.write(header_row, 1, 'Fizioterapeits', table_header_format)
    ws.write(header_row, 2, 'Summa, €', table_header_format)
    ws.write(header_row, 3, 'Apmaksas veids', table_header_format)
    ws.write(header_row, 4, 'Status', table_header_format)  # New header

    if df.empty:
        row += 1
        ws.write(row, 0, "Nav atrasti dati.")
        return

    # Only exclude canceled visits, keep planned ones
    visits = df[df['Vizītes status'].str.lower() != 'atcelts']

    if visits.empty:
        row += 1
        ws.write(row, 0, "Nav atrasti vizītes.")
        return

    # Add data rows
    data_row = header_row + 1
    total_amount = 0.0

    for _, row_data in visits.iterrows():
        client_name = row_data['Klienta dati'].split(' - ')[0] if ' - ' in row_data['Klienta dati'] else row_data['Klienta dati']

        ws.write(data_row, 0, client_name)
        ws.write(data_row, 1, row_data['Fizioteirapeits'])
        ws.write(data_row, 2, float(row_data['Summa, no']))
        ws.write(data_row, 3, row_data['Apmaksas veids'])
        ws.write(data_row, 4, row_data['Vizītes status'])  # New column with status

        total_amount += float(row_data['Summa, no'])
        data_row += 1

    # Add total row
    ws.write(data_row, 0, 'Kopā', total_format)
    ws.write(data_row, 1, '', total_format)
    ws.write(data_row, 2, round(total_amount, 2), total_format)
    ws.write(data_row, 3, '', total_format)
    ws.write(data_row, 4, '', total_format)  # Empty cell for status column

    # Add autofilter (updated to include status column)
    ws.autofilter(header_row, 0, data_row - 1, 4)

    
def generate_invoice_client_sheet(workbook, df, header_format, table_header_format, total_format, date_range):
    """Generate invoice client report - only for staff users"""
    from django.db.models import Count, Sum, Q

    ws = workbook.add_worksheet('Klienti ar rēķiniem')
    ws.set_column('A:A', 30)  # Client name
    ws.set_column('B:B', 15)  # Phone
    ws.set_column('C:C', 15)  # Service count
    ws.set_column('D:D', 15)  # Total amount

    # Add title with date range
    row = 0
    ws.write(row, 0, f'Klienti ar rēķiniem ({date_range})', workbook.add_format({
        'bold': True,
        'color': 'red',
    }))

    row += 2
    header_row = row
    ws.write(header_row, 0, 'Klients', table_header_format)
    ws.write(header_row, 1, 'Tālrunis', table_header_format)
    ws.write(header_row, 2, 'Pakalpojumu skaits', table_header_format)
    ws.write(header_row, 3, 'Kopējā summa, €', table_header_format)

    # Debug print unique payment types
    unique_payment_types = df['Apmaksas veids'].unique()
    print(f"Debug - Unique payment types in DataFrame: {unique_payment_types}")

    # Get unique client IDs from the dataframe that used 'rēķins' payment type
    # More flexible matching - look for 'rēķin' substring
    invoice_clients = df[df['Apmaksas veids'].str.lower().str.contains('check')]

    print(f"Debug - Found {len(invoice_clients)} rows with invoice payment type")

    if invoice_clients.empty:
        row += 1
        ws.write(row, 0, "Nav atrasti klienti ar rēķiniem.")
        return

    # Group by client and calculate metrics
    client_data = {}
    for _, row_data in invoice_clients.iterrows():
        client_id = row_data['client_id']
        client_name = row_data['Klienta dati'].split(' - ')[0]  # Extract name from "Name Surname - Phone"
        client_phone = row_data['Klienta dati'].split(' - ')[1] if ' - ' in row_data['Klienta dati'] else ''
        price = float(row_data['Summa, no'])

        if client_id not in client_data:
            client_data[client_id] = {
                'name': client_name,
                'phone': client_phone,
                'service_count': 0,
                'total_amount': 0.0
            }

        client_data[client_id]['service_count'] += 1
        client_data[client_id]['total_amount'] += price

    # Add data rows
    data_row = header_row + 1
    total_services = 0
    total_amount = 0.0

    # Sort clients by total amount (highest first)
    sorted_clients = sorted(client_data.items(), key=lambda x: x[1]['total_amount'], reverse=True)

    for client_id, data in sorted_clients:
        ws.write(data_row, 0, data['name'])
        ws.write(data_row, 1, data['phone'])
        ws.write(data_row, 2, data['service_count'])
        ws.write(data_row, 3, round(data['total_amount'], 2))  # Round to 2 decimal places

        total_services += data['service_count']
        total_amount += data['total_amount']
        data_row += 1

    # Add total row
    ws.write(data_row, 0, 'Kopā', total_format)
    ws.write(data_row, 1, '', total_format)
    ws.write(data_row, 2, total_services, total_format)
    ws.write(data_row, 3, round(total_amount, 2), total_format)

    # Add autofilter
    ws.autofilter(header_row, 0, data_row - 1, 3)


def generate_therapist_sheets(workbook, df, user, user_therapist, header_format, blue_format, total_format,
                              table_header_format, date_range):
    """Generate therapist view sheets"""
    # Add date format
    date_format = workbook.add_format({'num_format': 'dd.mm.yyyy'})

    if not df.empty:
        # Filter out canceled and planned visitations from calculations for all but Mana alga
        df_filtered = df[~df['Vizītes status'].isin(['atcelts', 'ieplānots'])].copy()
        df_with_canceled = df[df['Vizītes status'] != 'ieplānots'].copy()

        # Convert dates to proper datetime objects for sorting
        df_filtered['date_obj'] = pd.to_datetime(df_filtered['full_date'])
        df_filtered = df_filtered.sort_values('date_obj')

        # Also prepare the version with canceled for Mana alga
        df_with_canceled['date_obj'] = pd.to_datetime(df_with_canceled['full_date'])
        df_with_canceled = df_with_canceled.sort_values('date_obj')

        # SHEET 1: Main therapist report table (use filtered data)
        ws1 = workbook.add_worksheet('Terapeitu atskaite')
        ws1.set_column('A:A', 20)
        ws1.set_column('B:B', 15)
        ws1.set_column('C:H', 12)
        ws1.set_column('I:I', 15)

        # Add date range to sheet header using the passed date range
        ws1.write(0, 0, f'Terapeitu atskaite ({date_range})', workbook.add_format({
            'bold': True,
            'color': 'red',
        }))

        # Filter therapists based on user role
        if user.is_staff:
            first_sheet_therapists = Therapist.objects.all()
        else:
            if user_therapist:
                first_sheet_therapists = Therapist.objects.filter(id=user_therapist.id)
            else:
                first_sheet_therapists = Therapist.objects.none()

        # Get unique dates as datetime objects
        unique_dates = sorted(df_filtered['date_obj'].dt.date.unique()) if not df_filtered.empty else []
        manip_types = ['K', 'M', 'T', 'V']

        row_idx = 2  # Start after the header
        header_row = row_idx
        ws1.write(header_row, 0, 'Fizioterapeits', table_header_format)
        ws1.write(header_row, 1, 'Datums', table_header_format)

        col_idx = 2
        for manip in manip_types:
            ws1.write(header_row, col_idx, manip + ', €', table_header_format)  # Added euro symbol
            col_idx += 1

        ws1.write(header_row, col_idx, 'Kopā, €', table_header_format)  # Changed "Grand Total" to "Kopā, €"

        data_row = header_row + 1
        grand_totals = {manip: 0.0 for manip in manip_types}
        grand_totals['Grand Total'] = 0.0

        for therapist in first_sheet_therapists:
            therapist_full_name = f"{therapist.name} {therapist.surname}"

            # Create therapist DataFrame only if there's data for this therapist
            if therapist_full_name in df_filtered['Fizioteirapeits'].values:
                therapist_df = df_filtered[df_filtered['Fizioteirapeits'] == therapist_full_name].copy()

                # Process each date only if we have data
                for date_obj in unique_dates:
                    # Check if there's any non-zero data for this therapist on this date
                    date_mask = therapist_df['date_obj'].dt.date == date_obj
                    if date_mask.any():  # Only process if there's at least one matching row
                        date_filtered = therapist_df[date_mask]
                        has_data = False
                        for manip in manip_types:
                            manip_mask = date_filtered['Manipulācija'] == manip
                            value = date_filtered[manip_mask]['Ieņēmumi no klienta'].sum() if manip_mask.any() else 0
                            if value > 0:
                                has_data = True
                                break

                        # Skip this row if there's no data and we're in staff view
                        if not has_data and user.is_staff:
                            continue

                        ws1.write(data_row, 0, therapist_full_name)
                        ws1.write_datetime(data_row, 1, datetime.combine(date_obj, datetime.min.time()), date_format)

                        col_idx = 2
                        row_total = 0.0

                        for manip in manip_types:
                            manip_mask = date_filtered['Manipulācija'] == manip
                            value = float(
                                date_filtered[manip_mask]['Ieņēmumi no klienta'].sum()) if manip_mask.any() else 0.0
                            # Round to 2 decimal places
                            value = round(value, 2)

                            if value > 0:
                                ws1.write(data_row, col_idx, value, blue_format)
                            else:
                                ws1.write(data_row, col_idx, 0.0)

                            grand_totals[manip] += value
                            row_total += value
                            col_idx += 1

                        # Round row total
                        row_total = round(row_total, 2)
                        ws1.write(data_row, col_idx, row_total)
                        grand_totals['Grand Total'] += row_total
                        data_row += 1

        # Round grand totals
        for manip in grand_totals:
            grand_totals[manip] = round(grand_totals[manip], 2)

        # Grand total row
        ws1.write(data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
        ws1.write(data_row, 1, '', total_format)
        col_idx = 2
        for manip in manip_types:
            ws1.write(data_row, col_idx, grand_totals[manip], total_format)
            col_idx += 1
        ws1.write(data_row, col_idx, grand_totals['Grand Total'], total_format)

        ws1.autofilter(header_row, 0, data_row, col_idx)

        # SHEET 2: Client sheet (use filtered data)
        ws2 = workbook.add_worksheet('Klientu atskaite')
        ws2.set_column('A:A', 30)
        ws2.set_column('B:B', 15)
        ws2.set_column('C:H', 12)

        # Add date range to sheet header
        ws2.write(0, 0, f'Klientu atskaite ({date_range})', workbook.add_format({
            'bold': True,
            'color': 'red',
        }))

        # Create pivot with date objects
        client_data = []
        for _, row in df_filtered.iterrows():
            client_data.append({
                'Klienta dati': row['Klienta dati'],
                'date_obj': row['date_obj'].date(),
                'Manipulācija': row['Manipulācija'],
                'Ieņēmumi no klienta': round(float(row['Ieņēmumi no klienta']), 2)  # Round to 2 decimals
            })

        # Group by client and date
        from collections import defaultdict
        grouped_data = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))

        for item in client_data:
            client = item['Klienta dati']
            date = item['date_obj']
            manip = item['Manipulācija']
            amount = item['Ieņēmumi no klienta']  # Already rounded
            grouped_data[client][date][manip] += amount

        manip_types = ['K', 'M', 'T', 'V']

        client_header_row = 2  # Start after the header
        ws2.write(client_header_row, 0, 'Klienta dati', table_header_format)
        ws2.write(client_header_row, 1, 'Datums', table_header_format)

        col_idx = 2
        for manip in manip_types:
            ws2.write(client_header_row, col_idx, manip + ', €', table_header_format)  # Added euro symbol
            col_idx += 1

        ws2.write(client_header_row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"

        data_row = client_header_row + 1

        # Sort data by client and date
        for client in sorted(grouped_data.keys()):
            for date in sorted(grouped_data[client].keys()):
                ws2.write(data_row, 0, client)
                ws2.write_datetime(data_row, 1, datetime.combine(date, datetime.min.time()), date_format)

                col_idx = 2
                row_total = 0.0
                for manip in manip_types:
                    value = float(grouped_data[client][date].get(manip, 0.0))
                    value = round(value, 2)  # Round to 2 decimals

                    if value > 0:
                        ws2.write(data_row, col_idx, value, blue_format)
                    else:
                        ws2.write(data_row, col_idx, 0.0)

                    row_total += value
                    col_idx += 1

                row_total = round(row_total, 2)  # Round row total
                ws2.write(data_row, col_idx, row_total)
                data_row += 1

        ws2.autofilter(client_header_row, 0, data_row - 1, col_idx)

        # SHEET 3: Salary sheet for non-staff users - include canceled visits for display only
        if not user.is_staff and user_therapist:
            ws3 = workbook.add_worksheet('Mana alga')
            ws3.set_column('A:A', 15)
            ws3.set_column('B:B', 30)
            ws3.set_column('C:F', 12)

            # Add salary data for the specific therapist
            therapist_full_name = f"{user_therapist.name} {user_therapist.surname}"

            # Use df_with_canceled for display (which excludes planned but keeps canceled)
            therapist_all_df = df_with_canceled[
                df_with_canceled['Fizioteirapeits'] == therapist_full_name].copy() if therapist_full_name in \
                                                                                      df_with_canceled[
                                                                                          'Fizioteirapeits'].values else pd.DataFrame()

            if not therapist_all_df.empty:
                row = 0
                ws3.write(row, 0, f'Algas atskaite - {therapist_full_name} ({date_range})', workbook.add_format({
                    'bold': True,
                    'color': 'red',
                }))

                row += 2
                detail_header_row = row
                ws3.write(row, 0, 'Datums', table_header_format)
                ws3.write(row, 1, 'Klienta dati', table_header_format)

                all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']  # Capitalized status names
                col_idx = 2
                for status in all_statuses:
                    ws3.write(row, col_idx, status + ', €', table_header_format)  # Added euro symbol
                    col_idx += 1
                ws3.write(row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"

                # Add actual client visit data with proper dates
                detail_data_row = row + 1

                # Group data by date and client, sum amounts, keep first status
                grouped = therapist_all_df.groupby(['date_obj', 'Klienta dati']).agg({
                    'Vizītes status': 'first',
                    'Ieņēmumi no klienta': 'sum'
                }).reset_index()

                # Sort by date
                grouped = grouped.sort_values('date_obj')

                # We need to map lowercase statuses to capitalized ones for comparison
                status_map = {'atcelts': 'Atcelts', 'apmaksāts': 'Apmaksāts', 'izpildīts': 'Izpildīts'}
                lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']

                grand_totals = {status: 0.0 for status in all_statuses}
                grand_totals['Grand Total'] = 0.0

                for _, visit_data in grouped.iterrows():
                    ws3.write_datetime(detail_data_row, 0, visit_data['date_obj'].to_pydatetime(), date_format)
                    ws3.write(detail_data_row, 1, visit_data['Klienta dati'])

                    # Fill status columns
                    col_idx = 2

                    if visit_data['Vizītes status'] == 'atcelts':
                        # Show "Atcelts" in all status columns for canceled appointments
                        for status in all_statuses:
                            ws3.write(detail_data_row, col_idx, "Atcelts")  # Capitalized
                            col_idx += 1
                        ws3.write(detail_data_row, col_idx, "")  # Empty grand total for canceled
                    else:
                        # Show value in appropriate column for valid statuses
                        row_total = 0.0
                        for i, status in enumerate(all_statuses):
                            # Match lowercase status with capitalized one
                            if visit_data['Vizītes status'] == lowercase_statuses[i]:
                                value = float(visit_data['Ieņēmumi no klienta'])
                                value = round(value, 2)  # Round to 2 decimals
                                ws3.write(detail_data_row, col_idx, value)
                                row_total += value
                                grand_totals[status] += value
                            else:
                                ws3.write(detail_data_row, col_idx, 0.0)
                            col_idx += 1

                        row_total = round(row_total, 2)  # Round row total
                        ws3.write(detail_data_row, col_idx, row_total)
                        grand_totals['Grand Total'] += row_total

                    detail_data_row += 1

                # Round grand totals
                for status in grand_totals:
                    grand_totals[status] = round(grand_totals[status], 2)

                # Add grand total row
                ws3.write(detail_data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
                ws3.write(detail_data_row, 1, '', total_format)
                col_idx = 2
                for status in all_statuses:
                    ws3.write(detail_data_row, col_idx, grand_totals[status], total_format)
                    col_idx += 1
                ws3.write(detail_data_row, col_idx, grand_totals['Grand Total'], total_format)

                ws3.autofilter(detail_header_row, 0, detail_data_row, col_idx)
            else:
                # No data case
                ws3.write(0, 0, 'Nav datu par šo periodu')


def generate_admin_sheets(workbook, df, red_bold_format, table_header_format, total_format, date_range):
    """Generate admin view sheets - Each table on a separate sheet"""
    # Filter out canceled and planned visitations
    df_filtered = df[~df['Vizītes status'].isin(['atcelts', 'ieplānots'])].copy()

    # SHEET 1: Therapist statistics
    ws1 = workbook.add_worksheet('Terapeitu statistika')
    ws1.set_column('A:A', 25)
    ws1.set_column('B:D', 12)
    ws1.set_column('E:G', 15)

    if not df_filtered.empty:
        row = 0
        ws1.write(row, 0, f'Fizioterapeitu statistika ({date_range})', red_bold_format)
        row += 2

        all_therapists = Therapist.objects.all()
        therapist_stats = []

        for therapist in all_therapists:
            therapist_full_name = f"{therapist.name} {therapist.surname}"
            therapist_df = df_filtered[
                df_filtered['Fizioteirapeits'] == therapist_full_name].copy() if therapist_full_name in df_filtered[
                'Fizioteirapeits'].values else pd.DataFrame()

            if not therapist_df.empty:
                # Use Summa, no (cost) instead of Ieņēmumi no klienta (price)
                cost_sum = round(float(therapist_df['Summa, no'].sum()), 2)  # Round to 2 decimals
                client_count = therapist_df['Klienta dati'].nunique()
            else:
                cost_sum = 0.0
                client_count = 0

            therapist_stats.append({
                'Fizioterapeits': therapist_full_name,
                'Ienākumi': cost_sum,  # This is actually the cost now, not price
                'Klientu skaits': client_count
            })

        # Write headers
        header_row = row
        ws1.write(header_row, 0, 'Fizioterapeits', table_header_format)
        ws1.write(header_row, 1, 'Ienākumi, €', table_header_format)  # Added euro symbol
        ws1.write(header_row, 2, 'Klientu skaits', table_header_format)

        # Write data
        data_row = row + 1
        total_cost = 0.0
        total_clients = 0

        for therapist_data in therapist_stats:
            ws1.write(data_row, 0, therapist_data['Fizioterapeits'])
            ws1.write(data_row, 1, therapist_data['Ienākumi'])  # Already rounded
            ws1.write(data_row, 2, int(therapist_data['Klientu skaits']))

            total_cost += float(therapist_data['Ienākumi'])
            total_clients += int(therapist_data['Klientu skaits'])
            data_row += 1

        total_cost = round(total_cost, 2)  # Round total

        ws1.write(data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
        ws1.write(data_row, 1, total_cost, total_format)
        ws1.write(data_row, 2, total_clients, total_format)

        ws1.autofilter(header_row, 0, data_row, 2)

    # SHEET 2: Service statistics by date (separate sheet)
    # Also update to use cost in this sheet
    ws2 = workbook.add_worksheet('Pakalpojumu statistika')
    ws2.set_column('A:A', 15)
    ws2.set_column('B:F', 12)

    if not df_filtered.empty:
        row = 0
        ws2.write(row, 0, f'Pakalpojumu statistika pa datumiem ({date_range})', red_bold_format)
        row += 2

        # Add date format
        date_format = workbook.add_format({'num_format': 'dd.mm.yyyy'})

        # Group services by date
        df_copy = df_filtered.copy()
        df_copy['date_obj'] = pd.to_datetime(df_copy['full_date'])

        # Get unique dates
        unique_dates = sorted(df_copy['date_obj'].dt.date.unique()) if not df_copy.empty else []
        manip_types = ['K', 'M', 'T', 'V']

        # Headers
        header_row = row
        ws2.write(header_row, 0, 'Datums', table_header_format)
        col_idx = 1
        for manip in manip_types:
            ws2.write(header_row, col_idx, manip + ', €', table_header_format)  # Added euro symbol
            col_idx += 1
        ws2.write(header_row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"

        data_row = header_row + 1
        grand_totals = {manip: 0.0 for manip in manip_types}
        grand_totals['Grand Total'] = 0.0

        for date in unique_dates:
            ws2.write_datetime(data_row, 0, datetime.combine(date, datetime.min.time()), date_format)

            date_mask = df_copy['date_obj'].dt.date == date
            date_df = df_copy[date_mask] if date_mask.any() else pd.DataFrame()

            col_idx = 1
            row_total = 0.0
            for manip in manip_types:
                # Use Summa, no (cost) instead of Ieņēmumi no klienta (price)
                if not date_df.empty:
                    manip_mask = date_df['Manipulācija'] == manip
                    value = float(date_df[manip_mask]['Summa, no'].sum()) if manip_mask.any() else 0.0
                else:
                    value = 0.0

                value = round(value, 2)  # Round to 2 decimals
                ws2.write(data_row, col_idx, value)
                grand_totals[manip] += value
                row_total += value
                col_idx += 1

            row_total = round(row_total, 2)  # Round row total
            ws2.write(data_row, col_idx, row_total)
            grand_totals['Grand Total'] += row_total
            data_row += 1

        # Round grand totals
        for manip in grand_totals:
            grand_totals[manip] = round(grand_totals[manip], 2)

        # Grand total row
        ws2.write(data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
        col_idx = 1
        for manip in manip_types:
            ws2.write(data_row, col_idx, grand_totals[manip], total_format)
            col_idx += 1
        ws2.write(data_row, col_idx, grand_totals['Grand Total'], total_format)

        ws2.autofilter(header_row, 0, data_row, col_idx)


def generate_salary_sheets(workbook, df, red_bold_format, table_header_format, total_format, date_range):
    """Generate salary view sheets - completely exclude canceled and planned visitations"""
    # Filter out both canceled and planned visitations entirely
    df_filtered = df[~df['Vizītes status'].isin(['atcelts', 'ieplānots'])].copy()

    # SHEET 1: Salary summary
    ws1 = workbook.add_worksheet('Algu kopsavilkums')
    ws1.set_column('A:A', 20)
    ws1.set_column('B:E', 12)

    if not df_filtered.empty:
        ws1.write(0, 0, f'Atlīdzība par izpildītām vizītēm – kopsavilkums ({date_range})', red_bold_format)

        all_therapists = Therapist.objects.all()
        all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']  # Capitalized status names
        lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']  # For matching with data

        row = 2
        header_row = row
        ws1.write(row, 0, 'Fizioterapeits', table_header_format)
        col_idx = 1
        for status in all_statuses:
            ws1.write(row, col_idx, status + ', €', table_header_format)  # Added euro symbol
            col_idx += 1
        ws1.write(row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"

        data_row = header_row + 1

        # Prepare data for all therapists
        grand_total = {status: 0.0 for status in all_statuses}
        grand_total['Grand Total'] = 0.0

        for therapist in all_therapists:
            therapist_full_name = f"{therapist.name} {therapist.surname}"

            # Get data for calculations (non-canceled/planned only)
            therapist_df = df_filtered[
                df_filtered['Fizioteirapeits'] == therapist_full_name].copy() if therapist_full_name in df_filtered[
                'Fizioteirapeits'].values else pd.DataFrame()

            # Only add the therapist if they have any valid data
            if not therapist_df.empty:
                ws1.write(data_row, 0, therapist_full_name)

                # Calculate totals by status
                row_total = 0.0
                col_idx = 1
                for i, status in enumerate(all_statuses):
                    status_total = 0.0
                    if not therapist_df.empty:
                        status_mask = therapist_df['Vizītes status'] == lowercase_statuses[i]
                        status_total = float(
                            therapist_df[status_mask]['Ieņēmumi no klienta'].sum()) if status_mask.any() else 0.0

                    status_total = round(status_total, 2)  # Round to 2 decimals
                    ws1.write(data_row, col_idx, status_total)
                    grand_total[status] += status_total
                    row_total += status_total
                    col_idx += 1

                row_total = round(row_total, 2)  # Round row total
                ws1.write(data_row, col_idx, row_total)
                grand_total['Grand Total'] += row_total

                data_row += 1

        # Round grand totals
        for status in grand_total:
            grand_total[status] = round(grand_total[status], 2)

        # Write grand total row
        ws1.write(data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
        col_idx = 1
        for status in all_statuses:
            ws1.write(data_row, col_idx, grand_total[status], total_format)
            col_idx += 1
        ws1.write(data_row, col_idx, grand_total['Grand Total'], total_format)
        ws1.autofilter(header_row, 0, data_row, col_idx)

    # SHEET 2: Detailed salary report
    ws2 = workbook.add_worksheet('Detalizēta algu atskaite')
    ws2.set_column('A:A', 20)
    ws2.set_column('B:B', 15)
    ws2.set_column('C:C', 30)
    ws2.set_column('D:H', 12)

    if not df_filtered.empty:
        date_format = workbook.add_format({'num_format': 'dd.mm.yyyy'})
        row = 0
        ws2.write(row, 0, f'Atlīdzība par izpildītām vizītēm – izvērsts ({date_range})', red_bold_format)
        row += 2
        detail_header_row = row
        ws2.write(row, 0, 'Fizioterapeits', table_header_format)
        ws2.write(row, 1, 'Datums', table_header_format)
        ws2.write(row, 2, 'Klienta dati', table_header_format)
        all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']  # Capitalized status names
        lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']  # For matching with data

        col_idx = 3
        for status in all_statuses:
            ws2.write(row, col_idx, status + ', €', table_header_format)  # Added euro symbol
            col_idx += 1
        ws2.write(row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"
        detail_data_row = row + 1

        # Convert dates for proper sorting if data exists
        if not df_filtered.empty:
            df_filtered['date_obj'] = pd.to_datetime(df_filtered['full_date'])

            # For each therapist, show details of valid visits only
            all_therapists = Therapist.objects.all()
            for therapist in all_therapists:
                therapist_full_name = f"{therapist.name} {therapist.surname}"
                therapist_df = df_filtered[
                    df_filtered['Fizioteirapeits'] == therapist_full_name].copy() if therapist_full_name in df_filtered[
                    'Fizioteirapeits'].values else pd.DataFrame()

                if not therapist_df.empty:
                    # Group by date and client
                    grouped = therapist_df.sort_values(['date_obj']).groupby(
                        ['date_obj', 'Klienta dati', 'Vizītes status']).agg({
                        'Ieņēmumi no klienta': 'sum'
                    }).reset_index()

                    for _, visit_data in grouped.iterrows():
                        ws2.write(detail_data_row, 0, therapist_full_name)
                        ws2.write_datetime(detail_data_row, 1, visit_data['date_obj'].to_pydatetime(), date_format)
                        ws2.write(detail_data_row, 2, visit_data['Klienta dati'])

                        # Handle status columns - only valid statuses will be shown
                        row_total = 0.0
                        for i, status in enumerate(all_statuses):
                            # Match lowercase status from data with capitalized status for display
                            val = float(visit_data['Ieņēmumi no klienta']) if visit_data['Vizītes status'] == \
                                                                          lowercase_statuses[i] else 0.0
                            val = round(val, 2)  # Round to 2 decimals
                            ws2.write(detail_data_row, 3 + i, val)
                            row_total += val

                        row_total = round(row_total, 2)  # Round row total
                        ws2.write(detail_data_row, 6, row_total)
                        detail_data_row += 1

        ws2.autofilter(detail_header_row, 0, detail_data_row - 1, col_idx)

    # NEW SHEET 3: Income Summary - uses price values instead of cost
    ws3 = workbook.add_worksheet('Ienākumu kopsavilkums')
    ws3.set_column('A:A', 20)
    ws3.set_column('B:E', 12)

    if not df_filtered.empty:
        ws3.write(0, 0, f'Ienākumi no izpildītām vizītēm – kopsavilkums ({date_range})', red_bold_format)

        all_therapists = Therapist.objects.all()
        all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']  # Capitalized status names
        lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']  # For matching with data

        row = 2
        header_row = row
        ws3.write(row, 0, 'Fizioterapeits', table_header_format)
        col_idx = 1
        for status in all_statuses:
            ws3.write(row, col_idx, status + ', €', table_header_format)  # Added euro symbol
            col_idx += 1
        ws3.write(row, col_idx, 'Kopā, €', table_header_format)  # Changed to "Kopā, €"

        data_row = header_row + 1

        # Prepare data for all therapists - use Summa, no (price) instead of Ieņēmumi no klienta (cost)
        grand_total = {status: 0.0 for status in all_statuses}
        grand_total['Grand Total'] = 0.0

        for therapist in all_therapists:
            therapist_full_name = f"{therapist.name} {therapist.surname}"

            # Get data for calculations (non-canceled/planned only)
            therapist_df = df_filtered[
                df_filtered['Fizioteirapeits'] == therapist_full_name].copy() if therapist_full_name in df_filtered[
                'Fizioteirapeits'].values else pd.DataFrame()

            # Only add the therapist if they have any valid data
            if not therapist_df.empty:
                ws3.write(data_row, 0, therapist_full_name)

                # Calculate totals by status using price instead of cost
                row_total = 0.0
                col_idx = 1
                for i, status in enumerate(all_statuses):
                    status_total = 0.0
                    if not therapist_df.empty:
                        status_mask = therapist_df['Vizītes status'] == lowercase_statuses[i]
                        # Use Summa, no (price) instead of Ieņēmumi no klienta (cost)
                        status_total = float(
                            therapist_df[status_mask]['Summa, no'].sum()) if status_mask.any() else 0.0

                    status_total = round(status_total, 2)  # Round to 2 decimals
                    ws3.write(data_row, col_idx, status_total)
                    grand_total[status] += status_total
                    row_total += status_total
                    col_idx += 1

                row_total = round(row_total, 2)  # Round row total
                ws3.write(data_row, col_idx, row_total)
                grand_total['Grand Total'] += row_total

                data_row += 1

        # Round grand totals
        for status in grand_total:
            grand_total[status] = round(grand_total[status], 2)

        # Write grand total row
        ws3.write(data_row, 0, 'Kopā', total_format)  # Changed from "Grand Total" to "Kopā"
        col_idx = 1
        for status in all_statuses:
            ws3.write(data_row, col_idx, grand_total[status], total_format)
            col_idx += 1
        ws3.write(data_row, col_idx, grand_total['Grand Total'], total_format)
        ws3.autofilter(header_row, 0, data_row, col_idx)

def generate_data_sheet(workbook, df, header_format, date_range):
    """Generate data sheet with raw data"""
    ws = workbook.add_worksheet('Dati')

    # Add date range to sheet header
    ws.write(0, 0, f'Datu tabula ({date_range})', workbook.add_format({
        'bold': True,
        'color': 'red',
    }))

    # Add date format
    date_format = workbook.add_format({'num_format': 'dd.mm.yyyy'})

    if not df.empty:
        data_columns = [
            'Fizioteirapeits', 'full_date', 'Manipulācija', 'Ieņēmumi no klienta',
            'Klienta dati', 'Summa, no', 'Vizītes status', 'Apmaksas veids', 'klienta diagnoze'
        ]

        display_headers = [
            'Fizioterapeits', 'Datums', 'Manipulācija', 'Ieņēmumi no klienta, €',  # Added euro symbol
            'Klienta dati', 'Summa, no, €',  # Added euro symbol
            'Vizītes status', 'Apmaksas veids', 'Klienta diagnoze'
        ]

        # Write headers - start at row 2 to leave space for the title
        header_row = 2
        for col_num, header in enumerate(display_headers):
            ws.write(header_row, col_num, header, header_format)

        # Convert full_date to datetime for proper sorting
        df_copy = df.copy()
        df_copy['date_obj'] = pd.to_datetime(df_copy['full_date'])
        df_copy = df_copy.sort_values(['date_obj', 'Fizioteirapeits'])

        # Write data
        for row_num, (_, row_data) in enumerate(df_copy.iterrows()):
            for col_num, col_name in enumerate(data_columns):
                if col_name == 'full_date':
                    # Write as actual date
                    date_obj = pd.to_datetime(row_data[col_name])
                    ws.write_datetime(row_num + header_row + 1, col_num, date_obj.to_pydatetime(), date_format)
                elif col_name in ['Ieņēmumi no klienta', 'Summa, no']:
                    # Ensure monetary values are floats and rounded
                    value = round(float(row_data.get(col_name, 0.0)), 2)
                    ws.write(row_num + header_row + 1, col_num, value)
                else:
                    value = row_data.get(col_name, '')
                    ws.write(row_num + header_row + 1, col_num, value)

        ws.autofilter(header_row, 0, header_row + len(df_copy), len(data_columns) - 1)
    else:
        ws.write(2, 0, 'Nav datu par šo periodu.')

@login_required
def reports_view(request):
    # Check if user is both staff and a therapist
    user_is_therapist = False
    try:
        user_therapist = Therapist.objects.get(user=request.user)
        user_is_therapist = True
    except Therapist.DoesNotExist:
        user_is_therapist = False

    form = ReportForm(
        request.POST or None,
        is_staff=request.user.is_staff and not user_is_therapist,  # Only true for staff-only users
        is_superuser=request.user.is_superuser,
        user=request.user
    )

    return render(request, 'reports.html', {
        'form': form,
        'is_staff': request.user.is_staff,
        'is_superuser': request.user.is_superuser,
        'user_is_therapist': user_is_therapist,  # Pass this to the template
    })

# -------------------------
# Work Time Page
# -------------------------
@login_required
def worktime(request):
    is_staff = request.user.is_staff
    therapist = getattr(request.user, 'therapist', None)

    if is_staff:
        therapists = Therapist.objects.filter(active=True)
    else:
        therapists = Therapist.objects.filter(id=therapist.id) if therapist else Therapist.objects.none()

    break_service = Service_Catalogue.objects.filter(
        name="Sistēmas Pārtraukums",
        category="Pārtraukums"
    ).first()

    if not break_service:
        break_service = Service_Catalogue.objects.create(
            name="Sistēmas Pārtraukums",
            category="Pārtraukums",
            duration=timedelta(minutes=30),
            price=0.00,
            cost=0.00,
        )
        created = True
    else:
        created = False

    break_client = Client.objects.filter(name="Pārtraukums", surname="").first()
    if not break_client:
        break_client = Client.objects.create(
            name="Pārtraukums",
            surname="",
            phone="00000000",
            description="Automātiski izveidots klients pārtraukumiem"
        )

    if request.method == 'POST':
        form = WorkTimeForm(
            request.POST,
            therapists=therapists,
            user_is_staff=is_staff,
            user_therapist=therapist,
            break_service=break_service
        )

        if form.is_valid():
            therapist = form.cleaned_data['therapist']
            date = form.cleaned_data['date']
            start_time = form.cleaned_data['start_time']
            end_time = form.cleaned_data['end_time']
            repeat = form.cleaned_data['repeat']
            repeat_unit = form.cleaned_data['repeat_unit']
            repeat_until = form.cleaned_data.get('repeat_until')

            start_datetime = datetime.combine(date, start_time)
            end_datetime = datetime.combine(date, end_time)
            duration_minutes = int((end_datetime - start_datetime).total_seconds() // 60)

            # Generate a sequence_id for all related breaks
            sequence_id = str(uuid.uuid4()) if repeat and repeat_unit and repeat_until else None

            # Create the primary break
            create_single_grafik(
                break_client=break_client,
                therapist=therapist,
                date_time=start_datetime,
                duration_minutes=duration_minutes,
                break_service=break_service,
                sequence_id=sequence_id
            )

            # Handle recurrence
            if repeat and repeat_unit and repeat_until:
                if repeat_unit == 'katru dienu':
                    next_date = start_datetime + timedelta(days=1)
                    next_end_datetime = end_datetime + timedelta(days=1)
                    while next_date.date() <= repeat_until:
                        create_single_grafik(
                            break_client=break_client,
                            therapist=therapist,
                            date_time=next_date,
                            duration_minutes=duration_minutes,
                            break_service=break_service,
                            sequence_id=sequence_id
                        )
                        next_date += timedelta(days=1)
                        next_end_datetime += timedelta(days=1)
                else:
                    next_date = start_datetime + timedelta(days=7)
                    next_end_datetime = end_datetime + timedelta(days=7)
                    while next_date.date() <= repeat_until:
                        create_single_grafik(
                            break_client=break_client,
                            therapist=therapist,
                            date_time=next_date,
                            duration_minutes=duration_minutes,
                            break_service=break_service,
                            sequence_id=sequence_id
                        )
                        next_date += timedelta(days=7)
                        next_end_datetime += timedelta(days=7)

            messages.success(request, "Grafiks veiksmīgi izveidots")
            return redirect('darba_laiki')
        else:
            messages.error(request, "Lūdzu pārbaudiet ievadītos datus.")

            if is_staff:
                break_services = Service.objects.filter(
                    service_catalogue__category="Pārtraukums"
                ).select_related('therapist', 'service_catalogue', 'visitation').order_by('date_time')
            elif therapist:
                break_services = Service.objects.filter(
                    service_catalogue__category="Pārtraukums",
                    therapist=therapist
                ).select_related('therapist', 'service_catalogue', 'visitation').order_by('date_time')

            for break_service_obj in break_services:
                break_service_obj.duration_minutes = int(
                    break_service_obj.service_catalogue.duration.total_seconds() / 60
                )

            context = {
                'form': form,
                'therapists': therapists,
                'user_therapist': therapist,
                'break_service': break_service,
                'break_services': break_services,
                'break_client': break_client,
                'today': timezone.now().strftime('%Y-%m-%d'),
            }
            return render(request, 'worktime.html', context)
    else:
        # Handle different views
        if is_staff:
            break_services = Service.objects.filter(
                service_catalogue__category="Pārtraukums"
            ).select_related('therapist', 'service_catalogue', 'visitation').order_by('date_time')
        elif therapist:
            break_services = Service.objects.filter(
                service_catalogue__category="Pārtraukums",
                therapist=therapist
            ).select_related('therapist', 'service_catalogue', 'visitation').order_by('date_time')

        form = WorkTimeForm(
            therapists=therapists,
            user_is_staff=is_staff,
            user_therapist=therapist,
            break_service=break_service,
        )

        for break_service_obj in break_services:
            break_service_obj.duration_minutes = int(break_service_obj.service_catalogue.duration.total_seconds() / 60)
            # Make sure we're attaching sequence_id to the break objects
            if not hasattr(break_service_obj, 'sequence_id'):
                break_service_obj.sequence_id = getattr(break_service_obj, 'sequence_id', None)

        context = {
            'form': form,
            'therapists': therapists,
            'user_therapist': therapist,
            'break_service': break_service,
            'break_services': break_services,
            'break_client': break_client,
            'today': timezone.now().strftime('%Y-%m-%d'),
        }
        return render(request, 'worktime.html', context)


@login_required
def delete_break_sequence(request):
    if request.method == 'POST':
        break_ids = request.POST.get('break_ids', '').split(',')
        if break_ids:
            # Delete all breaks with the given IDs
            for break_id in break_ids:
                try:
                    # Get the service object (which represents a break)
                    service = Service.objects.get(id=break_id)

                    # Check if user has permission
                    if not request.user.is_staff and (
                            not hasattr(request.user, 'therapist') or request.user.therapist != service.therapist):
                        continue  # Skip this one if no permission

                    # Delete the associated visitation (cascade will delete the service)
                    if service.visitation:
                        service.visitation.delete()
                    else:
                        service.delete()
                except Service.DoesNotExist:
                    pass

            messages.success(request, "Pārtraukumu sērija veiksmīgi dzēsta")

    return redirect('darba_laiki')


def create_single_grafik(break_client, therapist, date_time, duration_minutes, break_service, sequence_id=None):
    visitation = Visitation.objects.create(
        client=break_client,
        status="pārtraukums",
        payment_type="cits"
    )

    service = Service.objects.create(
        visitation=visitation,
        service_catalogue=break_service,
        therapist=therapist,
        date_time=date_time,
        service_price=break_service.price,
        service_cost=break_service.cost,
        sequence_id=sequence_id  # Add the sequence_id here
    )

    if duration_minutes != 30:
        duration = timedelta(minutes=duration_minutes)
        if break_service.duration != duration:
            # Check if a break service with this duration already exists
            custom_break = Service_Catalogue.objects.filter(
                category="Pārtraukums",
                duration=duration
            ).first()

            # If not, create a new one
            if not custom_break:
                custom_break = Service_Catalogue.objects.create(
                    name=f"Sistēmas Pārtraukums ({duration_minutes} min)",
                    category="Pārtraukums",
                    duration=duration,
                    price=0.00,
                    cost=0.00
                )

            service.service_catalogue = custom_break
            service.save()

    return service


@login_required
def delete_grafik(request, break_id):
    if request.method == 'POST':
        # Use category for more reliable matching
        service = get_object_or_404(Service, id=break_id, service_catalogue__category="Pārtraukums")

        # Check if user has permission to delete this break
        if not request.user.is_staff and (
                not hasattr(request.user, 'therapist') or request.user.therapist != service.therapist):
            messages.error(request, "Jums nav tiesību dzēst šo grafiku")
            return redirect('darba_laiki')

        # Delete the associated visitation (cascade will delete the service)
        visitation = service.visitation
        visitation.delete()

        messages.success(request, "Grafiks veiksmīgi dzēsts")

    return redirect('darba_laiki')


@require_http_methods(["POST"])
def break_client(request):
    try:
        #check if break client exists
        break_client = Client.objects.filter(name="Pārtraukums", surname="").first()

        #if not, create it
        if not break_client:
            break_client = Client.objects.create(
                name="Pārtraukums",
                surname="",
                phone="00000000",
                description="Automātiski izveidots klients pārtraukumiem"
            )

        return JsonResponse({
            'success': True,
            'client_id': break_client.id
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def client_autocomplete(request):
    """API endpoint for client autocomplete suggestions"""
    user = request.user
    print(user.username, user.is_staff, user.is_superuser)
    query = request.GET.get('q', '').strip()
    name_filter = request.GET.get('name', '').strip()
    surname_filter = request.GET.get('surname', '').strip()
    phone_filter = request.GET.get('phone', '').strip()
    show_all = request.GET.get('show_all', '0') == '1'

    if len(query) < 1:
        return JsonResponse({'results': []})

    # Start with all clients except breaks
    clients = Client.objects.exclude(name='Pārtraukums')

    if not show_all and not user.is_staff and not user.is_superuser:
        try:
            therapist = Therapist.objects.get(user=user)
            clients = clients.filter(
                Q(assigned_therapist=therapist) | Q(assigned_extra_therapist=therapist)
            )
        except Therapist.DoesNotExist:
            pass

    # Apply AND filters for already filled fields
    if name_filter:
        clients = clients.filter(name__icontains=name_filter)
    if surname_filter:
        clients = clients.filter(surname__icontains=surname_filter)
    if phone_filter:
        clients = clients.filter(phone__icontains=phone_filter)

    # Apply current search query
    clients = clients.filter(
        Q(name__icontains=query) |
        Q(surname__icontains=query) |
        Q(phone__icontains=query)
    )[:10]

    results = []
    for client in clients:
        results.append({
            'id': client.id,
            'name': client.name,
            'surname': client.surname,
            'phone': client.phone,
            'display': f"{client.name} {client.surname} - {client.phone}",
            'url': reverse('ind_klients_info', args=[client.id]),
        })

    return JsonResponse({'results': results})


@login_required
def live_preview_report(request):
    """Generate live preview of report data with user role restrictions"""
    try:
        # Check if user is both staff and a therapist
        user_is_therapist = False
        user_therapist = None
        try:
            user_therapist = Therapist.objects.get(user=request.user)
            user_is_therapist = True
        except Therapist.DoesNotExist:
            user_is_therapist = False

        # For staff (non-superuser AND non-therapist), we expect a single date
        if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
            single_date_str = request.GET.get('single_date')
            if not single_date_str:
                return JsonResponse({'error': 'Trūkst datuma parametra'}, status=400)

            # Use the same date for start and end
            start_date_str = single_date_str
            end_date_str = single_date_str
            report_view = 'visitation_view'  # Force this view for staff-only users
        else:
            # For superusers, therapists, and regular users, use normal date range
            start_date_str = request.GET.get('start_date')
            end_date_str = request.GET.get('end_date')
            report_view = request.GET.get('report_view')

            if not all([start_date_str, end_date_str, report_view]):
                return JsonResponse({'error': 'Trūkst obligāto parametru'}, status=400)

            # For users who are both staff and therapists, override to therapist view
            if user_is_therapist:
                report_view = 'therapist_view'

        # Check permissions
        if not request.user.is_superuser and report_view in ['admin_view', 'salary_view', 'invoice_clients']:
            return JsonResponse({'error': 'Nav atļaujas šim atskaites tipam'}, status=403)

        # Handle date parsing with multiple possible formats
        try:
            from datetime import datetime, time
            # Try to parse with multiple formats
            formats = ['%Y-%m-%d', '%d.%m.%Y']

            start_date = None
            end_date = None

            for fmt in formats:
                try:
                    start_date = datetime.strptime(start_date_str, fmt).date()
                    end_date = datetime.strptime(end_date_str, fmt).date()
                    break
                except ValueError:
                    continue

            if start_date is None or end_date is None:
                return JsonResponse({
                    'error': f'Nederīgs datuma formāts. Paraugs: YYYY-MM-DD',
                    'provided': f'start={start_date_str}, end={end_date_str}'
                }, status=400)
        except Exception as e:
            return JsonResponse({
                'error': f'Kļūda apstrādājot datumu: {str(e)}',
                'provided': f'start={start_date_str}, end={end_date_str}'
            }, status=400)

        # Format dates for display
        start_date_display = start_date.strftime('%d.%m.%Y')
        end_date_display = end_date.strftime('%d.%m.%Y')

        # For staff users who aren't superusers AND aren't therapists, the date range is just a single day
        if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
            date_range = start_date_display  # Just the single date
        else:
            date_range = f"{start_date_display} - {end_date_display}"

        start_datetime = timezone.make_aware(datetime.combine(start_date, time.min))
        end_datetime = timezone.make_aware(datetime.combine(end_date, time.max))

        # Query services - IMPORTANT: Using only explicitly needed fields
        services = Service.objects.filter(
            date_time__gte=start_datetime,
            date_time__lte=end_datetime
        ).exclude(
            service_catalogue__name='Pārtraukums'
        ).exclude(
            service_catalogue__category='Pārtraukums'
        ).exclude(
            visitation__client__name='Pārtraukums'
        ).select_related(
            'therapist',
            'visitation',
            'visitation__client',
            'service_catalogue',
            'visitation__client__diagnosis'
        ).only(
            'id', 'date_time', 'service_price', 'service_cost',
            'therapist__name', 'therapist__surname', 'therapist__id',
            'visitation__client__name', 'visitation__client__surname',
            'visitation__client__phone', 'visitation__client__id',
            'visitation__status', 'visitation__payment_type',
            'service_catalogue__name', 'service_catalogue__category',
            'visitation__client__diagnosis__name'
        )

        # Filter for non-staff users OR therapist users
        if not request.user.is_staff or user_is_therapist:
            if user_therapist:
                services = services.filter(therapist=user_therapist)
            else:
                services = services.none()

        # Prepare data
        manipulation_mapping = {
            'Fizioterapeita konsultācija': 'K',
            'Ārstnieciskā masāža': 'M',
            'Ārstnieciskā masāža bērniem līdz 16 g.v.': 'M',
            'Ārstnieciskā vingrošana': 'V',
            'TRX nodarbība': 'T',
            'Zīdaiņu vingrošana': 'V',
            'Trenažieri': 'T',
            'Iegurņa pamatnes muskulatūras': 'V'
        }

        data = []
        for service in services:
            try:
                if not service.visitation or not service.visitation.client:
                    continue
                client = service.visitation.client
                category = service.service_catalogue.category
                manipulation_code = manipulation_mapping.get(category, 'V')
                date_formatted = service.date_time.strftime('%d.%m')

                client_data = f"{client.name} {client.surname} - {client.phone}"
                therapist_full_name = f"{service.therapist.name} {service.therapist.surname}" if service.therapist else 'Nav norādīts'

                # Choose the appropriate field based on report type
                amount_field = service.service_price
                if not request.user.is_staff or user_is_therapist or report_view == 'salary_view':
                    amount_field = service.service_cost

                # Ensure values are floats
                cost_value = float(service.service_cost)
                price_value = float(service.service_price)

                data.append({
                    'Fizioteirapeits': therapist_full_name,
                    'Datums': date_formatted,
                    'Manipulācija': manipulation_code,
                    'Ieņēmumi no klienta': cost_value,  # Always use service_cost
                    'Klienta dati': client_data,
                    'Summa, no': price_value,  # Always use service_price
                    'Vizītes status': service.visitation.status,
                    'Apmaksas veids': service.visitation.payment_type,
                    'klienta diagnoze': client.diagnosis.name if client.diagnosis else '',
                    'full_date': service.date_time.strftime('%Y-%m-%d'),
                    'therapist_id': service.therapist.id if service.therapist else 0,
                    'client_id': client.id,
                })
            except Exception as e:
                print(f"Error processing service {service.id}: {e}")
                continue

        if not data:
            return JsonResponse({'success': True, 'sheets': {'Nav datu': [['Nav datu par šo periodu']]}})

        # Generate different views based on selection with the date range
        sheets = {}

        # For staff who aren't superusers AND aren't therapists, show the visitation report
        if request.user.is_staff and not request.user.is_superuser and not user_is_therapist:
            sheets['Vizītu atskaite'] = generate_visitation_preview(data, date_range)
        else:
            # For superusers, therapists, and regular users, use normal report types
            if report_view == 'therapist_view' or user_is_therapist:
                sheets = generate_therapist_preview(data, request.user, user_therapist, date_range)
                sheets['Klienti'] = generate_client_preview(request.user)
            elif report_view == 'admin_view' and request.user.is_superuser:
                sheets = generate_admin_preview(data, date_range)
                sheets['Klienti'] = generate_client_preview(request.user)
            elif report_view == 'salary_view' and request.user.is_superuser:
                sheets = generate_salary_preview(data, date_range)
            elif report_view == 'invoice_clients' and request.user.is_superuser:
                sheets['Klienti ar rēķiniem'] = generate_invoice_client_preview(data, date_range)
            elif report_view == 'visitation_view':
                sheets['Vizītu atskaite'] = generate_visitation_preview(data, date_range)
            else:
                return JsonResponse({'error': 'Nav atļaujas šim atskaites tipam.'}, status=403)

        return JsonResponse({'success': True, 'sheets': sheets})

    except Exception as e:
        print(f"Error in live_preview_report: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': f'Server error: {str(e)}'}, status=500)


def generate_visitation_preview(data, date_str):
    """Generate preview data for simple visitation report including planned visits and status"""
    visitation_table = []
    visitation_table.append([f'Vizītu atskaite ({date_str})'])  # Title
    visitation_table.append([])  # Empty row
    visitation_table.append(['Klients', 'Fizioterapeits', 'Summa, €', 'Apmaksas veids', 'Status'])  # Added status column

    # Only exclude canceled visits, keep planned ones
    visits = [item for item in data if item['Vizītes status'].lower() != 'atcelts']

    if not visits:
        visitation_table.append(["Nav atrasti vizītes.", "", "", "", ""])  # Updated empty row
        return visitation_table

    # Add data rows
    total_amount = 0.0

    for item in visits:
        client_name = item['Klienta dati'].split(' - ')[0] if ' - ' in item['Klienta dati'] else item['Klienta dati']
        amount = float(item['Summa, no'])

        visitation_table.append([
            client_name,
            item['Fizioteirapeits'],
            round(amount, 2),
            item['Apmaksas veids'],
            item['Vizītes status']  # Added status
        ])

        total_amount += amount

    # Add total row
    visitation_table.append(['Kopā', '', round(total_amount, 2), '', ''])  # Updated total row

    return visitation_table

def generate_invoice_client_preview(data, date_range):
    """Generate preview data for invoice clients report"""
    invoice_table = []
    invoice_table.append([f'Klienti ar rēķiniem ({date_range})'])  # Title
    invoice_table.append([])  # Empty row
    invoice_table.append(['Klients', 'Tālrunis', 'Pakalpojumu skaits', 'Kopējā summa, €'])

    # Print unique payment types for debugging
    payment_types = set(item['Apmaksas veids'] for item in data)
    print(f"Debug - Unique payment types found: {payment_types}")

    # More flexible matching - look for 'rēķin' substring instead of exact match
    invoice_data = [item for item in data if 'check' in item['Apmaksas veids'].lower()]

    print(f"Debug - Found {len(invoice_data)} items with invoice payment type")

    if not invoice_data:
        invoice_table.append(["Nav atrasti klienti ar rēķiniem.", "", "", ""])
        return invoice_table

    # Group by client and calculate metrics
    import pandas as pd
    from collections import defaultdict

    client_data = defaultdict(lambda: {
        'name': '',
        'phone': '',
        'service_count': 0,
        'total_amount': 0.0
    })

    for item in invoice_data:
        client_id = item['client_id']
        client_parts = item['Klienta dati'].split(' - ')
        client_name = client_parts[0]
        client_phone = client_parts[1] if len(client_parts) > 1 else ''

        price = float(item['Summa, no'])

        client_data[client_id]['name'] = client_name
        client_data[client_id]['phone'] = client_phone
        client_data[client_id]['service_count'] += 1
        client_data[client_id]['total_amount'] += price

    # Sort clients by total amount (highest first)
    sorted_clients = sorted(client_data.items(), key=lambda x: x[1]['total_amount'], reverse=True)

    # Add data rows
    total_services = 0
    total_amount = 0.0

    for client_id, data in sorted_clients:
        invoice_table.append([
            data['name'],
            data['phone'],
            data['service_count'],
            round(data['total_amount'], 2)  # Round to 2 decimal places
        ])

        total_services += data['service_count']
        total_amount += data['total_amount']

    # Add total row
    invoice_table.append(['Kopā', '', total_services, round(total_amount, 2)])

    return invoice_table

def generate_client_preview(user):
    """Generate client list preview data with optimized visitation counting"""
    client_table = []
    client_table.append(['Klientu saraksts'])  # Title
    client_table.append([])  # Empty row
    client_table.append(
        ['Vārds, Uzvārds', 'Tālrunis', 'Diagnoze', 'Piešķirtais terapeits', 'Papildu terapeits', 'Kopā vizītes'])

    # Get clients based on user role
    if user.is_staff:
        clients = Client.objects.all().order_by('surname', 'name')
    else:
        try:
            therapist = Therapist.objects.get(user=user)
            clients = Client.objects.filter(
                Q(assigned_therapist=therapist) |
                Q(assigned_extra_therapist=therapist)
            ).order_by('surname', 'name')
        except Therapist.DoesNotExist:
            clients = Client.objects.none()

    # Get all client IDs
    client_ids = [c.id for c in clients if c.name != 'Pārtraukums']

    # Use annotate to efficiently get visitation counts for all clients at once
    from django.db.models import Count
    client_visits = {}

    if client_ids:
        # Get counts for all clients in one query
        visit_counts = Client.objects.filter(
            id__in=client_ids
        ).annotate(
            visit_count=Count('visitation')
        ).values('id', 'visit_count')

        # Create a lookup dictionary
        for item in visit_counts:
            client_visits[item['id']] = item['visit_count']

    # Add client data rows
    for client in clients:
        if client.name == 'Pārtraukums':
            continue

        client_table.append([
            f"{client.name} {client.surname}",
            client.phone or "-",
            client.diagnosis.name if client.diagnosis else "-",
            f"{client.assigned_therapist.name} {client.assigned_therapist.surname}" if client.assigned_therapist else "-",
            f"{client.assigned_extra_therapist.name} {client.assigned_extra_therapist.surname}" if client.assigned_extra_therapist else "-",
            client_visits.get(client.id, 0)  # Get count from the lookup dictionary
        ])

    if len(client_table) <= 3:  # Only headers, no data
        client_table.append(["Nav atrasti klienti.", "", "", "", "", ""])

    return client_table

def generate_therapist_preview(data, user, user_therapist, date_range):
    """Generate therapist view preview tables with updated filtering for empty rows"""
    sheets = {}

    # Filter out canceled and planned visitations for most sheets
    filtered_data = [item for item in data if item['Vizītes status'] not in ['atcelts', 'ieplānots']]

    # For Mana alga: exclude planned, keep canceled for display
    with_canceled_data = [item for item in data if item['Vizītes status'] != 'ieplānots']

    # 1. Main therapist summary (using filtered data)
    if user.is_staff:
        first_sheet_therapists = Therapist.objects.all()
    else:
        if user_therapist:
            first_sheet_therapists = Therapist.objects.filter(id=user_therapist.id)
        else:
            first_sheet_therapists = Therapist.objects.none()

    # Convert data to a simple format for processing (for summary/client sheets)
    df_data = {}
    for item in filtered_data:
        key = (item['Fizioteirapeits'], item['Datums'], item['Manipulācija'])
        if key not in df_data:
            df_data[key] = 0.0
        df_data[key] += float(item['Ieņēmumi no klienta'])
        # Round after addition
        df_data[key] = round(df_data[key], 2)

    dates = sorted(list(set(item['Datums'] for item in filtered_data)))
    manip_types = ['K', 'M', 'T', 'V']

    therapist_summary = []
    therapist_summary.append([f'Terapeitu atskaite ({date_range})'])  # Add title with date range
    therapist_summary.append([])  # Empty row
    therapist_summary.append(
        ['Fizioterapeits', 'Datums'] + [m + ', €' for m in manip_types] + ['Kopā, €'])  # Added € and changed to "Kopā"

    grand_totals = {manip: 0.0 for manip in manip_types}
    grand_totals['Grand Total'] = 0.0

    for therapist in first_sheet_therapists:
        therapist_full_name = f"{therapist.name} {therapist.surname}"

        for date in dates:
            # Check if there's any non-zero data for this therapist on this date
            has_data = False
            row_total = 0.0
            for manip in manip_types:
                key = (therapist_full_name, date, manip)
                value = round(float(df_data.get(key, 0.0)), 2)  # Round to 2 decimals
                if value > 0:
                    has_data = True
                    row_total += value

            # Skip this row if there's no data and we're in staff view
            if not has_data and user.is_staff:
                continue

            row = [therapist_full_name, date]
            row_total = 0.0  # Reset for accurate calculation

            for manip in manip_types:
                key = (therapist_full_name, date, manip)
                value = round(float(df_data.get(key, 0.0)), 2)  # Round to 2 decimals
                row.append(value)
                grand_totals[manip] += value
                row_total += value

            row_total = round(row_total, 2)  # Round row total
            row.append(row_total)
            therapist_summary.append(row)

    # Round grand totals
    for manip in grand_totals:
        grand_totals[manip] = round(grand_totals[manip], 2)

    grand_row = ['Kopā', ''] + [grand_totals[manip] for manip in manip_types] + [grand_totals['Grand Total']]
    therapist_summary.append(grand_row)
    sheets['Terapeitu atskaite'] = therapist_summary

    # 2. Client report (using filtered data)
    if filtered_data:
        client_summary = []
        client_summary.append([f'Klientu atskaite ({date_range})'])  # Add title with date range
        client_summary.append([])  # Empty row
        client_summary.append(['Klienta dati', 'Datums'] + [m + ', €' for m in manip_types] + [
            'Kopā, €'])  # Added € and changed to "Kopā"

        client_data = {}
        for item in filtered_data:
            key = (item['Klienta dati'], item['Datums'], item['Manipulācija'])
            if key not in client_data:
                client_data[key] = 0.0
            client_data[key] += float(item['Ieņēmumi no klienta'])
            # Round after addition
            client_data[key] = round(client_data[key], 2)

        client_dates = sorted(list(set((key[0], key[1]) for key in client_data.keys())))

        for client, date in client_dates:
            row = [client, date]
            row_total = 0.0
            for manip in manip_types:
                key = (client, date, manip)
                value = round(float(client_data.get(key, 0.0)), 2)  # Round to 2 decimals
                row.append(value)
                row_total += value

            row_total = round(row_total, 2)  # Round row total
            row.append(row_total)
            client_summary.append(row)

        sheets['Klientu atskaite'] = client_summary

    # 3. "Mana alga" - show canceled with "atcelts", don't include in calculations
    if not user.is_staff and user_therapist:
        therapist_full_name = f"{user_therapist.name} {user_therapist.surname}"
        therapist_data = [item for item in with_canceled_data if item['Fizioteirapeits'] == therapist_full_name]

        if therapist_data:
            salary_summary = []
            salary_summary.append(
                [f'Algas atskaite - {therapist_full_name} ({date_range})'])  # Add title with date range
            salary_summary.append([])  # Empty row

            # Use capitalized status names
            all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']
            lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']  # For matching with data

            salary_summary.append(['Datums', 'Klienta dati', 'Atcelts, €', 'Apmaksāts, €', 'Izpildīts, €',
                                   'Kopā, €'])  # Capitalized and added €

            grand_totals = {status: 0.0 for status in all_statuses}
            grand_totals['Grand Total'] = 0.0

            # Sort by date for better display
            import datetime
            # Convert string dates like "12.08" to proper datetime objects
            for item in therapist_data:
                try:
                    # Add the current year for sorting (just for preview)
                    current_year = datetime.datetime.now().year
                    date_parts = item['Datums'].split('.')
                    if len(date_parts) == 2:
                        item['sort_date'] = datetime.datetime(current_year, int(date_parts[1]), int(date_parts[0]))
                    else:
                        item['sort_date'] = datetime.datetime.now()  # Fallback
                except:
                    item['sort_date'] = datetime.datetime.now()  # Fallback

            # Sort by this temporary date field
            therapist_data = sorted(therapist_data, key=lambda x: x['sort_date'])

            for item in therapist_data:
                if item['Vizītes status'] == 'atcelts':
                    # For canceled visits, show "Atcelts" in all columns (capitalized)
                    row = [item['Datums'], item['Klienta dati'], "Atcelts", "Atcelts", "Atcelts", ""]
                else:
                    row = [item['Datums'], item['Klienta dati']]
                    row_total = 0.0
                    for i, status in enumerate(all_statuses):
                        # Match lowercase status from data with capitalized column
                        val = float(item['Ieņēmumi no klienta']) if item['Vizītes status'] == lowercase_statuses[i] else 0.0
                        val = round(val, 2)  # Round to 2 decimals
                        row.append(val)
                        row_total += val
                        grand_totals[status] += val

                    row_total = round(row_total, 2)  # Round row total
                    row.append(row_total)
                    grand_totals['Grand Total'] += row_total
                salary_summary.append(row)

            # Round grand totals
            for status in grand_totals:
                grand_totals[status] = round(grand_totals[status], 2)

            # Grand total row
            grand_row = ['Kopā', ''] + [grand_totals[status] for status in all_statuses] + [grand_totals['Grand Total']]
            salary_summary.append(grand_row)
            sheets['Mana alga'] = salary_summary

    return sheets


def generate_admin_preview(data, date_range):
    """Generate admin view preview tables with float values and using cost field"""
    sheets = {}

    # Filter out canceled and planned visitations
    filtered_data = [item for item in data if item['Vizītes status'] not in ['atcelts', 'ieplānots']]

    # Convert all monetary values to float
    for item in filtered_data:
        item['Ieņēmumi no klienta'] = round(float(item['Ieņēmumi no klienta']), 2)
        item['Summa, no'] = round(float(item['Summa, no']), 2)

    # Table 1: Therapist statistics
    all_therapists = Therapist.objects.all()
    therapist_stats = []
    therapist_stats.append([f'Fizioterapeitu statistika ({date_range})'])  # Add title with date range
    therapist_stats.append([])  # Empty row
    therapist_stats.append(['Fizioterapeits', 'Ienākumi, €', 'Klientu skaits'])  # Added € symbol

    total_cost = 0.0
    total_clients = 0

    # Group data by therapist
    therapist_data = {}
    for item in filtered_data:
        therapist = item['Fizioteirapeits']
        if therapist not in therapist_data:
            therapist_data[therapist] = {'cost': 0.0, 'clients': set()}
        # Use Summa, no (cost) instead of Ieņēmumi no klienta (price)
        therapist_data[therapist]['cost'] += float(item['Summa, no'])  # Use cost field
        therapist_data[therapist]['clients'].add(item['Klienta dati'])

    for therapist in all_therapists:
        therapist_full_name = f"{therapist.name} {therapist.surname}"

        if therapist_full_name in therapist_data:
            cost_sum = round(float(therapist_data[therapist_full_name]['cost']), 2)  # Round to 2 decimals
            client_count = len(therapist_data[therapist_full_name]['clients'])
        else:
            cost_sum = 0.0
            client_count = 0

        therapist_stats.append([therapist_full_name, cost_sum, client_count])
        total_cost += cost_sum
        total_clients += client_count

    total_cost = round(total_cost, 2)  # Round total
    therapist_stats.append(['Kopā', total_cost, total_clients])  # Changed from "Grand Total" to "Kopā"
    sheets['Terapeitu statistika'] = therapist_stats

    # Table 2: Service statistics by date
    # Format dates to dd.mm.yyyy format
    for item in filtered_data:
        try:
            date_obj = datetime.strptime(item['full_date'], '%Y-%m-%d')
            item['formatted_date'] = date_obj.strftime('%d.%m.%Y')
        except:
            item['formatted_date'] = item['full_date']

    # Get unique dates in the Excel format
    dates = sorted(list(set(item['formatted_date'] for item in filtered_data)))
    manip_types = ['K', 'M', 'T', 'V']

    service_stats = []
    service_stats.append([f'Pakalpojumu statistika pa datumiem ({date_range})'])  # Add title with date range
    service_stats.append([])  # Empty row
    service_stats.append(['Datums'] + [m + ', €' for m in manip_types] + ['Kopā, €'])  # Added € and changed to "Kopā"

    # Group data by formatted date and manipulation type
    date_manip_data = {}
    for item in filtered_data:
        key = (item['formatted_date'], item['Manipulācija'])
        if key not in date_manip_data:
            date_manip_data[key] = 0.0
        # Use Summa, no (cost) instead of Ieņēmumi no klienta (price)
        date_manip_data[key] += float(item['Summa, no'])  # Use cost field
        # Round after addition
        date_manip_data[key] = round(date_manip_data[key], 2)

    grand_totals = {manip: 0.0 for manip in manip_types}
    grand_totals['Grand Total'] = 0.0

    for date in dates:
        row = [date]
        row_total = 0.0

        for manip in manip_types:
            key = (date, manip)
            value = round(float(date_manip_data.get(key, 0.0)), 2)  # Round to 2 decimals
            row.append(value)
            grand_totals[manip] += value
            row_total += value

        row_total = round(row_total, 2)  # Round row total
        row.append(row_total)
        grand_totals['Grand Total'] += row_total
        service_stats.append(row)

    # Round grand totals
    for manip in grand_totals:
        grand_totals[manip] = round(grand_totals[manip], 2)

    # Add grand total row
    grand_row = ['Kopā'] + [grand_totals[manip] for manip in manip_types] + [grand_totals['Grand Total']]  # Changed from "Grand Total" to "Kopā"
    service_stats.append(grand_row)

    sheets['Pakalpojumu statistika'] = service_stats

    return sheets


def generate_salary_preview(data, date_range):
    """Generate admin salary preview tables with float values"""
    sheets = {}

    all_therapists = Therapist.objects.all()
    all_statuses = ['Atcelts', 'Apmaksāts', 'Izpildīts']  # Capitalized status names
    lowercase_statuses = ['atcelts', 'apmaksāts', 'izpildīts']  # For matching with data

    # Filter out both canceled and planned visitations entirely
    filtered_data = [item for item in data if item['Vizītes status'] not in ['atcelts', 'ieplānots']]

    # Convert all monetary values to float and round to 2 decimal places
    for item in filtered_data:
        item['Ieņēmumi no klienta'] = round(float(item['Ieņēmumi no klienta']), 2)
        item['Summa, no'] = round(float(item['Summa, no']), 2)

    # If no data after filtering, return empty sheets
    if not filtered_data:
        sheets['Algu kopsavilkums'] = [
            [f'Atlīdzība par izpildītām vizītēm – kopsavilkums ({date_range})'],
            [],
            ['Fizioterapeits', 'Atcelts, €', 'Apmaksāts, €', 'Izpildīts, €', 'Kopā, €'],
            ['Kopā', 0.0, 0.0, 0.0, 0.0]
        ]
        sheets['Ienākumu kopsavilkums'] = [  # Add empty income summary sheet
            [f'Ienākumi no izpildītām vizītēm – kopsavilkums ({date_range})'],
            [],
            ['Fizioterapeits', 'Atcelts, €', 'Apmaksāts, €', 'Izpildīts, €', 'Kopā, €'],
            ['Kopā', 0.0, 0.0, 0.0, 0.0]
        ]
        sheets['Detalizēta algu atskaite'] = [
            [f'Atlīdzība par izpildītām vizītēm – izvērsts ({date_range})'],
            [],
            ['Fizioterapeits', 'Datums', 'Klienta dati', 'Atcelts, €', 'Apmaksāts, €', 'Izpildīts, €', 'Kopā, €']
        ]
        return sheets

    # 1. Algu kopsavilkums (Salary Summary) - uses cost values
    salary_summary = []
    salary_summary.append(
        [f'Atlīdzība par izpildītām vizītēm – kopsavilkums ({date_range})'])  # Add title with date range
    salary_summary.append([])  # Empty row
    salary_summary.append(
        ['Fizioterapeits'] + [s + ', €' for s in all_statuses] + ['Kopā, €'])  # Added € and changed to "Kopā"

    # Group data by therapist and status (only valid visits) - using costs
    therapist_status_data = {}
    for item in filtered_data:
        therapist = item['Fizioteirapeits']
        status = item['Vizītes status']
        if therapist not in therapist_status_data:
            therapist_status_data[therapist] = {s: 0.0 for s in all_statuses}
            therapist_status_data[therapist]['total'] = 0.0

        # Map lowercase status to capitalized status for indexing
        status_idx = lowercase_statuses.index(status)
        capitalized_status = all_statuses[status_idx]

        therapist_status_data[therapist][capitalized_status] += float(item['Ieņēmumi no klienta'])  # Use cost
        # Round after addition
        therapist_status_data[therapist][capitalized_status] = round(
            therapist_status_data[therapist][capitalized_status], 2)
        therapist_status_data[therapist]['total'] += float(item['Ieņēmumi no klienta'])  # Use cost
        # Round after addition
        therapist_status_data[therapist]['total'] = round(therapist_status_data[therapist]['total'], 2)

    grand_total_data = {status: 0.0 for status in all_statuses}
    grand_total_data['Grand Total'] = 0.0

    for therapist in all_therapists:
        therapist_full_name = f"{therapist.name} {therapist.surname}"

        # Only include therapists with valid data
        if therapist_full_name in therapist_status_data:
            row = [therapist_full_name]

            # Add the status amounts
            row_total = 0.0
            for status in all_statuses:
                val = round(float(therapist_status_data.get(therapist_full_name, {}).get(status, 0.0)),
                            2)  # Round to 2 decimals
                row.append(val)
                grand_total_data[status] += val
                row_total += val

            row_total = round(row_total, 2)  # Round row total
            row.append(row_total)
            grand_total_data['Grand Total'] += row_total

            salary_summary.append(row)

    # Round grand totals
    for status in grand_total_data:
        grand_total_data[status] = round(grand_total_data[status], 2)

    # Grand total row
    grand_row = ['Kopā'] + [grand_total_data[status] for status in all_statuses] + [
        grand_total_data['Grand Total']]  # Changed from "Grand Total" to "Kopā"
    salary_summary.append(grand_row)

    sheets['Algu kopsavilkums'] = salary_summary

    # NEW: 2. Ienākumu kopsavilkums (Income Summary) - uses price values
    income_summary = []
    income_summary.append(
        [f'Ienākumi no izpildītām vizītēm – kopsavilkums ({date_range})'])  # Add title with date range
    income_summary.append([])  # Empty row
    income_summary.append(
        ['Fizioterapeits'] + [s + ', €' for s in all_statuses] + ['Kopā, €'])  # Added € and changed to "Kopā"

    # Group data by therapist and status (only valid visits) - using prices
    therapist_status_price_data = {}
    for item in filtered_data:
        therapist = item['Fizioteirapeits']
        status = item['Vizītes status']
        if therapist not in therapist_status_price_data:
            therapist_status_price_data[therapist] = {s: 0.0 for s in all_statuses}
            therapist_status_price_data[therapist]['total'] = 0.0

        # Map lowercase status to capitalized status for indexing
        status_idx = lowercase_statuses.index(status)
        capitalized_status = all_statuses[status_idx]

        therapist_status_price_data[therapist][capitalized_status] += float(item['Summa, no'])  # Use price
        # Round after addition
        therapist_status_price_data[therapist][capitalized_status] = round(
            therapist_status_price_data[therapist][capitalized_status], 2)
        therapist_status_price_data[therapist]['total'] += float(item['Summa, no'])  # Use price
        # Round after addition
        therapist_status_price_data[therapist]['total'] = round(therapist_status_price_data[therapist]['total'], 2)

    grand_total_price_data = {status: 0.0 for status in all_statuses}
    grand_total_price_data['Grand Total'] = 0.0

    for therapist in all_therapists:
        therapist_full_name = f"{therapist.name} {therapist.surname}"

        # Only include therapists with valid data
        if therapist_full_name in therapist_status_price_data:
            row = [therapist_full_name]

            # Add the status amounts
            row_total = 0.0
            for status in all_statuses:
                val = round(float(therapist_status_price_data.get(therapist_full_name, {}).get(status, 0.0)),
                            2)  # Round to 2 decimals
                row.append(val)
                grand_total_price_data[status] += val
                row_total += val

            row_total = round(row_total, 2)  # Round row total
            row.append(row_total)
            grand_total_price_data['Grand Total'] += row_total

            income_summary.append(row)

    # Round grand totals
    for status in grand_total_price_data:
        grand_total_price_data[status] = round(grand_total_price_data[status], 2)

    # Grand total row
    grand_row = ['Kopā'] + [grand_total_price_data[status] for status in all_statuses] + [
        grand_total_price_data['Grand Total']]
    income_summary.append(grand_row)

    sheets['Ienākumu kopsavilkums'] = income_summary

    # 3. Detailed salary report - only include valid visits
    salary_detail = []
    salary_detail.append([f'Atlīdzība par izpildītām vizītēm – izvērsts ({date_range})'])  # Add title with date range
    salary_detail.append([])  # Empty row
    salary_detail.append(
        ['Fizioterapeits', 'Datums', 'Klienta dati', 'Atcelts, €', 'Apmaksāts, €', 'Izpildīts, €',
         'Kopā, €'])  # Capitalized and added €

    # Sort data by therapist, date and client
    import datetime
    for item in filtered_data:
        try:
            # Add the current year for sorting (just for preview)
            current_year = datetime.datetime.now().year
            date_parts = item['Datums'].split('.')
            if len(date_parts) == 2:
                item['sort_date'] = datetime.datetime(current_year, int(date_parts[1]), int(date_parts[0]))
            else:
                item['sort_date'] = datetime.datetime.now()  # Fallback
        except:
            item['sort_date'] = datetime.datetime.now()  # Fallback

    sorted_data = sorted(filtered_data,
                         key=lambda x: (x['Fizioteirapeits'], x.get('sort_date', x['Datums']), x['Klienta dati']))

    for item in sorted_data:
        row = [item['Fizioteirapeits'], item['Datums'], item['Klienta dati']]
        vals = []
        row_total = 0.0
        for i, status in enumerate(all_statuses):
            # Match lowercase status from data with capitalized column
            val = float(item['Ieņēmumi no klienta']) if item['Vizītes status'] == lowercase_statuses[i] else 0.0
            val = round(val, 2)  # Round to 2 decimals
            vals.append(val)
            row_total += val

        row_total = round(row_total, 2)  # Round row total
        row += vals + [row_total]
        salary_detail.append(row)

    sheets['Detalizēta algu atskaite'] = salary_detail

    return sheets

@login_required
def client_last_visitation(request, client_id):
    try:
        client = Client.objects.get(pk=client_id)
        last_visitation = Visitation.objects.filter(client=client).order_by('-id').first()
        if not last_visitation:
            return JsonResponse({'services': []})

        services = last_visitation.service_set.all().order_by('id')
        service_data = []
        for s in services:
            # --- Add duration ---
            duration_val = ""
            if s.service_catalogue and hasattr(s.service_catalogue, "duration"):
                duration_val = str(s.service_catalogue.duration)
            service_data.append({
                'service_catalogue': s.service_catalogue.id,
                'therapist': s.therapist.id if s.therapist else '',
                'service_price': str(s.service_price) if s.service_price else '',
                'service_cost': str(s.service_cost) if s.service_cost else '',
                'duration': duration_val,
                # 'date_time': s.date_time.isoformat() if s.date_time else '',  # do NOT send datetime for autofill
            })
        return JsonResponse({'services': service_data})
    except Client.DoesNotExist:
        return JsonResponse({'services': []})


@login_required
def therapist_services_json(request, pk):
    try:
        therapist = Therapist.objects.get(pk=pk)
        services = Service_Catalogue.objects.filter(
            assigned_therapists=therapist
        ).exclude(name__icontains='Pārtraukums')

        return JsonResponse({
            'services': [
                {'id': s.id, 'name': f"{s.category} {s.name}"}
                for s in services
            ]
        })
    except Therapist.DoesNotExist:
        return JsonResponse({'services': []})


@login_required
def all_services_json(request):
    """Return all available services (excluding breaks)"""
    services = Service_Catalogue.objects.exclude(
        name__icontains='Pārtraukums'
    ).exclude(
        category__icontains='Pārtraukums'
    )

    return JsonResponse({
        'services': [
            {'id': s.id, 'name': f"{s.category} {s.name}"}
            for s in services
        ]
    })


@login_required
def all_therapists_json(request):
    """Return all active therapists"""
    therapists = Therapist.objects.filter(active=True)

    return JsonResponse({
        'therapists': [
            {'id': t.id, 'name': f"{t.name} {t.surname}, {t.phone}"}
            for t in therapists
        ]
    })


@login_required
def service_therapists_json(request, pk):
    """Return therapists assigned to a specific service"""
    try:
        service = Service_Catalogue.objects.get(pk=pk)
        therapists = service.assigned_therapists.filter(active=True)

        return JsonResponse({
            'therapists': [
                {'id': t.id, 'name': f"{t.name} {t.surname}"}
                for t in therapists
            ]
        })
    except Service_Catalogue.DoesNotExist:
        return JsonResponse({'therapists': []})


def check_room_availability(request):
    if request.method == 'POST':
        try:
            import json
            from datetime import datetime, timedelta
            from django.utils import timezone
            from django.db.models import Q

            data = json.loads(request.body)
            date_time_str = data.get('date_time')
            service_ids = data.get('service_ids', [])
            visitation_id = data.get('visitation_id')

            # Parse datetime
            try:
                try:
                    naive_date_time = datetime.strptime(date_time_str, '%Y-%m-%dT%H:%M')
                except ValueError:
                    try:
                        naive_date_time = datetime.strptime(date_time_str, '%Y-%m-%d %H:%M')
                    except ValueError:
                        naive_date_time = datetime.strptime(date_time_str, '%Y-%m-%d %H:%M:%S')
                date_time = timezone.make_aware(naive_date_time)
            except Exception as e:
                return JsonResponse({'success': False, 'message': f'Invalid date format: {str(e)}'})

            # Get all services being booked (for multi-service visit)
            from .models import Service, Service_Catalogue

            services = Service_Catalogue.objects.filter(id__in=service_ids)

            room_types = {
                'small_room': 5,
                'big_room': 18,
                # 'no_room': None,  # unlimited, not counted
            }
            room_counts = {key: 0 for key in room_types.keys()}
            warning_needed = False
            warnings = []

            # Find durations for new services (to determine time window)
            durations = [service.duration for service in services if service.duration]
            # Use the longest duration in the batch
            max_duration = max(durations) if durations else timedelta(minutes=60)
            start_time = date_time
            end_time = date_time + max_duration

            # For each room type, count overlapping services
            for room, limit in room_types.items():
                overlapping_services_query = (
                    Q(service_catalogue__room_choice=room) &
                    (
                        Q(date_time__gte=start_time, date_time__lt=end_time) |
                        Q(date_time__lt=start_time, date_time__gte=start_time - timedelta(minutes=60))
                    )
                )
                overlapping_services = Service.objects.filter(
                    overlapping_services_query
                ).exclude(
                    visitation__status='atcelts'
                )
                if visitation_id:
                    overlapping_services = overlapping_services.exclude(visitation_id=visitation_id)
                # Only count unique visitations in the time slot for this room
                unique_visitation_ids = set()
                for service in overlapping_services:
                    service_start = service.date_time
                    service_end = service_start + service.service_catalogue.duration
                    if (service_start >= end_time) or (service_end <= start_time):
                        continue
                    unique_visitation_ids.add(service.visitation_id)
                room_counts[room] = len(unique_visitation_ids)

            # Check if adding the new service(s) would reach or exceed the room limit
            # For each selected service, check its room
            for service in services:
                room = service.room_choice
                limit = room_types.get(room)
                if limit:
                    # If adding this service would reach/exceed the limit
                    if room_counts[room] >= limit:
                        warning_needed = True
                        warnings.append(f"Uzmanību! Šajā laikā jau ir rezervētas {room_counts[room]} vizītes šai telpai(telpā ir {limit} vietas).")

            result = {
                'success': True,
                'room_counts': room_counts,
                'warning_needed': warning_needed,
                'warnings': warnings,
            }
            return JsonResponse(result)
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    return JsonResponse({'success': False, 'message': 'Only POST method allowed'})

@require_http_methods(["POST"])
def services_info(request):
    """Get information about multiple services"""
    try:
        data = json.loads(request.body)
        service_ids = data.get('service_ids', [])

        if not service_ids:
            return JsonResponse({'success': False, 'message': 'No service IDs provided'})

        services = Service_Catalogue.objects.filter(id__in=service_ids)

        services_data = []
        for service in services:
            services_data.append({
                'id': service.id,
                'name': service.name,
            })

        return JsonResponse({
            'success': True,
            'services': services_data
        })
    except Exception as e:
        print(f"Error in services_info: {str(e)}")
        return JsonResponse({'success': False, 'message': str(e)})