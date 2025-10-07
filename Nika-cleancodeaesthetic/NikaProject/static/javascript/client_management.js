document.addEventListener('DOMContentLoaded', function () {
  const nameInput = document.getElementById('id_name');
  const surnameInput = document.getElementById('id_surname');
  const phoneInput = document.getElementById('id_phone');

  const autocompleteInputs = [
    {input: nameInput, container: document.getElementById('search_name-suggestions'), field: 'name'},
    {input: surnameInput, container: document.getElementById('search_surname-suggestions'), field: 'surname'},
    {input: phoneInput, container: document.getElementById('search_phone-suggestions'), field: 'phone'},
  ];

  let debounceTimer = null;
  let currentFocus = -1;
  let currentSuggestions = [];
  let lastAutofilledClientId = null;

  autocompleteInputs.forEach(({input, container, field}) => {
    if (!input) return;

    input.addEventListener('input', function() {
      const query = this.value.trim();

      clearTimeout(debounceTimer);

      if (query.length < 2) {
        hideSuggestions(container);
        return;
      }

      debounceTimer = setTimeout(() => {
        fetchSuggestions(query, container, input, field);
      }, 300);
    });

    input.addEventListener('keydown', function(e) {
      const suggestions = container.querySelectorAll('.autocomplete-suggestion');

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
        hideSuggestions(container);
        currentFocus = -1;
      }
    });

    input.addEventListener('blur', function() {
      setTimeout(() => {
        hideSuggestions(container);
        currentFocus = -1;
      }, 200);
    });
  });

  function fetchSuggestions(query, container, input, currentFieldName) {
    const nameValue = nameInput ? nameInput.value.trim() : '';
    const surnameValue = surnameInput ? surnameInput.value.trim() : '';
    const phoneValue = phoneInput ? phoneInput.value.trim() : '';

    let url = `/api/client/autocomplete/?q=${encodeURIComponent(query)}`;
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

  function selectClient(client) {
    if (client.url) {
        window.location.href = client.url;
    } else {
        console.warn("No client URL provided.");
    }
  }

  document.addEventListener('click', function(e) {
    if (!e.target.closest('.autocomplete-container')) {
      document.querySelectorAll('.autocomplete-suggestions').forEach(container => {
        hideSuggestions(container);
      });
      currentFocus = -1;
    }
  });
});