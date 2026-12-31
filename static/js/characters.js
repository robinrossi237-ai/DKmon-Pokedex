const CHARACTER_STATE = {
  q: '',
  role: '',
  region: '',
  media: '',
  sort: 'name',
  hasTeam: false,
};

const characterRegionsEl = document.getElementById('character-regions');
const characterSearchInput = document.getElementById('character-search-input');
const characterCountLabel = document.getElementById('character-count-label');
const characterSortSelect = document.getElementById('character-sort-select');
const charactersInitialPayload = window.__CHARACTERS_INITIAL_PAYLOAD__ || null;
const characterRegionsRaw = window.__CHARACTER_REGIONS__ || [];

const CHARACTER_REGION_ORDER = characterRegionsRaw.map(region => ({
  slug: region.slug,
  name: region.name,
  order: Number(region.sort_order ?? 999),
}));

function debounceCharacters(callback, delay = 300) {
  let timeoutId = null;
  return (...args) => {
    window.clearTimeout(timeoutId);
    timeoutId = window.setTimeout(() => callback(...args), delay);
  };
}

function escapeHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function characterThemeStyle(theme) {
  const palette = theme || {};
  return [
    `--card-color:${palette.accent_color || '#e8541c'}`,
    `--character-accent:${palette.accent_color || '#e8541c'}`,
    `--character-accent-soft:${palette.accent_soft || 'rgba(232, 84, 28, 0.14)'}`,
    `--character-accent-surface:${palette.accent_surface || 'rgba(232, 84, 28, 0.08)'}`,
    `--character-accent-border:${palette.accent_border || 'rgba(232, 84, 28, 0.26)'}`,
    `--character-accent-shadow:${palette.accent_shadow || 'rgba(232, 84, 28, 0.22)'}`,
    `--character-accent-secondary:${palette.accent_secondary || palette.accent_color || '#e8541c'}`,
  ].join(';');
}

function renderCharacterCard(character) {
  const signature = character.signature_pokemon;

  return `
    <a href="/personnage/${encodeURIComponent(character.slug)}" class="character-card pokemon-card" style="${characterThemeStyle(character.theme)}">
      <div class="pokemon-image-wrap character-card-media">
        <img src="${escapeHtml(character.image || '')}" alt="${escapeHtml(character.display_name)}" class="pokemon-image character-card-image" loading="lazy" onerror="this.style.opacity='.15'">
        ${signature?.image ? `
          <div class="character-card-signature" aria-hidden="true">
            <img src="${escapeHtml(signature.image)}" alt="" loading="lazy" onerror="this.style.opacity='.15'">
          </div>
        ` : ''}
      </div>
      <div class="character-card-status">${escapeHtml(prettyRole(character.role) || 'Personnage')}</div>
      <div class="pokemon-name character-card-name">${escapeHtml(character.display_name)}</div>
      ${character.region ? `<div class="character-card-region">${escapeHtml(character.region)}</div>` : ''}
    </a>
  `;
}

const ROLE_DISPLAY_FR = {
  'Maitre de Ligue': 'Maître de Ligue',
  "Champion d'Arene": "Champion d'Arène",
  'Cerveau Frontiere': 'Cerveau Frontière',
  "Capitaine d'Epreuve": "Capitaine d'Épreuve",
};

function prettyRole(role) {
  return ROLE_DISPLAY_FR[role] || role;
}

function buildCharacterParams() {
  const params = new URLSearchParams({
    per_page: '1000',
    sort: CHARACTER_STATE.sort,
  });

  if (CHARACTER_STATE.q) params.set('q', CHARACTER_STATE.q);
  if (CHARACTER_STATE.role) params.set('role', CHARACTER_STATE.role);
  if (CHARACTER_STATE.region) params.set('region', CHARACTER_STATE.region);
  if (CHARACTER_STATE.media) params.set('media', CHARACTER_STATE.media);
  if (CHARACTER_STATE.hasTeam) params.set('has_team', '1');

  return params;
}

function syncCharacterUrl() {
  const params = buildCharacterParams();
  params.delete('per_page');
  const query = params.toString();
  const nextUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;
  window.history.replaceState({}, '', nextUrl);
}

function syncCharacterControls() {
  document.querySelectorAll('[data-character-role-btn]').forEach(button => {
    button.classList.toggle('active', button.dataset.roleSlug === CHARACTER_STATE.role);
  });
  document.querySelectorAll('[data-character-region-btn]').forEach(button => {
    button.classList.toggle('active', button.dataset.regionSlug === CHARACTER_STATE.region);
  });
  document.querySelectorAll('[data-character-media-btn]').forEach(button => {
    button.classList.toggle('active', button.dataset.mediaSlug === CHARACTER_STATE.media);
  });

  const teamToggle = document.getElementById('character-team-toggle');
  if (teamToggle) {
    teamToggle.classList.toggle('active', CHARACTER_STATE.hasTeam);
  }

  if (characterSearchInput) characterSearchInput.value = CHARACTER_STATE.q;
  if (characterSortSelect) characterSortSelect.value = CHARACTER_STATE.sort;
}

function groupCharactersByRegion(results) {
  const buckets = new Map();

  results.forEach(character => {
    const slug = character.region_slug || 'autres';
    if (!buckets.has(slug)) {
      buckets.set(slug, {
        slug,
        name: character.region || 'Autres',
        order: Number(character.region_order ?? 999),
        characters: [],
      });
    }
    buckets.get(slug).characters.push(character);
  });

  const knownOrder = new Map(CHARACTER_REGION_ORDER.map(region => [region.slug, region]));
  return [...buckets.values()]
    .map(group => {
      const known = knownOrder.get(group.slug);
      return known ? { ...group, name: known.name, order: known.order } : group;
    })
    .sort((a, b) => (a.order - b.order) || a.name.localeCompare(b.name));
}

function renderRegionSection(group) {
  return `
    <section class="character-region-section fade-in" data-region-section="${escapeHtml(group.slug)}">
      <div class="character-region-head">
        <div>
          <div class="character-region-kicker">Région</div>
          <h2>${escapeHtml(group.name)}</h2>
        </div>
        <span class="character-region-count">${group.characters.length} personnage${group.characters.length > 1 ? 's' : ''}</span>
      </div>
      <div class="character-region-carousel-shell">
        <div class="character-region-carousel" data-region-carousel="${escapeHtml(group.slug)}">
          ${group.characters.map(renderCharacterCard).join('')}
        </div>
      </div>
      <div class="legendary-progress-track">
        <div class="legendary-progress-thumb" data-region-progress="${escapeHtml(group.slug)}"></div>
      </div>
    </section>
  `;
}

function syncCarouselProgress(carousel) {
  if (!carousel) return;
  const shell = carousel.closest('.character-region-carousel-shell');
  const thumb = shell?.parentElement?.querySelector('.legendary-progress-thumb');
  if (!thumb) return;

  const maxScroll = carousel.scrollWidth - carousel.clientWidth;
  const visibleRatio = carousel.scrollWidth ? Math.min(1, carousel.clientWidth / carousel.scrollWidth) : 1;
  const thumbWidth = Math.max(12, visibleRatio * 100);
  const progress = maxScroll <= 0 ? 0 : carousel.scrollLeft / maxScroll;

  thumb.style.width = `${thumbWidth}%`;
  thumb.style.left = `${progress * (100 - thumbWidth)}%`;
}

function bindRegionCarousels() {
  if (!characterRegionsEl) return;
  characterRegionsEl.querySelectorAll('[data-region-carousel]').forEach(carousel => {
    if (carousel.dataset.carouselBound === '1') return;
    carousel.dataset.carouselBound = '1';
    carousel.addEventListener('scroll', () => syncCarouselProgress(carousel), { passive: true });
    syncCarouselProgress(carousel);
  });
}

const characterRegionNav = document.getElementById('character-region-nav');
let regionSectionObserver = null;

function syncRegionNavOffset() {
  if (!characterRegionNav) return;
  const navbar = document.querySelector('.navbar-dkmon');
  const offset = navbar ? navbar.offsetHeight : 60;
  characterRegionNav.style.top = `${offset}px`;
  characterRegionsEl?.querySelectorAll('.character-region-section').forEach(section => {
    section.style.scrollMarginTop = `${offset + 70}px`;
  });
}

function bindRegionNav() {
  const sections = characterRegionsEl
    ? characterRegionsEl.querySelectorAll('[data-region-section]')
    : [];

  if (characterRegionNav) {
    characterRegionNav.querySelectorAll('[data-region-jump]').forEach(chip => {
      if (chip.dataset.jumpBound === '1') return;
      chip.dataset.jumpBound = '1';
      chip.addEventListener('click', () => {
        const section = characterRegionsEl?.querySelector(`[data-region-section="${CSS.escape(chip.dataset.regionJump)}"]`);
        if (section) section.scrollIntoView({ behavior: 'smooth', block: 'start' });
        setActiveRegionChip(chip.dataset.regionJump);
      });
    });
  }

  if (regionSectionObserver) regionSectionObserver.disconnect();
  if (typeof IntersectionObserver === 'undefined' || !sections.length) return;

  regionSectionObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) setActiveRegionChip(entry.target.dataset.regionSection);
    });
  }, { rootMargin: '-140px 0px -60% 0px', threshold: 0 });

  sections.forEach(section => regionSectionObserver.observe(section));
}

function setActiveRegionChip(slug) {
  if (!characterRegionNav) return;
  characterRegionNav.querySelectorAll('[data-region-jump]').forEach(chip => {
    chip.classList.toggle('active', chip.dataset.regionJump === slug);
  });
}

function applyCharacterPayload(payload) {
  if (!characterRegionsEl) return;

  const results = payload?.results || [];
  if (characterCountLabel) {
    characterCountLabel.textContent = payload?.total ?? results.length;
  }

  if (!results.length) {
    characterRegionsEl.innerHTML = window.uiStateHtml({
      type: 'empty',
      title: 'Aucun personnage trouve',
      message: 'Essayez de modifier vos criteres ou votre recherche.',
    });
    return;
  }

  const groups = groupCharactersByRegion(results);
  characterRegionsEl.innerHTML = groups.map(renderRegionSection).join('');
  bindRegionCarousels();
  syncRegionNavOffset();
  bindRegionNav();
}

async function fetchCharacters() {
  try {
    const response = await fetch(`/api/characters?${buildCharacterParams().toString()}`);
    if (!response.ok) throw new Error(`Erreur ${response.status}`);
    const payload = await response.json();
    applyCharacterPayload(payload);
    syncCharacterUrl();
  } catch (error) {
    console.error('fetchCharacters error:', error);
    if (characterRegionsEl) {
      characterRegionsEl.innerHTML = window.uiStateHtml({
        type: 'error',
        title: 'Chargement impossible',
        message: error.message,
        retryLabel: 'Reessayer',
      });
      const retryBtn = characterRegionsEl.querySelector('.ui-state-retry');
      if (retryBtn) retryBtn.addEventListener('click', () => fetchCharacters());
    }
  }
}

function hydrateCharacterState() {
  const params = new URLSearchParams(window.location.search);
  const initialFilters = (charactersInitialPayload && charactersInitialPayload.filters) || {};

  CHARACTER_STATE.q = params.get('q') || initialFilters.q || '';
  CHARACTER_STATE.role = params.get('role') || initialFilters.role || '';
  CHARACTER_STATE.region = params.get('region') || initialFilters.region || '';
  CHARACTER_STATE.media = params.get('media') || initialFilters.media || '';
  CHARACTER_STATE.sort = params.get('sort') || initialFilters.sort || 'name';
  CHARACTER_STATE.hasTeam = params.get('has_team') === '1' || Boolean(initialFilters.has_team);
}

function bindCharacterEvents() {
  if (characterSearchInput) {
    characterSearchInput.addEventListener('input', debounceCharacters(() => {
      CHARACTER_STATE.q = characterSearchInput.value.trim();
      fetchCharacters();
    }, 320));
  }

  if (characterSortSelect) {
    characterSortSelect.addEventListener('change', () => {
      CHARACTER_STATE.sort = characterSortSelect.value;
      fetchCharacters();
    });
  }

  window.addEventListener('resize', () => {
    if (characterRegionsEl) {
      characterRegionsEl.querySelectorAll('[data-region-carousel]').forEach(syncCarouselProgress);
    }
    syncRegionNavOffset();
  });
}

function setCharacterRole(roleSlug) {
  CHARACTER_STATE.role = CHARACTER_STATE.role === roleSlug ? '' : roleSlug;
  fetchCharacters();
}

function setCharacterRegion(regionSlug) {
  CHARACTER_STATE.region = CHARACTER_STATE.region === regionSlug ? '' : regionSlug;
  fetchCharacters();
}

function setCharacterMedia(mediaSlug) {
  CHARACTER_STATE.media = CHARACTER_STATE.media === mediaSlug ? '' : mediaSlug;
  fetchCharacters();
}

function toggleCharacterTeamsOnly() {
  CHARACTER_STATE.hasTeam = !CHARACTER_STATE.hasTeam;
  fetchCharacters();
}

function initCharactersPage() {
  hydrateCharacterState();
  bindCharacterEvents();
  syncCharacterControls();

  if (charactersInitialPayload) {
    applyCharacterPayload(charactersInitialPayload);
    return;
  }

  fetchCharacters();
}

document.addEventListener('DOMContentLoaded', initCharactersPage);

window.setCharacterRole = setCharacterRole;
window.setCharacterRegion = setCharacterRegion;
window.setCharacterMedia = setCharacterMedia;
window.toggleCharacterTeamsOnly = toggleCharacterTeamsOnly;