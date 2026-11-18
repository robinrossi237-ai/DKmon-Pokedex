const TYPE_COLORS_COMPARE = window.TYPE_COLORS_COMPARE || {};
const FR_TYPE_NAMES_COMPARE = window.FR_TYPE_NAMES_COMPARE || {};
const comparePokemon = { a: null, b: null };
const compareTrainers = { a: null, b: null };

const COMPARE_STAT_LABELS = {
  hp: 'HP',
  attack: 'Attaque',
  defense: 'Defense',
  'special-attack': 'Att. Spe.',
  'special-defense': 'Def. Spe.',
  speed: 'Vitesse',
};

const COMPARE_STAT_COLORS = {
  hp: '#4CAF50',
  attack: '#FF5722',
  defense: '#2196F3',
  'special-attack': '#9C27B0',
  'special-defense': '#009688',
  speed: '#FF9800',
};

const compareDebounce = window.debounce || function debounceFallback(fn, delay) {
  let timeoutId = null;
  return (...args) => {
    window.clearTimeout(timeoutId);
    timeoutId = window.setTimeout(() => fn(...args), delay);
  };
};

function escapeCompareHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function normalizeCompareText(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/gi, ' ')
    .trim()
    .toLowerCase();
}

function formatCompareType(type) {
  return FR_TYPE_NAMES_COMPARE[type] || type;
}

function renderTypeBadges(types) {
  return (types || []).map(type => {
    if (typeof type === 'string') {
      return `<span class="type-badge me-1" style="background:${TYPE_COLORS_COMPARE[type] || '#888'}">${formatCompareType(type)}</span>`;
    }
    return `<span class="type-badge me-1 type-${escapeCompareHtml(type.name || '')}">${escapeCompareHtml(type.label || type.name || '')}</span>`;
  }).join('');
}

function statsArrayToMap(stats) {
  if (!Array.isArray(stats)) return {};
  return stats.reduce((acc, stat) => {
    if (stat && stat.name) acc[stat.name] = stat.value || 0;
    return acc;
  }, {});
}

async function resolveCompareIdentifier(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';

  if (window.resolvePokemonSearchPath) {
    const path = await window.resolvePokemonSearchPath(trimmed);
    return decodeURIComponent((path || '').split('/').pop() || '');
  }

  return trimmed.toLowerCase();
}

function renderCompareResults(side, results) {
  const dropdown = document.getElementById(`search-${side}-autocomplete`);
  if (!dropdown) return;

  if (!results.length) {
    dropdown.innerHTML = '';
    dropdown.style.display = 'none';
    return;
  }

  dropdown.innerHTML = results.map(pokemon => `
    <div class="autocomplete-item" onclick="selectCompareResult('${side}', '${escapeCompareHtml(pokemon.name)}')">
      <img src="${escapeCompareHtml(pokemon.sprite || '')}" alt="${escapeCompareHtml(pokemon.display_name || pokemon.name)}" onerror="this.src=''">
      <span class="text-capitalize">${escapeCompareHtml(pokemon.display_name || pokemon.name)}</span>
      <small class="text-muted ms-auto">#${escapeCompareHtml(pokemon.pokedex_id || '')}</small>
    </div>
  `).join('');
  dropdown.style.display = 'block';
}

async function loadPokemon(side, explicitName = '') {
  const input = document.getElementById(`search-${side}`);
  const query = String(explicitName || input?.value || '').trim();
  if (!query) return;

  const identifier = explicitName || await resolveCompareIdentifier(query);
  if (!identifier) {
    window.alert('Pokemon introuvable');
    return;
  }

  const response = await fetch(`/api/pokemon/${encodeURIComponent(identifier)}`);
  if (!response.ok) {
    window.alert('Pokemon introuvable');
    return;
  }

  const data = await response.json();
  data.stats_map = statsArrayToMap(data.stats);
  comparePokemon[side] = data;

  if (input) input.value = data.display_name || data.name;
  const dropdown = document.getElementById(`search-${side}-autocomplete`);
  if (dropdown) dropdown.style.display = 'none';

  renderCompareCard(side, data);
  if (comparePokemon.a && comparePokemon.b) {
    renderPokemonComparison();
  }
}

function selectCompareResult(side, name) {
  loadPokemon(side, name);
}

function renderCompareCard(side, data) {
  document.getElementById(`placeholder-${side}`).style.display = 'none';

  const card = document.getElementById(`card-${side}`);
  card.style.display = 'block';

  document.getElementById(`img-${side}`).src = data.sprite || '';
  document.getElementById(`img-${side}`).alt = data.display_name || data.name;
  document.getElementById(`name-${side}`).textContent = data.display_name || data.name;
  document.getElementById(`types-${side}`).innerHTML = renderTypeBadges(data.types || []);

  document.getElementById(`stats-${side}`).innerHTML = Object.entries(COMPARE_STAT_LABELS).map(([key, label]) => {
    const value = data.stats_map[key] || 0;
    const width = Math.min((value / 255) * 100, 100);
    return `
      <div class="d-flex align-items-center gap-2 mb-2">
        <span style="width:88px;font-size:0.75rem;color:#64748b;text-transform:uppercase;font-weight:700">${label}</span>
        <span style="width:38px;text-align:right;font-weight:800;font-size:0.85rem;color:${COMPARE_STAT_COLORS[key]}">${value}</span>
        <div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;height:8px;overflow:hidden">
          <div style="width:${width}%;height:100%;border-radius:10px;background:${COMPARE_STAT_COLORS[key]}"></div>
        </div>
      </div>
    `;
  }).join('');
}

function renderPokemonComparison() {
  const pokemonA = comparePokemon.a;
  const pokemonB = comparePokemon.b;
  document.getElementById('compare-section').style.display = 'block';

  let aWins = 0;
  let bWins = 0;

  const bars = Object.entries(COMPARE_STAT_LABELS).map(([key, label]) => {
    const valueA = pokemonA.stats_map[key] || 0;
    const valueB = pokemonB.stats_map[key] || 0;
    const maxValue = Math.max(valueA, valueB, 1);

    if (valueA > valueB) aWins += 1;
    if (valueB > valueA) bWins += 1;

    return `
      <div class="mb-3">
        <div class="d-flex justify-content-between mb-1">
          <span class="${valueA > valueB ? 'compare-stat-winner' : ''}">${escapeCompareHtml(pokemonA.display_name || pokemonA.name)}: ${valueA}</span>
          <span class="text-uppercase text-muted" style="font-size:0.75rem">${label}</span>
          <span class="${valueB > valueA ? 'compare-stat-winner compare-stat-winner-blue' : ''}">${escapeCompareHtml(pokemonB.display_name || pokemonB.name)}: ${valueB}</span>
        </div>
        <div class="d-flex gap-1 align-items-center">
          <div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;height:12px;overflow:hidden;direction:rtl">
            <div style="width:${(valueA / maxValue) * 100}%;height:100%;border-radius:8px;background:#CC0000"></div>
          </div>
          <div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;height:12px;overflow:hidden">
            <div style="width:${(valueB / maxValue) * 100}%;height:100%;border-radius:8px;background:#3B4CCA"></div>
          </div>
        </div>
      </div>
    `;
  });

  document.getElementById('compare-bars').innerHTML = bars.join('');

  const totalA = Object.values(pokemonA.stats_map).reduce((sum, value) => sum + value, 0);
  const totalB = Object.values(pokemonB.stats_map).reduce((sum, value) => sum + value, 0);
  const winner = aWins > bWins
    ? (pokemonA.display_name || pokemonA.name)
    : bWins > aWins
      ? (pokemonB.display_name || pokemonB.name)
      : null;

  document.getElementById('winner-suggestion').innerHTML = winner
    ? `<i class="fa-solid fa-trophy text-pk-red me-2"></i><strong class="text-pk-red">${escapeCompareHtml(winner)}</strong> domine ${Math.max(aWins, bWins)} categories sur ${Object.keys(COMPARE_STAT_LABELS).length}. Total: ${escapeCompareHtml(pokemonA.display_name || pokemonA.name)} ${totalA} vs ${escapeCompareHtml(pokemonB.display_name || pokemonB.name)} ${totalB}.`
    : `<i class="fa-solid fa-equals text-muted me-2"></i>Egalite parfaite. Total: ${escapeCompareHtml(pokemonA.display_name || pokemonA.name)} ${totalA} vs ${escapeCompareHtml(pokemonB.display_name || pokemonB.name)} ${totalB}.`;
}

function bindCompareAutocomplete(side) {
  const input = document.getElementById(`search-${side}`);
  const dropdown = document.getElementById(`search-${side}-autocomplete`);
  if (!input || !dropdown) return;

  input.addEventListener('input', compareDebounce(async () => {
    const query = input.value.trim();
    if (query.length < 2 && !/^\d$/.test(query)) {
      renderCompareResults(side, []);
      return;
    }

    const results = await fetch(`/api/search?q=${encodeURIComponent(query)}`).then(response => response.json());
    renderCompareResults(side, results);
  }, 220));

  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      loadPokemon(side);
    }
    if (event.key === 'Escape') {
      dropdown.style.display = 'none';
    }
  });

  document.addEventListener('click', event => {
    if (!event.target.closest(`.compare-search-shell[data-side="${side}"]`)) {
      dropdown.style.display = 'none';
    }
  });
}

async function resolveTrainerIdentifier(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';

  try {
    const response = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}&scope=characters`);
    const results = response.ok ? await response.json() : [];
    if (Array.isArray(results) && results.length) {
      const normalizedQuery = normalizeCompareText(trimmed);
      const exactMatch = results.find(result =>
        normalizedQuery === normalizeCompareText(result.slug)
        || normalizedQuery === normalizeCompareText(result.name)
        || normalizedQuery === normalizeCompareText(result.display_name)
      );
      return (exactMatch || results[0]).slug || '';
    }
  } catch (error) {
    console.error('resolveTrainerIdentifier error:', error);
  }

  return trimmed
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9-]+/gi, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase();
}

function renderTrainerSearchResults(side, results) {
  const dropdown = document.getElementById(`trainer-search-${side}-autocomplete`);
  if (!dropdown) return;

  if (!results.length) {
    dropdown.innerHTML = '';
    dropdown.style.display = 'none';
    return;
  }

  dropdown.innerHTML = results.map(character => `
    <div class="autocomplete-item" onclick="selectTrainerCompareResult('${side}', '${escapeCompareHtml(character.slug)}')">
      <img src="${escapeCompareHtml(character.image || '')}" alt="${escapeCompareHtml(character.display_name || character.name)}" onerror="this.src=''">
      <div class="autocomplete-copy">
        <span class="autocomplete-title">${escapeCompareHtml(character.display_name || character.name)}</span>
        <small class="autocomplete-meta">${escapeCompareHtml(character.role || 'Personnage')}${character.region ? ` • ${escapeCompareHtml(character.region)}` : ''}</small>
      </div>
      <span class="autocomplete-entity is-character">Dresseur</span>
    </div>
  `).join('');
  dropdown.style.display = 'block';
}

function renderTrainerMember(member) {
  const number = member.pokedex_number ? `#${String(member.pokedex_number).padStart(3, '0')}` : '';
  return `
    <a href="${escapeCompareHtml(member.link || '#')}" class="trainer-compare-member text-decoration-none">
      <img src="${escapeCompareHtml(member.image || '')}" alt="${escapeCompareHtml(member.display_name || '')}" class="trainer-compare-member-image" onerror="this.src='';this.style.opacity='.15'">
      <div class="trainer-compare-member-number">${escapeCompareHtml(number)}</div>
      <div class="trainer-compare-member-name">${escapeCompareHtml(member.display_name || '')}</div>
      <div class="trainer-compare-member-types">${renderTypeBadges(member.types || [])}</div>
    </a>
  `;
}

function renderTrainerCard(side, character) {
  document.getElementById(`trainer-placeholder-${side}`).style.display = 'none';

  const card = document.getElementById(`trainer-card-${side}`);
  card.style.display = 'grid';

  const badges = [
    `<span class="trainer-compare-pill role">${escapeCompareHtml(character.role || 'Personnage')}</span>`,
    character.region ? `<span class="trainer-compare-pill region">${escapeCompareHtml(character.region)}</span>` : '',
    character.games ? '<span class="trainer-compare-pill media">Jeux</span>' : '',
    character.anime ? '<span class="trainer-compare-pill media">Anime</span>' : '',
    character.manga ? '<span class="trainer-compare-pill media">Manga</span>' : '',
  ].filter(Boolean).join('');

  const signature = character.signature_pokemon;
  const primaryTeam = character.primary_team;

  card.innerHTML = `
    <div class="trainer-compare-head">
      <div class="trainer-compare-media">
        ${character.image
          ? `<img src="${escapeCompareHtml(character.image)}" alt="${escapeCompareHtml(character.display_name || character.name)}" class="trainer-compare-image" onerror="this.src='';this.style.opacity='.15'">`
          : '<div class="text-muted fw-bold">Sans image</div>'}
      </div>
      <div>
        <h3 class="trainer-compare-name">${escapeCompareHtml(character.display_name || character.name)}</h3>
        <div class="trainer-compare-badges mb-2">${badges}</div>
        ${character.description_excerpt ? `<p class="trainer-compare-copy mb-3">${escapeCompareHtml(character.description_excerpt)}</p>` : ''}
        <div class="trainer-compare-metrics">
          <div class="trainer-compare-metric">
            <span class="trainer-compare-metric-label">Equipes</span>
            <strong>${Number(character.team_count || 0)}</strong>
          </div>
          <div class="trainer-compare-metric">
            <span class="trainer-compare-metric-label">Equipe principale</span>
            <strong>${Number(primaryTeam?.team_size || 0)}</strong>
          </div>
          <div class="trainer-compare-metric">
            <span class="trainer-compare-metric-label">Citations</span>
            <strong>${Number(character.quote_count || 0)}</strong>
          </div>
        </div>
      </div>
    </div>
    ${signature ? `
      <div class="trainer-compare-signature">
        ${signature.image ? `<img src="${escapeCompareHtml(signature.image)}" alt="${escapeCompareHtml(signature.display_name || signature.name)}" onerror="this.src='';this.style.opacity='.15'">` : ''}
        <div>
          <div class="trainer-compare-signature-label">Pokemon signature</div>
          <div class="trainer-compare-signature-name">${escapeCompareHtml(signature.display_name || signature.name || '')}</div>
          <div>${renderTypeBadges(signature.types || [])}</div>
        </div>
      </div>
    ` : ''}
    <div class="trainer-compare-team">
      <div class="trainer-compare-team-head">
        <h4 class="trainer-compare-team-title">Equipe principale</h4>
        ${primaryTeam?.game_label ? `<span class="trainer-compare-pill media">${escapeCompareHtml(primaryTeam.game_label)}</span>` : ''}
        ${primaryTeam?.battle_label ? `<span class="trainer-compare-pill media">${escapeCompareHtml(primaryTeam.battle_label)}</span>` : ''}
      </div>
      ${primaryTeam?.location_label ? `<p class="trainer-compare-team-copy mt-2 mb-0">${escapeCompareHtml(primaryTeam.location_label)}</p>` : ''}
      ${primaryTeam
        ? `<div class="trainer-compare-members">${(primaryTeam.members || []).map(renderTrainerMember).join('')}</div>`
        : '<div class="trainer-compare-empty-team">Aucune equipe principale exploitable n est encore disponible pour ce dresseur.</div>'}
    </div>
  `;
}

function renderTrainerComparison() {
  const trainerA = compareTrainers.a;
  const trainerB = compareTrainers.b;
  const section = document.getElementById('trainer-compare-section');
  const summary = document.getElementById('trainer-compare-summary');

  if (!trainerA || !trainerB || !section || !summary) return;

  const sizeA = Number(trainerA.primary_team?.team_size || 0);
  const sizeB = Number(trainerB.primary_team?.team_size || 0);
  const teamCountA = Number(trainerA.team_count || 0);
  const teamCountB = Number(trainerB.team_count || 0);

  const rosterA = new Set((trainerA.primary_team?.members || []).map(member => (member.pokemon_slug || member.display_name || '').toLowerCase()).filter(Boolean));
  const rosterB = new Set((trainerB.primary_team?.members || []).map(member => (member.pokemon_slug || member.display_name || '').toLowerCase()).filter(Boolean));

  const sharedPokemon = (trainerA.primary_team?.members || [])
    .filter(member => rosterB.has((member.pokemon_slug || member.display_name || '').toLowerCase()))
    .map(member => member.display_name || member.pokemon_slug || '')
    .filter(Boolean);

  const largerPrimaryTeam = sizeA > sizeB
    ? `${trainerA.display_name} a l equipe principale la plus complete (${sizeA} Pokemon).`
    : sizeB > sizeA
      ? `${trainerB.display_name} a l equipe principale la plus complete (${sizeB} Pokemon).`
      : `Les deux dresseurs ont une equipe principale de meme taille (${sizeA} Pokemon).`;

  const broaderCatalog = teamCountA > teamCountB
    ? `${trainerA.display_name} possede plus d equipes en base (${teamCountA} contre ${teamCountB}).`
    : teamCountB > teamCountA
      ? `${trainerB.display_name} possede plus d equipes en base (${teamCountB} contre ${teamCountA}).`
      : `Les deux fiches ont le meme nombre d equipes en base (${teamCountA}).`;

  const overlapCopy = sharedPokemon.length
    ? `Pokemon partages : ${sharedPokemon.join(', ')}.`
    : 'Aucun Pokemon partage dans leurs equipes principales.';

  summary.innerHTML = `
    <div class="trainer-compare-summary-grid">
      <div class="trainer-compare-summary-card">
        <strong>Equipe principale</strong>
        <span>${escapeCompareHtml(largerPrimaryTeam)}</span>
      </div>
      <div class="trainer-compare-summary-card">
        <strong>Profondeur de fiche</strong>
        <span>${escapeCompareHtml(broaderCatalog)}</span>
      </div>
      <div class="trainer-compare-summary-card">
        <strong>Lecture croisee</strong>
        <span>${escapeCompareHtml(overlapCopy)}</span>
      </div>
    </div>
  `;

  section.style.display = 'block';
}

async function loadTrainer(side, explicitSlug = '') {
  const input = document.getElementById(`trainer-search-${side}`);
  const query = String(explicitSlug || input?.value || '').trim();
  if (!query) return;

  const slug = explicitSlug || await resolveTrainerIdentifier(query);
  if (!slug) {
    window.alert('Dresseur introuvable');
    return;
  }

  const response = await fetch(`/api/compare/characters/${encodeURIComponent(slug)}`);
  if (!response.ok) {
    window.alert('Dresseur introuvable');
    return;
  }

  const data = await response.json();
  compareTrainers[side] = data;

  if (input) input.value = data.display_name || data.name;
  const dropdown = document.getElementById(`trainer-search-${side}-autocomplete`);
  if (dropdown) dropdown.style.display = 'none';

  renderTrainerCard(side, data);
  if (compareTrainers.a && compareTrainers.b) {
    renderTrainerComparison();
  }
}

function selectTrainerCompareResult(side, slug) {
  loadTrainer(side, slug);
}

function bindTrainerAutocomplete(side) {
  const input = document.getElementById(`trainer-search-${side}`);
  const dropdown = document.getElementById(`trainer-search-${side}-autocomplete`);
  if (!input || !dropdown) return;

  input.addEventListener('input', compareDebounce(async () => {
    const query = input.value.trim();
    if (query.length < 2) {
      renderTrainerSearchResults(side, []);
      return;
    }

    const response = await fetch(`/api/search?q=${encodeURIComponent(query)}&scope=characters`);
    const results = response.ok ? await response.json() : [];
    renderTrainerSearchResults(side, results);
  }, 220));

  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      loadTrainer(side);
    }
    if (event.key === 'Escape') {
      dropdown.style.display = 'none';
    }
  });

  document.addEventListener('click', event => {
    if (!event.target.closest(`.compare-search-shell[data-trainer-side="${side}"]`)) {
      dropdown.style.display = 'none';
    }
  });
}

document.addEventListener('DOMContentLoaded', () => {
  ['a', 'b'].forEach(side => {
    bindCompareAutocomplete(side);
    bindTrainerAutocomplete(side);
  });

  const params = new URLSearchParams(window.location.search);
  if (params.get('a')) {
    document.getElementById('search-a').value = params.get('a');
    loadPokemon('a');
  }
  if (params.get('b')) {
    document.getElementById('search-b').value = params.get('b');
    loadPokemon('b');
  }
  if (params.get('trainer_a')) {
    document.getElementById('trainer-search-a').value = params.get('trainer_a');
    loadTrainer('a');
  }
  if (params.get('trainer_b')) {
    document.getElementById('trainer-search-b').value = params.get('trainer_b');
    loadTrainer('b');
  }
});

window.loadPokemon = loadPokemon;
window.loadComparePokemon = loadPokemon;
window.selectCompareResult = selectCompareResult;
window.loadTrainer = loadTrainer;
window.selectTrainerCompareResult = selectTrainerCompareResult;
