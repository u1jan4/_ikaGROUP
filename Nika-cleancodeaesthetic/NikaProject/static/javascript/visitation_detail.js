function formatTime(time) {
    const [hours, minutes, seconds] = time.split(':').map(Number);
    let result = '';

    //stundas
    if (hours > 0) {
        if (hours === 1) {
            result += '1 stunda';
        } else {
            result += `${hours} stundas`;
        }
    }
    //minūtes
    if (minutes > 0) {
        if (hours > 0) result += ' ';
        if (minutes === 1) {
            result += '1 minūte';
        } else {
            result += `${minutes} minūtes`;
        }
    }

    //sekundes
    if (hours === 0 && minutes === 0 && seconds > 0) {
        if (seconds === 1) {
            result += '1 sekunde';
        } else {
            result += `${seconds} sekundes`;
        }
    }

    //nekas
    if (hours === 0 && minutes === 0 && seconds === 0) {
        result = '0 sekundes';
    }

    return result.trim();
}

// --- ROOM AVAILABILITY CHECK LOGIC ---
async function performRoomAvailabilityCheck() {
    // Create or find the warning alert box (reuse if exists)
    let warningElement = document.getElementById('room-availability-warning');
    let messageElement = document.getElementById('warning-message');
    if (!warningElement) {
        warningElement = document.createElement('div');
        warningElement.id = 'room-availability-warning';
        warningElement.className = 'alert alert-warning';
        warningElement.style.display = 'none';
        messageElement = document.createElement('span');
        messageElement.id = 'warning-message';
        warningElement.appendChild(messageElement);
        // Insert above the submit button or at the top of the form
        const form = document.getElementById('visitation-form');
        if (form) {
            form.insertBefore(warningElement, form.firstChild);
        }
    }

    // Hide any existing warning first
    warningElement.style.display = 'none';
    messageElement.innerHTML = '';

    // Get all service rows and collect service IDs and first found datetime
    const rows = document.querySelectorAll('tr.service-form-row');
    const serviceIds = [];
    let dateTimeToCheck = null;

    rows.forEach(row => {
        const serviceField = row.querySelector('[name$="-service_catalogue"]');
        const dateTimeField = row.querySelector('[name$="-date_time"]');
        if (serviceField && serviceField.value) {
            serviceIds.push(serviceField.value);
            if (!dateTimeToCheck && dateTimeField && dateTimeField.value) {
                dateTimeToCheck = dateTimeField.value;
            }
        }
    });

    if (serviceIds.length === 0 || !dateTimeToCheck) return;

    // Get the visitation ID (always present on edit view)
    const visitationIdField = document.querySelector('input[name="visitation_id"]');
    const visitationId = visitationIdField ? visitationIdField.value : null;

    try {
        const response = await fetch('/api/check-room-availability/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value
            },
            body: JSON.stringify({
                date_time: dateTimeToCheck,
                service_ids: serviceIds,
                visitation_id: visitationId
            })
        });

        const data = await response.json();

        warningElement.style.display = 'none';
        messageElement.innerHTML = '';

        if (data.success && data.warning_needed && data.warnings && data.warnings.length > 0) {
            messageElement.innerHTML = data.warnings.map(w => `<div>${w}</div>`).join('');
            warningElement.style.display = 'block';
        }
    } catch (error) {
        console.error('Error checking room availability:', error);
    }
}

document.addEventListener('DOMContentLoaded', function () {
    const config = JSON.parse(document.getElementById('visitation-detail-config').textContent);
    const isStaff = config.isStaff;
    const userTherapistId = config.userTherapistId;
    const isBreak = config.isBreak;

    const header = document.getElementById('header');
    if (isBreak) {
        document.title = "Pārtraukuma detaļas";
        document.querySelectorAll('input[name$="-duration"]').forEach(function(input){
          if (input.value && /^\d{1,2}:\d{2}(:\d{2})?$/.test(input.value)) {
            input.value = formatTime(input.value);
          }
          input.disabled = true;
        });
        if (header) header.innerHTML = 'Pārtraukuma detaļas';
        document.querySelectorAll('#visitation-form input, #visitation-form select, #visitation-form textarea, #visitation-form button:not(.btn-secondary)').forEach(element => {
            element.setAttribute('disabled', 'disabled');
        });
        document.querySelectorAll('#visitation-form .form-control, #visitation-form select, #visitation-form textarea').forEach(control => {
            control.classList.add('bg-light');
            control.style.cursor = 'not-allowed';
        });
        document.querySelectorAll('#visitation-form input[type="hidden"]').forEach(field => {
            field.setAttribute('disabled', 'disabled');
        });
        const form = document.getElementById('visitation-form');
        form.addEventListener('submit', function(event) {
            event.preventDefault();
            alert('Pārtraukumu detaļas nevar tikt mainītas šajā skatā.');
            return false;
        });
        form.onsubmit = function() { return false; };
        const csrfToken = document.querySelector('input[name="csrfmiddlewaretoken"]');
        if (csrfToken) {
            csrfToken.disabled = true;
        }

        // REMOVED: Red button creation code
        const submitButton = document.querySelector('button[type="submit"]');
        if (submitButton) {
            // Simply hide the button instead of replacing it with a return button
            submitButton.style.display = 'none';
        }
    } else {
        document.title = "Vizītes rediģēšana";
        if (header) header.innerHTML = 'Vizītes rediģēšana ';
        document.querySelectorAll('#visitation-form input, #visitation-form select, #visitation-form textarea, #visitation-form button:not(.btn-secondary)').forEach(element => {
            element.removeAttribute('disabled');
        });
    }

    // Function to load all services - used when no therapist is selected
    function loadAllServices(serviceSelect) {
        fetch('/api/all-services/')
            .then(response => response.json())
            .then(data => {
                // Save current selection
                const currentServiceId = serviceSelect.value;

                // Clear and rebuild dropdown
                serviceSelect.innerHTML = '';

                // Add empty option
                const emptyOption = document.createElement('option');
                emptyOption.value = '';
                emptyOption.text = 'Izvēlēties pakalpojumu';
                serviceSelect.appendChild(emptyOption);

                // Add all services
                data.services.forEach(function(service) {
                    const option = document.createElement('option');
                    option.value = service.id;
                    option.text = service.name;
                    serviceSelect.appendChild(option);
                });

                // Try to restore previous selection if still available
                if ([...serviceSelect.options].some(opt => opt.value === currentServiceId)) {
                    serviceSelect.value = currentServiceId;
                }
            })
            .catch(error => {
                console.error('Error fetching all services:', error);
            });
    }

    // 3. Make client field readonly: for <select> use disabled + hidden, for <input> use readonly
    const clientSelect = document.querySelector('#visitation-form select[name="client"]');
    if (clientSelect) {
        clientSelect.disabled = true;
        clientSelect.style.cursor = 'not-allowed';
        // Add hidden to preserve value for POST
        if (!clientSelect.parentNode.querySelector('input[type="hidden"][name="client"]')) {
            const hiddenInput = document.createElement('input');
            hiddenInput.type = 'hidden';
            hiddenInput.name = clientSelect.name;
            hiddenInput.value = clientSelect.value;
            clientSelect.parentNode.appendChild(hiddenInput);
        }
    }
    // If rendered as input (not select)
    const clientInput = document.querySelector('#visitation-form input[name="client"]');
    if (clientInput && clientInput.type !== "hidden") {
        clientInput.style.cursor = 'not-allowed';
    }

    // 2. For non-staff users, make other therapists' services readonly except their own, therapist/service fields show values but disable/readonly
    if (!isStaff && userTherapistId) {
        document.querySelectorAll('tr.service-form-row').forEach(function(tr) {
            let therapistSelect = tr.querySelector('select[name$="-therapist"], input[name$="-therapist"]');
            let serviceSelect = tr.querySelector('select[name$="-service_catalogue"], input[name$="-service_catalogue"]');
            let therapistValue = therapistSelect ? therapistSelect.value : null;

            if (therapistValue && String(therapistValue) !== String(userTherapistId)) {
                // Disable and style only, DO NOT clear options/values
                [therapistSelect, serviceSelect].forEach(function(field) {
                    if (!field) return;
                    field.disabled = true;
                    field.style.cursor = 'not-allowed';

                    // For selects, add hidden input to keep value on submit
                    if (field.tagName === 'SELECT') {
                        if (!field.parentNode.querySelector('input[type="hidden"][name="' + field.name + '"]')) {
                            const hiddenInput = document.createElement('input');
                            hiddenInput.type = 'hidden';
                            hiddenInput.name = field.name;
                            hiddenInput.value = field.value;
                            field.parentNode.appendChild(hiddenInput);
                        }
                    }
                });

                // Additionally, disable all other editable fields in this row except hidden, therapist, service
                tr.querySelectorAll('input, select, textarea').forEach(function(field) {
                    if (field.type === 'hidden' || field === therapistSelect || field === serviceSelect) return;
                    field.setAttribute('disabled', 'disabled');
                    field.style.cursor = 'not-allowed';
                });
            } else if (therapistValue && String(therapistValue) === String(userTherapistId)) {
                // User's own row: make editable except therapist select (which should be disabled for non-staff)
                tr.querySelectorAll('input, select, textarea').forEach(function(field) {
                    if (field.type === 'hidden') return;
                    field.removeAttribute('disabled');
                    field.classList.remove('bg-light');
                    field.style.cursor = '';
                });
                if (therapistSelect) {
                    therapistSelect.disabled = true;
                    therapistSelect.style.backgroundColor = '#f8f9fa';
                    therapistSelect.style.cursor = 'not-allowed';
                    if (!therapistSelect.parentNode.querySelector('input[type="hidden"][name="' + therapistSelect.name + '"]')) {
                        const hiddenInput = document.createElement('input');
                        hiddenInput.type = 'hidden';
                        hiddenInput.name = therapistSelect.name;
                        hiddenInput.value = therapistSelect.value;
                        therapistSelect.parentNode.appendChild(hiddenInput);
                    }
                }
            }
        });
    }

    // Initial page load: filter services based on pre-selected therapists
    if (isStaff) {
        document.querySelectorAll('tr.service-form-row').forEach(function(tr) {
            let therapistSelect = tr.querySelector('select[name$="-therapist"]');
            let serviceSelect = tr.querySelector('select[name$="-service_catalogue"]');

            if (therapistSelect && therapistSelect.value && serviceSelect) {
                // On page load, filter services based on the pre-selected therapist
                const therapistId = therapistSelect.value;
                fetch(`/api/therapist/${therapistId}/services/`)
                    .then(response => response.json())
                    .then(data => {
                        // Save current selection
                        const currentServiceId = serviceSelect.value;

                        // Clear and rebuild dropdown
                        serviceSelect.innerHTML = '';

                        // Add empty option
                        const emptyOption = document.createElement('option');
                        emptyOption.value = '';
                        emptyOption.text = 'Izvēlēties pakalpojumu';
                        serviceSelect.appendChild(emptyOption);

                        // Add services assigned to this therapist
                        data.services.forEach(function(service) {
                            const option = document.createElement('option');
                            option.value = service.id;
                            option.text = service.name;
                            serviceSelect.appendChild(option);
                        });

                        // Restore the current selection
                        serviceSelect.value = currentServiceId;
                    })
                    .catch(error => {
                        console.error('Error filtering services on page load:', error);
                    });
            }
        });
    }

    // For staff users: filter service dropdown based on therapist
    if (isStaff) {
        document.querySelectorAll('select[name$="-therapist"]').forEach(function (therapistSelect) {
            therapistSelect.addEventListener('change', function () {
                const therapistId = this.value;
                const row = this.closest('tr.service-form-row');
                if (!row) return;

                const serviceSelect = row.querySelector('select[name$="-service_catalogue"]');
                if (!serviceSelect) return;

                if (therapistId) {
                    // Save current service selection
                    const currentServiceId = serviceSelect.value;

                    // Fetch services for this therapist
                    fetch(`/api/therapist/${therapistId}/services/`)
                        .then(response => response.json())
                        .then(data => {
                            serviceSelect.innerHTML = '';

                            // Add empty option
                            const emptyOption = document.createElement('option');
                            emptyOption.value = '';
                            emptyOption.text = 'Izvēlēties pakalpojumu';
                            serviceSelect.appendChild(emptyOption);

                            // Add services assigned to this therapist
                            data.services.forEach(function(service) {
                                const option = document.createElement('option');
                                option.value = service.id;
                                option.text = service.name;
                                serviceSelect.appendChild(option);
                            });

                            // Try to restore previous selection if still available
                            if ([...serviceSelect.options].some(opt => opt.value === currentServiceId)) {
                                serviceSelect.value = currentServiceId;
                            }

                            performRoomAvailabilityCheck();
                        })
                        .catch(error => {
                            console.error('Error fetching services for therapist:', error);
                        });
                } else {
                    // When no therapist selected, show ALL services
                    loadAllServices(serviceSelect);
                    performRoomAvailabilityCheck();
                }
            });
        });

        // For staff users: filter therapist dropdown based on service
        document.querySelectorAll('select[name$="-service_catalogue"]').forEach(function (serviceSelect) {
            serviceSelect.addEventListener('change', function () {
                const serviceId = this.value;
                const row = this.closest('tr.service-form-row');
                if (!row) return;

                const therapistSelect = row.querySelector('select[name$="-therapist"]');
                if (!therapistSelect) return;

                if (serviceId) {
                    // Save current therapist selection
                    const currentTherapistId = therapistSelect.value;

                    // Fetch therapists for this service
                    fetch(`/api/service/${serviceId}/json/`)
                        .then(response => response.json())
                        .then(data => {
                            therapistSelect.innerHTML = '';

                            // Add empty option
                            const emptyOption = document.createElement('option');
                            emptyOption.value = '';
                            emptyOption.text = 'Izvēlēties terapeitu';
                            therapistSelect.appendChild(emptyOption);

                            // Add therapists assigned to this service
                            data.therapists.forEach(function(therapist) {
                                const option = document.createElement('option');
                                option.value = therapist.id;
                                option.text = therapist.name;
                                therapistSelect.appendChild(option);
                            });

                            // Try to restore previous selection if still available
                            if ([...therapistSelect.options].some(opt => opt.value === currentTherapistId)) {
                                therapistSelect.value = currentTherapistId;
                            }

                            performRoomAvailabilityCheck();
                        })
                        .catch(error => {
                            console.error('Error fetching therapists for service:', error);
                        });
                } else {
                    // When no service selected, show ALL therapists
                    const allTherapists = document.querySelectorAll('select[name$="-therapist"]')[0];
                    if (allTherapists) {
                        // Use the first dropdown's options as a source of all therapists
                        const options = Array.from(allTherapists.options);
                        therapistSelect.innerHTML = '';
                        options.forEach(opt => {
                            const newOpt = opt.cloneNode(true);
                            therapistSelect.appendChild(newOpt);
                        });
                    }
                    performRoomAvailabilityCheck();
                }
            });
        });
    }

    // Autofill price, cost, and duration on service change
    document.querySelectorAll('select[name$="service_catalogue"]').forEach(function(select){
      select.addEventListener('change', function() {
        const formIndex = this.name.match(/\d+/)[0];
        const priceInput = document.querySelector(`input[name="form-${formIndex}-service_price"]`);
        const costInput = document.querySelector(`input[name="form-${formIndex}-service_cost"]`);
        const durationInput = document.querySelector(`input[name="form-${formIndex}-duration"]`);
        if (this.value) {
          fetch(`/api/service/${this.value}/json/`)
            .then(resp => resp.json())
            .then(data => {
              if (data.price !== undefined && priceInput) priceInput.value = data.price;
              if (data.cost !== undefined && costInput) costInput.value = data.cost;
              if (data.duration !== undefined && durationInput) {
                durationInput.value = formatTime(data.duration);
                durationInput.disabled = true;
              }
              performRoomAvailabilityCheck();
            });
        } else {
          if (priceInput) priceInput.value = '';
          if (costInput) costInput.value = '';
          if (durationInput) {
            durationInput.value = '';
            durationInput.disabled = true;
          }
          performRoomAvailabilityCheck();
        }
      });
    });

    // On page load, set all duration fields to disabled
    document.querySelectorAll('input[name$="-duration"]').forEach(function(input){
      if (input.value && /^\d{1,2}:\d{2}(:\d{2})?$/.test(input.value)) {
        input.value = formatTime(input.value);
      }
      input.disabled = true;
    });

    // Also check room availability on datetime change
    document.querySelectorAll('input[name$="-date_time"]').forEach(function(input){
        input.addEventListener('change', performRoomAvailabilityCheck);
    });

    // Initial check on page load
    setTimeout(performRoomAvailabilityCheck, 500);

    document.getElementById('visitation-form').addEventListener('submit', function(e) {
        const serviceSelects = document.querySelectorAll('select[name$="-service_catalogue"]');
        const therapistSelects = document.querySelectorAll('select[name$="-therapist"]');

        let hasValidService = false;
        let hasValidTherapist = false;

        serviceSelects.forEach(function(select) {
            if (select.value && select.value.trim() !== '') {
                hasValidService = true;
            }
        });

        therapistSelects.forEach(function(select) {
            if (select.value && select.value.trim() !== '') {
                hasValidTherapist = true;
            }
        });

        if (!isStaff && userTherapistId) {
            hasValidTherapist = true;
        }
    });
});