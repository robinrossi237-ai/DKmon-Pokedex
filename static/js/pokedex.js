const POKEDEX_TYPE_COLORS = window.TYPE_COLORS || {
  normal: '#9ea0a0',
  fire: '#e56624',
  water: '#4d90d5',
  electric: '#f4d23c',
  grass: '#63bc5a',
  ice: '#74cec0',
  fighting: '#ce4069',
  poison: '#ab6ac8',
  ground: '#d97845',
  flying: '#8fa9de',
  psychic: '#f97176',
  bug: '#91c12f',
  rock: '#c8b78a',
  ghost: '#5269ac',
  dragon: '#0f6ac0',
  dark: '#595761',
  steel: '#5a8ea2',
  fairy: '#ec8fe6',
};

const POKEDEX_TYPE_NAMES = window.FR_TYPE_NAMES || {};

let state = {
  page: 1,
  perPage: 24,
  totalPages: 1,
  total: 0,
  search: '',
  typeFilter: '',
  genFilter: 0,
  special: '',
  move: '',
  ability: '',
  sort: 'id',
  loading: false,
};

let latestRequestId = 0;

const grid = document.getElementById('pokemon-grid');
const searchInput = document.getElementById('search-input');
const countLabel = document.getElementById('count-label');
const paginationEl = document.getElementById('pagination');
const sortSelect = document.getElementById('sort-select');
const perPageSelect = document.getElementById('perpage-select');
const initialPayload = window.__POKEDEX_INITIAL_PAYLOAD__ || null;

function typeBadge(typeObject) {
  return `<span class="type-badge type-${typeObject.name}">${typeObject.label}</span>`;
}

function specialBadges(pokemon) {
  let badges = '';
  if (pokemon.is_legendary) badges += '<span class="badge-legendary">Legendaire</span> ';
  if (pokemon.is_mythical) badges += '<span class="badge-mythical">Mythique</span> ';
  if (pokemon.is_mega) badges += '<span class="badge-mega">Mega</span> ';
  if (pokemon.is_gmax) badges += '<span class="badge-gmax">Gigamax</span> ';
  if (pokemon.is_alola) badges += '<span class="badge-alola">Alola</span> ';
  if (pokemon.is_alternate_form) badges += '<span class="badge-form">Forme</span> ';
  return badges;
}

function statBar(value, cssClass) {
  const pct = Math.min(100, Math.round((value || 0) / 255 * 100));
  return `<div class="stat-bar"><div class="stat-bar-fill ${cssClass}" data-fill="${pct}"></div></div>`;
}

function padId(id) {
  return `#${String(id).padStart(4, '0')}`;
}

function cardColor(types) {
  if (!types || !types.length) return '#ff6b35';
  return POKEDEX_TYPE_COLORS[types[0]] || '#ff6b35';
}

function renderCard(pokemon) {
  const color = cardColor(pokemon.types || []);
  const image = pokemon.artwork_url || pokemon.sprite_url || pokemon.sprite || '';
  const types = (pokemon.types || []).map(typeName => typeBadge({
    name: typeName,
    label: POKEDEX_TYPE_NAMES[typeName] || typeName,
  })).join('');
  const megaEmblem = pokemon.is_mega
    ? `
      <span class="mega-card-emblem" aria-hidden="true">
        <img src="/static/mega-evolution-emblem.png" alt="">
      </span>
    `
    : '';

  return `
    <a class="pokemon-card ${pokemon.is_mega ? 'is-mega-card' : ''} ${pokemon.is_special_form ? 'is-special-form-card' : ''}" href="/pokemon/${pokemon.name}" style="--card-color:${color}">
      ${megaEmblem}
      <div class="pokemon-number">${padId(pokemon.id)}</div>
      <div style="margin-bottom:4px">${specialBadges(pokemon)}</div>
      <div class="pokemon-image-wrap">
        <img class="pokemon-image" src="${image}" alt="${pokemon.display_name || pokemon.name}"
             loading="lazy" onerror="this.style.opacity='.2'">
      </div>
      <div class="pokemon-name">${pokemon.display_name || pokemon.name}</div>
      <div class="pokemon-name-en">${pokemon.name_en || pokemon.name}</div>
      <div>${types}</div>
      <div class="mini-stat mt-2">
        <small style="color:var(--pk-text-muted);font-size:.7rem">Total</small>
        <div class="flex-grow-1 ms-2">${statBar(pokemon.total || 0, 'total')}</div>
        <small style="font-weight:700;font-size:.75rem">${pokemon.total || 0}</small>
      </div>
    </a>`;
}

function buildParams() {
  // On n'envoie que les filtres réellement choisis (gen=0 signifiait « génération 0 » côté serveur)
  const params = new URLSearchParams({ page: String(state.page), per_page: String(state.perPage), sort: state.sort || 'id' });
  if (state.search) params.set('q', state.search);
  if (state.typeFilter) params.set('type', state.typeFilter);
  if (state.genFilter) params.set('gen', String(state.genFilter));
  if (state.special) params.set('special', state.special);
  if (state.move) params.set('move', state.move);
  if (state.ability) params.set('ability', state.ability);
  return params;
}

function syncUrlToState() {
  const params = new URLSearchParams();

  if (state.search) params.set('q', state.search);
  if (state.typeFilter) params.set('type', state.typeFilter);
  if (state.genFilter) params.set('generation', String(state.genFilter));
  if (state.special) params.set('special', state.special);
  if (state.move) params.set('move', state.move);
  if (state.ability) params.set('ability', state.ability);
  if (state.sort && state.sort !== 'id') params.set('sort', state.sort);
  if (state.perPage && state.perPage !== 24) params.set('per_page', String(state.perPage));
  if (state.page && state.page !== 1) params.set('page', String(state.page));

  const queryString = params.toString();
  const nextUrl = queryString ? `${window.location.pathname}?${queryString}` : window.location.pathname;
  window.history.replaceState({}, '', nextUrl);
}

function showSkeletons() {
  grid.innerHTML = Array(state.perPage).fill(`
    <div class="pokemon-card" style="pointer-events:none">
      <div class="skeleton" style="height:14px;width:50px;margin:0 auto 8px"></div>
      <div class="skeleton" style="height:100px;margin-bottom:10px;border-radius:50%"></div>
      <div class="skeleton" style="height:16px;margin-bottom:6px"></div>
      <div class="skeleton" style="height:24px;width:60%;margin:0 auto"></div>
    </div>
  `).join('');
}

function applyPayload(data) {
  const results = data.results || data.pokemon || [];

  state.totalPages = data.pages || 1;
  state.total = data.total || results.length;

  if (!results.length) {
    grid.innerHTML = window.uiStateHtml({
      type: 'empty',
      title: 'Aucun Pokemon trouve',
      message: 'Essayez de modifier vos criteres de recherche.',
    });
  } else {
    grid.innerHTML = results.map(renderCard).join('');
  }

  if (countLabel) {
    countLabel.textContent = `${state.total} Pokemon`;
  }

  renderPagination();
}

async function fetchPokemon() {
  const requestId = ++latestRequestId;
  state.loading = true;
  syncUrlToState();
  showSkeletons();

  try {
    const response = await fetch(`/api/pokemon?${buildParams()}`);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    if (requestId !== latestRequestId) return;
    applyPayload(data);
  } catch (error) {
    if (requestId !== latestRequestId) return;
    console.error('fetchPokemon error:', error);
    grid.innerHTML = window.uiStateHtml({
      type: 'error',
      title: 'Erreur de chargement',
      message: error.message,
      retryLabel: 'Reessayer',
    });
    const retryBtn = grid.querySelector('.ui-state-retry');
    if (retryBtn) retryBtn.addEventListener('click', () => fetchPokemon());
    if (countLabel) {
      countLabel.textContent = 'Chargement impossible';
    }
    paginationEl.innerHTML = '';
  } finally {
    if (requestId === latestRequestId) {
      state.loading = false;
    }
  }
}

function renderPagination() {
  if (!paginationEl) return;
  if (state.totalPages <= 1) {
    paginationEl.innerHTML = '';
    return;
  }

  const currentPage = state.page;
  const totalPages = state.totalPages;
  const pages = new Set([1, 2, currentPage - 1, currentPage, currentPage + 1, totalPages - 1, totalPages]
    .filter(page => page >= 1 && page <= totalPages));

  let html = `<button class="page-btn" onclick="goPage(${currentPage - 1})" ${currentPage === 1 ? 'disabled' : ''}>&lsaquo;</button>`;
  let previous = 0;

  [...pages].sort((a, b) => a - b).forEach(page => {
    if (previous && page - previous > 1) {
      html += `<span style="color:var(--pk-text-muted);padding:0 4px">...</span>`;
    }
    html += `<button class="page-btn ${page === currentPage ? 'active' : ''}" onclick="goPage(${page})">${page}</button>`;
    previous = page;
  });

  html += `<button class="page-btn" onclick="goPage(${currentPage + 1})" ${currentPage === totalPages ? 'disabled' : ''}>&rsaquo;</button>`;
  paginationEl.innerHTML = html;
}

function goPage(page) {
  if (page < 1 || page > state.totalPages) return;
  state.page = page;
  window.scrollTo({ top: 0, behavior: 'smooth' });
  fetchPokemon();
}

function setFilter(key, value) {
  state[key] = value;
  state.page = 1;
  document.querySelectorAll(`[data-filter="${key}"]`).forEach(element => {
    element.classList.toggle('active', element.dataset.value === String(value));
  });
  fetchPokemon();
}

function setTypeFilter(typeName) {
  state.typeFilter = state.typeFilter === typeName ? '' : typeName;
  state.page = 1;
  document.querySelectorAll('[data-type-btn]').forEach(element => {
    const isActive = element.dataset.typeName === state.typeFilter;
    element.style.opacity = isActive ? '1' : '.85';
    element.classList.toggle('active', isActive);
    element.style.transform = isActive ? 'scale(1.05)' : 'scale(1)';
  });
  fetchPokemon();
}

function setSpecial(value) {
  state.special = state.special === value ? '' : value;
  state.page = 1;
  document.querySelectorAll('[data-special-btn]').forEach(element => {
    element.classList.toggle('active', element.dataset.specialName === state.special);
  });
  fetchPokemon();
}

function hydrateFromQuery() {
  const params = new URLSearchParams(window.location.search);
  state.search = params.get('q') || '';
  state.typeFilter = params.get('type') || '';
  state.genFilter = Number(params.get('generation') || params.get('gen') || 0);
  state.special = params.get('special') || '';
  state.move = params.get('move') || '';
  state.ability = params.get('ability') || '';
  state.sort = params.get('sort') || 'id';
  state.page = Number(params.get('page') || 1);
  state.perPage = Number(params.get('per_page') || 24);

  if (params.get('legendary') === '1' && params.get('mythical') === '1') {
    state.special = '';
  } else if (params.get('legendary') === '1') {
    state.special = 'legendary';
  } else if (params.get('mythical') === '1') {
    state.special = 'mythical';
  }

  if (searchInput) searchInput.value = state.search;
  if (sortSelect) sortSelect.value = state.sort;
  if (perPageSelect && ['24', '48', '96'].includes(String(state.perPage))) {
    perPageSelect.value = String(state.perPage);
  }

  document.querySelectorAll('[data-filter="genFilter"]').forEach(element => {
    element.classList.toggle('active', element.dataset.value === String(state.genFilter));
  });

  if (state.typeFilter) {
    setTimeout(() => {
      document.querySelectorAll('[data-type-btn]').forEach(element => {
        const isActive = element.dataset.typeName === state.typeFilter;
        element.style.opacity = isActive ? '1' : '.85';
        element.classList.toggle('active', isActive);
        element.style.transform = isActive ? 'scale(1.05)' : 'scale(1)';
      });
    }, 0);
  }

  if (state.special) {
    document.querySelectorAll('[data-special-btn]').forEach(element => {
      element.classList.toggle('active', element.dataset.specialName === state.special);
    });
  }
}

function bindEvents() {
  if (searchInput) {
    searchInput.addEventListener('input', debounce(() => {
      state.search = searchInput.value.trim();
      state.page = 1;
      fetchPokemon();
    }, 350));
  }

  if (sortSelect) {
    sortSelect.addEventListener('change', () => {
      state.sort = sortSelect.value;
      state.page = 1;
      fetchPokemon();
    });
  }

  if (perPageSelect) {
    perPageSelect.addEventListener('change', () => {
      state.perPage = Number(perPageSelect.value);
      state.page = 1;
      fetchPokemon();
    });
  }
}

/* ---------- Recherche avancée : capacité / talent ---------- */
const advanced = { moves: [], abilities: [] };

function findOption(list, value) {
  const folded = normalizeSearchText(value);
  return list.find(item => normalizeSearchText(item.name) === folded || item.slug === String(value || '').toLowerCase());
}

function syncAdvancedClearButtons() {
  document.querySelectorAll('.px-adv__clear').forEach(btn => {
    const input = document.getElementById(btn.dataset.clear);
    btn.hidden = !input || !input.value;
  });
}

function initAdvancedSearch() {
  const moveInput = document.getElementById('adv-move');
  const abilityInput = document.getElementById('adv-ability');
  if (!moveInput || !abilityInput) return;

  fetch('/api/search-options')
    .then(response => (response.ok ? response.json() : { moves: [], abilities: [] }))
    .then(data => {
      advanced.moves = data.moves || [];
      advanced.abilities = data.abilities || [];
      const fill = (id, list) => {
        document.getElementById(id).innerHTML = list
          .map(item => `<option value="${item.name}">${item.count} Pokémon</option>`).join('');
      };
      fill('adv-move-list', advanced.moves);
      fill('adv-ability-list', advanced.abilities);
      // Afficher le nom français si l'adresse contenait un identifiant (move=earthquake)
      const move = findOption(advanced.moves, state.move);
      const ability = findOption(advanced.abilities, state.ability);
      if (move) moveInput.value = move.name;
      if (ability) abilityInput.value = ability.name;
      syncAdvancedClearButtons();
    })
    .catch(() => {});

  if (state.move) moveInput.value = state.move;
  if (state.ability) abilityInput.value = state.ability;

  const apply = (input, key, list) => {
    const value = input.value.trim();
    const option = findOption(list, value);
    const next = value ? (option ? option.slug : null) : '';
    syncAdvancedClearButtons();
    if (next === null || next === state[key]) return; // saisie en cours : on attend un nom complet
    state[key] = next;
    state.page = 1;
    fetchPokemon();
  };
  moveInput.addEventListener('input', debounce(() => apply(moveInput, 'move', advanced.moves), 250));
  abilityInput.addEventListener('input', debounce(() => apply(abilityInput, 'ability', advanced.abilities), 250));
  moveInput.addEventListener('change', () => apply(moveInput, 'move', advanced.moves));
  abilityInput.addEventListener('change', () => apply(abilityInput, 'ability', advanced.abilities));

  document.querySelectorAll('.px-adv__clear').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = document.getElementById(btn.dataset.clear);
      input.value = '';
      input.dispatchEvent(new Event('change'));
      input.focus();
    });
  });
}

function initPokedexPage() {
  hydrateFromQuery();
  bindEvents();
  initAdvancedSearch();
  if (initialPayload) {
    applyPayload(initialPayload);
    return;
  }
  fetchPokemon();
}

document.addEventListener('DOMContentLoaded', initPokedexPage);
