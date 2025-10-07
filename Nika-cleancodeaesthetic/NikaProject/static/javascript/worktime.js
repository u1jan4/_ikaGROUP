document.addEventListener('DOMContentLoaded', function() {
    // Make sure userIsTherapist is defined
    if (typeof window.userIsTherapist === 'undefined') {
        window.userIsTherapist = document.getElementById('id_therapist') &&
                                document.getElementById('id_therapist').disabled;
    }

    // Style all therapist fields to be consistent
    function styleTherapistFields() {
        // Style form therapist field
        const therapistField = document.getElementById('id_therapist');
        if (therapistField && window.userIsTherapist) {
            therapistField.disabled = true;
            therapistField.classList.add('form-control');
            therapistField.style.backgroundColor = '#f8f9fa';
            therapistField.style.opacity = '0.8';
            therapistField.style.color = '#495057';
            therapistField.style.borderColor = '#ced4da';
            therapistField.style.boxShadow = 'none';
        }

        // Style filter therapist dropdown
        const therapistFilterDropdown = document.getElementById('filter-therapist');
        if (therapistFilterDropdown && window.userIsTherapist) {
            therapistFilterDropdown.disabled = true;
            therapistFilterDropdown.style.backgroundColor = '#f8f9fa';
            therapistFilterDropdown.style.opacity = '0.8';
            therapistFilterDropdown.style.color = '#495057';
            therapistFilterDropdown.style.borderColor = '#ced4da';
            therapistFilterDropdown.style.boxShadow = 'none';
        }
    }

    // Run styling immediately and after a short delay to ensure it's applied
    styleTherapistFields();
    setTimeout(styleTherapistFields, 300);

    // Form functionality - weekly repeat toggles
    const repeatCheckbox = document.getElementById('id_repeat');
    const repeatUntilGroup = document.getElementById('repeat-until-group');
    const repeatUntilInput = document.getElementById('id_repeat_until');
    const dateField = document.getElementById('id_date');
    const form = document.querySelector('.form-section form');

    function toggleRepeat() {
        if (repeatCheckbox && repeatCheckbox.checked) {
            repeatUntilGroup.style.display = '';
        } else {
            repeatUntilGroup.style.display = 'none';
            if (repeatUntilInput) repeatUntilInput.value = '';
        }
    }

    if (repeatCheckbox) {
        toggleRepeat();
        repeatCheckbox.addEventListener('change', toggleRepeat);
    }

    // Check for break client
    checkBreakClient();

    // TABLE FILTERING AND SORTING FUNCTIONALITY
    const tableContainer = document.getElementById('breaks-table-container');
    if (!tableContainer) return;

    // Get filter controls
    const sortSelect = document.getElementById('sort-by');
    const groupSelect = document.getElementById('group-by');
    const dateFrom = document.getElementById('date-from');
    const dateTo = document.getElementById('date-to');
    const filterTherapist = document.getElementById('filter-therapist');
    const clearFiltersBtn = document.getElementById('clear-filters');
    const sortableHeaders = document.querySelectorAll('.sortable');
    const tbody = document.getElementById('breaks-tbody');

    // Keep a reference to the original rows
    let originalRows = [];
    document.querySelectorAll('.break-row.original-row').forEach(row => {
        originalRows.push(row.cloneNode(true));
    });

    // Clear filters button
    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener('click', function() {
            // Reset all form inputs
            if (sortSelect) sortSelect.value = 'date-asc';
            if (groupSelect) groupSelect.value = 'none';
            if (dateFrom) dateFrom.value = '';
            if (dateTo) dateTo.value = '';
            if (filterTherapist && !window.userIsTherapist) filterTherapist.value = 'all';

            // Force rebuild the table from original rows
            rebuildTable();
        });
    }

    // Group related breaks (those with the same sequence_id)
    function groupRelatedBreaks(rows) {
        const groups = {};
        const singles = [];

        rows.forEach(row => {
            const sequenceId = row.getAttribute('data-sequence-id');
            if (sequenceId && sequenceId !== 'null' && sequenceId !== '') {
                if (!groups[sequenceId]) {
                    groups[sequenceId] = [];
                }
                groups[sequenceId].push(row);
            } else {
                singles.push(row);
            }
        });

        return { groups, singles };
    }

    // Create a consolidated row for a multi-day break
    function createMultiDayBreakRow(breakGroup) {
        // Sort the breaks by date
        breakGroup.sort((a, b) => {
            const dateA = new Date(a.getAttribute('data-date'));
            const dateB = new Date(b.getAttribute('data-date'));
            return dateA - dateB;
        });

        // Get first and last dates
        const firstBreak = breakGroup[0];
        const lastBreak = breakGroup[breakGroup.length - 1];

        const startDate = new Date(firstBreak.getAttribute('data-date'));
        const endDate = new Date(lastBreak.getAttribute('data-date'));

        const therapistId = firstBreak.getAttribute('data-therapist-id');
        const therapistName = firstBreak.getAttribute('data-therapist');
        const startTime = firstBreak.getAttribute('data-time');
        const duration = firstBreak.getAttribute('data-duration');
        const sequenceId = firstBreak.getAttribute('data-sequence-id');

        // Collect all IDs
        const allIds = breakGroup.map(row => row.getAttribute('data-id')).join(',');

        // Format dates
        const formatOptions = { day: 'numeric', month: 'numeric', year: 'numeric' };
        const formattedStartDate = startDate.toLocaleDateString('lv-LV', formatOptions);
        const formattedEndDate = endDate.toLocaleDateString('lv-LV', formatOptions);

        // Create new row
        const newRow = document.createElement('tr');
        newRow.className = 'break-row multi-day-break';
        newRow.setAttribute('data-therapist-id', therapistId);
        newRow.setAttribute('data-therapist', therapistName);
        newRow.setAttribute('data-date', firstBreak.getAttribute('data-date'));
        newRow.setAttribute('data-time', startTime);
        newRow.setAttribute('data-datetime', firstBreak.getAttribute('data-datetime'));
        newRow.setAttribute('data-duration', duration);
        newRow.setAttribute('data-week', firstBreak.getAttribute('data-week'));
        newRow.setAttribute('data-sequence-id', sequenceId);
        newRow.setAttribute('data-all-ids', allIds);

        const dateRange = formattedStartDate === formattedEndDate
            ? formattedStartDate
            : `${formattedStartDate} - ${formattedEndDate}`;

        newRow.innerHTML = `
            <td>${therapistName}</td>
            <td>${dateRange} <span style="padding: 0.25em 0.6em; font-size: 75%; font-weight: 700; line-height: 1; color: white; background-color: #e85c26; border-radius: 0.375rem; vertical-align: baseline; white-space: nowrap">${breakGroup.length} dienas</span></td>
            <td>${startTime}</td>
            <td>${duration} min</td>
            <td>
                <button type="button" class="delete-btn delete-sequence"
                        data-sequence-id="${sequenceId}"
                        data-ids="${allIds}"><i class="fa-solid fa-trash"></i></button>
            </td>
        `;

        return newRow;
    }

    // Filter rows based on current filters
    function filterRows(rows) {
        // Get filter values
        const fromDate = dateFrom && dateFrom.value ? new Date(dateFrom.value) : null;
        const toDate = dateTo && dateTo.value ? new Date(dateTo.value) : null;
        const therapistFilter = filterTherapist ? filterTherapist.value : 'all';

        // Apply filters
        return rows.filter(row => {
            const therapistId = row.getAttribute('data-therapist-id');
            const rowDateStr = row.getAttribute('data-date');
            if (!rowDateStr) return false;

            const rowDate = new Date(rowDateStr);

            // Apply date filters
            if (fromDate && rowDate < fromDate) return false;
            if (toDate && rowDate > toDate) return false;

            // Apply therapist filter - this is the key part
            if (therapistFilter !== 'all' && String(therapistId) !== String(therapistFilter)) return false;

            return true;
        });
    }

    // Rebuilds the table completely from filtered original rows
    function rebuildTable() {
        if (!tbody) return;

        // Clear the current table
        while (tbody.firstChild) {
            tbody.removeChild(tbody.firstChild);
        }

        // Get filtered rows first
        const filteredRows = filterRows(originalRows);

        // If no rows match filters, show empty message
        if (filteredRows.length === 0) {
            const emptyRow = document.createElement('tr');
            emptyRow.innerHTML = '<td colspan="5" class="text-center">Nav atrasts neviens grafiks ar norādītajiem filtriem</td>';
            tbody.appendChild(emptyRow);
            return;
        }

        // Group related breaks from the filtered rows
        const { groups, singles } = groupRelatedBreaks(filteredRows);

        // First add single breaks
        singles.forEach(row => {
            const newRow = row.cloneNode(true);
            tbody.appendChild(newRow);
        });

        // Then add grouped breaks as consolidated rows
        Object.values(groups).forEach(breakGroup => {
            if (breakGroup.length > 1) {
                const consolidatedRow = createMultiDayBreakRow(breakGroup);
                tbody.appendChild(consolidatedRow);
            } else {
                // If there's only one in the group, treat it as a single
                const newRow = breakGroup[0].cloneNode(true);
                tbody.appendChild(newRow);
            }
        });

        // Apply sorting and grouping to visible rows
        applySortingAndGrouping();

        // Add event listeners to delete buttons
        addDeleteListeners();
    }

    // Apply sorting and grouping to the table
    function applySortingAndGrouping() {
        if (!tbody) return;

        const sort = sortSelect ? sortSelect.value : 'date-asc';
        const group = groupSelect ? groupSelect.value : 'none';

        // Get all break rows (now filtered already)
        const allRows = Array.from(tbody.querySelectorAll('.break-row'));
        if (allRows.length === 0) return;

        // Remove any existing group headers
        tbody.querySelectorAll('.group-header').forEach(el => el.remove());

        // Sort rows
        allRows.sort((a, b) => {
            try {
                if (sort === 'date-asc' || sort === 'date-desc') {
                    const dateStrA = a.getAttribute('data-datetime');
                    const dateStrB = b.getAttribute('data-datetime');
                    const dateA = new Date(dateStrA).getTime();
                    const dateB = new Date(dateStrB).getTime();

                    if (isNaN(dateA) || isNaN(dateB)) return 0;

                    return sort === 'date-asc' ? dateA - dateB : dateB - dateA;
                }
                else if (sort === 'therapist') {
                    const valueA = a.getAttribute('data-therapist') || '';
                    const valueB = b.getAttribute('data-therapist') || '';
                    return valueA.localeCompare(valueB);
                }
                else if (sort === 'duration') {
                    const valueA = parseInt(a.getAttribute('data-duration') || '0');
                    const valueB = parseInt(b.getAttribute('data-duration') || '0');
                    return valueA - valueB;
                }
                return 0;
            } catch (error) {
                console.error('Error sorting:', error);
                return 0;
            }
        });

        // Apply grouping if needed
        if (group === 'none') {
            // Reorder rows based on sort order
            allRows.forEach(row => {
                // Detach row from current position
                if (row.parentNode) {
                    row.parentNode.removeChild(row);
                }
                // Reattach at the end in sorted order
                tbody.appendChild(row);
            });
        } else {
            // Group rows
            const groups = {};

            // Remove all rows from their current position
            allRows.forEach(row => {
                if (row.parentNode) {
                    row.parentNode.removeChild(row);
                }

                let groupKey, groupTitle;
                if (group === 'therapist') {
                    groupKey = row.getAttribute('data-therapist-id') || 'unknown';
                    groupTitle = row.getAttribute('data-therapist') || 'Unknown';
                } else if (group === 'date') {
                    groupKey = row.getAttribute('data-date') || 'unknown';
                    try {
                        const dateObj = new Date(groupKey);
                        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
                        groupTitle = dateObj.toLocaleDateString('lv-LV', options);
                    } catch (e) {
                        groupTitle = groupKey;
                    }
                } else if (group === 'week') {
                    groupKey = row.getAttribute('data-week') || 'unknown';
                    const [year, week] = groupKey.split('-');
                    groupTitle = `${year}. gada ${week}. nedēļa`;
                }

                if (!groups[groupKey]) {
                    groups[groupKey] = { title: groupTitle, rows: [] };
                }
                groups[groupKey].rows.push(row);
            });

            // Insert group headers and rows in the right order
            Object.entries(groups).forEach(([key, group]) => {
                // Create and insert group header
                const headerRow = document.createElement('tr');
                headerRow.className = 'group-header';
                headerRow.innerHTML = `<td colspan="5">${group.title}</td>`;
                tbody.appendChild(headerRow);

                // Add rows in this group after the header
                group.rows.forEach(row => {
                    tbody.appendChild(row);
                });
            });
        }
    }

    // Add event listeners to delete sequence buttons
    function addDeleteListeners() {
        document.querySelectorAll('.delete-sequence').forEach(button => {
            button.addEventListener('click', function() {
                if (confirm('Vai tiešām vēlaties dzēst visu pārtraukumu sēriju?')) {
                    const breakIds = this.getAttribute('data-ids').split(',');
                    deleteBreakSequence(breakIds);
                }
            });
        });
    }

    // Delete a sequence of breaks
    function deleteBreakSequence(breakIds) {
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        // Create a form dynamically
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = '/darba_laiki_nodzest_seriju/'; // You'll need to create this endpoint
        form.style.display = 'none';

        // Add CSRF token
        const csrfInput = document.createElement('input');
        csrfInput.type = 'hidden';
        csrfInput.name = 'csrfmiddlewaretoken';
        csrfInput.value = csrfToken;
        form.appendChild(csrfInput);

        // Add break IDs
        const idsInput = document.createElement('input');
        idsInput.type = 'hidden';
        idsInput.name = 'break_ids';
        idsInput.value = breakIds.join(',');
        form.appendChild(idsInput);

        // Submit the form
        document.body.appendChild(form);
        form.submit();
    }

    // Add event listeners
    if (sortSelect) sortSelect.addEventListener('change', rebuildTable);
    if (groupSelect) groupSelect.addEventListener('change', rebuildTable);
    if (dateFrom) dateFrom.addEventListener('change', rebuildTable);
    if (dateTo) dateTo.addEventListener('change', rebuildTable);
    if (filterTherapist) filterTherapist.addEventListener('change', rebuildTable);

    // Click on column headers to sort
    sortableHeaders.forEach(header => {
        header.addEventListener('click', () => {
            if (!sortSelect) return;

            const sortType = header.getAttribute('data-sort');
            let newSort;

            if (sortType === 'date' || sortType === 'time') {
                newSort = sortSelect.value === 'date-asc' ? 'date-desc' : 'date-asc';
            } else if (sortType === 'therapist') {
                newSort = 'therapist';
            } else if (sortType === 'duration') {
                newSort = 'duration';
            }

            if (newSort) {
                sortSelect.value = newSort;
                rebuildTable();
            }
        });
    });

    // Initialize table on page load
    rebuildTable();

    // Function to set up break client
    function checkBreakClient() {
        const clientIdField = document.getElementById('id_client_id');
        if (!clientIdField) return;

        let breakClientId = clientIdField.value;
        if (!breakClientId) {
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]');
            if (!csrfToken) return;

            fetch('/api/break_client/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken.value,
                },
                body: JSON.stringify({ action: 'get_or_create' })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success && data.client_id) {
                    clientIdField.value = data.client_id;
                }
            })
            .catch(error => {
                console.error("Error checking break client:", error);
            });
        }
    }
});