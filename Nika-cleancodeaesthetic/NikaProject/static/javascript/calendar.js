// Get Django data from the HTML
const djangoData = JSON.parse(document.getElementById('django-data').textContent || "{}");
const VISIT_URL = djangoData.visit_url || '';

// Global variables for state management
var therapistColorMap = {};
var therapistColorPickerOpen = null;
var currentDate = new Date();
var calendarInitialized = false;
var inDayView = false;
var lastSelectedTherapists = [];
var currentCalendarView = 'dayGridMonth'; // Track current calendar view
var calendarEl = null;
var calendar = null;
var isViewChanging = false; // Prevent recursive view changes
var isNavigating = false; // Prevent recursive navigation
var datePickerButton = null; // Reference to date picker button
var datePickerInitialized = false; // Flag to track if datepicker is initialized

// Function to check if we're on a mobile device
function isMobileDevice() {
  return window.innerWidth <= 767;
}

// Function to map status to colors
function getStatusColor(status) {
  if (!status) return '#6c757d'; // default grey for null/undefined

  switch(status.toLowerCase()) {
    case 'ieplānots':
    case 'ieplanots':
      return '#ffc107'; // yellow
    case 'izpildīts':
    case 'izpildits':
      return '#0d6efd'; // blue
    case 'apmaksāts':
    case 'apmaksats':
      return '#198754'; // green
    case 'atcelts':
      return '#6c757d'; // grey
    case 'pārtraukums':
    case 'partraukums':
      return '#dc3545'; // red
    default:
      console.log('Unknown status:', status);
      return '#6c757d'; // default grey
  }
}

// Function to format date as YYYY-MM-DD using local time
function formatDateYYYYMMDD(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

// Function to format time with leading zeros for both hours and minutes
function formatTime(date) {
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  return `${hours}:${minutes}`;
}

// Function to handle date selection from flatpickr
function selectDate(date) {
  if (calendar) {
    // Get the current view type
    const currentView = calendar.view.type;

    // Handle navigation based on the current view
    if (inDayView) {
      // In day view, navigate to the selected date
      navigateToDay(date);
    } else {
      // For month view or other views, just navigate to the date
      calendar.gotoDate(date);
      if (currentView !== 'timeGridDay') {
        calendar.changeView(currentView);
      }
    }
  }
}

// Clean up existing date picker and remove duplicate buttons
function cleanupDatePicker() {
  // Find all date picker buttons (there should only be one, but we'll clean up if there are more)
  const datePickerButtons = document.querySelectorAll('.fc-datePicker-button');

  // If more than one button exists, remove all but the first one
  if (datePickerButtons.length > 1) {
    for (let i = 1; i < datePickerButtons.length; i++) {
      datePickerButtons[i].remove();
    }
  }

  // If we have a flatpickr instance, destroy it
  const datePickerInput = document.getElementById('calendar-date-picker');
  if (datePickerInput && datePickerInput._flatpickr) {
    datePickerInput._flatpickr.destroy();
  }

  // Reset initialization flag
  datePickerInitialized = false;
  datePickerButton = null;
}

// Function to initialize the date picker for the custom button
function initializeDatePicker() {
  // Clean up any existing date pickers first
  cleanupDatePicker();

  // Find the button after it's created by FullCalendar
  datePickerButton = document.querySelector('.fc-datePicker-button');

  if (!datePickerButton) {
    console.error("Date picker button not found");
    return;
  }

  // Create and append the input inside the button
  const input = document.createElement('input');
  input.type = 'text';
  input.id = 'calendar-date-picker';
  input.className = 'calendar-date-picker-input'; // Add class for easier styling
  datePickerButton.appendChild(input);

  // Initialize flatpickr on the input
  flatpickr("#calendar-date-picker", {
    dateFormat: "Y-m-d",
    locale: "lv",
    disableMobile: true,
    onChange: function(selectedDates, dateStr) {
      if (selectedDates.length > 0) {
        selectDate(selectedDates[0]);
      }
    }
  });

  // Replace the button's click handler to focus the input
  datePickerButton.addEventListener('click', function(e) {
    e.preventDefault();
    e.stopPropagation();

    // Update the date in the picker to match the calendar
    const datePickerInput = document.getElementById('calendar-date-picker');
    if (datePickerInput && datePickerInput._flatpickr) {
      datePickerInput._flatpickr.setDate(calendar.getDate());
      datePickerInput._flatpickr.open();
    }

    return false;
  });

  datePickerInitialized = true;

  // Reposition date picker button in mobile view
  repositionDatePickerButtonForMobile();
}

// Function to reposition date picker button in mobile view
function repositionDatePickerButtonForMobile() {
  if (window.innerWidth <= 767) {
    const todayButton = document.querySelector('.fc-today-button');
    const datePickerButton = document.querySelector('.fc-datePicker-button');
    const toolbarLeft = document.querySelector('.fc-toolbar-chunk:first-child') ||
                         document.querySelector('.fc-left');

    if (todayButton && datePickerButton && toolbarLeft) {
      // Move date picker button after today button
      if (todayButton.nextSibling !== datePickerButton) {
        toolbarLeft.insertBefore(datePickerButton, todayButton.nextSibling);
      }
    }
  }
}

// Add this at the end of your document.addEventListener('DOMContentLoaded', function() {...}) block
window.addEventListener('resize', function() {
  if (datePickerInitialized) {
    repositionDatePickerButtonForMobile();
  }
});

// Debug helper
function debugCalendarState(label) {
  console.log('Debug [' + (label || '') + ']', {
    currentView: window.calendar ? window.calendar.view.type : 'No calendar',
    currentCalendarView: currentCalendarView,
    inDayView: inDayView,
    date: window.calendar ? formatDateYYYYMMDD(window.calendar.getDate()) : 'No date',
    lastSelectedTherapists: lastSelectedTherapists,
    isViewChanging: isViewChanging,
    isNavigating: isNavigating
  });
}

// Debug cell IDs helper
function debugCellIds() {
  const cells = document.querySelectorAll('.appointment-cell');
  console.log(`Found ${cells.length} appointment cells:`);
  cells.forEach(cell => {
    console.log(`Cell ID: ${cell.id}, therapist: ${cell.dataset.therapistId}, time: ${cell.dataset.time}`);
  });
}

function pastelColorPalette(count) {
  var colors = [];
  for (var i=0; i<count; i++) {
    var hue = Math.round((360 * i) / count);
    var sat = 65 + Math.floor(Math.random() * 10);
    var light = 82 + Math.floor(Math.random() * 8);
    colors.push(`hsl(${hue},${sat}%,${light}%)`);
  }
  return colors;
}

function getTherapistColor(id, therapists) {
  if (therapistColorMap[id]) return therapistColorMap[id];
  var ids = therapists.map(t => t.id);
  var idx = ids.indexOf(parseInt(id));
  if (idx === -1) idx = 0;
  var palette = pastelColorPalette(Math.max(therapists.length, 36));
  var color = palette[idx % palette.length];
  therapistColorMap[id] = color;
  return color;
}

function setTherapistColor(id, color) {
  // Update the color map
  therapistColorMap[id] = color;

  // Update legend colors (badges in the sidebar)
  updateLegendColors();

  // Update regular calendar colors
  updateCalendarColors();

  // If in day view, we need to handle appointment colors differently
  if (inDayView) {
    // Update the color badge in the header
    const headerBadge = document.querySelector(`.therapist-column[data-therapist-id="${id}"] .therapist-color-badge`);
    if (headerBadge) {
      headerBadge.style.backgroundColor = color;
    }

    // Update all cells for this therapist
    const cells = document.querySelectorAll(`.appointment-cell[data-therapist-id="${id}"]`);
    cells.forEach(cell => {
      const appointment = cell.querySelector('.appointment');
      if (appointment) {
        appointment.style.backgroundColor = color;
      }
    });
  }
}

function updateLegendColors() {
  // Only update color badges in the legend
  document.querySelectorAll('.minimal-color-badge[data-therapist-id], .therapist-color-badge[data-therapist-id]').forEach(function(el) {
    var tid = el.getAttribute('data-therapist-id');
    if (tid && therapistColorMap[tid]) {
      el.style.backgroundColor = therapistColorMap[tid];
    }
  });
}

function updateCalendarColors() {
  if (window.calendar) window.calendar.refetchEvents();
}

function renderColorPicker(targetEl, therapistId) {
  if (therapistColorPickerOpen) {
    therapistColorPickerOpen.remove();
    therapistColorPickerOpen = null;
  }
  var picker = document.createElement('div');
  picker.className = 'color-picker-popup';
  var palette = pastelColorPalette(24);
  palette.forEach(function(color) {
    var swatch = document.createElement('span');
    swatch.className = 'color-picker-swatch';
    swatch.style.backgroundColor = color;
    swatch.title = color;
    swatch.addEventListener('click', function(e) {
      setTherapistColor(therapistId, color);
      picker.remove();
      therapistColorPickerOpen = null;
      e.stopPropagation();
    });
    picker.appendChild(swatch);
  });

  // Place the picker directly below the button
  const rect = targetEl.getBoundingClientRect();
  picker.style.position = 'absolute';
  picker.style.left = (rect.left + window.scrollX) + 'px';
  picker.style.top = (rect.bottom + window.scrollY + 4) + 'px'; // 4px gap below the button
  picker.style.zIndex = 10000;
  picker.style.background = '#fff';
  picker.style.border = '1px solid #ccc';
  picker.style.padding = '6px 10px';
  picker.style.borderRadius = '8px';
  picker.style.boxShadow = '0 2px 12px rgba(0,0,0,0.10)';

  document.body.appendChild(picker);
  therapistColorPickerOpen = picker;

  // Close picker when clicking outside
  setTimeout(function() {
    document.addEventListener('mousedown', function docClick(e) {
      if (!picker.contains(e.target)) {
        picker.remove();
        therapistColorPickerOpen = null;
        document.removeEventListener('mousedown', docClick);
      }
    });
  }, 0);
}

// Create legend list for admin view
function createColorLegendList(therapists) {
  var legendContainer = document.getElementById('color-legend-list');
  if (!legendContainer) return;
  legendContainer.innerHTML = '';

  therapists.forEach(function(therapist) {
    var rowDiv = document.createElement('div');
    rowDiv.className = 'mb-2 d-flex align-items-center minimal-legend-row justify-content-between';
    rowDiv.style.gap = '10px';

    var leftDiv = document.createElement('div');
    leftDiv.className = 'd-flex align-items-center';
    leftDiv.style.gap = '8px';

    var colorBadge = document.createElement('span');
    colorBadge.className = 'minimal-color-badge';
    colorBadge.setAttribute('data-therapist-id', therapist.id);
    colorBadge.style.backgroundColor = getTherapistColor(therapist.id, therapists);
    colorBadge.style.cursor = 'pointer';
    colorBadge.title = "Mainīt krāsu";
    colorBadge.addEventListener('click', function(e) {
      renderColorPicker(colorBadge, therapist.id);
      e.stopPropagation();
    });

    var nameSpan = document.createElement('span');
    nameSpan.textContent = therapist.name + ' ' + therapist.surname;

    leftDiv.appendChild(colorBadge);
    leftDiv.appendChild(nameSpan);

    var checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.className = 'form-check-input therapist-checkbox blue-checkbox';
    checkbox.id = 'therapist-' + therapist.id;
    checkbox.value = therapist.id;
    checkbox.checked = true; // Set to true to select all therapists by default

    rowDiv.appendChild(leftDiv);
    rowDiv.appendChild(checkbox);

    legendContainer.appendChild(rowDiv);
  });
}

// Update select all button text based on initial selection state
function updateSelectAllButtonText() {
  var therapistCheckboxes = document.querySelectorAll('.therapist-checkbox');
  var allSelected = true;

  therapistCheckboxes.forEach(function(checkbox) {
    if (!checkbox.checked) {
      allSelected = false;
    }
  });

  var selectAllButton = document.getElementById('select-all-therapists');
  if (selectAllButton) {
    selectAllButton.textContent = allSelected ? "Noņemt visus" : "Atlasīt visus";
  }
}

// Function to select/deselect all therapists
function selectAllTherapists() {
  var therapistCheckboxes = document.querySelectorAll('.therapist-checkbox');
  var allSelected = true;

  // Check if all therapists are currently selected
  therapistCheckboxes.forEach(function(checkbox) {
    if (!checkbox.checked) {
      allSelected = false;
    }
  });

  // Toggle selection based on current state
  therapistCheckboxes.forEach(function(checkbox) {
    checkbox.checked = !allSelected;
  });

  // Update button text
  document.getElementById('select-all-therapists').textContent = allSelected ? "Atlasīt visus" : "Noņemt visus";

  // Update the saved selection
  lastSelectedTherapists = getSelectedTherapistIds();

  // Trigger update
  updateCalendarAndURL();
}

// Non-admin legend
function createColorLegend(therapists) {
  var legendContainer = document.getElementById('color-legend');
  if (!legendContainer) return;
  legendContainer.innerHTML = '';

  therapists.forEach(function(therapist) {
    // Create a single row with name and badge side by side
    var rowDiv = document.createElement('div');
    rowDiv.className = 'therapist-legend-row'; // This will use flex styling

    var nameSpan = document.createElement('span');
    nameSpan.className = 'therapist-legend-name';
    nameSpan.textContent = therapist.name + ' ' + therapist.surname;

    var colorBadge = document.createElement('span');
    colorBadge.className = 'therapist-legend-badge';
    colorBadge.setAttribute('data-therapist-id', therapist.id);
    colorBadge.style.backgroundColor = getTherapistColor(therapist.id, therapists);
    colorBadge.title = "Mainīt krāsu";
    colorBadge.addEventListener('click', function(e) {
      renderColorPicker(colorBadge, therapist.id);
      e.stopPropagation();
    });

    // Put name then badge (badge on the right)
    rowDiv.appendChild(nameSpan);
    rowDiv.appendChild(colorBadge);

    legendContainer.appendChild(rowDiv);
  });
}


// Date navigation helper functions
function addDays(date, days) {
  const result = new Date(date);
  result.setDate(result.getDate() + days);
  return result;
}

function formatDateForDisplay(date) {
  return date.toLocaleDateString('lv-LV', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  });
}

// Parse date strings safely
function safeParseDateISO(dateStr) {
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) {
      return new Date(); // fallback to current date if invalid
    }
    return d;
  } catch (e) {
    console.error("Error parsing date:", e);
    return new Date();
  }
}

// Get selected therapist IDs
function getSelectedTherapistIds() {
  var therapistCheckboxes = document.querySelectorAll('.therapist-checkbox');
  var ids = [];
  therapistCheckboxes.forEach(function(box) {
    if (box.checked) ids.push(box.value);
  });
  return ids;
}

// Parse URL for initial therapist selection
function getInitialTherapistSelection() {
  try {
    const url = new URL(window.location);
    const therapistParam = url.searchParams.get('therapist_id');
    if (therapistParam) {
      return therapistParam.split(',');
    }
    return [];
  } catch (e) {
    console.error("Error parsing URL parameters:", e);
    return [];
  }
}

// Initialize checkboxes based on URL parameters
function initializeCheckboxesFromURL() {
  const selectedTherapists = getInitialTherapistSelection();
  if (selectedTherapists.length > 0) {
    // Update checkboxes based on URL parameters
    document.querySelectorAll('.therapist-checkbox').forEach(function(checkbox) {
      checkbox.checked = selectedTherapists.includes(checkbox.value);
    });
    // Update lastSelectedTherapists
    lastSelectedTherapists = [...selectedTherapists];
  } else {
    // If no therapists specified in URL, select all and update lastSelectedTherapists
    document.querySelectorAll('.therapist-checkbox').forEach(function(checkbox) {
      lastSelectedTherapists.push(checkbox.value);
    });
  }

  // Update select all button text
  updateSelectAllButtonText();
}

// Therapist Day View Functions
function showTherapistDayView(date) {
  if (isViewChanging) return;
  isViewChanging = true;

  try {
    // Store current selected therapists
    var currentSelected = getSelectedTherapistIds();
    if (currentSelected.length > 0) {
      lastSelectedTherapists = [...currentSelected];
    }

    // Hide calendar view, keep header visible
    const calendarViewHarness = document.querySelector('.fc-view-harness');
    if (calendarViewHarness) {
      calendarViewHarness.style.display = 'none';
    }

    // Show day view
    document.getElementById('therapist-day-view').style.display = 'block';

    // Update calendar and state
    if (window.calendar) {
      window.calendar.changeView('timeGridDay');
      window.calendar.gotoDate(date);
    }

    // Create a fresh date object to avoid reference issues
    currentDate = new Date(date.getTime());
    console.log('Set currentDate to:', formatDateYYYYMMDD(currentDate));
    inDayView = true;

    // Generate table content
    generateTherapistColumns();
    generateTimeSlots();

    // Fetch and display events
    setTimeout(function() {
      fetchTherapistDayEvents(currentDate);
    }, 100);

    // Set active button state
    setActiveViewButton('therapistDayBtn');
  } catch (e) {
    console.error("Error showing therapist day view:", e);
  } finally {
    isViewChanging = false;
  }
}

function setActiveViewButton(buttonName) {
  try {
    // Remove active class from all view buttons
    document.querySelectorAll('.fc-button-group .fc-button').forEach(btn => {
      btn.classList.remove('fc-button-active');
    });

    // Add active class to the specified button
    const activeButton = document.querySelector(`.fc-${buttonName}-button`);
    if (activeButton) {
      activeButton.classList.add('fc-button-active');
    }
  } catch (e) {
    console.error("Error setting active view button:", e);
  }
}

function navigateToDay(date) {
  try {
    // Prevent recursive navigation
    if (isNavigating) return;
    isNavigating = true;

    // Update calendar date
    if (window.calendar) {
      window.calendar.gotoDate(date);
    }

    // Create a fresh date object to avoid reference issues
    currentDate = new Date(date.getTime());
    console.log('Navigated to:', formatDateYYYYMMDD(currentDate));

    // Fetch events for the new date
    fetchTherapistDayEvents(currentDate);

    // Reset navigation flag after a delay
    setTimeout(() => { isNavigating = false; }, 100);
  } catch (e) {
    console.error("Error navigating to day:", e);
    isNavigating = false;
  }
}

function hideTherapistDayView() {
  if (isViewChanging) return;
  isViewChanging = true;

  try {
    // Store current view before hiding day view
    const savedView = currentCalendarView || 'dayGridMonth';
    const currentCalendarDate = window.calendar ? window.calendar.getDate() : new Date();

    // Show the calendar's internal view
    const calendarViewHarness = document.querySelector('.fc-view-harness');
    if (calendarViewHarness) {
      calendarViewHarness.style.display = '';
    }

    // Hide day view
    const dayView = document.getElementById('therapist-day-view');
    if (dayView) {
      dayView.style.display = 'none';
    }

    inDayView = false;

    // Reinitialize calendar with current settings
    initCalendarWithCurrentSettings();

    // Restore view and date
    if (window.calendar) {
      window.calendar.changeView(savedView);
      window.calendar.gotoDate(currentCalendarDate);

      // Set correct active button
      setActiveViewButton(savedView === 'dayGridMonth' ? 'dayGridMonth' : 'dayGridMonth');
    }
  } catch (e) {
    console.error("Error hiding therapist day view:", e);
  } finally {
    isViewChanging = false;
  }
}

function generateTherapistColumns() {
  try {
    const headerRow = document.getElementById('therapist-header-row');
    if (!headerRow) return;

    // Clear existing therapist columns (keep the time column)
    while (headerRow.children.length > 1) {
      headerRow.removeChild(headerRow.lastChild);
    }

    // Get therapists from Django data
    const therapists = djangoData.therapists;

    // For admin view, filter therapists based on selection
    let filteredTherapists = therapists;
    if (djangoData.is_admin) {
      if (lastSelectedTherapists.length > 0) {
        filteredTherapists = therapists.filter(t => lastSelectedTherapists.includes(t.id.toString()));
      } else {
        filteredTherapists = [];
      }
    }

    // Check if we need to enable horizontal scrolling (more than 7 therapists)
    const enableHorizontalScroll = filteredTherapists.length > 7;

    // Set up horizontal scrolling if needed
    const container = document.querySelector('.therapist-day-container');
    if (container) {
      if (enableHorizontalScroll) {
        container.style.overflowX = 'auto';
        const table = container.querySelector('.therapist-day-table');
        if (table) {
          const totalWidth = 80 + (120 * filteredTherapists.length);
          table.style.minWidth = totalWidth + 'px';
        }
      } else {
        container.style.overflowX = 'visible';
        const table = container.querySelector('.therapist-day-table');
        if (table) {
          table.style.minWidth = '';
        }
      }
    }

    // Add therapist columns
    filteredTherapists.forEach(therapist => {
      let th = document.createElement('th');
      th.className = 'therapist-column';
      th.setAttribute('data-therapist-id', therapist.id);

      // Set fixed width for therapist columns
      if (enableHorizontalScroll) {
        th.style.width = '100px';
        th.style.minWidth = '100px';
      }

      // Create wrapper for name and color badge
      let wrapper = document.createElement('div');
      wrapper.className = 'd-flex flex-column align-items-center';

      // Add therapist name
      let name = document.createElement('div');
      name.textContent = `${therapist.name} ${therapist.surname}`;
      name.className = 'therapist-name';
      wrapper.appendChild(name);

      // Add color badge
      let badge = document.createElement('div');
      badge.className = 'therapist-color-badge';
      badge.setAttribute('data-therapist-id', therapist.id);
      badge.style.backgroundColor = getTherapistColor(therapist.id, therapists);
      wrapper.appendChild(badge);

      th.appendChild(wrapper);
      headerRow.appendChild(th);
    });

    // If no therapists to display in admin view, show a message
    if (filteredTherapists.length === 0 && djangoData.is_admin) {
      let th = document.createElement('th');
      th.className = 'no-therapists-message';
      th.colSpan = 2;
      th.style.textAlign = 'center';
      th.textContent = 'Nav atlasīts neviens fizioterapeits';
      headerRow.appendChild(th);
    }
  } catch (e) {
    console.error("Error generating therapist columns:", e);
  }
}

function generateTimeSlots() {
  try {
    const tbody = document.getElementById('therapist-day-body');
    if (!tbody) return;
    tbody.innerHTML = '';

    // Get therapists from Django data
    const therapists = djangoData.therapists;

    // For admin view, filter therapists based on selection
    let filteredTherapists = therapists;
    if (djangoData.is_admin) {
      if (lastSelectedTherapists.length > 0) {
        filteredTherapists = therapists.filter(t => lastSelectedTherapists.includes(t.id.toString()));
      } else {
        filteredTherapists = [];
      }
    }

    // If no therapists to display in admin view, show a message
    if (filteredTherapists.length === 0 && djangoData.is_admin) {
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.colSpan = 2;
      cell.style.textAlign = 'center';
      cell.style.padding = '30px';
      cell.textContent = 'Atlasiet vismaz vienu fizioterapeitu, lai redzētu to grafiku';
      row.appendChild(cell);
      tbody.appendChild(row);
      return;
    }

    // Generate time slots (from 8:00 to 20:00 with 30-minute intervals)
    for (let hour = 8; hour < 20; hour++) {
      for (let minute = 0; minute < 60; minute += 30) {
        const timeString = `${hour.toString().padStart(2, '0')}:${minute.toString().padStart(2, '0')}`;
        const row = document.createElement('tr');

        // Time cell
        const timeCell = document.createElement('td');
        timeCell.className = 'time-cell';
        timeCell.textContent = timeString;
        row.appendChild(timeCell);

        // Cells for each therapist
        filteredTherapists.forEach(therapist => {
          const cell = document.createElement('td');
          cell.className = 'appointment-cell';
          cell.dataset.time = timeString;
          cell.dataset.therapistId = therapist.id;

          // Create consistent cell IDs with standardized format
          const timeCode = timeString.replace(':', '');
          cell.id = `cell-${therapist.id}-${timeCode}`;

          // Add clickable behavior for empty cells
          cell.classList.add('clickable-cell');
          cell.title = "Klikšķini lai plānotu vizīti";

          // Add click handler to redirect to visitation form
          cell.addEventListener('click', function() {
            // Check if cell already has an appointment
            if (!this.querySelector('.appointment')) {
              // Format date with explicit timezone offset to prevent any server-side conversion
              const year = currentDate.getFullYear();
              const month = String(currentDate.getMonth() + 1).padStart(2, '0');
              const day = String(currentDate.getDate()).padStart(2, '0');
              const dateStr = `${year}-${month}-${day}`;

              const [hours, minutes] = timeString.split(':');

              // Get local timezone offset
              const tzOffset = -currentDate.getTimezoneOffset();
              const tzOffsetHours = Math.floor(Math.abs(tzOffset) / 60);
              const tzOffsetMinutes = Math.abs(tzOffset) % 60;
              const tzSign = tzOffset >= 0 ? '+' : '-';
              const tzString = `${tzSign}${String(tzOffsetHours).padStart(2, '0')}:${String(tzOffsetMinutes).padStart(2, '0')}`;

              // Include timezone info in the datetime string
              const dateTimeStr = `${dateStr}T${hours}:${minutes}:00${tzString}`;

              console.log('Redirecting with date:', {
                currentDate,
                dateStr,
                timeString,
                dateTimeStr,
                tzOffset,
                tzString
              });

              // Redirect to visitation form with date, time and therapist
              window.location.href = `${VISIT_URL}?datetime=${encodeURIComponent(dateTimeStr)}&therapist_id=${therapist.id}`;
            }
          });

          row.appendChild(cell);
        });

        tbody.appendChild(row);
      }
    }
  } catch (e) {
    console.error("Error generating time slots:", e);
  }
}

async function fetchTherapistDayEvents(date) {
  try {
    // Format date as YYYY-MM-DD using the formatDateYYYYMMDD function instead of toISOString
    const dateStr = formatDateYYYYMMDD(date);
    console.log('Fetching events for date:', dateStr);

    // Get selected therapists (if any)
    let therapistParam = '';
    const isAdmin = djangoData.is_admin;

    if (isAdmin) {
      // Use the stored lastSelectedTherapists
      const selectedTherapists = lastSelectedTherapists;

      if (selectedTherapists.length > 0) {
        therapistParam = `&therapist_id=${selectedTherapists.join(',')}`;
      } else {
        // If no therapists selected in admin view, don't fetch any events
        renderTherapistDayEvents([], date);
        return;
      }
    } else {
      // Non-admin view, use the selected therapist
      if (djangoData.selected_therapist && djangoData.selected_therapist !== 'all') {
        therapistParam = `&therapist_id=${djangoData.selected_therapist}`;
      }
    }

    // Add date parameter for server-side filtering
    const url = `${djangoData.calendar_events_url}?date=${dateStr}${therapistParam}`;

    const response = await fetch(url);
    if (!response.ok) throw new Error(`Network response was not ok: ${response.status}`);

    const events = await response.json();
    renderTherapistDayEvents(events, date);
  } catch (error) {
    console.error('Error fetching events:', error);
    renderTherapistDayEvents([], date); // Render empty state on error
  }
}

function renderTherapistDayEvents(events, date) {
  try {
    // Clear any existing events first
    document.querySelectorAll('.appointment').forEach(el => el.remove());

    if (!events || events.length === 0) return;

    // Filter out canceled events
    events = events.filter(event =>
      !(event.extendedProps &&
        (event.extendedProps.status === 'atcelts' ||
         event.extendedProps.status === 'Atcelts'))
    );

    // Get therapists from Django data
    const therapists = djangoData.therapists;

    // Track cells with appointments to handle multiple appointments per cell
    const cellAppointments = {};

    // First pass: organize events by cell
    events.forEach(event => {
      try {
        // Skip events not for the selected day
        const eventDate = safeParseDateISO(event.start);
        if (eventDate.toDateString() !== date.toDateString()) return;

        // Get the event details
        const therapistId = event.extendedProps?.therapist_id;
        if (!therapistId) return;

        // Format time for cell lookup
        const hours = eventDate.getHours().toString().padStart(2, '0');
        const minutes = eventDate.getMinutes().toString().padStart(2, '0');
        const timeCode = `${hours}${minutes}`;

        // Find the cell - try multiple formats
        let cellId = `cell-${therapistId}-${timeCode}`;
        let cell = document.getElementById(cellId);

        // If not found, try without leading zeros
        if (!cell) {
          cellId = `cell-${therapistId}-${parseInt(hours)}${minutes}`;
          cell = document.getElementById(cellId);
        }

        // If still not found, try closest time slot
        if (!cell) {
          const timeSlots = document.querySelectorAll(`[data-therapist-id="${therapistId}"]`);
          if (timeSlots.length > 0) {
            const eventTimeMinutes = parseInt(hours) * 60 + parseInt(minutes);
            let closestCell = null;
            let minDiff = Infinity;

            timeSlots.forEach(slot => {
              const slotTime = slot.dataset.time;
              if (slotTime) {
                const [slotHours, slotMinutes] = slotTime.split(':').map(Number);
                const slotTimeMinutes = slotHours * 60 + slotMinutes;
                const diff = Math.abs(eventTimeMinutes - slotTimeMinutes);

                if (diff < minDiff && diff <= 30) { // within 30 min
                  minDiff = diff;
                  closestCell = slot;
                }
              }
            });

            if (closestCell) {
              cell = closestCell;
              cellId = cell.id;
            }
          }
        }

        if (!cell) return;

        // Calculate duration
        const startTime = safeParseDateISO(event.start);
        const endTime = safeParseDateISO(event.end);
        const durationMs = endTime - startTime;
        const durationMinutes = Math.max(30, durationMs / (1000 * 60)); // minimum 30 minutes
        const slots = Math.ceil(durationMinutes / 30);

        // Add event to tracking object
        if (!cellAppointments[cellId]) {
          cellAppointments[cellId] = [];
        }

        cellAppointments[cellId].push({
          event,
          therapistId,
          slots,
          startTime,
          endTime
        });
      } catch (eventError) {
        console.error(`Error processing event:`, eventError, event);
      }
    });

    // Second pass: render appointments with proper positioning
    Object.entries(cellAppointments).forEach(([cellId, appointments]) => {
      const cell = document.getElementById(cellId);
      if (!cell) return;

      // Remove clickable-cell class from cells with appointments
      cell.classList.remove('clickable-cell');

      // Check if we're on a mobile device
      const isMobile = isMobileDevice();

      // Set the cell height based on number of appointments for mobile
      if (isMobile && appointments.length > 1) {
        // Set a minimum height per appointment
        const heightPerAppointment = 30; // px
        const totalHeight = Math.max(40, appointments.length * heightPerAppointment);
        cell.style.height = `${totalHeight}px`;
        cell.style.maxHeight = `${totalHeight}px`;
      }

      // For each appointment in this cell
      appointments.forEach((appointment, index) => {
        const { event, therapistId, slots, startTime } = appointment;
        const totalAppointments = appointments.length;

        // Get status color
        const eventStatus = event.extendedProps?.status;
        const statusColor = getStatusColor(eventStatus);

        // Create appointment element
        const appt = document.createElement('div');
        appt.className = 'appointment';
        appt.style.backgroundColor = getTherapistColor(therapistId, therapists);
        appt.style.borderLeft = `4px solid ${statusColor}`; // Add status indicator

        // Different rendering for mobile vs desktop
        if (isMobile && totalAppointments > 1) {
          // Mobile with multiple appointments: stack vertically
          appt.style.position = 'relative';
          appt.style.width = '100%';
          appt.style.left = '0';
          appt.style.height = 'auto';
          appt.style.minHeight = '22px';
          appt.style.fontSize = '0.75em';
          appt.style.marginBottom = '2px';
          appt.style.marginTop = index === 0 ? '0' : '2px';
        } else {
          // Desktop or mobile with single appointment: position horizontally
          appt.style.height = `calc(${slots * 100}% - 2px)`;
          appt.style.zIndex = '1';
          appt.style.color = 'black';

          // Handle multiple appointments in same cell for desktop
          if (totalAppointments > 1) {
            // Calculate width for each appointment
            const appointmentWidth = 100 / totalAppointments;
            appt.style.width = `${appointmentWidth}%`;

            // Calculate left position based on index
            const leftPosition = appointmentWidth * index;
            appt.style.left = `${leftPosition}%`;

            // Add position: absolute
            appt.style.position = 'absolute';

            // Adjust font size for narrower elements
            if (appointmentWidth < 50) {
              appt.style.fontSize = '0.8em';
            }
          }
        }

        // Add title
        const title = document.createElement('div');
        title.className = 'appointment-title';
        title.textContent = event.title;
        title.style.color = 'black';
        title.style.fontWeight = 'normal';
        appt.appendChild(title);

        // Add time to second line
        const timeDiv = document.createElement('div');
        timeDiv.className = 'appointment-time';
        timeDiv.style.fontSize = '0.85em';
        timeDiv.style.color = 'black';
        timeDiv.style.fontWeight = 'bold';

        // Format time as start-end time range with proper formatting
        const formattedStartTime = formatTime(startTime);
        const formattedEndTime = formatTime(appointment.endTime);
        timeDiv.textContent = `${formattedStartTime} - ${formattedEndTime}`;

        appt.appendChild(timeDiv);

        // Add click handler for navigation
        if (event.url) {
          appt.style.cursor = 'pointer';
          appt.addEventListener('click', () => {
            window.location.href = event.url;
          });
        }

        cell.appendChild(appt);
      });

      // For mobile, add more padding to ensure all appointments are visible
      if (isMobile && appointments.length > 1) {
        cell.style.paddingBottom = '5px';
      }
    });
  } catch (e) {
    console.error("Error rendering events:", e);
  }
}

document.addEventListener('DOMContentLoaded', function() {
  try {
    // Store the calendar element reference
    calendarEl = document.getElementById('calendar');
    if (!calendarEl) {
      console.error("Calendar element not found");
      return;
    }

    // Add CSS to remove bold font from calendar events
    const style = document.createElement('style');
    style.textContent = `
      .fc-event-title, .fc-event-title-container, .fc-daygrid-event {
        font-weight: normal !important;
        color: black !important;
      }
      
      /* Add this to make time bold */
      .fc-event-time, .appointment-time {
        font-weight: bold !important;
      }
    `;
    document.head.appendChild(style);

    // Get therapists from Django data
    const therapists = djangoData.therapists || [];

    if (djangoData.is_admin) {
      createColorLegendList(therapists);

      // Set up the select all button for admin
      var selectAllButton = document.getElementById('select-all-therapists');
      if (selectAllButton) {
        selectAllButton.addEventListener('click', selectAllTherapists);
      }

      // Initialize checkboxes from URL parameters
      initializeCheckboxesFromURL();
    } else {
      createColorLegend(therapists);
    }

    // If no therapist is selected, don't show any events
    function initCalendar(therapistIds) {
      if (calendar) calendar.destroy();

      // If therapistIds is empty array, show no events
      var eventSource;
      if (Array.isArray(therapistIds) && therapistIds.length === 0) {
        eventSource = []; // No events
      } else {
        var therapistParam = therapistIds;
        if (Array.isArray(therapistIds)) therapistParam = therapistIds.join(',');

        // Use a function for more control over event loading
        eventSource = function(fetchInfo, successCallback, failureCallback) {
          // Build URL with parameters
          const params = new URLSearchParams();
          if (therapistParam) {
            params.append('therapist_id', therapistParam);
          }
          // Add date range parameters
          params.append('start', fetchInfo.startStr.split('T')[0]);
          params.append('end', fetchInfo.endStr.split('T')[0]);

          // Fetch events from server
          fetch(djangoData.calendar_events_url + '?' + params.toString())
            .then(response => {
              if (!response.ok) {
                throw new Error(`HTTP error! Status: ${response.status}`);
              }
              return response.json();
            })
            .then(events => {
              // Filter out canceled events
              const filteredEvents = events.filter(event =>
                !(event.extendedProps &&
                  (event.extendedProps.status === 'atcelts' ||
                   event.extendedProps.status === 'Atcelts'))
              );
              // Pass filtered events to calendar
              successCallback(filteredEvents);
            })
            .catch(error => {
              console.error('Error loading events:', error);
              failureCallback(error);
            });
        };
      }

      try {
        calendar = new FullCalendar.Calendar(calendarEl, {
          initialView: currentCalendarView,
          locale: 'lv',
          timeZone: 'local',
          firstDay: 1, // Monday as first day
          headerToolbar: {
            left: 'prev,next today datePicker',
            center: 'title',
            right: 'dayGridMonth,therapistDayBtn'
          },
          buttonText: {
            today: 'Šodien',
            month: 'Mēnesis',
            week: 'Nedēļa',
            day: 'Diena'
          },
          customButtons: {
            therapistDayBtn: {
              text: 'Diena',
              click: function() {
                showTherapistDayView(calendar.getDate());
              }
            },
            datePicker: {
              text: '📅'
            }
          },

          // Format event time to always show minutes
          eventTimeFormat: {
            hour: '2-digit',
            minute: '2-digit',
            hour12: false
          },

          // Make days in month view clickable
          dateClick: function(info) {
            showTherapistDayView(info.date);
          },

          // Hook into view changes
          datesSet: function(info) {
            // Store current view when it changes
            if (!inDayView && !isViewChanging && !isNavigating) {
              currentCalendarView = info.view.type;
            }

            // If in day view and not navigating, update the day view
            if (inDayView && !isNavigating) {
              fetchTherapistDayEvents(info.start);
            }
          },

          events: eventSource,
          eventClick: function(info) {
            if (info.event.url) {
              window.location.href = info.event.url;
              info.jsEvent.preventDefault();
            }
          },
          eventDidMount: function(info) {
            // Get colors
            var eventStatus = info.event.extendedProps.status;
            var statusColor = getStatusColor(eventStatus);
            var therapistId = info.event.extendedProps.therapist_id;
            var therapistColor = getTherapistColor(therapistId, therapists);

            // Apply colors
            info.el.style.backgroundColor = therapistColor;
            info.el.style.borderColor = statusColor;

            // Add left border for status
            info.el.style.borderLeft = `4px solid ${statusColor}`;
            info.el.style.borderRadius = '3px';

            // Ensure text is not bold and is black
            const titleEl = info.el.querySelector('.fc-event-title');
            if (titleEl) {
              titleEl.style.fontWeight = 'normal';
              titleEl.style.color = 'black';

            }
            const timeEl = info.el.querySelector('.fc-event-time');
            if (timeEl) {
              timeEl.style.fontWeight = 'bold';
            }

            // Hide the dot since we're using border instead
            const dot = info.el.querySelector('.fc-daygrid-event-dot');
            if (dot) {
              dot.style.display = 'none';
            }

            // Add tooltip
            if (info.event.extendedProps && info.event.extendedProps.therapist) {
              let statusText = '';
              switch(eventStatus) {
                case 'ieplanots': statusText = 'Ieplānots'; break;
                case 'izpildits': statusText = 'Izpildīts'; break;
                case 'apmaksats': statusText = 'Apmaksāts'; break;
                case 'atcelts': statusText = 'Atcelts'; break;
                case 'partraukums': statusText = 'Pārtraukums'; break;
                default: statusText = eventStatus;
              }
              info.el.title = info.event.title + '\nFizioterapeits: ' + info.event.extendedProps.therapist + '\nStatuss: ' + statusText;
            }
          },

          loading: function(bool) {
            document.body.style.cursor = bool ? 'wait' : 'default';
          }
        });

        calendar.render();
        window.calendar = calendar;
        calendarInitialized = true;

        // Initialize date picker
        initializeDatePicker();

        // Set up navigation buttons
        setupNavButtonListeners();
      } catch (calendarError) {
        console.error("Error initializing calendar:", calendarError);
      }
    }

    function setupNavButtonListeners() {
      try {
        // Handle prev/next/today buttons in day view
        const buttons = {
          prev: document.querySelector('.fc-prev-button'),
          next: document.querySelector('.fc-next-button'),
          today: document.querySelector('.fc-today-button')
        };

        // Set up handlers for each button
        Object.entries(buttons).forEach(([key, button]) => {
          if (!button) return;

          button.addEventListener('click', function(e) {
            if (!inDayView) return;

            e.preventDefault();
            e.stopPropagation();
            e.stopImmediatePropagation();

            if (key === 'prev') {
              navigateToDay(addDays(currentDate, -1));
            } else if (key === 'next') {
              navigateToDay(addDays(currentDate, 1));
            } else if (key === 'today') {
              navigateToDay(new Date());
            }

            return false;
          }, true);
        });

        // Handle view buttons
        function setupViewButton(selector, viewType) {
          document.querySelectorAll(selector).forEach(btn => {
            btn.addEventListener('click', function(e) {
              if (inDayView) {
                e.preventDefault();
                e.stopPropagation();
                e.stopImmediatePropagation();
                currentCalendarView = viewType;
                hideTherapistDayView();
                return false;
              } else {
                currentCalendarView = viewType;
              }
            }, true);
          });
        }

        setupViewButton('.fc-dayGridMonth-button', 'dayGridMonth');
      } catch (e) {
        console.error("Error setting up nav button listeners:", e);
      }
    }

    // Initialize calendar with current settings
    function initCalendarWithCurrentSettings() {
      try {
        var therapistIds = getSelectedTherapistIds();

        // Store current state
        const currentCalendarDate = calendar ? calendar.getDate() : new Date();
        const viewToRestore = currentCalendarView;

        // Clean up existing date picker
        cleanupDatePicker();

        // Clear and reinitialize
        calendar = null;
        if (calendarEl) calendarEl.innerHTML = '';

        // Initialize with proper selection
        initCalendar(therapistIds.length > 0 ? therapistIds :
                    djangoData.is_admin ? [] :
                    djangoData.selected_therapist || 'all');

        // Restore view and date
        if (calendar) {
          calendar.changeView(viewToRestore);
          calendar.gotoDate(currentCalendarDate);

          // Set active button
          document.querySelectorAll('.fc-button-group .fc-button').forEach(btn => {
            btn.classList.remove('fc-button-active');
            if (btn.classList.contains(`fc-${viewToRestore}-button`)) {
              btn.classList.add('fc-button-active');
            }
          });
        }
      } catch (e) {
        console.error("Error initializing calendar with current settings:", e);
      }
    }

    // Checkbox logic for admin
    if (djangoData.is_admin) {
      var therapistCheckboxes = document.querySelectorAll('.therapist-checkbox');

      function updateCalendarAndURL() {
        try {
          var therapistIds = getSelectedTherapistIds();

          // Update lastSelectedTherapists
          lastSelectedTherapists = [...therapistIds];

          // Update select all button text
          updateSelectAllButtonText();

          // Update URL
          try {
            var url = new URL(window.location);
            if (therapistIds.length === 0) {
              url.searchParams.delete('therapist_id');
            } else {
              url.searchParams.set('therapist_id', therapistIds.join(','));
            }
            window.history.pushState({}, '', url);
          } catch (urlError) {
            console.error("Error updating URL:", urlError);
          }

          if (!inDayView) {
            // Regular view - preserve current view and date
            const currentView = calendar ? calendar.view.type : currentCalendarView;
            const currentDate = calendar ? calendar.getDate() : new Date();

            // Reinitialize
            initCalendarWithCurrentSettings();

            // Restore view and date
            if (window.calendar) {
              window.calendar.changeView(currentView);
              window.calendar.gotoDate(currentDate);
            }
          } else {
            // Day view - rebuild tables and refresh events
            generateTherapistColumns();
            generateTimeSlots();
            fetchTherapistDayEvents(currentDate);
          }
        } catch (e) {
          console.error("Error updating calendar and URL:", e);
        }
      }

      // Add change handlers to checkboxes
      therapistCheckboxes.forEach(function(box) {
        box.addEventListener('change', function(e) {
          updateCalendarAndURL();
          e.stopPropagation();
        });
      });

      // Initialize calendar with selected therapists
      const initialTherapists = getInitialTherapistSelection();
      if (initialTherapists.length > 0) {
        lastSelectedTherapists = [...initialTherapists];
        initCalendar(initialTherapists);
      } else {
        // When no therapists are specified in URL, select all
        const allTherapistIds = therapists.map(t => t.id.toString());
        lastSelectedTherapists = [...allTherapistIds];
        initCalendar(allTherapistIds);
      }
    } else {
      // Non-admin initialization
      var initialTherapist = djangoData.selected_therapist || 'all';
      initCalendar(initialTherapist);
    }

    // Make helper functions available globally for debugging
    window.setTherapistColor = setTherapistColor;
    window.updateLegendColors = updateLegendColors;
    window.updateCalendarColors = updateCalendarColors;
    window.initCalendarWithCurrentSettings = initCalendarWithCurrentSettings;
    window.updateCalendarAndURL = updateCalendarAndURL;
    window.debugCalendarState = debugCalendarState;
    window.formatDateYYYYMMDD = formatDateYYYYMMDD;
  } catch (e) {
    console.error("Error in main initialization:", e);
  }
});