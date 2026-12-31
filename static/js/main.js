function debounce(fn, delay) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), delay);
  };
}

const TYPE_COLORS = {
  normal: '#9da0aa',
  fire: '#ff4d4d',
  water: '#4d9dff',
  electric: '#f5c518',
  grass: '#4ade80',
  ice: '#7ed6ff',
  fighting: '#e85d2a',
  poison: '#b45eff',
  ground: '#d4a55a',
  flying: '#7eb8ff',
  psychic: '#ff6baa',
  bug: '#91c61d',
  rock: '#b8a038',
  ghost: '#7b62a3',
  dragon: '#6c4ff0',
  dark: '#5a5a78',
  steel: '#9eb8c4',
  fairy: '#ff9eee',
};

const FR_TYPE_NAMES = {
  normal: 'Normal',
  fire: 'Feu',
  water: 'Eau',
  electric: 'Électrik',
  grass: 'Plante',
  ice: 'Glace',
  fighting: 'Combat',
  poison: 'Poison',
  ground: 'Sol',
  flying: 'Vol',
  psychic: 'Psy',
  bug: 'Insecte',
  rock: 'Roche',
  ghost: 'Spectre',
  dragon: 'Dragon',
  dark: 'Ténèbres',
  steel: 'Acier',
  fairy: 'Fée',
};

window.TYPE_COLORS = TYPE_COLORS;
window.FR_TYPE_NAMES = FR_TYPE_NAMES;

function normalizeSearchText(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/gi, ' ')
    .trim()
    .toLowerCase();
}

function buildPokemonRouteToken(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';
  if (/^\d+$/.test(trimmed)) return trimmed;
  return trimmed
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9-]+/gi, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase();
}

async function resolvePokemonSearchPath(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';

  if (/^\d+$/.test(trimmed)) {
    return `/pokemon/${encodeURIComponent(trimmed)}`;
  }

  try {
    const response = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}`);
    if (response.ok) {
      const results = await response.json();
      if (Array.isArray(results) && results.length) {
        const normalizedQuery = normalizeSearchText(trimmed);
        const exactMatch = results.find(result =>
          normalizedQuery === normalizeSearchText(result.name)
          || normalizedQuery === normalizeSearchText(result.display_name)
          || trimmed === String(result.pokedex_id || '').trim()
        );
        const target = exactMatch || results[0];
        if (target?.name) {
          return `/pokemon/${encodeURIComponent(target.name)}`;
        }
      }
    }
  } catch (error) {
    console.error('resolvePokemonSearchPath error:', error);
  }

  const fallbackToken = buildPokemonRouteToken(trimmed);
  return fallbackToken ? `/pokemon/${encodeURIComponent(fallbackToken)}` : '';
}

async function resolveGlobalSearchPath(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';

  if (/^\d+$/.test(trimmed)) {
    return `/pokemon/${encodeURIComponent(trimmed)}`;
  }

  try {
    const response = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}&scope=all`);
    if (response.ok) {
      const results = await response.json();
      if (Array.isArray(results) && results.length) {
        const normalizedQuery = normalizeSearchText(trimmed);
        const exactMatch = results.find(result =>
          normalizedQuery === normalizeSearchText(result.name)
          || normalizedQuery === normalizeSearchText(result.display_name)
          || trimmed === String(result.pokedex_id || '').trim()
        );
        const target = exactMatch || results[0];
        if (target?.route) {
          return target.route;
        }
      }
    }
  } catch (error) {
    console.error('resolveGlobalSearchPath error:', error);
  }

  return resolvePokemonSearchPath(trimmed);
}

async function submitPokemonSearch(query) {
  const path = await resolvePokemonSearchPath(query);
  if (path) {
    window.location = path;
  }
}

async function submitGlobalSearch(query) {
  const path = await resolveGlobalSearchPath(query);
  if (path) {
    window.location = path;
  }
}

// Accents manquants dans certains libellés de la base (« Maitre de Ligue »…)
function frMeta(text) {
  return String(text).replace(/Maitre/g, 'Maître').replace(/Pokemon/g, 'Pokémon');
}

function renderAutocompleteItems(results) {
  return results.map(result => `
    <div class="autocomplete-item" data-search-route="${result.route || `/pokemon/${result.name}`}">
      <img src="${result.image || result.sprite || ''}" alt="${result.display_name || result.name}" onerror="this.src=''">
      <div class="autocomplete-copy">
        <span class="text-capitalize autocomplete-title">${result.display_name || result.name}</span>
        <small class="autocomplete-meta">${frMeta(result.meta_primary || `#${result.pokedex_id || '--'}`)}${result.meta_secondary ? ` • ${frMeta(result.meta_secondary)}` : ''}</small>
      </div>
      <span class="autocomplete-entity ${result.entity === 'character' ? 'is-character' : 'is-pokemon'}">
        ${result.entity === 'character' ? 'Personnage' : 'Pokémon'}
      </span>
    </div>
  `).join('');
}

function bindSearchAutocomplete({ input, dropdown, shellSelector, scope = 'pokemon' }) {
  if (!input || !dropdown) return;

  const hideDropdown = () => {
    dropdown.style.display = 'none';
    dropdown.innerHTML = '';
  };

  dropdown.addEventListener('click', event => {
    const item = event.target.closest('[data-search-route]');
    if (!item) return;
    window.location = item.dataset.searchRoute;
  });

  input.addEventListener('input', debounce(async () => {
    const query = input.value.trim();
    if (query.length < 2 && !/^\d$/.test(query)) {
      hideDropdown();
      return;
    }

    try {
      const response = await fetch(`/api/search?q=${encodeURIComponent(query)}&scope=${encodeURIComponent(scope)}`);
      const data = response.ok ? await response.json() : [];
      if (!Array.isArray(data) || !data.length) {
        hideDropdown();
        return;
      }
      dropdown.innerHTML = renderAutocompleteItems(data);
      dropdown.style.display = 'block';
    } catch (error) {
      console.error('bindSearchAutocomplete error:', error);
      hideDropdown();
    }
  }, 220));

  document.addEventListener('click', event => {
    if (!event.target.closest(shellSelector)) {
      hideDropdown();
    }
  });

  input.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      hideDropdown();
    }
  });
}

function getStatColor(val) {
  if (val >= 130) return '#22c55e';
  if (val >= 90) return '#84cc16';
  if (val >= 60) return '#eab308';
  if (val >= 40) return '#f97316';
  return '#ef4444';
}

function statLabel(key) {
  const map = {
    hp: 'HP',
    attack: 'Attaque',
    defense: 'Defense',
    'special-attack': 'Att. Spe.',
    'special-defense': 'Def. Spe.',
    speed: 'Vitesse',
  };
  return map[key] || key;
}

function statClass(key) {
  const map = {
    hp: 'stat-hp',
    attack: 'stat-atk',
    defense: 'stat-def',
    'special-attack': 'stat-spatk',
    'special-defense': 'stat-spdef',
    speed: 'stat-spd',
  };
  return map[key] || '';
}

function buildRarityBadge(rarityClass) {
  if (rarityClass === 'legendary') {
    return '<span class="rarity-badge badge-legendary">Legendaire</span>';
  }
  if (rarityClass === 'mythical') {
    return '<span class="rarity-badge badge-mythical">Mythique</span>';
  }
  return '';
}

function buildPokemonCard(p) {
  const rarityClass = p.rarity_class || 'normal';
  const cardClass = rarityClass === 'legendary'
    ? 'card-legendary'
    : rarityClass === 'mythical'
      ? 'card-mythical'
      : '';
  const badge = buildRarityBadge(rarityClass);
  const types = (p.types || [])
    .map(type => `<span class="type-badge type-${type}">${FR_TYPE_NAMES[type] || type}</span>`)
    .join('');
  const sprite = p.sprite || '';
  const primaryType = (p.types || ['normal'])[0];
  const label = p.display_name || p.name;

  return `
    <div class="col-6 col-md-4 col-lg-3">
      <a href="/pokemon/${p.name}" class="pokemon-card ${cardClass} fade-in" data-primary-type="${primaryType}">
        ${badge}
        <div class="pokemon-number">#${String(p.id).padStart(3, '0')}</div>
        <img src="${sprite}" class="pokemon-sprite" alt="${label}" loading="lazy" onerror="this.src=''">
        <div class="pokemon-name">${label}</div>
        <div class="text-center">${types}</div>
      </a>
    </div>`;
}

function escapeUiText(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

window.uiStateHtml = function (options = {}) {
  const type = options.type || 'empty';
  const icons = { empty: 'bi-search', error: 'bi-exclamation-triangle' };
  const body = type === 'loading'
    ? '<div class="ui-spinner" role="status" aria-label="Chargement"></div>'
    : `<div class="ui-state-icon"><i class="bi ${icons[type] || icons.empty}"></i></div>`;
  const title = options.title ? `<div class="ui-state-title">${escapeUiText(options.title)}</div>` : '';
  const message = options.message ? `<p class="ui-state-copy">${escapeUiText(options.message)}</p>` : '';
  const retry = options.retryLabel
    ? `<button type="button" class="btn btn-dk-red ui-state-retry" data-ui-retry>${escapeUiText(options.retryLabel)}</button>`
    : '';
  return `<div class="ui-state ui-state--${escapeUiText(type)}">${body}${title}${message}${retry}</div>`;
};

window.setUiState = function (container, options = {}) {
  if (!container) return null;
  container.innerHTML = window.uiStateHtml(options);
  const retryBtn = container.querySelector('[data-ui-retry]');
  if (retryBtn && typeof options.onRetry === 'function') {
    retryBtn.addEventListener('click', options.onRetry);
  }
  return container;
};

document.addEventListener('DOMContentLoaded', () => {
  const navbar = document.querySelector('.navbar-dkmon');
  if (navbar) {
    const syncNavbarBg = () => {
      navbar.classList.toggle('navbar-scrolled', window.scrollY > 8);
    };
    window.addEventListener('scroll', syncNavbarBg, { passive: true });
    syncNavbarBg();
  }

  const drawer = document.getElementById('navMenu');
  const drawerToggle = document.getElementById('nav-drawer-toggle');
  const drawerClose = document.getElementById('nav-drawer-close');
  const drawerLegendaryImg = document.getElementById('nav-drawer-legendary-img');

  if (drawerLegendaryImg) {
    fetch('/api/legendary-random')
      .then((response) => (response.ok ? response.json() : null))
      .then((pokemon) => {
        if (pokemon && pokemon.sprite) {
          drawerLegendaryImg.src = pokemon.sprite;
          drawerLegendaryImg.alt = pokemon.display_name || pokemon.name || 'Pokemon legendaire';
        }
      })
      .catch(() => {});
  }

  const setDrawer = (open) => {
    if (!drawer) return;
    drawer.classList.toggle('drawer-open', open);
    document.body.style.overflow = open ? 'hidden' : '';
  };

  if (drawerToggle) drawerToggle.addEventListener('click', () => setDrawer(!drawer.classList.contains('drawer-open')));
  if (drawerClose) drawerClose.addEventListener('click', () => setDrawer(false));
  window.addEventListener('resize', () => { if (window.innerWidth >= 992) setDrawer(false); });

  const navSearchForm = document.getElementById('nav-search-form');
  const navSearch = document.getElementById('nav-search');
  const navAutocomplete = document.getElementById('nav-autocomplete');
  if (!navSearchForm || !navSearch) return;

  navSearchForm.addEventListener('submit', event => {
    event.preventDefault();
    submitGlobalSearch(navSearch.value);
  });

  bindSearchAutocomplete({
    input: navSearch,
    dropdown: navAutocomplete,
    shellSelector: '.nav-search-shell',
    scope: 'all',
  });
});

window.resolvePokemonSearchPath = resolvePokemonSearchPath;
window.resolveGlobalSearchPath = resolveGlobalSearchPath;
window.submitPokemonSearch = submitPokemonSearch;
window.submitGlobalSearch = submitGlobalSearch;
window.bindSearchAutocomplete = bindSearchAutocomplete;

(function initStatBarEngine() {
  const supportsObserver = typeof IntersectionObserver !== 'undefined';
  const observer = supportsObserver
    ? new IntersectionObserver((entries, obs) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const bar = entry.target;
          const target = bar.dataset.fill || bar.dataset.pct || '0';
          bar.style.width = `${target}%`;
          obs.unobserve(bar);
        });
      }, { threshold: 0.15, rootMargin: '0px 0px -5% 0px' })
    : null;

  window.initStatBarAnimations = function (root) {
    const scope = root || document;
    scope.querySelectorAll('.stat-bar-fill[data-fill], .stat-bar-fill[data-pct]').forEach((bar) => {
      if (bar.dataset.statBarReady === '1') return;
      bar.dataset.statBarReady = '1';
      if (observer) {
        bar.style.width = '0%';
        observer.observe(bar);
      } else {
        bar.style.width = `${bar.dataset.fill || bar.dataset.pct || '0'}%`;
      }
    });
  };

  const boot = () => window.initStatBarAnimations(document);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }

  if (typeof MutationObserver !== 'undefined' && document.body) {
    const mutationObserver = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        if (mutation.addedNodes && mutation.addedNodes.length) {
          window.initStatBarAnimations(document);
          break;
        }
      }
    });
    mutationObserver.observe(document.body, { childList: true, subtree: true });
  }
})();

(function pokemonDetailPrefetch() {
  const requested = new Set();

  window.prefetchPokemonDetail = function (name) {
    const key = String(name || '').trim().toLowerCase();
    if (!key || requested.has(key)) return;
    requested.add(key);
    try {
      fetch(`/api/pokemon/${encodeURIComponent(key)}`, { priority: 'low' }).catch(() => {});
    } catch (error) {
      /* ignore prefetch failures */
    }
  };

  document.addEventListener('pointerover', (event) => {
    const target = event.target;
    if (!target || typeof target.closest !== 'function') return;
    const link = target.closest('a[href^="/pokemon/"]');
    if (!link) return;
    const href = link.getAttribute('href') || '';
    const slug = href.split('/').filter(Boolean).pop();
    if (slug && !slug.includes('?')) window.prefetchPokemonDetail(decodeURIComponent(slug));
  }, { passive: true });
})();
