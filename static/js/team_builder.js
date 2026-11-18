let team = JSON.parse(localStorage.getItem('dk_team') || '[]');
let currentSlot = null;
let searchModal = null;
let latestModalSearchId = 0;

async function resolvePokemonIdentifier(query) {
  const trimmed = String(query || '').trim();
  if (!trimmed) return '';

  if (window.resolvePokemonSearchPath) {
    const path = await window.resolvePokemonSearchPath(trimmed);
    return decodeURIComponent((path || '').split('/').pop() || '');
  }

  return trimmed.toLowerCase();
}

document.addEventListener('DOMContentLoaded', () => {
  searchModal = new bootstrap.Modal(document.getElementById('search-modal'));
  renderTeamSlots();
  loadSavedTeams();

  const modalSearch = document.getElementById('modal-search');
  modalSearch.addEventListener('input', debounce(async () => {
    const q = modalSearch.value.trim();
    const resultsContainer = document.getElementById('modal-results');
    if (q.length < 2 && !/^\d$/.test(q)) {
      resultsContainer.innerHTML = '';
      resultsContainer.style.display = 'none';
      return;
    }

    const searchId = ++latestModalSearchId;
    const results = await fetch(`/api/search?q=${encodeURIComponent(q)}`).then(r => r.json());
    if (searchId !== latestModalSearchId) return;
    renderModalResults(results);
  }, 300));

  modalSearch.addEventListener('keydown', async event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      const resolved = await resolvePokemonIdentifier(modalSearch.value);
      if (resolved) {
        selectPokemon(resolved);
      }
    }
  });

  const modalResults = document.getElementById('modal-results');
  modalResults.addEventListener('mousedown', event => {
    const item = event.target.closest('.autocomplete-item[data-name]');
    if (!item) return;
    event.preventDefault();
    selectPokemon(item.dataset.name);
  });
});

function renderModalResults(results) {
  const container = document.getElementById('modal-results');
  if (!results.length) {
    container.innerHTML = '<div class="text-center text-muted py-3">Aucun resultat</div>';
    container.style.display = 'block';
    return;
  }

  container.innerHTML = results.map(p => `
    <div class="autocomplete-item" data-name="${p.name}">
      <img src="${p.sprite || ''}" alt="${p.display_name || p.name}" onerror="this.src=''">
      <span class="text-capitalize">${p.display_name || p.name}</span>
      <small class="text-muted ms-auto">#${p.pokedex_id || ''}</small>
    </div>
  `).join('');
  container.style.display = 'block';
}

async function selectPokemon(name) {
  if (currentSlot === null) return;
  const data = await fetch(`/api/pokemon-card/${encodeURIComponent(name)}`)
    .then(r => (r.ok ? r.json() : null))
    .catch(() => null);
  if (!data || !data.id) return;

  const stats = Array.isArray(data.stats)
    ? Object.fromEntries(data.stats.map(s => [s.name, s.value]))
    : (data.stats || {});

  team[currentSlot] = {
    name: data.name,
    sprite: data.sprite,
    types: data.types,
    rarity_class: data.rarity_class,
    is_legendary: data.is_legendary,
    is_mythical: data.is_mythical,
    stats,
  };
  localStorage.setItem('dk_team', JSON.stringify(team));
  searchModal.hide();
  document.getElementById('modal-results').style.display = 'none';
  renderTeamSlots();
  if (team.filter(Boolean).length >= 2) analyzeTeam();
}

function openSlotSearch(slotIndex) {
  currentSlot = slotIndex;
  document.getElementById('modal-search').value = '';
  document.getElementById('modal-results').innerHTML = '';
  document.getElementById('modal-results').style.display = 'none';
  searchModal.show();
  setTimeout(() => document.getElementById('modal-search').focus(), 300);
}

function renderTeamSlots() {
  const count = team.filter(Boolean).length;
  document.getElementById('team-count').textContent = `${count} / 6`;

  for (let i = 0; i < 6; i++) {
    const slot = document.getElementById(`slot-${i}`);
    if (!slot) continue;
    const p = team[i];

    if (p) {
      const rc = p.rarity_class || 'normal';
      const border = rc === 'legendary' ? '#ffd700' : rc === 'mythical' ? '#c026d3' : '#dee2e6';
      const bg = rc === 'legendary' ? '#fffbeb' : rc === 'mythical' ? '#fdf4ff' : '#fff';
      const badge = rc === 'legendary' ? 'Legend' : rc === 'mythical' ? 'Myth' : '';
      const types = (p.types || []).map(t => `<span class="type-badge type-${t}" style="font-size:.6rem">${t}</span>`).join('');

      slot.style.borderColor = border;
      slot.style.background = bg;
      slot.style.borderStyle = 'solid';
      slot.classList.add('filled');
      slot.onclick = () => openSlotSearch(i);
      slot.innerHTML = `
        <button class="remove-btn" onclick="event.stopPropagation();removePokemon(${i})">
          <i class="fa fa-times"></i>
        </button>
        <div class="fw-800" style="font-size:.65rem;color:#aaa;margin-bottom:2px">${badge ? `${badge} • ` : ''}Slot ${i + 1}</div>
        <img src="${p.sprite || ''}" style="width:64px;height:64px;object-fit:contain" onerror="this.src=''">
        <div class="fw-800 text-capitalize mt-1" style="font-size:.8rem">${p.name}</div>
        <div>${types}</div>`;
    } else {
      slot.style.borderColor = '';
      slot.style.background = '';
      slot.style.borderStyle = 'dashed';
      slot.classList.remove('filled');
      slot.onclick = () => openSlotSearch(i);
      slot.innerHTML = `
        <div class="text-muted" style="font-size:2rem">+</div>
        <div class="text-muted fw-600" style="font-size:.85rem">Slot ${i + 1}</div>`;
    }
  }

  checkWarnings();
}

function checkWarnings() {
  const filledTeam = team.filter(Boolean);
  const container = document.getElementById('team-warnings');
  container.innerHTML = '';
  const legCount = filledTeam.filter(p => p.is_legendary || p.is_mythical).length;
  if (legCount > 2) {
    const level = legCount === 6 ? 'danger' : 'warning';
    const msg = legCount === 6
      ? 'Mode God: equipe 100% legendaire ou mythique.'
      : `Equipe Dieu: ${legCount} legendaires ou mythiques dans l'equipe.`;
    container.innerHTML = `<div class="alert alert-${level} fw-700 rounded-3 py-2">${msg}</div>`;
  }
}

function removePokemon(index) {
  team[index] = null;
  localStorage.setItem('dk_team', JSON.stringify(team));
  renderTeamSlots();
  document.getElementById('team-analysis').style.display = 'none';
}

function clearTeam() {
  if (!confirm("Vider toute l'equipe ?")) return;
  team = [null, null, null, null, null, null];
  localStorage.setItem('dk_team', JSON.stringify(team));
  renderTeamSlots();
  document.getElementById('team-analysis').style.display = 'none';
}

async function analyzeTeam() {
  const filledTeam = team.filter(Boolean);
  if (!filledTeam.length) {
    alert("L'equipe est vide !");
    return;
  }

  const data = await fetch('/api/team/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pokemon: filledTeam.map(p => p.name) }),
  }).then(r => r.json());

  const analysisDiv = document.getElementById('team-analysis');
  analysisDiv.style.display = '';

  document.getElementById('synergy-score').textContent = `${data.synergy_score || 0}/100`;
  document.getElementById('legendary-count').textContent = data.legendary_count || 0;
  document.getElementById('types-count').textContent = (data.types_covered || []).length;

  const warnings = document.getElementById('team-warnings');
  let warningsHtml = '';
  (data.warnings || []).forEach(w => {
    const cls = w.level === 'danger' ? 'danger' : w.level === 'warning' ? 'warning' : 'info';
    warningsHtml += `<div class="alert alert-${cls} py-2 rounded-3 fw-600">${w.message}</div>`;
  });
  warnings.innerHTML = warningsHtml;

  const weakList = document.getElementById('weaknesses-list');
  const resList = document.getElementById('resistances-list');

  const sortedWeak = Object.entries(data.weaknesses || {}).sort((a, b) => b[1] - a[1]).slice(0, 8);
  const sortedRes = Object.entries(data.resistances || {}).sort((a, b) => b[1] - a[1]).slice(0, 8);

  weakList.innerHTML = sortedWeak.map(([t, c]) => `
    <div class="d-flex align-items-center gap-2 mb-1">
      <span class="type-badge type-${t}" style="font-size:.65rem;min-width:70px;text-align:center">${t}</span>
      <div class="flex-1" style="flex:1;height:8px;background:#fee2e2;border-radius:50px;overflow:hidden">
        <div style="height:100%;width:${(c / 6) * 100}%;background:#ef4444;border-radius:50px"></div>
      </div>
      <span class="fw-700 text-danger" style="font-size:.75rem">${c}/6</span>
    </div>`).join('') || '<p class="text-muted" style="font-size:.85rem">Aucune faiblesse critique</p>';

  resList.innerHTML = sortedRes.map(([t, c]) => `
    <div class="d-flex align-items-center gap-2 mb-1">
      <span class="type-badge type-${t}" style="font-size:.65rem;min-width:70px;text-align:center">${t}</span>
      <div style="flex:1;height:8px;background:#dcfce7;border-radius:50px;overflow:hidden">
        <div style="height:100%;width:${(c / 6) * 100}%;background:#22c55e;border-radius:50px"></div>
      </div>
      <span class="fw-700 text-success" style="font-size:.75rem">${c}/6</span>
    </div>`).join('') || '<p class="text-muted" style="font-size:.85rem">Aucune resistance notable</p>';

  const avgContainer = document.getElementById('avg-stats-bars');
  const avgStats = data.avg_stats || {};
  const statOrder = ['hp', 'attack', 'defense', 'special-attack', 'special-defense', 'speed'];
  avgContainer.innerHTML = statOrder.map(s => {
    const v = avgStats[s] || 0;
    const pct = Math.min(100, Math.round((v / 255) * 100));
    return `
      <div class="stat-bar-wrapper">
        <div class="stat-label">${statLabel(s)}</div>
        <div class="stat-value">${v}</div>
        <div class="stat-bar-bg">
          <div class="stat-bar-fill ${statClass(s)}" data-fill="${pct}"></div>
        </div>
      </div>`;
  }).join('');
}

function generateRandom() {
  const opt = document.getElementById('random-options');
  opt.style.display = opt.style.display === 'none' ? '' : 'none';
}

async function confirmRandom() {
  const gen = document.getElementById('rand-gen').value;
  const legMode = document.querySelector('input[name="rand-leg"]:checked').value;
  const params = new URLSearchParams({ generation: gen });
  if (legMode === 'legendary') params.set('legendary', '1');
  if (legMode === 'only_legendary') {
    params.set('legendary', '1');
    params.set('only_legendary', '1');
  }
  if (legMode === 'no_legendary') params.set('no_legendary', '1');

  document.getElementById('random-options').style.display = 'none';
  const results = await fetch(`/api/random-team?${params}`).then(r => r.json());

  team = Array(6).fill(null);
  results.forEach((p, i) => {
    if (i < 6) {
      team[i] = {
        name: p.name,
        sprite: p.sprite,
        types: p.types,
        rarity_class: p.rarity_class,
        is_legendary: p.is_legendary,
        is_mythical: p.is_mythical,
        stats: p.stats || {},
      };
    }
  });
  localStorage.setItem('dk_team', JSON.stringify(team));
  renderTeamSlots();
  if (team.filter(Boolean).length >= 2) analyzeTeam();
}

function saveTeam() {
  const name = document.getElementById('team-name-input').value.trim() || `Team ${new Date().toLocaleDateString()}`;
  const saved = JSON.parse(localStorage.getItem('dk_saved_teams') || '[]');
  saved.push({ name, team: team.filter(Boolean), date: new Date().toISOString() });
  localStorage.setItem('dk_saved_teams', JSON.stringify(saved.slice(-10)));
  document.getElementById('team-name-input').value = '';
  loadSavedTeams();
}

function loadSavedTeams() {
  const saved = JSON.parse(localStorage.getItem('dk_saved_teams') || '[]');
  const container = document.getElementById('saved-teams-list');
  if (!saved.length) {
    container.innerHTML = '<p class="text-muted text-center" style="font-size:.85rem">Aucune team sauvegardee</p>';
    return;
  }
  container.innerHTML = saved.slice().reverse().map((t, i) => `
    <div class="d-flex align-items-center justify-content-between p-2 border rounded-3 mb-2">
      <div>
        <div class="fw-700" style="font-size:.85rem">${t.name}</div>
        <div class="text-muted" style="font-size:.7rem">${t.team.length} Pokemon</div>
      </div>
      <div class="d-flex gap-1">
        <button class="btn btn-dk-outline btn-sm" onclick="loadSavedTeam(${saved.length - 1 - i})">
          <i class="fa fa-upload"></i>
        </button>
        <button class="btn btn-sm text-danger" onclick="deleteSavedTeam(${saved.length - 1 - i})">
          <i class="fa fa-trash"></i>
        </button>
      </div>
    </div>`).join('');
}

function loadSavedTeam(index) {
  const saved = JSON.parse(localStorage.getItem('dk_saved_teams') || '[]');
  const t = saved[index];
  if (!t) return;
  team = Array(6).fill(null);
  t.team.forEach((p, i) => {
    if (i < 6) team[i] = p;
  });
  localStorage.setItem('dk_team', JSON.stringify(team));
  renderTeamSlots();
}

function deleteSavedTeam(index) {
  const saved = JSON.parse(localStorage.getItem('dk_saved_teams') || '[]');
  saved.splice(index, 1);
  localStorage.setItem('dk_saved_teams', JSON.stringify(saved));
  loadSavedTeams();
}

function exportTeam() {
  const filledTeam = team.filter(Boolean);
  if (!filledTeam.length) {
    alert('Equipe vide !');
    return;
  }
  const blob = new Blob([JSON.stringify({ team: filledTeam }, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'dkmon-team.json';
  a.click();
}

function importTeam() {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.json';
  input.onchange = e => {
    const file = e.target.files[0];
    const reader = new FileReader();
    reader.onload = ev => {
      try {
        const data = JSON.parse(ev.target.result);
        team = Array(6).fill(null);
        (data.team || []).forEach((p, i) => {
          if (i < 6) team[i] = p;
        });
        localStorage.setItem('dk_team', JSON.stringify(team));
        renderTeamSlots();
      } catch {
        alert('Fichier JSON invalide');
      }
    };
    reader.readAsText(file);
  };
  input.click();
}
