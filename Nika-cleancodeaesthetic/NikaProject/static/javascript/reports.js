document.addEventListener('DOMContentLoaded', function() {
  const previewSection = document.getElementById('previewSection');
  const closeBtn = document.getElementById('closePreview');

  // Get relevant input elements based on user role
  const isStaffOnly = window.userIsStaff === true && window.userIsSuperuser !== true && !window.userIsTherapist;
  const isRegularUser = !window.userIsStaff && !window.userIsSuperuser;
  const isTherapistStaff = window.userIsStaff && window.userIsTherapist;

  let dateInput, startDateInput, endDateInput, reportViewSelect;

  if (isStaffOnly) {
    // Staff (non-superuser) mode: single date and hidden report view
    dateInput = document.getElementById('single_date');
    startDateInput = document.getElementById('start_date'); // hidden
    endDateInput = document.getElementById('end_date');     // hidden
    reportViewSelect = document.getElementById('report_view'); // hidden with fixed value
  } else {
    // Normal mode: date range and report type selection
    startDateInput = document.getElementById('start_date');
    endDateInput = document.getElementById('end_date');
    reportViewSelect = document.getElementById('report_view');

    // For regular users or therapist-staff, pre-select and disable the report view dropdown
    if ((isRegularUser || isTherapistStaff) && reportViewSelect) {
      reportViewSelect.value = 'therapist_view';
      reportViewSelect.disabled = true;
      // Apply disabled styling
      reportViewSelect.style.backgroundColor = '#f8f9fa';
      reportViewSelect.style.opacity = '0.8';
      reportViewSelect.style.color = '#495057';
      reportViewSelect.style.borderColor = '#ced4da';
      reportViewSelect.style.boxShadow = 'none';
    }
  }

  // Date preset buttons
  const todayPresetBtn = document.getElementById('today-preset');
  const prevMonthPresetBtn = document.getElementById('prev-month-preset');

  // Helper function to format date as YYYY-MM-DD
  function formatDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  // Initialize flatpickr and set up change handlers
  function setupFlatpickr() {
    if (isStaffOnly && dateInput) {
      if (dateInput._flatpickr) {
        // Reset handlers to avoid duplicates
        dateInput._flatpickr.destroy();
      }

      // Initialize flatpickr for staff users
      flatpickr("#single_date", {
        defaultDate: new Date(),
        disableMobile: true,
        dateFormat: "Y-m-d",
        locale: "lv",
        onChange: function(selectedDates, dateStr) {
          // Copy to hidden fields
          if (startDateInput) startDateInput.value = dateStr;
          if (endDateInput) endDateInput.value = dateStr;
          autoPreview();
        }
      });

      // Today preset for staff users
      if (todayPresetBtn) {
        todayPresetBtn.addEventListener('click', function() {
          const today = new Date();
          const dateStr = formatDate(today);

          // Update flatpickr
          if (dateInput._flatpickr) {
            dateInput._flatpickr.setDate(today);
          } else {
            dateInput.value = dateStr;
            if (startDateInput) startDateInput.value = dateStr;
            if (endDateInput) endDateInput.value = dateStr;
            autoPreview();
          }
        });
      }
    } else {
      // For superusers, regular users, and therapist-staff
      if (startDateInput && startDateInput._flatpickr) {
        startDateInput._flatpickr.destroy();
      }
      if (endDateInput && endDateInput._flatpickr) {
        endDateInput._flatpickr.destroy();
      }

      // Initialize flatpickr for date range users
      flatpickr("#start_date", {
        defaultDate: new Date(),
        disableMobile: true,
        dateFormat: "Y-m-d",
        locale: "lv",
        onChange: function() { autoPreview(); }
      });

      flatpickr("#end_date", {
        defaultDate: new Date(),
        disableMobile: true,
        dateFormat: "Y-m-d",
        locale: "lv",
        onChange: function() { autoPreview(); }
      });

      // Preset buttons for date range users
      if (todayPresetBtn) {
        todayPresetBtn.addEventListener('click', function() {
          const today = new Date();

          if (startDateInput._flatpickr) {
            startDateInput._flatpickr.setDate(today);
          }
          if (endDateInput._flatpickr) {
            endDateInput._flatpickr.setDate(today);
          }
        });
      }

      if (prevMonthPresetBtn) {
        prevMonthPresetBtn.addEventListener('click', function() {
          const today = new Date();
          const firstDayPrevMonth = new Date(today.getFullYear(), today.getMonth() - 1, 1);
          const lastDayPrevMonth = new Date(today.getFullYear(), today.getMonth(), 0);

          if (startDateInput._flatpickr) {
            startDateInput._flatpickr.setDate(firstDayPrevMonth);
          }
          if (endDateInput._flatpickr) {
            endDateInput._flatpickr.setDate(lastDayPrevMonth);
          }
        });
      }

      // Add change handler for report view select (only if not regular user or therapist-staff)
      if (reportViewSelect && !isRegularUser && !isTherapistStaff) {
        reportViewSelect.addEventListener('change', autoPreview);
      }
    }
  }

  // Ensure flatpickr is set up properly
  setupFlatpickr();

  // Also set up after a delay to handle any race conditions
  setTimeout(setupFlatpickr, 500);

  // Auto-preview functionality
  function autoPreview() {
    if (isStaffOnly) {
      const date = dateInput ? dateInput.value : '';

      if (date) {
        // Copy single date to both start and end date hidden inputs
        if (startDateInput) startDateInput.value = date;
        if (endDateInput) endDateInput.value = date;
        generatePreview(date, date, 'visitation_view');
      } else {
        document.getElementById('previewContent').innerHTML =
          '<div id="loadingMessage" style="text-align: center;font-size: 20px;">Izvēlieties datumu, lai redzētu priekšskatījumu</div>';
        document.getElementById('sheetTabs').innerHTML = '';
      }
    } else {
      const startDate = startDateInput ? startDateInput.value : '';
      const endDate = endDateInput ? endDateInput.value : '';
      let reportView = reportViewSelect ? reportViewSelect.value : '';

      // For regular users or therapist-staff, always use therapist_view
      if (isRegularUser || isTherapistStaff) {
        reportView = 'therapist_view';
      }

      if (startDate && endDate && reportView) {
        generatePreview(startDate, endDate, reportView);
      } else {
        document.getElementById('previewContent').innerHTML =
          '<div id="loadingMessage" style="text-align: center;font-size: 20px;">Izvēlieties datumu un atskaites veidu, lai redzētu priekšskatījumu</div>';
        document.getElementById('sheetTabs').innerHTML = '';
      }
    }
  }

  // Ensure date input changes trigger preview for staff users
  if (isStaffOnly && dateInput) {
    dateInput.addEventListener('change', function() {
      if (startDateInput) startDateInput.value = this.value;
      if (endDateInput) endDateInput.value = this.value;
      autoPreview();
    });
  }

  // Close preview button
  if (closeBtn) {
    closeBtn.addEventListener('click', function() {
      previewSection.style.display = 'none';
    });
  }

  function generatePreview(startDate, endDate, reportView) {
    // Reset content
    document.getElementById('sheetTabs').innerHTML = '';
    document.getElementById('previewContent').innerHTML = '<div id="loadingMessage" style="text-align: center;font-size: 20px;">Ģenerē priekšskatījumu...</div>';

    let url;
    if (isStaffOnly) {
      // For staff only, use single_date parameter
      url = `/reports/preview/?single_date=${encodeURIComponent(startDate)}`;
    } else {
      // Normal view with date range and report type
      url = `/reports/preview/?start_date=${encodeURIComponent(startDate)}&end_date=${encodeURIComponent(endDate)}&report_view=${encodeURIComponent(reportView)}`;
    }

    // Fetch preview data
    fetch(url)
      .then(response => {
        if (!response.ok) {
          // Try to parse the error message from the JSON response
          return response.json().then(errorData => {
            throw new Error(errorData.error || `HTTP error! status: ${response.status}`);
          }).catch(jsonError => {
            // If we can't parse JSON (or other error), fall back to generic message
            throw new Error(`HTTP error! status: ${response.status}`);
          });
        }
        return response.json();
      })
      .then(data => {
        if (data.error) {
          throw new Error(data.error);
        }
        displayPreview(data.sheets);
      })
      .catch(error => {
        console.error('Error:', error);
        document.getElementById('previewContent').innerHTML =
          `<div class="error-message">${error.message}</div>`;
      });
  }

  function displayPreview(sheets) {
    const tabsContainer = document.getElementById('sheetTabs');
    const contentContainer = document.getElementById('previewContent');

    tabsContainer.innerHTML = '';
    contentContainer.innerHTML = '';

    const sheetNames = Object.keys(sheets);

    if (sheetNames.length === 0) {
      contentContainer.innerHTML = '<div class="error-message">Nav datu priekšskatījumam</div>';
      return;
    }

    // Create tabs only if there's more than one sheet
    if (sheetNames.length > 1) {
      sheetNames.forEach((sheetName, index) => {
        const tab = document.createElement('div');
        tab.className = `sheet-tab ${index === 0 ? 'active' : ''}`;
        tab.textContent = sheetName;
        tab.setAttribute('data-sheet', sheetName);
        tab.addEventListener('click', function() {
          switchSheet(sheetName);
        });
        tabsContainer.appendChild(tab);
      });
    }

    // Create content for each sheet
    sheetNames.forEach((sheetName, index) => {
      const sheetDiv = document.createElement('div');
      sheetDiv.className = `sheet-content ${index === 0 ? 'active' : ''}`;
      sheetDiv.setAttribute('data-sheet', sheetName);

      // Add sheet title if multiple sheets
      if (sheetNames.length > 1) {
        const title = document.createElement('h4');
        title.textContent = sheetName;
        title.style.marginBottom = '15px';
        sheetDiv.appendChild(title);
      }

      const table = createTableFromData(sheets[sheetName]);
      sheetDiv.appendChild(table);
      contentContainer.appendChild(sheetDiv);
    });
  }

  function switchSheet(sheetName) {
    // Update tabs
    document.querySelectorAll('.sheet-tab').forEach(tab => {
      tab.classList.remove('active');
    });
    const activeTab = document.querySelector(`[data-sheet="${sheetName}"].sheet-tab`);
    if (activeTab) activeTab.classList.add('active');

    // Update content
    document.querySelectorAll('.sheet-content').forEach(content => {
      content.classList.remove('active');
    });
    const activeContent = document.querySelector(`[data-sheet="${sheetName}"].sheet-content`);
    if (activeContent) activeContent.classList.add('active');
  }

  function createTableFromData(data) {
    const table = document.createElement('table');
    table.className = 'preview-table';

    if (!data || data.length === 0) {
      const row = document.createElement('tr');
      const cell = document.createElement('td');
      cell.textContent = 'Nav datu';
      cell.colSpan = 1;
      row.appendChild(cell);
      table.appendChild(row);
      return table;
    }

    // Find therapist column index if user is non-staff or therapist-staff
    let therapistColIndex = -1;
    if ((isRegularUser || isTherapistStaff) && data.length > 0 && data[0]) {
      therapistColIndex = data[0].findIndex(header =>
        header === 'Fizioteirapeits' || header === 'Fizioterapeits' || header === 'Terapeits'
      );
    }

    data.forEach((rowData, rowIndex) => {
      const row = document.createElement('tr');

      if (!rowData || rowData.length === 0) {
        const cell = document.createElement('td');
        cell.textContent = '';
        row.appendChild(cell);
      } else {
        rowData.forEach((cellData, cellIndex) => {
          const cell = document.createElement(rowIndex === 0 || rowIndex === 2 ? 'th' : 'td');
          cell.textContent = cellData !== null && cellData !== undefined ? cellData : '';
          cell.title = cell.textContent; // Tooltip for long text

          // Add special styling for totals and headers
          if (typeof cellData === 'string') {
            if (cellData.includes('Grand Total') || cellData.includes('Total') ||
                cellData.includes('Kopā')) {
              cell.style.fontWeight = 'bold';
              cell.style.backgroundColor = '#f0f0f0';
            }
          }

          // For non-staff users or therapist-staff, style the therapist column as disabled
          if ((isRegularUser || isTherapistStaff) && therapistColIndex === cellIndex) {
            // Apply the same styling as disabled fields
            cell.style.backgroundColor = '#f8f9fa';
            cell.style.opacity = '0.8';
            cell.style.color = '#495057';
            cell.style.borderColor = '#ced4da';
            cell.style.boxShadow = 'none';

            // Add italic styling for better visual distinction
            if (rowIndex > 0) {
              cell.style.fontStyle = 'italic';
            }
          }

          row.appendChild(cell);
        });
      }

      table.appendChild(row);
    });

    return table;
  }

  // Trigger initial preview if data is available
  if (isStaffOnly) {
    if (dateInput && dateInput.value) {
      autoPreview();
    }
  } else {
    if (startDateInput && startDateInput.value &&
        endDateInput && endDateInput.value) {
      // For regular users or therapist-staff, we don't need to check reportViewSelect.value
      // as we're forcing it to be 'therapist_view'
      autoPreview();
    }
  }
});