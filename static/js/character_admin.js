const CHARACTER_ADMIN_STATE = {
  page: 1,
  perPage: 18,
  totalPages: 1,
  total: 0,
  q: '',
  role: '',
  region: '',
  hasTeam: false,
  selectedSlug: window.__CHARACTER_ADMIN_INITIAL_SLUG__ || '',
  mode: 'edit',
};

const characterAdminInitialPayload = window.__CHARACTER_ADMIN_INITIAL_PAYLOAD__ || null;
const characterAdminInitialContentDashboard = window.__CHARACTER_ADMIN_INITIAL_CONTENT_DASHBOARD__ || null;
let currentAdminCharacter = null;
let currentAdminContentDashboard = characterAdminInitialContentDashboard;
let adminDashboardPollTimer = null;
let isHydratingAdminForm = false;

const adminList = document.getElementById('character-admin-list');
const adminPagination = document.getElementById('character-admin-pagination');
const adminCount = document.getElementById('character-admin-count');
const adminEmpty = document.getElementById('character-admin-empty');
const adminEditor = document.getElementById('character-admin-editor');
const adminPreview = document.getElementById('character-admin-preview');
const adminForm = document.getElementById('character-admin-form');
const adminStatus = document.getElementById('character-admin-status');
const adminCreateButton = document.getElementById('character-admin-create');
const adminDeleteButton = document.getElementById('character-admin-delete');
const adminResetButton = document.getElementById('character-admin-reset');
const adminSaveCopy = document.getElementById('character-admin-savecopy');
const adminDashboardRefreshButton = document.getElementById('character-admin-dashboard-refresh');
const adminMetrics = document.getElementById('character-admin-metrics');
const adminSyncActions = document.getElementById('character-admin-sync-actions');
const adminSyncTasks = document.getElementById('character-admin-sync-tasks');
const adminSyncRunning = document.getElementById('character-admin-sync-running');
const adminImagesCharacters = document.getElementById('character-admin-images-characters');
const adminImagesAnime = document.getElementById('character-admin-images-anime');
const adminImagesCharacterCount = document.getElementById('character-admin-images-character-count');
const adminImagesAnimeCount = document.getElementById('character-admin-images-anime-count');
const adminTranslations = document.getElementById('character-admin-translations');
const adminTranslationCount = document.getElementById('character-admin-translation-count');
const adminIncompleteCharacters = document.getElementById('character-admin-incomplete-characters');
const adminIncompleteRegions = document.getElementById('character-admin-incomplete-regions');
const adminIncompleteCharacterCount = document.getElementById('character-admin-incomplete-character-count');
const adminIncompleteRegionCount = document.getElementById('character-admin-incomplete-region-count');

function escapeAdminHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function adminThemeStyle(theme) {
  const palette = theme || {};
  return [
    `--character-accent:${palette.accent_color || '#e8541c'}`,
    `--character-accent-soft:${palette.accent_soft || 'rgba(232, 84, 28, 0.14)'}`,
    `--character-accent-surface:${palette.accent_surface || 'rgba(232, 84, 28, 0.08)'}`,
    `--character-accent-border:${palette.accent_border || 'rgba(232, 84, 28, 0.26)'}`,
    `--character-accent-shadow:${palette.accent_shadow || 'rgba(232, 84, 28, 0.22)'}`,
    `--character-accent-secondary:${palette.accent_secondary || palette.accent_color || '#e8541c'}`,
  ].join(';');
}

function renderAdminTypeBadge(type) {
  if (!type || !type.name) return '';
  return `<span class="type-badge type-${escapeAdminHtml(type.name)}">${escapeAdminHtml(type.label || type.name)}</span>`;
}

function renderAdminIssuePill(label, tone = '') {
  return `<span class="character-admin-issue-pill ${tone}">${escapeAdminHtml(label)}</span>`;
}

function renderAdminDashboardMetricCard(title, value, copy, tone = '') {
  return `
    <article class="character-admin-metric-card ${tone}">
      <div class="character-admin-metric-label">${escapeAdminHtml(title)}</div>
      <div class="character-admin-metric-value">${escapeAdminHtml(String(value))}</div>
      <div class="character-admin-metric-copy">${escapeAdminHtml(copy)}</div>
    </article>
  `;
}

function renderAdminDashboardEmpty(message) {
  return `
    <div class="character-empty-state character-admin-dashboard-empty">
      <div style="font-weight:800;color:var(--pk-text-soft);margin-bottom:6px">Rien a signaler</div>
      <div>${escapeAdminHtml(message)}</div>
    </div>
  `;
}

function renderAdminAuditRow(item, options = {}) {
  const issueLabels = Array.isArray(options.issues) ? options.issues : [];
  const metaParts = [item.role, item.region].filter(Boolean);
  const actionLabel = options.actionLabel || 'Corriger';
  const actionData = options.actionKind === 'region'
    ? `data-admin-region="${escapeAdminHtml(item.slug || '')}"`
    : options.actionKind === 'anime'
      ? `data-admin-anime="${escapeAdminHtml(String(item.mal_id || ''))}"`
      : `data-admin-slug="${escapeAdminHtml(item.slug || '')}"`;

  return `
    <div class="character-admin-audit-row">
      <div class="character-admin-audit-copy">
        <div class="character-admin-audit-name">${escapeAdminHtml(item.display_name || item.name || item.display_title || 'Element')}</div>
        ${metaParts.length ? `<div class="character-admin-audit-meta">${escapeAdminHtml(metaParts.join(' / '))}</div>` : ''}
        ${issueLabels.length ? `<div class="character-admin-audit-pills">${issueLabels.map(label => renderAdminIssuePill(label)).join('')}</div>` : ''}
      </div>
      <button type="button" class="filter-btn character-admin-mini-action" ${actionData}>${escapeAdminHtml(actionLabel)}</button>
    </div>
  `;
}

function getRunningAdminSyncCount(payload) {
  const tasks = Array.isArray(payload?.syncs?.tasks) ? payload.syncs.tasks : [];
  return tasks.filter(task => task.status === 'running').length;
}

function hasRunningAdminSync(payload) {
  return getRunningAdminSyncCount(payload) > 0;
}

function stopAdminDashboardPolling() {
  if (adminDashboardPollTimer) {
    window.clearTimeout(adminDashboardPollTimer);
    adminDashboardPollTimer = null;
  }
}

function scheduleAdminDashboardPolling(delay = 5000) {
  stopAdminDashboardPolling();
  adminDashboardPollTimer = window.setTimeout(() => {
    fetchAdminContentDashboard({ silent: true });
  }, delay);
}

function syncAdminDashboardPolling(payload) {
  if (hasRunningAdminSync(payload)) {
    scheduleAdminDashboardPolling();
    return;
  }
  stopAdminDashboardPolling();
}

function renderAdminMetrics(payload) {
  if (!adminMetrics) return;
  const metrics = payload?.metrics || {};
  const databaseOk = Boolean(payload?.database?.ok);
  adminMetrics.innerHTML = [
    renderAdminDashboardMetricCard('Base', databaseOk ? 'OK' : 'A revoir', databaseOk ? 'Connexion PostgreSQL active.' : 'Verifier la connexion DB.', databaseOk ? 'is-success' : 'is-warning'),
    renderAdminDashboardMetricCard('Images manquantes', metrics.character_images_missing || 0, 'Personnages sans assets locaux complets.', 'is-accent'),
    renderAdminDashboardMetricCard('Textes anglais', metrics.translations_remaining || 0, 'Descriptions et biographies a relire.', 'is-warning'),
    renderAdminDashboardMetricCard('Fiches incompletes', metrics.characters_incomplete || 0, 'Personnages avec informations essentielles manquantes.', 'is-danger'),
    renderAdminDashboardMetricCard('Regions a verifier', metrics.regions_incomplete || 0, 'Hero, resume ou contenu regional a completer.', ''),
    renderAdminDashboardMetricCard('Syncs actives', metrics.running_syncs || 0, 'Suivi des resynchronisations en cours.', 'is-info'),
  ].join('');
}

function renderAdminSyncSection(payload) {
  const actions = Array.isArray(payload?.syncs?.actions) ? payload.syncs.actions : [];
  const tasks = Array.isArray(payload?.syncs?.tasks) ? payload.syncs.tasks : [];

  if (adminSyncRunning) {
    const runningCount = tasks.filter(task => task.status === 'running').length;
    adminSyncRunning.textContent = `${runningCount} en cours`;
  }

  if (adminSyncActions) {
    adminSyncActions.innerHTML = actions.length
      ? actions.map(action => `
          <button
            type="button"
            class="character-admin-sync-button ${action.is_running ? 'is-running' : ''}"
            data-sync-action="${escapeAdminHtml(action.key)}"
            ${action.is_running ? 'disabled' : ''}
          >
            <span class="character-admin-sync-label">${escapeAdminHtml(action.label)}</span>
            <span class="character-admin-sync-copy">${escapeAdminHtml(action.description || '')}</span>
          </button>
        `).join('')
      : renderAdminDashboardEmpty('Aucune action de sync disponible.');
  }

  if (!adminSyncTasks) return;
  if (!tasks.length) {
    adminSyncTasks.innerHTML = renderAdminDashboardEmpty('Aucune synchronisation recente.');
    return;
  }

  adminSyncTasks.innerHTML = tasks.map(task => {
    const outputLines = Array.isArray(task.output_tail) ? task.output_tail : [];
    return `
      <article class="character-admin-task-card">
        <div class="character-admin-task-head">
          <div>
            <div class="character-admin-task-title">${escapeAdminHtml(task.label || task.action || 'Synchronisation')}</div>
            <div class="character-admin-task-meta">${escapeAdminHtml(task.started_at || task.created_at || '')}</div>
          </div>
          <span class="character-admin-task-status is-${escapeAdminHtml(task.status || 'idle')}">${escapeAdminHtml(task.status || 'idle')}</span>
        </div>
        ${task.summary ? `<div class="character-admin-task-summary">${escapeAdminHtml(task.summary)}</div>` : ''}
        ${outputLines.length ? `<pre class="character-admin-task-output">${escapeAdminHtml(outputLines.join('\n'))}</pre>` : ''}
      </article>
    `;
  }).join('');
}

function renderAdminImagesSection(payload) {
  const characters = Array.isArray(payload?.images?.characters) ? payload.images.characters : [];
  const anime = Array.isArray(payload?.images?.anime) ? payload.images.anime : [];

  if (adminImagesCharacterCount) {
    adminImagesCharacterCount.textContent = String(payload?.images?.characters_total || 0);
  }
  if (adminImagesAnimeCount) {
    adminImagesAnimeCount.textContent = String(payload?.images?.anime_total || 0);
  }

  if (adminImagesCharacters) {
    adminImagesCharacters.innerHTML = characters.length
      ? characters.map(item => renderAdminAuditRow(item, {
          issues: (item.missing_parts || []).map(part => part === 'artwork local' ? 'Artwork local' : part === 'portrait local' ? 'Portrait local' : part),
          actionLabel: 'Ouvrir',
        })).join('')
      : renderAdminDashboardEmpty('Les images locales des personnages sont completes.');
  }

  if (adminImagesAnime) {
    adminImagesAnime.innerHTML = anime.length
      ? anime.map(item => renderAdminAuditRow({
          mal_id: item.mal_id,
          display_name: item.display_title,
          role: item.media_type ? String(item.media_type).toUpperCase() : '',
          region: item.year || '',
        }, {
          issues: [item.has_remote_image ? 'Poster local absent' : 'Aucune image distante'],
          actionKind: 'anime',
          actionLabel: 'Voir la serie',
        })).join('')
      : renderAdminDashboardEmpty('Les posters anime locaux sont complets.');
  }
}

function renderAdminTranslationsSection(payload) {
  const items = Array.isArray(payload?.translations?.characters) ? payload.translations.characters : [];
  if (adminTranslationCount) {
    adminTranslationCount.textContent = String(payload?.translations?.total || 0);
  }
  if (!adminTranslations) return;

  adminTranslations.innerHTML = items.length
    ? items.map(item => renderAdminAuditRow(item, {
        issues: (item.fields || []).map(field => `${field} a revoir`),
        actionLabel: 'Corriger',
      })).join('')
    : renderAdminDashboardEmpty('Les textes principaux sont deja propres en francais.');
}

function renderAdminCompletenessSection(payload) {
  const characters = Array.isArray(payload?.completeness?.characters) ? payload.completeness.characters : [];
  const regions = Array.isArray(payload?.completeness?.regions) ? payload.completeness.regions : [];

  if (adminIncompleteCharacterCount) {
    adminIncompleteCharacterCount.textContent = String(payload?.completeness?.characters_total || 0);
  }
  if (adminIncompleteRegionCount) {
    adminIncompleteRegionCount.textContent = String(payload?.completeness?.regions_total || 0);
  }

  if (adminIncompleteCharacters) {
    adminIncompleteCharacters.innerHTML = characters.length
      ? characters.map(item => renderAdminAuditRow(item, {
          issues: (item.issues || []).map(issue => {
            const labels = {
              role: 'Role',
              region: 'Region',
              description: 'Description',
              signature: 'Pokemon signature',
              equipe: 'Equipe',
              source: 'Source',
              image: 'Image',
            };
            return labels[issue] || issue;
          }),
          actionLabel: 'Completer',
        })).join('')
      : renderAdminDashboardEmpty('Les fiches personnages clefs sont completes.');
  }

  if (adminIncompleteRegions) {
    adminIncompleteRegions.innerHTML = regions.length
      ? regions.map(item => renderAdminAuditRow({
          slug: item.slug,
          display_name: item.name,
          role: item.generation ? `Generation ${item.generation}` : '',
          region: item.character_count ? `${item.character_count} personnages` : '',
        }, {
          issues: (item.issues || []).map(issue => {
            const labels = {
              hero: 'Hero',
              headline: 'Titre',
              resume: 'Resume',
              pokemon: 'Pokemon marquants',
              evenements: 'Evenements',
              figures: 'Figures de region',
            };
            return labels[issue] || issue;
          }),
          actionKind: 'region',
          actionLabel: 'Voir la page',
        })).join('')
      : renderAdminDashboardEmpty('Les pages regions ont toutes leur contenu principal.');
  }
}

function applyAdminContentDashboard(payload) {
  currentAdminContentDashboard = payload || {};
  renderAdminMetrics(currentAdminContentDashboard);
  renderAdminSyncSection(currentAdminContentDashboard);
  renderAdminImagesSection(currentAdminContentDashboard);
  renderAdminTranslationsSection(currentAdminContentDashboard);
  renderAdminCompletenessSection(currentAdminContentDashboard);
  syncAdminDashboardPolling(currentAdminContentDashboard);
}

function debounceAdmin(callback, delay = 260) {
  let timeoutId = null;
  return (...args) => {
    window.clearTimeout(timeoutId);
    timeoutId = window.setTimeout(() => callback(...args), delay);
  };
}

function getEmptyAdminCharacter() {
  return {
    slug: '',
    name: '',
    display_name: '',
    role: 'Personnage',
    role_slug: '',
    region: '',
    region_slug: '',
    gender: '',
    age: '',
    hometown: '',
    description: '',
    personality: '',
    appearance: '',
    biography: '',
    image: '',
    portrait: '',
    image_url: '',
    official_artwork_url: '',
    image_local_path: '',
    official_artwork_local_path: '',
    first_appearance: '',
    signature_pokemon_slug: '',
    signature_pokemon_display_name: '',
    signature_pokemon: null,
    anime: false,
    manga: false,
    games: true,
    team_count: 0,
    quote_count: 0,
    aliases: [],
    quotes: [],
    source: {
      page_title: '',
      page_url: '',
    },
    theme: {
      accent_color: '#e8541c',
      accent_soft: 'rgba(232, 84, 28, 0.14)',
      accent_surface: 'rgba(232, 84, 28, 0.08)',
      accent_border: 'rgba(232, 84, 28, 0.26)',
      accent_shadow: 'rgba(232, 84, 28, 0.22)',
      accent_secondary: '#e8541c',
      types: [],
    },
    updated_at: '',
  };
}

function buildAdminParams() {
  const params = new URLSearchParams({
    page: String(CHARACTER_ADMIN_STATE.page),
    per_page: String(CHARACTER_ADMIN_STATE.perPage),
    sort: 'name',
  });
  if (CHARACTER_ADMIN_STATE.q) params.set('q', CHARACTER_ADMIN_STATE.q);
  if (CHARACTER_ADMIN_STATE.role) params.set('role', CHARACTER_ADMIN_STATE.role);
  if (CHARACTER_ADMIN_STATE.region) params.set('region', CHARACTER_ADMIN_STATE.region);
  if (CHARACTER_ADMIN_STATE.hasTeam) params.set('has_team', '1');
  if (CHARACTER_ADMIN_STATE.selectedSlug && CHARACTER_ADMIN_STATE.mode !== 'create') {
    params.set('slug', CHARACTER_ADMIN_STATE.selectedSlug);
  }
  return params;
}

function syncAdminUrl() {
  const query = buildAdminParams().toString();
  const nextUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;
  window.history.replaceState({}, '', nextUrl);
}

function setAdminStatus(message, tone = '') {
  if (!adminStatus) return;
  adminStatus.textContent = message;
  adminStatus.className = `character-admin-status ${tone}`.trim();
}

function setAdminSaveCopy() {
  if (!adminSaveCopy) return;
  adminSaveCopy.textContent = CHARACTER_ADMIN_STATE.mode === 'create'
    ? 'Cette nouvelle fiche sera creee directement dans PostgreSQL.'
    : 'Les modifications sont enregistrees directement dans PostgreSQL.';
}

function updateAdminActionButtons() {
  setAdminSaveCopy();
  if (adminDeleteButton) {
    adminDeleteButton.disabled = CHARACTER_ADMIN_STATE.mode === 'create' || !CHARACTER_ADMIN_STATE.selectedSlug;
  }
  if (adminResetButton) {
    adminResetButton.textContent = CHARACTER_ADMIN_STATE.mode === 'create' ? 'Vider' : 'Reinitialiser';
  }
}

function renderAdminListItem(character) {
  const signatureTypes = Array.isArray(character.signature_pokemon?.types)
    ? character.signature_pokemon.types.map(renderAdminTypeBadge).join('')
    : '';

  return `
    <button
      type="button"
      class="character-admin-listitem ${CHARACTER_ADMIN_STATE.mode !== 'create' && CHARACTER_ADMIN_STATE.selectedSlug === character.slug ? 'active' : ''}"
      style="${adminThemeStyle(character.theme)}"
      onclick="selectAdminCharacter('${escapeAdminHtml(character.slug)}')"
    >
      <div class="character-admin-listitem-media">
        ${character.image ? `<img src="${escapeAdminHtml(character.image)}" alt="${escapeAdminHtml(character.display_name)}" loading="lazy" onerror="this.style.opacity='.15'">` : '<div class="character-admin-placeholder">Sans image</div>'}
      </div>
      <div class="character-admin-listitem-copy">
        <div class="character-admin-listitem-topline">
          <span class="character-role-pill">${escapeAdminHtml(character.role || 'Personnage')}</span>
          ${character.region ? `<span class="character-region-pill">${escapeAdminHtml(character.region)}</span>` : ''}
        </div>
        <div class="character-admin-listitem-name">${escapeAdminHtml(character.display_name || character.name)}</div>
        <div class="character-admin-listitem-meta">
          <span><i class="bi bi-collection"></i> ${Number(character.team_count || 0)}</span>
          <span><i class="bi bi-chat-left-quote"></i> ${Number(character.quote_count || 0)}</span>
        </div>
        ${signatureTypes ? `<div class="character-signature-type-row">${signatureTypes}</div>` : ''}
      </div>
    </button>
  `;
}

function renderAdminPagination() {
  if (!adminPagination) return;
  if (CHARACTER_ADMIN_STATE.totalPages <= 1) {
    adminPagination.innerHTML = '';
    return;
  }

  const currentPage = CHARACTER_ADMIN_STATE.page;
  const totalPages = CHARACTER_ADMIN_STATE.totalPages;
  const pages = new Set([1, 2, currentPage - 1, currentPage, currentPage + 1, totalPages - 1, totalPages]
    .filter(page => page >= 1 && page <= totalPages));

  let html = `<button class="page-btn" onclick="goAdminCharacterPage(${currentPage - 1})" ${currentPage === 1 ? 'disabled' : ''}>&lsaquo;</button>`;
  let previous = 0;

  [...pages].sort((a, b) => a - b).forEach(page => {
    if (previous && page - previous > 1) {
      html += `<span style="color:var(--pk-text-muted);padding:0 4px">...</span>`;
    }
    html += `<button class="page-btn ${page === currentPage ? 'active' : ''}" onclick="goAdminCharacterPage(${page})">${page}</button>`;
    previous = page;
  });

  html += `<button class="page-btn" onclick="goAdminCharacterPage(${currentPage + 1})" ${currentPage === totalPages ? 'disabled' : ''}>&rsaquo;</button>`;
  adminPagination.innerHTML = html;
}

function showAdminEmptyState(title, message) {
  adminEmpty.innerHTML = `
    <div class="pokeball-spinner"></div>
    <h2 style="font-size:1.2rem;font-weight:800;margin:0">${escapeAdminHtml(title)}</h2>
    <p style="margin:0;color:var(--pk-text-muted)">${escapeAdminHtml(message)}</p>
  `;
  adminEmpty.style.display = '';
  adminEditor.style.display = 'none';
}

function applyAdminListPayload(data, options = {}) {
  const results = Array.isArray(data.results) ? data.results : [];
  const autoSelect = options.autoSelect !== false;

  CHARACTER_ADMIN_STATE.total = Number(data.total || results.length || 0);
  CHARACTER_ADMIN_STATE.totalPages = Number(data.pages || 1);

  if (adminCount) {
    adminCount.textContent = String(CHARACTER_ADMIN_STATE.total);
  }

  if (!results.length) {
    adminList.innerHTML = `
      <div class="character-empty-state">
        <div style="font-weight:800;color:var(--pk-text-soft);margin-bottom:6px">Aucun personnage trouve</div>
        <div>Essaie de modifier la recherche ou les filtres.</div>
      </div>
    `;
    renderAdminPagination();
    if (CHARACTER_ADMIN_STATE.mode !== 'create') {
      CHARACTER_ADMIN_STATE.selectedSlug = '';
      currentAdminCharacter = null;
      showAdminEmptyState('Aucun personnage selectionne', 'Aucune fiche ne correspond aux filtres actifs.');
      syncAdminUrl();
    }
    return results;
  }

  adminList.innerHTML = results.map(renderAdminListItem).join('');
  renderAdminPagination();

  if (CHARACTER_ADMIN_STATE.mode === 'create' || !autoSelect) {
    return results;
  }

  const hasSelected = results.some(item => item.slug === CHARACTER_ADMIN_STATE.selectedSlug);
  if (!hasSelected) {
    CHARACTER_ADMIN_STATE.selectedSlug = results[0].slug;
    loadAdminCharacter(CHARACTER_ADMIN_STATE.selectedSlug);
  }

  return results;
}

async function fetchAdminCharacters(options = {}) {
  syncAdminUrl();
  try {
    const response = await fetch(`/api/admin/characters?${buildAdminParams().toString()}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    return applyAdminListPayload(data, options);
  } catch (error) {
    console.error('fetchAdminCharacters error:', error);
    adminList.innerHTML = `
      <div class="character-empty-state">
        <div style="font-weight:800;color:var(--pk-text-soft);margin-bottom:6px">Chargement impossible</div>
        <div>${escapeAdminHtml(error.message)}</div>
      </div>
    `;
    return [];
  }
}

async function fetchAdminContentDashboard(options = {}) {
  const silent = Boolean(options.silent);
  if (adminDashboardRefreshButton && !silent) {
    adminDashboardRefreshButton.disabled = true;
  }

  try {
    const response = await fetch('/api/admin/content/overview');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    applyAdminContentDashboard(data);
    return data;
  } catch (error) {
    console.error('fetchAdminContentDashboard error:', error);
    if (!silent && adminMetrics) {
      adminMetrics.innerHTML = renderAdminDashboardEmpty(`Impossible de charger l'audit (${error.message}).`);
    }
    return null;
  } finally {
    if (adminDashboardRefreshButton) {
      adminDashboardRefreshButton.disabled = false;
    }
  }
}

function renderAdminPreview(character) {
  const badges = [
    `<span class="character-role-pill">${escapeAdminHtml(character.role || 'Personnage')}</span>`,
    character.region ? `<span class="character-region-pill">${escapeAdminHtml(character.region)}</span>` : '',
    character.games ? '<span class="character-media-dot is-games">Jeux</span>' : '',
    character.anime ? '<span class="character-media-dot is-anime">Anime</span>' : '',
    character.manga ? '<span class="character-media-dot is-manga">Manga</span>' : '',
  ].filter(Boolean).join('');

  const signatureTypes = Array.isArray(character.signature_pokemon?.types)
    ? character.signature_pokemon.types.map(renderAdminTypeBadge).join('')
    : '';

  const image = character.image || character.portrait || '';
  const previewName = character.display_name || character.name || 'Nouveau personnage';
  const sourceTitle = (character.source || {}).page_title || 'Source manuelle';
  const quoteCount = Array.isArray(character.quotes) && character.quotes.length ? character.quotes.length : Number(character.quote_count || 0);

  adminPreview.setAttribute('style', adminThemeStyle(character.theme));
  adminPreview.innerHTML = `
    <div class="character-admin-preview-layout">
      <div class="character-admin-preview-media">
        ${image
          ? `<img src="${escapeAdminHtml(image)}" alt="${escapeAdminHtml(previewName)}" loading="lazy" onerror="this.style.opacity='.15'">`
          : '<div class="character-admin-preview-placeholder">Apercu du personnage</div>'}
      </div>
      <div class="character-admin-preview-copy">
        <div class="character-page-kicker mb-1">${CHARACTER_ADMIN_STATE.mode === 'create' ? 'Creation' : 'Preview'}</div>
        <h2 class="character-detail-title">${escapeAdminHtml(previewName)}</h2>
        <div class="character-badge-row">${badges}</div>
        ${character.description ? `<p class="character-hero-copy mb-0">${escapeAdminHtml(character.description)}</p>` : '<p class="character-hero-copy mb-0">Ajoute une description pour voir le rendu de la fiche.</p>'}
        <div class="character-admin-preview-metrics">
          <div class="quick-stat-box character-catalog-stat"><div class="qs-label">Equipes</div><div class="qs-value">${Number(character.team_count || 0)}</div></div>
          <div class="quick-stat-box character-catalog-stat" data-quick-accent="capture"><div class="qs-label">Citations</div><div class="qs-value">${quoteCount}</div></div>
          <div class="quick-stat-box character-catalog-stat" data-quick-accent="height"><div class="qs-label">Source</div><div class="qs-value">${escapeAdminHtml(sourceTitle)}</div></div>
        </div>
        ${character.signature_pokemon ? `
          <div class="character-admin-signature-preview">
            ${character.signature_pokemon.image ? `<img src="${escapeAdminHtml(character.signature_pokemon.image)}" alt="${escapeAdminHtml(character.signature_pokemon.display_name)}" loading="lazy" onerror="this.style.opacity='.15'">` : ''}
            <div>
              <div class="character-signature-mini-label">Pokemon signature</div>
              <div class="character-admin-signature-name">${escapeAdminHtml(character.signature_pokemon.display_name || character.signature_pokemon.name || '')}</div>
              ${signatureTypes ? `<div class="character-signature-type-row">${signatureTypes}</div>` : ''}
            </div>
          </div>
        ` : ''}
      </div>
    </div>
  `;
}

function renderAdminSourceBox(character) {
  const source = character.source || {};
  if (!source.page_title && !source.page_url) {
    return `
      <div class="character-source-label">Source synchronisee</div>
      <div class="character-admin-source-title">Aucune source liee</div>
      <div class="character-copy-text">Cette fiche peut etre geree manuellement depuis la console admin.</div>
    `;
  }

  return `
    <div class="character-source-label">Source synchronisee</div>
    <div class="character-admin-source-title">${escapeAdminHtml(source.page_title || 'Bulbapedia')}</div>
    ${character.updated_at ? `<div class="character-copy-text">Derniere mise a jour: ${escapeAdminHtml(character.updated_at.replace('T', ' ').slice(0, 16))}</div>` : ''}
    ${source.page_url ? `<a href="${escapeAdminHtml(source.page_url)}" target="_blank" rel="noopener noreferrer">Ouvrir la source</a>` : ''}
  `;
}

function populateAdminForm(character) {
  isHydratingAdminForm = true;
  document.getElementById('character-admin-name').value = character.name || '';
  document.getElementById('character-admin-slug').value = character.slug || '';
  document.getElementById('character-admin-display-name').value = character.display_name || '';
  document.getElementById('character-admin-role-select').value = character.role_slug || '';
  document.getElementById('character-admin-region-select').value = character.region_slug || '';
  document.getElementById('character-admin-gender').value = character.gender || '';
  document.getElementById('character-admin-age').value = character.age ?? '';
  document.getElementById('character-admin-hometown').value = character.hometown || '';
  document.getElementById('character-admin-first-appearance').value = character.first_appearance || '';
  document.getElementById('character-admin-signature-pokemon').value = character.signature_pokemon_slug || '';
  document.getElementById('character-admin-games').checked = Boolean(character.games);
  document.getElementById('character-admin-anime').checked = Boolean(character.anime);
  document.getElementById('character-admin-manga').checked = Boolean(character.manga);
  document.getElementById('character-admin-image-url').value = character.image_url || '';
  document.getElementById('character-admin-artwork-url').value = character.official_artwork_url || '';
  document.getElementById('character-admin-image-local').value = character.image_local_path || '';
  document.getElementById('character-admin-artwork-local').value = character.official_artwork_local_path || '';
  document.getElementById('character-admin-description').value = character.description || '';
  document.getElementById('character-admin-personality').value = character.personality || '';
  document.getElementById('character-admin-appearance').value = character.appearance || '';
  document.getElementById('character-admin-biography').value = character.biography || '';
  document.getElementById('character-admin-aliases').value = (character.aliases || []).map(item => item.alias || '').filter(Boolean).join('\n');
  document.getElementById('character-admin-quotes').value = (character.quotes || []).map(item => {
    const source = String(item.source_label || '').trim();
    const quote = String(item.quote_text || '').trim();
    return source ? `${source} :: ${quote}` : quote;
  }).filter(Boolean).join('\n');
  document.getElementById('character-admin-sourcebox').innerHTML = renderAdminSourceBox(character);
  isHydratingAdminForm = false;
}

function collectAdminPayload() {
  return {
    name: document.getElementById('character-admin-name').value.trim(),
    slug: document.getElementById('character-admin-slug').value.trim(),
    display_name: document.getElementById('character-admin-display-name').value.trim(),
    role_slug: document.getElementById('character-admin-role-select').value,
    region_slug: document.getElementById('character-admin-region-select').value,
    gender: document.getElementById('character-admin-gender').value.trim(),
    age: document.getElementById('character-admin-age').value.trim(),
    hometown: document.getElementById('character-admin-hometown').value.trim(),
    first_appearance: document.getElementById('character-admin-first-appearance').value.trim(),
    signature_pokemon: document.getElementById('character-admin-signature-pokemon').value.trim(),
    games: document.getElementById('character-admin-games').checked,
    anime: document.getElementById('character-admin-anime').checked,
    manga: document.getElementById('character-admin-manga').checked,
    image_url: document.getElementById('character-admin-image-url').value.trim(),
    official_artwork_url: document.getElementById('character-admin-artwork-url').value.trim(),
    description: document.getElementById('character-admin-description').value.trim(),
    personality: document.getElementById('character-admin-personality').value.trim(),
    appearance: document.getElementById('character-admin-appearance').value.trim(),
    biography: document.getElementById('character-admin-biography').value.trim(),
    aliases: document.getElementById('character-admin-aliases').value.split('\n').map(item => item.trim()).filter(Boolean),
    quotes: document.getElementById('character-admin-quotes').value.split('\n').map(item => item.trim()).filter(Boolean),
  };
}

function buildPreviewCharacterFromForm() {
  const base = currentAdminCharacter || getEmptyAdminCharacter();
  const payload = collectAdminPayload();
  const roleSelect = document.getElementById('character-admin-role-select');
  const regionSelect = document.getElementById('character-admin-region-select');
  const roleLabel = payload.role_slug
    ? (roleSelect.options[roleSelect.selectedIndex]?.textContent || 'Personnage')
    : 'Personnage';
  const regionLabel = payload.region_slug
    ? (regionSelect.options[regionSelect.selectedIndex]?.textContent || '')
    : '';

  let signature = null;
  if (payload.signature_pokemon) {
    const currentSignature = base.signature_pokemon;
    const token = payload.signature_pokemon.toLowerCase();
    const matchesCurrentSignature = currentSignature && [
      String(currentSignature.id || ''),
      String(currentSignature.name || '').toLowerCase(),
      String(currentSignature.display_name || '').toLowerCase(),
    ].includes(token);

    if (matchesCurrentSignature) {
      signature = currentSignature;
    } else {
      signature = {
        id: null,
        name: payload.signature_pokemon,
        display_name: payload.signature_pokemon,
        image: '',
        types: [],
      };
    }
  }

  const quotes = payload.quotes.map(item => {
    if (item.includes('::')) {
      const parts = item.split('::');
      return {
        source_label: parts[0].trim(),
        quote_text: parts.slice(1).join('::').trim(),
      };
    }
    return {
      source_label: '',
      quote_text: item,
    };
  }).filter(item => item.quote_text);

  return {
    ...base,
    name: payload.name || base.name || '',
    slug: payload.slug || base.slug || '',
    display_name: payload.display_name || payload.name || base.display_name || base.name || 'Nouveau personnage',
    role_slug: payload.role_slug || '',
    role: roleLabel,
    region_slug: payload.region_slug || '',
    region: regionLabel,
    gender: payload.gender,
    age: payload.age,
    hometown: payload.hometown,
    first_appearance: payload.first_appearance,
    description: payload.description,
    personality: payload.personality,
    appearance: payload.appearance,
    biography: payload.biography,
    image_url: payload.image_url,
    official_artwork_url: payload.official_artwork_url,
    image: payload.official_artwork_url || payload.image_url || base.image || '',
    portrait: payload.image_url || payload.official_artwork_url || base.portrait || '',
    games: payload.games,
    anime: payload.anime,
    manga: payload.manga,
    aliases: payload.aliases.map(alias => ({ alias })),
    quotes,
    quote_count: quotes.length,
    signature_pokemon_slug: signature?.name || '',
    signature_pokemon_display_name: signature?.display_name || '',
    signature_pokemon: signature,
  };
}

function refreshAdminPreviewFromForm() {
  renderAdminPreview(buildPreviewCharacterFromForm());
}

async function loadAdminCharacter(slug) {
  if (!slug) return;

  CHARACTER_ADMIN_STATE.selectedSlug = slug;
  CHARACTER_ADMIN_STATE.mode = 'edit';
  syncAdminUrl();
  updateAdminActionButtons();

  try {
    const response = await fetch(`/api/admin/characters/${encodeURIComponent(slug)}`);
    if (!response.ok) throw new Error('not found');
    const data = await response.json();
    currentAdminCharacter = data;
    renderAdminPreview(data);
    populateAdminForm(data);
    adminEmpty.style.display = 'none';
    adminEditor.style.display = '';
    document.title = `DKmon - Console ${data.display_name || data.name}`;
    setAdminStatus('Aucune modification');
    applyAdminListSelection();
  } catch (error) {
    console.error('loadAdminCharacter error:', error);
    showAdminEmptyState('Chargement impossible', "La fiche demandee n'a pas pu etre ouverte.");
  }
}

function applyAdminListSelection() {
  adminList?.querySelectorAll('.character-admin-listitem').forEach(item => {
    const isActive = CHARACTER_ADMIN_STATE.mode !== 'create'
      && item.getAttribute('onclick')?.includes(`'${CHARACTER_ADMIN_STATE.selectedSlug}'`);
    item.classList.toggle('active', Boolean(isActive));
  });
}

function startAdminCreate() {
  CHARACTER_ADMIN_STATE.mode = 'create';
  CHARACTER_ADMIN_STATE.selectedSlug = '';
  currentAdminCharacter = getEmptyAdminCharacter();
  syncAdminUrl();
  updateAdminActionButtons();
  renderAdminPreview(currentAdminCharacter);
  populateAdminForm(currentAdminCharacter);
  adminEmpty.style.display = 'none';
  adminEditor.style.display = '';
  document.title = 'DKmon - Nouveau personnage';
  setAdminStatus('Nouveau personnage', 'is-dirty');
  applyAdminListSelection();
  document.getElementById('character-admin-name')?.focus();
}

function resetAdminForm() {
  if (CHARACTER_ADMIN_STATE.mode === 'create') {
    currentAdminCharacter = getEmptyAdminCharacter();
    populateAdminForm(currentAdminCharacter);
    renderAdminPreview(currentAdminCharacter);
    setAdminStatus('Formulaire vide', 'is-success');
    return;
  }

  if (!currentAdminCharacter) return;
  populateAdminForm(currentAdminCharacter);
  renderAdminPreview(currentAdminCharacter);
  setAdminStatus('Modifications annulees', 'is-success');
}

async function saveAdminCharacter(event) {
  event.preventDefault();

  const isCreating = CHARACTER_ADMIN_STATE.mode === 'create' || !CHARACTER_ADMIN_STATE.selectedSlug;
  const endpoint = isCreating
    ? '/api/admin/characters'
    : `/api/admin/characters/${encodeURIComponent(CHARACTER_ADMIN_STATE.selectedSlug)}`;

  setAdminStatus(isCreating ? 'Creation...' : 'Enregistrement...', 'is-saving');

  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(collectAdminPayload()),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || 'Sauvegarde impossible');
    }

    currentAdminCharacter = data;
    CHARACTER_ADMIN_STATE.mode = 'edit';
    CHARACTER_ADMIN_STATE.selectedSlug = data.slug || CHARACTER_ADMIN_STATE.selectedSlug;
    renderAdminPreview(data);
    populateAdminForm(data);
    updateAdminActionButtons();
    syncAdminUrl();
    setAdminStatus(isCreating ? 'Personnage cree en base' : 'Enregistre en base', 'is-success');
    await fetchAdminCharacters({ autoSelect: false });
    applyAdminListSelection();
    fetchAdminContentDashboard({ silent: true });
  } catch (error) {
    console.error('saveAdminCharacter error:', error);
    setAdminStatus(error.message || 'Erreur de sauvegarde', 'is-error');
  }
}

async function deleteAdminCharacter() {
  if (CHARACTER_ADMIN_STATE.mode === 'create' || !CHARACTER_ADMIN_STATE.selectedSlug) return;

  const label = currentAdminCharacter?.display_name || currentAdminCharacter?.name || CHARACTER_ADMIN_STATE.selectedSlug;
  const confirmed = window.confirm(`Supprimer definitivement ${label} ? Cette action effacera aussi ses equipes, alias et citations.`);
  if (!confirmed) return;

  setAdminStatus('Suppression...', 'is-saving');

  try {
    const response = await fetch(`/api/admin/characters/${encodeURIComponent(CHARACTER_ADMIN_STATE.selectedSlug)}`, {
      method: 'DELETE',
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || 'Suppression impossible');
    }

    CHARACTER_ADMIN_STATE.selectedSlug = '';
    CHARACTER_ADMIN_STATE.mode = 'edit';
    currentAdminCharacter = null;
    updateAdminActionButtons();

    const results = await fetchAdminCharacters({ autoSelect: false });
    if (results.length) {
      await loadAdminCharacter(results[0].slug);
    } else {
      showAdminEmptyState('Catalogue vide', 'Le personnage a ete supprime et aucun autre personnage ne correspond aux filtres actifs.');
    }
    fetchAdminContentDashboard({ silent: true });
  } catch (error) {
    console.error('deleteAdminCharacter error:', error);
    setAdminStatus(error.message || 'Erreur de suppression', 'is-error');
  }
}

function openAdminCharacterFromDashboard(slug) {
  if (!slug) return;
  loadAdminCharacter(slug).then(() => {
    adminEditor?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
}

function openAdminRegionFromDashboard(slug) {
  if (!slug) return;
  window.location.href = `/regions/${encodeURIComponent(slug)}`;
}

function openAdminAnimeFromDashboard(malId) {
  if (!malId) return;
  window.location.href = `/series-pokemon/${encodeURIComponent(malId)}`;
}

async function triggerAdminSyncAction(action) {
  if (!action) return;

  try {
    const response = await fetch('/api/admin/content/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || 'Synchronisation impossible');
    }
    await fetchAdminContentDashboard({ silent: true });
  } catch (error) {
    console.error('triggerAdminSyncAction error:', error);
    window.alert(error.message || 'Synchronisation impossible');
  }
}

function bindAdminFilters() {
  const searchInput = document.getElementById('character-admin-search');
  const roleFilter = document.getElementById('character-admin-role-filter');
  const regionFilter = document.getElementById('character-admin-region-filter');
  const teamFilter = document.getElementById('character-admin-team-filter');

  searchInput?.addEventListener('input', debounceAdmin(() => {
    CHARACTER_ADMIN_STATE.q = searchInput.value.trim();
    CHARACTER_ADMIN_STATE.page = 1;
    fetchAdminCharacters();
  }));

  roleFilter?.addEventListener('change', () => {
    CHARACTER_ADMIN_STATE.role = roleFilter.value;
    CHARACTER_ADMIN_STATE.page = 1;
    fetchAdminCharacters();
  });

  regionFilter?.addEventListener('change', () => {
    CHARACTER_ADMIN_STATE.region = regionFilter.value;
    CHARACTER_ADMIN_STATE.page = 1;
    fetchAdminCharacters();
  });

  teamFilter?.addEventListener('click', () => {
    CHARACTER_ADMIN_STATE.hasTeam = !CHARACTER_ADMIN_STATE.hasTeam;
    teamFilter.classList.toggle('active', CHARACTER_ADMIN_STATE.hasTeam);
    CHARACTER_ADMIN_STATE.page = 1;
    fetchAdminCharacters();
  });
}

function bindAdminFormDirtyState() {
  adminForm?.querySelectorAll('input, select, textarea').forEach(field => {
    field.addEventListener('input', () => {
      if (isHydratingAdminForm) return;
      setAdminStatus('Modifications non enregistrees', 'is-dirty');
      refreshAdminPreviewFromForm();
    });
    field.addEventListener('change', () => {
      if (isHydratingAdminForm) return;
      setAdminStatus('Modifications non enregistrees', 'is-dirty');
      refreshAdminPreviewFromForm();
    });
  });
}

function bindAdminActions() {
  adminCreateButton?.addEventListener('click', startAdminCreate);
  adminDeleteButton?.addEventListener('click', deleteAdminCharacter);
  adminResetButton?.addEventListener('click', resetAdminForm);
  adminForm?.addEventListener('submit', saveAdminCharacter);
}

function bindAdminDashboardActions() {
  adminDashboardRefreshButton?.addEventListener('click', () => {
    fetchAdminContentDashboard();
  });

  adminSyncActions?.addEventListener('click', event => {
    const button = event.target.closest('[data-sync-action]');
    if (!button) return;
    triggerAdminSyncAction(button.getAttribute('data-sync-action'));
  });

  [
    adminImagesCharacters,
    adminImagesAnime,
    adminTranslations,
    adminIncompleteCharacters,
    adminIncompleteRegions,
  ].forEach(container => {
    container?.addEventListener('click', event => {
      const characterButton = event.target.closest('[data-admin-slug]');
      if (characterButton) {
        openAdminCharacterFromDashboard(characterButton.getAttribute('data-admin-slug'));
        return;
      }

      const regionButton = event.target.closest('[data-admin-region]');
      if (regionButton) {
        openAdminRegionFromDashboard(regionButton.getAttribute('data-admin-region'));
        return;
      }

      const animeButton = event.target.closest('[data-admin-anime]');
      if (animeButton) {
        openAdminAnimeFromDashboard(animeButton.getAttribute('data-admin-anime'));
      }
    });
  });
}

function hydrateAdminState() {
  const params = new URLSearchParams(window.location.search);
  CHARACTER_ADMIN_STATE.q = params.get('q') || '';
  CHARACTER_ADMIN_STATE.role = params.get('role') || '';
  CHARACTER_ADMIN_STATE.region = params.get('region') || '';
  CHARACTER_ADMIN_STATE.page = Number(params.get('page') || 1);
  CHARACTER_ADMIN_STATE.hasTeam = params.get('has_team') === '1';
  CHARACTER_ADMIN_STATE.selectedSlug = params.get('slug') || CHARACTER_ADMIN_STATE.selectedSlug || '';

  const searchInput = document.getElementById('character-admin-search');
  const roleFilter = document.getElementById('character-admin-role-filter');
  const regionFilter = document.getElementById('character-admin-region-filter');
  const teamFilter = document.getElementById('character-admin-team-filter');

  if (searchInput) searchInput.value = CHARACTER_ADMIN_STATE.q;
  if (roleFilter) roleFilter.value = CHARACTER_ADMIN_STATE.role;
  if (regionFilter) regionFilter.value = CHARACTER_ADMIN_STATE.region;
  if (teamFilter) teamFilter.classList.toggle('active', CHARACTER_ADMIN_STATE.hasTeam);
}

function initCharacterAdmin() {
  hydrateAdminState();
  const hadExplicitSlug = Boolean(CHARACTER_ADMIN_STATE.selectedSlug);
  bindAdminFilters();
  bindAdminFormDirtyState();
  bindAdminActions();
  bindAdminDashboardActions();
  updateAdminActionButtons();

  if (characterAdminInitialContentDashboard) {
    applyAdminContentDashboard(characterAdminInitialContentDashboard);
  } else {
    fetchAdminContentDashboard({ silent: true });
  }

  if (characterAdminInitialPayload) {
    applyAdminListPayload(characterAdminInitialPayload);
    if (hadExplicitSlug && CHARACTER_ADMIN_STATE.selectedSlug) {
      loadAdminCharacter(CHARACTER_ADMIN_STATE.selectedSlug);
    }
  } else {
    fetchAdminCharacters().then(() => {
      if (hadExplicitSlug && CHARACTER_ADMIN_STATE.selectedSlug) {
        loadAdminCharacter(CHARACTER_ADMIN_STATE.selectedSlug);
      }
    });
  }
}

function selectAdminCharacter(slug) {
  loadAdminCharacter(slug);
}

function goAdminCharacterPage(page) {
  if (page < 1 || page > CHARACTER_ADMIN_STATE.totalPages) return;
  CHARACTER_ADMIN_STATE.page = page;
  fetchAdminCharacters();
}

document.addEventListener('DOMContentLoaded', initCharacterAdmin);

window.selectAdminCharacter = selectAdminCharacter;
window.goAdminCharacterPage = goAdminCharacterPage;
window.openAdminCharacterFromDashboard = openAdminCharacterFromDashboard;
