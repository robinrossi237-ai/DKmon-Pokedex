let playerData = null, enemyData = null;
let playerHP = 0, enemyHP = 0;
let playerMaxHP = 0, enemyMaxHP = 0;
let battleOver = false;
let defending = false;
let enemyQueue = [];

function pokemonStatMap(pokemon) {
  if (!pokemon || !pokemon.stats) return {};
  return Array.isArray(pokemon.stats)
    ? Object.fromEntries(pokemon.stats.map(s => [s.name, s.value]))
    : pokemon.stats;
}

document.addEventListener('DOMContentLoaded', () => {
  const winsEl = document.getElementById('battles-won');
  if (winsEl) winsEl.textContent = localStorage.getItem('dk_battle_wins') || '0';

  document.addEventListener('click', event => {
    const btn = event.target.closest('[data-action]');
    if (!btn || btn.disabled) return;
    const action = btn.dataset.action;
    if (action === 'quick-select') quickSelect(btn.dataset.name);
    else if (action === 'start-battle') startBattle();
    else if (action === 'attack') doAttack(btn.dataset.mode);
    else if (action === 'next-enemy') nextEnemy();
    else if (action === 'restart') window.location.reload();
  });

  const input = document.getElementById('player-search');
  const suggestions = document.getElementById('player-suggestions');
  if (!input) return;

  input.addEventListener('keydown', e => { if (e.key === 'Enter') loadPlayerPokemon(); });

  if (suggestions) {
    input.addEventListener('input', debounce(async () => {
      const q = input.value.trim();
      if (q.length < 2 && !/^\d$/.test(q)) {
        suggestions.style.display = 'none';
        suggestions.innerHTML = '';
        return;
      }
      try {
        const results = await fetch(`/api/search?q=${encodeURIComponent(q)}`).then(r => r.json());
        if (!Array.isArray(results) || !results.length) {
          suggestions.style.display = 'none';
          suggestions.innerHTML = '';
          return;
        }
        suggestions.innerHTML = results.map(p => `
          <div class="autocomplete-item" data-name="${p.name}">
            <img src="${p.sprite || ''}" alt="${p.display_name || p.name}" onerror="this.src=''">
            <span class="text-capitalize">${p.display_name || p.name}</span>
            <small class="text-muted ms-auto">#${p.pokedex_id || ''}</small>
          </div>`).join('');
        suggestions.style.display = 'block';
      } catch {
        suggestions.style.display = 'none';
      }
    }, 250));

    suggestions.addEventListener('mousedown', event => {
      const item = event.target.closest('.autocomplete-item[data-name]');
      if (!item) return;
      event.preventDefault();
      input.value = item.dataset.name;
      suggestions.style.display = 'none';
      suggestions.innerHTML = '';
      loadPlayerPokemon();
    });

    document.addEventListener('click', event => {
      if (!event.target.closest('.battle-search-shell')) {
        suggestions.style.display = 'none';
      }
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
  const data = await fetch(`/api/pokemon-card/${encodeURIComponent(name)}`)
    .then(r => (r.ok ? r.json() : null))
    .catch(() => null);
  if (!data || !data.id) {
    document.getElementById('player-preview').innerHTML = '<span class="text-danger fw-700">Pokémon introuvable !</span>';
    return;
  }
  playerData = data;
  const types = (data.types||[]).map(t=>`<span class="type-badge type-${t}" style="font-size:.65rem">${t}</span>`).join('');
  document.getElementById('player-preview').innerHTML = `
    <div class="text-center">
      <img src="${data.sprite||''}" style="height:80px;object-fit:contain" onerror="this.src=''">
      <div class="fw-800 text-capitalize">${data.name}</div>
      <div>${types}</div>
    </div>`;
  document.getElementById('start-battle-btn').disabled = false;
}

async function startBattle() {
  if (!playerData) return;
  document.getElementById('battle-menu').hidden = true;
  document.getElementById('battle-arena').hidden = false;

  const enemies = await fetch('/api/battle/legendary-team').then(r => r.json()).catch(() => []);
  enemyQueue = [...enemies];

  const playerStats = pokemonStatMap(playerData);
  playerMaxHP = playerStats.hp || 100;
  playerHP = playerMaxHP;

  document.getElementById('player-sprite').src = playerData.sprite || '';
  document.getElementById('player-name').textContent = playerData.name;
  document.getElementById('player-types').innerHTML = (playerData.types||[]).map(t=>`<span class="type-badge type-${t}" style="font-size:.65rem">${t}</span>`).join('');

  loadNextEnemy();
  addLog('⚔️ Le combat commence !');
}

function loadNextEnemy() {
  if (!enemyQueue.length) {
    showBattleResult(true, '🏆 Victoire Totale !', 'Tu as vaincu tous les boss légendaires !');
    return;
  }
  enemyData = enemyQueue.shift();
  enemyMaxHP = enemyData.hp || 150;
  enemyHP = enemyMaxHP;
  battleOver = false;
  defending = false;

  document.getElementById('enemy-sprite').src = enemyData.sprite || '';
  document.getElementById('enemy-name').textContent = enemyData.name;
  document.getElementById('enemy-types').innerHTML = (enemyData.types||[]).map(t=>`<span class="type-badge type-${t}" style="font-size:.65rem">${t}</span>`).join('');
  document.getElementById('battle-actions').hidden = false;
  document.getElementById('battle-result').hidden = true;

  updateHP();
  addLog(`✨ ${enemyData.name.charAt(0).toUpperCase()+enemyData.name.slice(1)} apparaît ! Boss légendaire !`);
}

function doAttack(type) {
  if (battleOver || !enemyData || !playerData) return;

  const playerStats = pokemonStatMap(playerData);
  const enemyStats = pokemonStatMap(enemyData);

  const playerAtk = playerStats.attack || 80;
  const playerSpAtk = playerStats['special-attack'] || 80;
  const enemyDef = enemyStats.defense || 80;
  const enemySpDef = enemyStats['special-defense'] || 80;

  let playerDmg = 0;
  let msg = '';

  if (type === 'normal') {
    playerDmg = Math.max(5, Math.floor((playerAtk / enemyDef) * 40 + Math.random() * 20));
    msg = `⚔️ ${playerData.name} attaque pour ${playerDmg} dégâts !`;
    defending = false;
  } else if (type === 'special') {
    playerDmg = Math.max(10, Math.floor((playerSpAtk / enemySpDef) * 55 + Math.random() * 25));
    msg = `⚡ Capacité spéciale ! ${playerData.name} inflige ${playerDmg} dégâts !`;
    defending = false;
  } else if (type === 'defend') {
    defending = true;
    msg = `🛡️ ${playerData.name} se protège ! Dégâts réduits ce tour !`;
    playerDmg = 0;
  }

  enemyHP = Math.max(0, enemyHP - playerDmg);
  addLog(msg);
  updateHP();

  if (enemyHP <= 0) {
    addLog(`🎉 ${enemyData.name} est KO !`);
    const wins = parseInt(localStorage.getItem('dk_battle_wins') || '0') + 1;
    localStorage.setItem('dk_battle_wins', wins);
    const achs = JSON.parse(localStorage.getItem('dk_achievements') || '[]');
    if (!achs.includes('battle_win')) { achs.push('battle_win'); localStorage.setItem('dk_achievements', JSON.stringify(achs)); }
    setTimeout(() => {
      if (enemyQueue.length > 0) { addLog('🔥 Prochain boss !'); loadNextEnemy(); }
      else showBattleResult(true, '🏆 Champion !', 'Tous les boss légendaires sont vaincus !');
    }, 1500);
    return;
  }

  setTimeout(() => {
    if (battleOver) return;
    const enemyAtk = enemyStats.attack || 100;
    const playerDef = playerStats.defense || 70;
    const dmgReduction = defending ? 0.4 : 1;
    let enemyDmg = Math.max(5, Math.floor((enemyAtk / playerDef) * 45 + Math.random() * 20));
    enemyDmg = Math.floor(enemyDmg * dmgReduction);
    playerHP = Math.max(0, playerHP - enemyDmg);
    const defMsg = defending ? ' (dégâts réduits !)' : '';
    addLog(`✨ ${enemyData.name} contre-attaque pour ${enemyDmg} dégâts !${defMsg}`);
    defending = false;
    updateHP();

    if (playerHP <= 0) {
      addLog(`💀 ${playerData.name} est KO…`);
      showBattleResult(false, '💀 Défaite…', `${enemyData.name} était trop puissant !`);
    }
  }, 600);
}

function nextEnemy() {
  if (enemyQueue.length > 0) loadNextEnemy();
  else showBattleResult(true, '🏆 Champion Total !', 'Tu as vaincu tous les boss !');
}

function updateHP() {
  const playerPct = Math.max(0, Math.round((playerHP / playerMaxHP) * 100));
  const enemyPct  = Math.max(0, Math.round((enemyHP  / enemyMaxHP)  * 100));

  const pBar = document.getElementById('player-hp-bar');
  const eBar = document.getElementById('enemy-hp-bar');
  pBar.style.width = playerPct + '%';
  eBar.style.width = enemyPct + '%';

  pBar.className = 'hp-fill' + (playerPct <= 20 ? ' low' : playerPct <= 50 ? ' medium' : '');
  eBar.className = 'hp-fill' + (enemyPct  <= 20 ? ' low' : enemyPct  <= 50 ? ' medium' : '');

  document.getElementById('player-hp-text').textContent = `${playerHP} / ${playerMaxHP}`;
  document.getElementById('enemy-hp-text').textContent  = `${enemyHP} / ${enemyMaxHP}`;
}

function showBattleResult(won, title, msg) {
  battleOver = true;
  document.getElementById('battle-actions').hidden = true;
  const result = document.getElementById('battle-result');
  result.hidden = false;
  document.getElementById('battle-result-icon').textContent = won ? '🏆' : '💀';
  document.getElementById('battle-result-title').textContent = title;
  document.getElementById('battle-result-msg').textContent = msg;
  document.getElementById('battles-won').textContent = localStorage.getItem('dk_battle_wins') || '0';
}

function addLog(msg) {
  const log = document.getElementById('battle-log');
  const p = document.createElement('p');
  p.className = 'mb-1';
  p.innerHTML = msg;
  log.appendChild(p);
  log.scrollTop = log.scrollHeight;
}
