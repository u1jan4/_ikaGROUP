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

document.addEventListener('DOMContentLoaded', function () {
  // Read config from the DOM
  const config = JSON.parse(document.getElementById('visitation-config').textContent);
  const isStaff = config.isStaff;
  const userTherapistId = config.userTherapistId;
  const therapistId = config.therapistId;

  let availableServices = [];
  let availableTherapists = [];

  setTimeout(() => {
    if (!isStaff && userTherapistId) {
      const firstServiceSelect = document.querySelector('select[name="form-0-service_catalogue"]');
      const firstTherapistSelect = document.querySelector('select[name="form-0-therapist"]');

      if (firstServiceSelect) {
        availableServices = Array.from(firstServiceSelect.options)
          .filter(option => option.value)
          .map(option => ({
            value: option.value,
            text: option.text
          }));
      }

      if (firstTherapistSelect) {
        availableTherapists = Array.from(firstTherapistSelect.options)
          .filter(option => option.value)
          .map(option => ({
            value: option.value,
            text: option.text
          }));
      }
    }
  }, 100);

  // Calendar day view logic: if booking from day view, there will be a datetime in the URL
  const urlParams = new URLSearchParams(window.location.search);
  const dateTime = urlParams.get('datetime');
  const therapistIdFromUrl = urlParams.get('therapist_id');
  const isCalendarDayView = !!dateTime;

  let effectiveTherapistId = therapistId;
  if (!isStaff && userTherapistId) {
    effectiveTherapistId = userTherapistId;
  } else if (therapistIdFromUrl) {
    effectiveTherapistId = therapistIdFromUrl;
  }

  // Initialize from URL parameters if available
  if (dateTime || effectiveTherapistId) {
    if (dateTime) {
      const dateTimeField = document.querySelector('input[name="form-0-date_time"]');
      if (dateTimeField) {
        // First destroy any existing flatpickr instance
        if (dateTimeField._flatpickr) {
          dateTimeField._flatpickr.destroy();
        }

        // Log the received dateTime for debugging
        console.log('Received datetime:', dateTime);

        // Parse the date with timezone information if present
        let parsedDate;
        try {
          parsedDate = new Date(dateTime);
          console.log('Parsed date:', parsedDate);

          // Format the date in a way that ensures local timezone interpretation
          const year = parsedDate.getFullYear();
          const month = String(parsedDate.getMonth() + 1).padStart(2, '0');
          const day = String(parsedDate.getDate()).padStart(2, '0');
          const hours = String(parsedDate.getHours()).padStart(2, '0');
          const minutes = String(parsedDate.getMinutes()).padStart(2, '0');

          // Create a local datetime string
          const localDateTimeStr = `${year}-${month}-${day}T${hours}:${minutes}`;
          console.log('Formatted local date:', localDateTimeStr);

          // Set the value directly
          dateTimeField.value = localDateTimeStr;
        } catch (e) {
          console.error('Error parsing date:', e);
          dateTimeField.value = dateTime;
        }

        // Then initialize flatpickr with explicit settings
        flatpickr(dateTimeField, {
          enableTime: true,
          dateFormat: "Y-m-d H:i",
          minuteIncrement: 5,
          time_24hr: true,
          locale: "lv",
          disableMobile: true,
          defaultDate: dateTimeField.value,
          allowInput: true,
          parseDate: (datestr) => {
            console.log('Flatpickr parsing:', datestr);
            return new Date(datestr);
          },
          formatDate: (date, format) => {
            console.log('Flatpickr formatting:', date, format);
            // Use flatpickr's internal formatter but ensure local timezone
            const formatter = flatpickr.formatDate;
            return formatter(date, format);
          }
        });
      }
    }

    if (effectiveTherapistId) {
      const therapistSelect = document.querySelector('select[name="form-0-therapist"]');
      if (therapistSelect) {
        therapistSelect.value = effectiveTherapistId;

        if (!isStaff) {
          therapistSelect.disabled = true;
          therapistSelect.style.cursor = 'not-allowed';
        }

        // CRITICAL FIX: Always filter services if coming from calendar view
        // Regardless of staff status, we should filter services by therapist
        if (therapistIdFromUrl) {
          const serviceSelect = document.querySelector('select[name="form-0-service_catalogue"]');
          if (serviceSelect) {
            console.log("Fetching services for therapist ID:", effectiveTherapistId);

            // Directly use the API endpoint to get services for this therapist
            fetch(`/api/therapist/${effectiveTherapistId}/services/`)
              .then(response => response.json())
              .then(data => {
                // Clear the dropdown
                serviceSelect.innerHTML = '';

                // Add empty option
                const emptyOption = document.createElement('option');
                emptyOption.value = '';
                emptyOption.text = 'Izvēlēties pakalpojumu';
                serviceSelect.appendChild(emptyOption);

                // Add services
                if (data.services && data.services.length > 0) {
                  data.services.forEach(function(service) {
                    const option = document.createElement('option');
                    option.value = service.id;
                    option.text = service.name;
                    serviceSelect.appendChild(option);
                  });
                  console.log(`Loaded ${data.services.length} services for therapist ID ${effectiveTherapistId}`);
                } else {
                  console.log("No services found for therapist ID:", effectiveTherapistId);
                }
              })
              .catch(error => {
                console.error("Error fetching services for therapist:", error);
              });
          }
        }
      }
    }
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

  // Function: Load all therapists when no service is selected
  function loadAllTherapists(therapistSelect) {
    fetch('/api/all-therapists/')
      .then(response => response.json())
      .then(data => {
        // Save current selection
        const currentTherapistId = therapistSelect.value;

        // Clear and rebuild dropdown
        therapistSelect.innerHTML = '';

        // Add empty option
        const emptyOption = document.createElement('option');
        emptyOption.value = '';
        emptyOption.text = 'Izvēlēties terapeitu';
        therapistSelect.appendChild(emptyOption);

        // Add all therapists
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
      })
      .catch(error => {
        console.error('Error fetching all therapists:', error);
      });
  }

  // For staff users: when therapist changes, filter the service dropdown
  if (isStaff) {
    document.querySelectorAll('select[name$="-therapist"]').forEach(function (therapistSelect) {
      therapistSelect.addEventListener('change', function () {
        const therapistId = this.value;
        const formDiv = this.closest('.formset-form');
        if (!formDiv) return;

        const serviceSelect = formDiv.querySelector('select[name$="-service_catalogue"]');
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

              // Check room availability after changing services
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

    // For staff users: when service changes, filter the therapist dropdown
    document.querySelectorAll('select[name$="-service_catalogue"]').forEach(function (serviceSelect) {
      serviceSelect.addEventListener('change', function () {
        const serviceId = this.value;
        const formDiv = this.closest('.formset-form');
        if (!formDiv) return;

        const therapistSelect = formDiv.querySelector('select[name$="-therapist"]');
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

              // Check room availability after changing services
              performRoomAvailabilityCheck();
            })
            .catch(error => {
              console.error('Error fetching therapists for service:', error);
            });
        } else {
          // When no service selected, show ALL therapists
          loadAllTherapists(therapistSelect);
          performRoomAvailabilityCheck();
        }
      });
    });
  }

  // Autofill price, cost, and duration on service change
  document.querySelectorAll('[name$="-service_catalogue"]').forEach(function(select) {
    select.addEventListener('change', function() {
      const formDiv = select.closest('.formset-form');
      const priceInput = formDiv.querySelector('[name$="-service_price"]');
      const costInput = formDiv.querySelector('[name$="-service_cost"]');
      const durationInput = formDiv.querySelector('[name$="-duration"]');
      if (select.value) {
        fetch(`/api/service/${select.value}/json/`)
          .then(resp => resp.json())
          .then(data => {
            if (data.price !== undefined && priceInput) priceInput.value = data.price;
            if (data.cost !== undefined && costInput) costInput.value = data.cost;
            if (data.duration !== undefined && durationInput) {
              durationInput.value = formatTime(data.duration);
            }

            // Check room availability after changing services
            performRoomAvailabilityCheck();
          })
          .catch(error => {});
      } else {
        if (priceInput) priceInput.value = '';
        if (costInput) costInput.value = '';
        if (durationInput) durationInput.value = '';

        // Check room availability after clearing service
        performRoomAvailabilityCheck();
      }
    });
  });

  // Room availability check functions
  function checkRoomAvailabilityOnChange() {
    // Get all service dropdowns and datetime fields
    const serviceFields = document.querySelectorAll('select[name$="-service_catalogue"]');
    const dateTimeFields = document.querySelectorAll('input[name$="-date_time"]');

    // Add change event listeners to each
    serviceFields.forEach(field => {
      field.addEventListener('change', performRoomAvailabilityCheck);
    });

    dateTimeFields.forEach(field => {
      field.addEventListener('change', performRoomAvailabilityCheck);
    });
  }

  // This function performs the room availability check
  async function performRoomAvailabilityCheck() {
    const warningElement = document.getElementById('room-availability-warning');
    const messageElement = document.getElementById('warning-message');

    // Hide any existing warning first
    warningElement.style.display = 'none';

    // Get all forms with services and datetimes
    const forms = document.querySelectorAll('.formset-form');

    // Collect all service IDs for validation
    const serviceIds = [];
    let dateTimeToCheck = null;
    forms.forEach(form => {
        const serviceField = form.querySelector('[name$="-service_catalogue"]');
        const dateTimeField = form.querySelector('[name$="-date_time"]');
        if (serviceField && serviceField.value) {
            serviceIds.push(serviceField.value);
            // Use the first found datetime (assuming all services in one visit are for the same time)
            if (!dateTimeToCheck && dateTimeField && dateTimeField.value) {
                dateTimeToCheck = dateTimeField.value;
            }
        }
    });

    if (serviceIds.length === 0 || !dateTimeToCheck) return;

    // Get the visitation ID if we're editing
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

        // Clear previous warnings
        warningElement.style.display = 'none';
        messageElement.innerHTML = '';

        // Show all warnings returned by backend
        if (data.success && data.warning_needed && data.warnings && data.warnings.length > 0) {
            messageElement.innerHTML = data.warnings.map(w => `<div>${w}</div>`).join('');
            warningElement.style.display = 'block';
        }
    } catch (error) {
        console.error('Error checking room availability:', error);
    }
}

  // --- Autocomplete logic and all unchanged parts below ---

  const nameInput = document.querySelector('input[name="name"]');
  const surnameInput = document.querySelector('input[name="surname"]');
  const phoneInput = document.querySelector('input[name="phone"]');

  const autocompleteInputs = document.querySelectorAll('.autocomplete-input');
  let debounceTimer = null;
  let currentFocus = -1;
  let currentSuggestions = [];

  let lastAutofilledClientId = null;

  function selectClient(client) {
    const nameInput = document.getElementById('name');
    const surnameInput = document.getElementById('surname');
    const phoneInput = document.getElementById('phone');

    if (nameInput) nameInput.value = client.name;
    if (surnameInput) surnameInput.value = client.surname;
    if (phoneInput) phoneInput.value = client.phone;

    document.querySelectorAll('.autocomplete-suggestions').forEach(container => {
      hideSuggestions(container);
    });

    // Check if we should autofill from last visitation
    const shouldAutofill = shouldAutofillFromLastVisit();

    // Only autofill if conditions are met
    if (shouldAutofill) {
      autofillServiceFormsFromLastVisitation(client.id);
    }

    lastAutofilledClientId = client.id;
  }

  // NEW FUNCTION: Check if we should autofill from last visitation
  function shouldAutofillFromLastVisit() {
    // For calendar day view, we'll handle this check in the autofill function itself
    if (isCalendarDayView) {
      return true; // Continue to autofill function where we'll check therapist match
    }

    // Check if any service fields already have data
    const serviceFields = document.querySelectorAll('select[name$="-service_catalogue"]');
    const hasServiceData = Array.from(serviceFields).some(field => field.value);

    // For non-staff: Don't autofill if service is already set
    if (!isStaff) {
      return !hasServiceData;
    }

    // For staff: Check if therapist is already selected
    const therapistFields = document.querySelectorAll('select[name$="-therapist"]');
    const hasTherapistData = Array.from(therapistFields).some(field => field.value);

    // Don't autofill if either service OR therapist is already set
    return !hasServiceData && !hasTherapistData;
  }

  function autofillServiceFormsFromLastVisitation(clientId) {
    fetch(`/api/client/${clientId}/last_visitation/`)
      .then(resp => resp.json())
      .then(data => {
        const services = data.services || [];
        if (!services.length) return;

        // If we're in calendar day view with a preselected therapist,
        // only proceed if the last visitation therapist matches
        if (isCalendarDayView && therapistIdFromUrl) {
          // Find the therapist from the last visitation's first service
          const lastVisitTherapistId = services[0]?.therapist;

          // Convert both IDs to strings for comparison
          const preselectedId = String(therapistIdFromUrl);
          const lastVisitId = String(lastVisitTherapistId);

          // If therapist doesn't match, don't autofill anything
          if (lastVisitId !== preselectedId) {
            console.log('Skipping autofill: preselected therapist does not match last visitation therapist');
            return;
          }

          console.log('Therapist match confirmed, proceeding with autofill');
        }

        // FIXED: Use services directly or filter by current therapist
        let filteredServices = services;

        // For non-staff users, try to use their own services first
        if (!isStaff && userTherapistId) {
          const therapistServices = services.filter(
            s => String(s.therapist) === String(userTherapistId)
          );

          // Only use filtered services if they exist, otherwise use all services
          if (therapistServices.length > 0) {
            filteredServices = therapistServices;
          }
        }

        let forms = document.querySelectorAll('.formset-form');
        const formsetContainer = document.getElementById('service-formset');
        const totalFormsInput = document.querySelector('#id_form-TOTAL_FORMS');

        // Save existing datetime values before clearing forms
        const existingDateTimes = [];
        forms.forEach((form, idx) => {
          const dtField = form.querySelector('[name$="-date_time"]');
          if (dtField && dtField.value) {
            existingDateTimes[idx] = dtField.value;
          }
        });

        forms.forEach((form, idx) => {
          if (idx === 0) {
            form.querySelectorAll('input, select').forEach(input => {
              if (input.name && !input.name.endsWith('date_time')) {
                if (
                  input.name.endsWith('therapist') &&
                  !isStaff &&
                  userTherapistId
                ) {
                  return;
                }
                input.value = '';
              }
              if (input.type === 'checkbox' || input.type === 'radio') input.checked = false;
            });
          } else {
            form.remove();
          }
        });

        let formCount = 1;
        while (formCount < filteredServices.length) {
          document.getElementById('add-service').click();
          formCount++;
        }
        forms = document.querySelectorAll('.formset-form');

        filteredServices.forEach((service, idx) => {
          const form = forms[idx];
          if (!form) return;

          // For therapist field
          if (service.therapist !== undefined) {
            let select = form.querySelector('[name$="-therapist"]');
            if (select) {
              if (isStaff) {
                select.value = service.therapist;

                // Trigger therapist change to update service dropdown for staff
                const event = new Event('change');
                select.dispatchEvent(event);
              } else if (userTherapistId) {
                // For non-staff, ALWAYS set to current user's therapist
                select.value = userTherapistId;
              }
            }
          }

          // Wait a bit for staff users to ensure the therapist onChange has completed
          // For non-staff users, just set values immediately
          const setRemainingFields = () => {
            // Set service after therapist to ensure it's in the filtered list
            if (service.service_catalogue !== undefined) {
              let select = form.querySelector('[name$="-service_catalogue"]');
              if (select) select.value = service.service_catalogue;
            }
            if (service.service_price !== undefined) {
              let input = form.querySelector('[name$="-service_price"]');
              if (input) input.value = service.service_price;
            }
            if (service.service_cost !== undefined) {
              let input = form.querySelector('[name$="-service_cost"]');
              if (input) input.value = service.service_cost;
            }
            // Autofill duration and make readonly
            if (service.duration !== undefined) {
              let input = form.querySelector('[name$="-duration"]');
              if (input) {
                input.value = service.duration;
              }
            }

            // Restore datetime field if it had a value (or keep calendar preset)
            let dt = form.querySelector('[name$="-date_time"]');
            if (dt && existingDateTimes[idx]) {
              dt.value = existingDateTimes[idx];
            }

            // Check room availability after autofilling services
            performRoomAvailabilityCheck();
          };

          // For staff users, wait for dropdown to populate
          if (isStaff) {
            setTimeout(setRemainingFields, 100);
          } else {
            setRemainingFields();
          }
        });
      })
      .catch(e => {
        console.error('Error fetching last visitation:', e);
      });
  }

  ['name', 'surname', 'phone'].forEach(fieldId => {
    const input = document.getElementById(fieldId);
    if (!input) return;
    input.addEventListener('input', function() {
      if (lastAutofilledClientId) {
        clearServiceForms();
        lastAutofilledClientId = null;
      }
    });
  });

  function clearServiceForms() {
    let forms = document.querySelectorAll('.formset-form');

    // Save existing datetime values
    const existingDateTimes = [];
    forms.forEach((form, idx) => {
      const dtField = form.querySelector('[name$="-date_time"]');
      if (dtField && dtField.value) {
        existingDateTimes[idx] = dtField.value;
      }
    });

    forms.forEach((form, idx) => {
      form.querySelectorAll('input, select').forEach(input => {
        // Don't clear datetime field
        if (input.name && !input.name.endsWith('date_time')) {
          if (
            input.name.endsWith('therapist') &&
            !isStaff &&
            userTherapistId
          ) {
            return;
          }
          input.value = '';
        }
        if (input.type === 'checkbox' || input.type === 'radio') input.checked = false;
      });

      // Restore datetime field if it had a value
      let dt = form.querySelector('[name$="-date_time"]');
      if (dt && existingDateTimes[idx]) {
        dt.value = existingDateTimes[idx];
      }
    });

    // Check room availability after clearing forms
    performRoomAvailabilityCheck();
  }

  autocompleteInputs.forEach(input => {
    const suggestionsContainer = document.getElementById(input.id + '-suggestions');

    input.addEventListener('input', function() {
      const query = this.value.trim();

      clearTimeout(debounceTimer);

      if (query.length < 2) {
        hideSuggestions(suggestionsContainer);
        return;
      }

      debounceTimer = setTimeout(() => {
        fetchSuggestions(query, suggestionsContainer, input);
      }, 300);
    });

    input.addEventListener('keydown', function(e) {
      const suggestions = suggestionsContainer.querySelectorAll('.autocomplete-suggestion');

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        currentFocus++;
        if (currentFocus >= suggestions.length) currentFocus = 0;
        addActive(suggestions);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        currentFocus--;
        if (currentFocus < 0) currentFocus = suggestions.length - 1;
        addActive(suggestions);
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (currentFocus > -1 && suggestions[currentFocus]) {
          suggestions[currentFocus].click();
        }
      } else if (e.key === 'Escape') {
        hideSuggestions(suggestionsContainer);
        currentFocus = -1;
      }
    });

    input.addEventListener('blur', function() {
      setTimeout(() => {
        hideSuggestions(suggestionsContainer);
        currentFocus = -1;
      }, 200);
    });
  });

  function fetchSuggestions(query, container, input) {
    const nameValue = nameInput ? nameInput.value.trim() : '';
    const surnameValue = surnameInput ? surnameInput.value.trim() : '';
    const phoneValue = phoneInput ? phoneInput.value.trim() : '';

    let url = `/api/client/autocomplete/?q=${encodeURIComponent(query)}`;
    const currentFieldName = input.getAttribute('data-field');
    url += `&field_type=${encodeURIComponent(currentFieldName)}`;
    let showAllClients = window.SHOW_ALL_CLIENTS ? '1' : '0';
    url += `&show_all=${showAllClients}`;

    if (currentFieldName !== 'name' && nameValue) {
        url += `&name=${encodeURIComponent(nameValue)}`;
    }
    if (currentFieldName !== 'surname' && surnameValue) {
        url += `&surname=${encodeURIComponent(surnameValue)}`;
    }
    if (currentFieldName !== 'phone' && phoneValue) {
        url += `&phone=${encodeURIComponent(phoneValue)}`;
    }

    fetch(url)
        .then(response => response.json())
        .then(data => {
            showSuggestions(data.results, container, input);
        })
        .catch(error => {
            hideSuggestions(container);
        });
  }

  function showSuggestions(results, container, input) {
    container.innerHTML = '';
    currentSuggestions = results;
    currentFocus = -1;

    if (results.length === 0) {
      const noResults = document.createElement('div');
      noResults.className = 'autocomplete-no-results';
      noResults.textContent = 'Nav atrasti klienti';
      container.appendChild(noResults);
      container.style.display = 'block';
      return;
    }

    results.forEach((client, index) => {
      const suggestion = document.createElement('div');
      suggestion.className = 'autocomplete-suggestion';
      suggestion.textContent = client.display;

      suggestion.addEventListener('click', function() {
        selectClient(client);
        hideSuggestions(container);
      });

      container.appendChild(suggestion);
    });

    container.style.display = 'block';
  }

  function hideSuggestions(container) {
    container.style.display = 'none';
    container.innerHTML = '';
  }

  function addActive(suggestions) {
    removeActive(suggestions);
    if (currentFocus >= 0 && suggestions[currentFocus]) {
      suggestions[currentFocus].classList.add('highlighted');
    }
  }

  function removeActive(suggestions) {
    suggestions.forEach(suggestion => {
      suggestion.classList.remove('highlighted');
    });
  }

  document.addEventListener('click', function(e) {
    if (!e.target.closest('.autocomplete-container')) {
      document.querySelectorAll('.autocomplete-suggestions').forEach(container => {
        hideSuggestions(container);
      });
      currentFocus = -1;
    }
  });

  // Updated remove button handler - now shows/hides instead of disabling
  function attachRemoveHandlers() {
    const removeButtons = document.querySelectorAll('.remove-form');
    const forms = document.querySelectorAll('.formset-form');

    removeButtons.forEach((btn, index) => {
      if (forms.length <= 1) {
        // Hide the button completely when there's only one form
        btn.style.display = 'none';
      } else {
        // Show the button when there are multiple forms
        btn.style.display = 'flex';
        btn.onclick = function() {
          const formDiv = btn.closest('.formset-form');
          formDiv.remove();
          updateFormIndices();
          attachRemoveHandlers();
          // Check room availability after removing service
          performRoomAvailabilityCheck();
        };
      }
    });
  }

  function updateFormIndices() {
    const forms = document.querySelectorAll('.formset-form');
    const totalFormsInput = document.querySelector('#id_form-TOTAL_FORMS');
    totalFormsInput.value = forms.length;
    forms.forEach(function(formDiv, idx) {
      formDiv.querySelectorAll('input, select, textarea, label').forEach(function(field) {
        if (field.name && /form-\d+-/.test(field.name)) {
          field.name = field.name.replace(/form-\d+-/, `form-${idx}-`);
        }
        if (field.id && /form-\d+-/.test(field.id)) {
          field.id = field.id.replace(/form-\d+-/, `form-${idx}-`);
        }
        if (field.htmlFor && /form-\d+-/.test(field.htmlFor)) {
          field.htmlFor = field.htmlFor.replace(/form-\d+-/, `form-${idx}-`);
        }
      });
    });

    // Destroy and reinitialize all flatpickr instances to ensure proper date handling
    forms.forEach(function(formDiv, idx) {
      const dateTimeField = formDiv.querySelector(`input[name="form-${idx}-date_time"]`);
      if (dateTimeField) {
        // Destroy existing instance if it exists
        if (dateTimeField._flatpickr) {
          dateTimeField._flatpickr.destroy();
        }

        // Get the current value before reinitializing
        const currentValue = dateTimeField.value;

        // Initialize with the current value as default
        flatpickr(dateTimeField, {
          enableTime: true,
          dateFormat: "Y-m-d H:i",
          minuteIncrement: 5,
          time_24hr: true,
          locale: "lv",
          disableMobile: true,
          defaultDate: currentValue || undefined,
          onChange: function(selectedDates, dateStr) {
            // Check room availability when date changes
            setTimeout(performRoomAvailabilityCheck, 100);
          }
        });
      }
    });
  }

  function attachPriceCostAutofill() {
    document.querySelectorAll('[name$="-service_catalogue"]').forEach(function(select) {
      select.addEventListener('change', function() {
        const formDiv = select.closest('.formset-form');
        const priceInput = formDiv.querySelector('[name$="-service_price"]');
        const costInput = formDiv.querySelector('[name$="-service_cost"]');
        const durationInput = formDiv.querySelector('[name$="-duration"]');
        if (select.value) {
          fetch(`/api/service/${select.value}/json/`)
            .then(resp => resp.json())
            .then(data => {
              if (data.price !== undefined && priceInput) priceInput.value = data.price;
              if (data.cost !== undefined && costInput) costInput.value = data.cost;
              if (data.duration !== undefined && durationInput) {
                durationInput.value = formatTime(data.duration);
              }
            })
            .catch(error => {});
        } else {
          if (priceInput) priceInput.value = '';
          if (costInput) costInput.value = '';
          if (durationInput) durationInput.value = '';
        }
      });
    });
  }

  function setupNonStaffForm(newForm) {
    if (!isStaff && userTherapistId) {
      const therapistSelect = newForm.querySelector('select[name$="-therapist"]');
      if (therapistSelect) {
        therapistSelect.innerHTML = '';

        availableTherapists.forEach(therapist => {
          const option = document.createElement('option');
          option.value = therapist.value;
          option.text = therapist.text;
          therapistSelect.appendChild(option);
        });

        therapistSelect.value = userTherapistId;
        therapistSelect.disabled = true;
        therapistSelect.style.cursor = 'not-allowed';

        const hiddenInput = document.createElement('input');
        hiddenInput.type = 'hidden';
        hiddenInput.name = therapistSelect.name;
        hiddenInput.value = userTherapistId;
        newForm.appendChild(hiddenInput);
      }

      const serviceCatalogueSelect = newForm.querySelector('select[name$="-service_catalogue"]');
      if (serviceCatalogueSelect) {
        serviceCatalogueSelect.innerHTML = '';

        const emptyOption = document.createElement('option');
        emptyOption.value = '';
        emptyOption.text = 'Izvēlieties pakalpojumu';
        serviceCatalogueSelect.appendChild(emptyOption);

        if (availableServices.length > 0) {
          availableServices.forEach(service => {
            const option = document.createElement('option');
            option.value = service.value;
            option.text = service.text;
            serviceCatalogueSelect.appendChild(option);
          });
        } else {
          setTimeout(() => {
            const firstServiceSelect = document.querySelector('select[name="form-0-service_catalogue"]');
            if (firstServiceSelect) {
              const services = Array.from(firstServiceSelect.options)
                .filter(option => option.value)
                .map(option => ({
                  value: option.value,
                  text: option.text
                }));

              services.forEach(service => {
                const option = document.createElement('option');
                option.value = service.value;
                option.text = service.text;
                serviceCatalogueSelect.appendChild(option);
              });
            }
          }, 100);
        }
      }
    }
  }

  function applyNonStaffRestrictions() {
    if (!isStaff && userTherapistId) {
      setTimeout(() => {
        document.querySelectorAll('.formset-form').forEach(function(form) {
          const serviceCatalogueSelect = form.querySelector('select[name$="-service_catalogue"]');
          const therapistSelect = form.querySelector('select[name$="-therapist"]');

          if (therapistSelect) {
            therapistSelect.disabled = true;
            therapistSelect.style.cursor = 'not-allowed';
          }
        });
      }, 200);
    }
  }

  attachRemoveHandlers();
  attachPriceCostAutofill();
  checkRoomAvailabilityOnChange();

  // Also perform an initial check in case form loads with values
  setTimeout(performRoomAvailabilityCheck, 500);

  const formsetContainer = document.getElementById('service-formset');
  const addButton = document.getElementById('add-service');
  const totalFormsInput = document.querySelector('#id_form-TOTAL_FORMS');

  addButton.addEventListener('click', function () {
    const formCount = parseInt(totalFormsInput.value);
    const forms = formsetContainer.querySelectorAll('.formset-form');
    const lastForm = forms[forms.length - 1];
    const newForm = lastForm.cloneNode(true);

    newForm.querySelectorAll('input, select, textarea').forEach(function (field) {
      if (field.name) {
        field.name = field.name.replace(/form-\d+-/, `form-${formCount}-`);
      }
      if (field.id) {
        field.id = field.id.replace(/form-\d+-/, `form-${formCount}-`);
      }
      if (field.type !== 'hidden' && field.type !== 'button') field.value = '';
      if (field.type === 'checkbox' || field.type === 'radio') field.checked = false;

      // Always destroy existing flatpickr instances
      if (field._flatpickr) {
        field._flatpickr.destroy();
      }
    });
    newForm.querySelectorAll('.service-id').forEach(function (el) { el.remove(); });
    newForm.querySelectorAll('.text-danger').forEach(function (el) { el.textContent = ''; });

    // Show remove buttons on all forms when adding a new one
    newForm.querySelector('.remove-form').style.display = 'flex';
    document.querySelectorAll('.remove-form').forEach(btn => {
      btn.style.display = 'flex';
    });

    // Handle non-staff scenario
    if (!isStaff && userTherapistId) {
      setupNonStaffForm(newForm);
    } else if (effectiveTherapistId && !isStaff) {
      var therapistSelect = newForm.querySelector('select[name$="-therapist"]');
      if (therapistSelect) {
          therapistSelect.value = effectiveTherapistId;
          therapistSelect.disabled = true;
      }
    }
    // For staff users, ensure the new form shows all services and therapists
    else if (isStaff) {
      // Reset the therapist dropdown (leave it empty)
      const therapistSelect = newForm.querySelector('select[name$="-therapist"]');
      if (therapistSelect) {
        // Make sure it's empty (no default selection)
        therapistSelect.value = '';
        // Load all therapists
        loadAllTherapists(therapistSelect);
      }

      // Load all services in the service dropdown
      const serviceSelect = newForm.querySelector('select[name$="-service_catalogue"]');
      if (serviceSelect) {
        // Clear any existing options
        serviceSelect.innerHTML = '';

        // Add empty option
        const emptyOption = document.createElement('option');
        emptyOption.value = '';
        emptyOption.text = 'Izvēlēties pakalpojumu';
        serviceSelect.appendChild(emptyOption);

        // Load all services for this dropdown
        loadAllServices(serviceSelect);
      }
    }

    formsetContainer.appendChild(newForm);
    totalFormsInput.value = formCount + 1;

    const newDateTimeField = newForm.querySelector(`input[name="form-${formCount}-date_time"]`);
    if (newDateTimeField) {
      flatpickr(newDateTimeField, {
        enableTime: true,
        dateFormat: "Y-m-d H:i",
        minuteIncrement: 5,
        time_24hr: true,
        locale: "lv",
        disableMobile: true,
        onChange: function(selectedDates, dateStr) {
          // Check room availability when date changes
          setTimeout(performRoomAvailabilityCheck, 100);
        }
      });
    }

    attachRemoveHandlers();
    attachPriceCostAutofill();
    checkRoomAvailabilityOnChange();

    // For staff users, attach the event handlers to the new form
    if (isStaff) {
      const newTherapistSelect = newForm.querySelector('select[name$="-therapist"]');
      if (newTherapistSelect) {
        newTherapistSelect.addEventListener('change', function () {
          const therapistId = this.value;
          const formDiv = this.closest('.formset-form');
          if (!formDiv) return;

          const serviceSelect = formDiv.querySelector('select[name$="-service_catalogue"]');
          if (!serviceSelect) return;

          if (therapistId) {
            // Save current service selection
            const currentServiceId = serviceSelect.value;

            fetch(`/api/therapist/${therapistId}/services/`)
              .then(response => response.json())
              .then(data => {
                serviceSelect.innerHTML = '';

                const emptyOption = document.createElement('option');
                emptyOption.value = '';
                emptyOption.text = 'Izvēlēties pakalpojumu';
                serviceSelect.appendChild(emptyOption);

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

                // Check availability after changing services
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
      }

      const newServiceSelect = newForm.querySelector('select[name$="-service_catalogue"]');
      if (newServiceSelect) {
        newServiceSelect.addEventListener('change', function () {
          const serviceId = this.value;
          const formDiv = this.closest('.formset-form');
          if (!formDiv) return;

          const therapistSelect = formDiv.querySelector('select[name$="-therapist"]');
          if (!therapistSelect) return;

          if (serviceId) {
            // Save current therapist selection
            const currentTherapistId = therapistSelect.value;

            fetch(`/api/service/${serviceId}/json/`)
              .then(response => response.json())
              .then(data => {
                therapistSelect.innerHTML = '';

                const emptyOption = document.createElement('option');
                emptyOption.value = '';
                emptyOption.text = 'Izvēlēties terapeitu';
                therapistSelect.appendChild(emptyOption);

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

                // Check availability after changing services
                performRoomAvailabilityCheck();
              })
              .catch(error => {
                console.error('Error fetching therapists for service:', error);
              });
          } else {
            // When no service selected, show ALL therapists
            loadAllTherapists(therapistSelect);
            performRoomAvailabilityCheck();
          }
        });
      }
    }
  });

  applyNonStaffRestrictions();
});