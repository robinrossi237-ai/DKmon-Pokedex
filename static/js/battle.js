// Mode Combat : un champion contre une série de boss légendaires.
let playerData = null, enemyData = null;
let playerHP = 0, enemyHP = 0;
let playerMaxHP = 0, enemyMaxHP = 0;
let battleOver = false;
let busy = false;
let defending = false;
let enemyQueue = [];
let bossTotal = 0, bossIndex = 0;

// Table des types (chargée depuis /api/types/chart)
let TYPE_CHART = null;
let BT_TYPE_COLORS = {};
const typeLabel = (t) => (window.FR_TYPE_NAMES || {})[t] || t;

function effectiveness(attackType, defenderTypes) {
  const row = (TYPE_CHART && TYPE_CHART[attackType]) || {};
  return (defenderTypes || []).reduce((m, t) => m * (row[t] ?? 1), 1);
}

function effectLabel(mult) {
  if (mult === 0) return { text: 'Sans effet', cls: 'is-none' };
  if (mult >= 4) return { text: 'Très efficace ×4', cls: 'is-super' };
  if (mult >= 2) return { text: 'Super efficace ×2', cls: 'is-super' };
  if (mult <= 0.25) return { text: 'Presque inefficace ×¼', cls: 'is-weak' };
  if (mult < 1) return { text: 'Peu efficace ×½', cls: 'is-weak' };
  return { text: 'Efficacité normale', cls: '' };
}

function effectMessage(mult, targetName) {
  if (mult === 0) return `Ça n'affecte pas ${targetName}…`;
  if (mult >= 2) return 'C\'est super efficace !';
  if (mult < 1) return 'Ce n\'est pas très efficace…';
  return '';
}

// Attaque la plus forte entre physique et spéciale, contre la défense correspondante
function attackPower(attacker, defender) {
  const a = pokemonStatMap(attacker), d = pokemonStatMap(defender);
  const atk = a.attack || attacker.attack || 80;
  const spa = a['special-attack'] || 0;
  const ratio = spa > atk
    ? spa / (d['special-defense'] || defender.defense || 80)
    : atk / (d.defense || defender.defense || 80);
  // Racine carrée : écarte moins les extrêmes (ex. Rayquaza contre Pikachu)
  return Math.sqrt(ratio);
}

function computeDamage(attacker, defender, attackType, base) {
  const mult = effectiveness(attackType, defender.types);
  if (mult === 0) return { dmg: 0, mult, crit: false };
  const stab = (attacker.types || []).includes(attackType) ? 1.25 : 1;
  const crit = Math.random() < 1 / 16;
  const raw = (attackPower(attacker, defender) * base + Math.random() * 15) * stab * mult * (crit ? 1.5 : 1);
  return { dmg: Math.max(1, Math.floor(raw)), mult, crit };
}

// PV de combat : base ×2 + 60 (évite les K.O. en un coup des petits Pokémon)
const battleHP = (base) => Math.round((base || 80) * 2 + 60);

const STAT_ROWS = [
  ['hp', 'PV'], ['attack', 'Attaque'], ['defense', 'Défense'],
  ['special-attack', 'Atq. Spé.'], ['special-defense', 'Déf. Spé.'], ['speed', 'Vitesse'],
];

function pokemonStatMap(pokemon) {
  if (!pokemon || !pokemon.stats) return {};
  return Array.isArray(pokemon.stats)
    ? Object.fromEntries(pokemon.stats.map(s => [s.name, s.value]))
    : pokemon.stats;
}

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nameOf = (p) => p ? (p.display_name || (p.name || '').replace(/^./, c => c.toUpperCase())) : '';
const artOf = (p) => (p && (p.artwork_url || p.sprite_url || p.sprite)) || '';
const typeBadges = (types) => (types || [])
  .map(t => `<span class="type-badge type-${esc(t)}">${esc((window.FR_TYPE_NAMES || {})[t] || t)}</span>`).join('');

document.addEventListener('DOMContentLoaded', () => {
  fetch('/api/types/chart').then(r => r.json()).then(chart => {
    TYPE_CHART = chart.effectiveness || {};
    BT_TYPE_COLORS = chart.colors || {};
    if (enemyData && !battleOver) renderActions();
  }).catch(() => { TYPE_CHART = {}; });

  const winsEl = document.getElementById('battles-won');
  try { if (winsEl) winsEl.textContent = localStorage.getItem('dk_battle_wins') || '0'; } catch (e) { /* stockage indisponible */ }

  document.addEventListener('click', event => {
    const btn = event.target.closest('[data-action]');
    if (!btn || btn.disabled) return;
    const action = btn.dataset.action;
    if (action === 'quick-select') quickSelect(btn.dataset.name);
    else if (action === 'start-battle') startBattle();
    else if (action === 'attack') doAttack(btn.dataset.mode, btn.dataset.type);
    else if (action === 'next-enemy') nextEnemy();
    else if (action === 'restart') window.location.reload();
  });

  const input = document.getElementById('player-search');
  const suggestions = document.getElementById('player-suggestions');
  if (!input) return;

  input.addEventListener('keydown', e => { if (e.key === 'Enter') loadPlayerPokemon(); });

  if (suggestions) {
    const hide = () => { suggestions.style.display = 'none'; suggestions.innerHTML = ''; };
    input.addEventListener('input', debounce(async () => {
      const q = input.value.trim();
      if (q.length < 2 && !/^\d$/.test(q)) return hide();
      try {
        const results = await fetch(`/api/search?q=${encodeURIComponent(q)}`).then(r => r.json());
        if (!Array.isArray(results) || !results.length) return hide();
        suggestions.innerHTML = results.map(p => `
          <div class="autocomplete-item" data-name="${esc(p.name)}">
            <img src="${esc(p.sprite || '')}" alt="" onerror="this.style.visibility='hidden'">
            <span>${esc(p.display_name || p.name)}</span>
            <small class="text-muted ms-auto">#${esc(p.pokedex_id || '')}</small>
          </div>`).join('');
        suggestions.style.display = 'block';
      } catch {
        hide();
      }
    }, 250));

    suggestions.addEventListener('mousedown', event => {
      const item = event.target.closest('.autocomplete-item[data-name]');
      if (!item) return;
      event.preventDefault();
      input.value = item.dataset.name;
      hide();
      loadPlayerPokemon();
    });

    document.addEventListener('click', event => {
      if (!event.target.closest('.battle-search-shell')) suggestions.style.display = 'none';
    });
  }
});

function quickSelect(name) {
  document.getElementById('player-search').value = name;
  loadPlayerPokemon();
}

async function loadPlayerPokemon() {
  const name = document.getElementById('player-search').value.trim().toLowerCase();
  if (!name) return;
  const error = document.getElementById('player-error');
  const card = (slug) => fetch(`/api/pokemon-card/${encodeURIComponent(slug)}`)
    .then(r => (r.ok ? r.json() : null))
    .catch(() => null);
  let data = await card(name);
  if (!data || !data.id) {
    // Nom français ou approximatif : on passe par la recherche
    const found = await fetch(`/api/search?q=${encodeURIComponent(name)}`).then(r => r.json()).catch(() => []);
    if (Array.isArray(found) && found.length) data = await card(found[0].name);
  }
  if (!data || !data.id) {
    error.hidden = false;
    return;
  }
  error.hidden = true;
  playerData = data;
  document.getElementById('player-search').value = nameOf(data);

  const stats = pokemonStatMap(data);
  const rows = STAT_ROWS.map(([key, label]) => {
    const value = stats[key] || 0;
    return `<div class="bt-stat"><span>${label}</span><i><em style="width:${Math.min(100, Math.round(value / 1.6))}%"></em></i><b>${value}</b></div>`;
  }).join('');

  document.getElementById('player-preview').innerHTML = `
    <div class="bt-pick__mon">
      <span class="bt-pick__id">#${String(data.id).padStart(4, '0')}</span>
      <img src="${esc(artOf(data))}" alt="${esc(nameOf(data))}">
      <h3>${esc(nameOf(data))}</h3>
      <div class="bt-types">${typeBadges(data.types)}</div>
      <div class="bt-stats">${rows}</div>
    </div>`;
  document.querySelectorAll('.bt-quick__item').forEach(b => b.classList.toggle('is-active', b.dataset.name === data.name));
  if (window.dkSound) window.dkSound.cry(data.cry || data.id, 0.35);
  document.getElementById('start-battle-btn').disabled = false;
}

async function startBattle() {
  if (!playerData) return;
  const btn = document.getElementById('start-battle-btn');
  btn.disabled = true;

  const enemies = await fetch('/api/battle/legendary-team').then(r => r.json()).catch(() => []);
  if (!Array.isArray(enemies) || !enemies.length) {
    btn.disabled = false;
    document.getElementById('player-error').textContent = 'Impossible de charger les boss. Réessaie.';
    document.getElementById('player-error').hidden = false;
    return;
  }
  enemyQueue = [...enemies];
  bossTotal = enemies.length;
  bossIndex = 0;

  document.getElementById('battle-menu').hidden = true;
  document.getElementById('battle-arena').hidden = false;
  document.getElementById('battle-arena').scrollIntoView({ behavior: 'smooth', block: 'start' });

  playerMaxHP = battleHP(pokemonStatMap(playerData).hp);
  playerHP = playerMaxHP;

  document.getElementById('player-sprite').src = artOf(playerData);
  document.getElementById('player-sprite').alt = nameOf(playerData);
  document.getElementById('player-name').textContent = nameOf(playerData);
  document.getElementById('player-types').innerHTML = typeBadges(playerData.types);

  addLog('Le combat commence !', 'start');
  loadNextEnemy();
}

function loadNextEnemy() {
  enemyData = enemyQueue.shift();
  bossIndex += 1;
  enemyMaxHP = battleHP(enemyData.hp || pokemonStatMap(enemyData).hp || 100);
  enemyHP = enemyMaxHP;
  battleOver = false;
  busy = false;
  defending = false;

  const sprite = document.getElementById('enemy-sprite');
  sprite.src = artOf(enemyData);
  sprite.alt = nameOf(enemyData);
  sprite.classList.remove('is-ko');
  sprite.classList.add('is-enter');
  setTimeout(() => sprite.classList.remove('is-enter'), 900);

  document.getElementById('enemy-name').textContent = nameOf(enemyData);
  if (window.dkSound) window.dkSound.cry(enemyData.id, 0.35);
  document.getElementById('enemy-types').innerHTML = typeBadges(enemyData.types);
  document.getElementById('battle-round').textContent = `Boss ${bossIndex} / ${bossTotal}`;
  document.getElementById('battle-actions').hidden = false;
  document.getElementById('battle-result').hidden = true;
  renderActions();
  setActionsDisabled(false);

  updateHP();
  addLog(`${nameOf(enemyData)} apparaît !`, 'boss');
}

// Une attaque par type du champion, une attaque Normale (Charge) et la garde
function renderActions() {
  const box = document.getElementById('battle-actions');
  if (!box || !playerData || !enemyData) return;
  const types = (playerData.types || []).slice(0, 2);
  const moves = types.map(t => ({ type: t, title: `Attaque ${typeLabel(t)}`, icon: 'bi-stars' }));
  if (!types.includes('normal')) moves.push({ type: 'normal', title: 'Charge', icon: 'bi-hand-index-thumb', plain: true });

  box.innerHTML = moves.map(m => {
    const eff = effectLabel(effectiveness(m.type, enemyData.types));
    const color = BT_TYPE_COLORS[m.type] || '#ffcb05';
    return `<button type="button" class="bt-action is-typed${m.plain ? ' is-plain' : ''}" data-action="attack" data-mode="type" data-type="${esc(m.type)}" style="--tc:${esc(color)}">
      <i class="bi ${m.icon}"></i><strong>${esc(m.title)}</strong>
      <span class="bt-eff ${eff.cls}">${esc(eff.text)}</span>
      <small>Type ${esc(typeLabel(m.type))}${m.plain ? '' : ' · bonus de type'}</small>
    </button>`;
  }).join('') + `<button type="button" class="bt-action is-guard" data-action="attack" data-mode="defend">
      <i class="bi bi-shield-shaded"></i><strong>Défense</strong><span>Dégâts subis −60 % ce tour</span>
    </button>`;
}

function setActionsDisabled(disabled) {
  document.querySelectorAll('.bt-action').forEach(b => { b.disabled = disabled; });
}

function hit(id) {
  const el = document.getElementById(id);
  el.classList.remove('is-hit');
  void el.offsetWidth; // relance l'animation
  el.classList.add('is-hit');
}

function doAttack(mode, attackType) {
  if (battleOver || busy || !enemyData || !playerData) return;
  busy = true;
  setActionsDisabled(true);

  const playerName = nameOf(playerData);
  const enemyName = nameOf(enemyData);

  let playerDmg = 0;
  if (mode === 'type' || mode === 'normal' || mode === 'special') {
    const moveType = mode === 'type' ? attackType : ((playerData.types || [])[0] || 'normal');
    const { dmg, mult, crit } = computeDamage(playerData, enemyData, moveType, 50);
    playerDmg = dmg;
    const label = moveType === 'normal' && !(playerData.types || []).includes('normal') ? 'Charge' : `une attaque ${typeLabel(moveType)}`;
    const extra = [crit && dmg ? 'Coup critique !' : '', effectMessage(mult, enemyName)].filter(Boolean).join(' ');
    addLog(`${playerName} lance ${label} : ${dmg} dégâts.${extra ? ' ' + extra : ''}`, mult >= 2 || crit ? 'special' : 'atk');
  } else {
    defending = true;
    addLog(`${playerName} se met en garde.`, 'guard');
  }

  if (playerDmg) {
    enemyHP = Math.max(0, enemyHP - playerDmg);
    hit('enemy-sprite');
  }
  updateHP();

  if (enemyHP <= 0) {
    battleOver = true;
    document.getElementById('enemy-sprite').classList.add('is-ko');
    addLog(`${enemyName} est K.O. !`, 'win');
    try {
      const wins = parseInt(localStorage.getItem('dk_battle_wins') || '0', 10) + 1;
      localStorage.setItem('dk_battle_wins', wins);
      const achs = JSON.parse(localStorage.getItem('dk_achievements') || '[]');
      if (!achs.includes('battle_win')) { achs.push('battle_win'); localStorage.setItem('dk_achievements', JSON.stringify(achs)); }
    } catch (e) { /* stockage indisponible */ }
    setTimeout(() => {
      if (enemyQueue.length) showBattleResult('win', 'Boss vaincu !', `${enemyName} est tombé. Il te reste ${playerHP} PV, et tu en récupères un peu avant le boss suivant.`);
      else showBattleResult('champion', 'Champion !', 'Tu as vaincu tous les boss légendaires.');
    }, 900);
    return;
  }

  setTimeout(() => {
    if (battleOver) return;
    const reduction = defending ? 0.4 : 1;
    // Le boss choisit le plus souvent son type le plus efficace contre toi
    const enemyTypes = (enemyData.types && enemyData.types.length) ? enemyData.types : ['normal'];
    const ranked = [...enemyTypes].sort((a, b) => effectiveness(b, playerData.types) - effectiveness(a, playerData.types));
    const enemyType = Math.random() < 0.7 ? ranked[0] : enemyTypes[Math.floor(Math.random() * enemyTypes.length)];
    const hitResult = computeDamage({ ...enemyData, types: [] }, playerData, enemyType, 34);
    const enemyDmg = Math.floor(hitResult.dmg * reduction);
    playerHP = Math.max(0, playerHP - enemyDmg);
    const extra = [hitResult.crit && enemyDmg ? 'Coup critique !' : '', effectMessage(hitResult.mult, playerName)].filter(Boolean).join(' ');
    addLog(`${enemyName} riposte avec une attaque ${typeLabel(enemyType)} : ${enemyDmg} dégâts${defending ? ' (réduits par ta garde)' : ''}.${extra ? ' ' + extra : ''}`, 'enemy');
    defending = false;
    hit('player-sprite');
    updateHP();

    if (playerHP <= 0) {
      battleOver = true;
      document.getElementById('player-sprite').classList.add('is-ko');
      addLog(`${playerName} est K.O.…`, 'lose');
      setTimeout(() => showBattleResult('lose', 'Défaite…', `${enemyName} était trop puissant. Change de champion ou retente ta chance.`), 700);
      return;
    }
    busy = false;
    setActionsDisabled(false);
  }, 650);
}

function nextEnemy() {
  if (!enemyQueue.length || playerHP <= 0) return;
  const healed = Math.min(playerMaxHP - playerHP, Math.round(playerMaxHP * 0.25));
  if (healed > 0) {
    playerHP += healed;
    addLog(`${nameOf(playerData)} reprend son souffle : +${healed} PV.`, 'guard');
  }
  loadNextEnemy();
}

function updateHP() {
  const set = (who, hp, max) => {
    const pct = Math.max(0, Math.round((hp / max) * 100));
    const bar = document.getElementById(`${who}-hp-bar`);
    bar.style.width = pct + '%';
    bar.className = 'hp-fill' + (pct <= 20 ? ' low' : pct <= 50 ? ' medium' : '');
    document.getElementById(`${who}-hp-text`).textContent = `${hp} / ${max}`;
  };
  set('player', playerHP, playerMaxHP);
  set('enemy', enemyHP, enemyMaxHP);
}

function showBattleResult(kind, title, msg) {
  battleOver = true;
  document.getElementById('battle-actions').hidden = true;
  const result = document.getElementById('battle-result');
  result.hidden = false;
  result.dataset.kind = kind;
  const icons = { win: 'bi-check2-circle', champion: 'bi-trophy-fill', lose: 'bi-heartbreak-fill' };
  document.getElementById('battle-result-icon').innerHTML = `<i class="bi ${icons[kind]}"></i>`;
  document.getElementById('battle-result-title').textContent = title;
  document.getElementById('battle-result-msg').textContent = msg;
  document.getElementById('next-enemy-btn').hidden = kind !== 'win';
  try { document.getElementById('battles-won').textContent = localStorage.getItem('dk_battle_wins') || '0'; } catch (e) { /* stockage indisponible */ }
}

const LOG_ICONS = {
  start: 'bi-flag-fill', boss: 'bi-stars', atk: 'bi-hand-index-thumb', special: 'bi-lightning-charge-fill',
  guard: 'bi-shield-shaded', enemy: 'bi-fire', win: 'bi-trophy-fill', lose: 'bi-heartbreak-fill',
};

function addLog(msg, kind = 'atk') {
  const log = document.getElementById('battle-log');
  const li = document.createElement('li');
  li.className = `is-${kind}`;
  li.innerHTML = `<i class="bi ${LOG_ICONS[kind] || 'bi-dot'}"></i><span>${esc(msg)}</span>`;
  log.prepend(li);
}
