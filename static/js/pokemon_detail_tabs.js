/* =====================================================================
   DKmon — nouveaux onglets de la fiche Pokémon
   Évolution (arbre avec embranchements) · Capacités (cartes filtrables)
   Informations (identité, échelle de taille, efficacités) · Adversaires
   Remplace les fonctions d'affichage de pokemon_detail.js, chargé avant.
   ===================================================================== */
(function () {
  'use strict';

  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const pad = (n) => `#${String(n || 0).padStart(4, '0')}`;
  const typeColor = (t) => (typeof getTypeColor === 'function' ? getTypeColor(t, '#8a90a3') : '#8a90a3');
  const typeName = (t) => (typeof detailTypeLabel === 'function' ? detailTypeLabel(t) : t);
  const badge = (t) => `<span class="type-badge type-${esc(t)}">${esc(typeName(t))}</span>`;
  const badges = (list) => (list || []).map(badge).join('');
  const ALL_TYPES = ['normal', 'fire', 'water', 'electric', 'grass', 'ice', 'fighting', 'poison', 'ground', 'flying', 'psychic', 'bug', 'rock', 'ghost', 'dragon', 'dark', 'steel', 'fairy'];
  const reduced = document.documentElement.classList.contains('dk-reduced');

  /* =================================================================
     CAPACITÉS
     ================================================================= */
  const CATEGORY = {
    physical: { label: 'Physique', icon: 'bi-hammer' },
    special: { label: 'Spéciale', icon: 'bi-stars' },
    status: { label: 'Statut', icon: 'bi-shield-shaded' },
  };
  let movesState = { list: [], cat: '', sort: 'level', q: '' };

  function moveCard(m) {
    const cat = CATEGORY[(m.damage_class || 'status').toLowerCase()] || CATEGORY.status;
    const power = Number(m.power) || 0;
    const acc = Number(m.accuracy) || 0;
    const color = typeColor(m.type);
    return `
      <article class="mv-card" style="--mt:${color}">
        <div class="mv-card__lvl"><small>Niv.</small><strong>${esc(m.level || '—')}</strong></div>
        <div class="mv-card__main">
          <h4>${esc(m.display_name || m.name)}</h4>
          <div class="mv-card__tags">
            ${badge(m.type)}
            <span class="mv-cat is-${esc((m.damage_class || 'status').toLowerCase())}"><i class="bi ${cat.icon}"></i>${cat.label}</span>
          </div>
        </div>
        <div class="mv-card__stats">
          <div class="mv-stat" title="Puissance">
            <span>Puissance</span><b>${power || '—'}</b>
            <i class="mv-bar"><em style="--w:${Math.min(100, power / 1.5)}%"></em></i>
          </div>
          <div class="mv-stat" title="Précision">
            <span>Précision</span><b>${acc ? acc + '%' : '—'}</b>
            <i class="mv-bar is-acc"><em style="--w:${acc}%"></em></i>
          </div>
          <div class="mv-pp" title="Points de pouvoir"><b>${esc(m.pp ?? '—')}</b><span>PP</span></div>
        </div>
      </article>`;
  }

  function drawMoves() {
    const grid = document.getElementById('mv-grid');
    const empty = document.getElementById('mv-empty');
    if (!grid) return;
    const q = movesState.q;
    let list = movesState.list.filter((m) =>
      (!movesState.cat || (m.damage_class || 'status').toLowerCase() === movesState.cat) &&
      (!q || `${m.display_name} ${m.name} ${typeName(m.type)}`.toLowerCase().includes(q)));
    const by = movesState.sort;
    list = list.slice().sort((a, b) => {
      if (by === 'power') return (Number(b.power) || 0) - (Number(a.power) || 0);
      if (by === 'accuracy') return (Number(b.accuracy) || 0) - (Number(a.accuracy) || 0);
      if (by === 'name') return String(a.display_name || a.name).localeCompare(String(b.display_name || b.name), 'fr');
      return (Number(a.level) || 0) - (Number(b.level) || 0);
    });
    grid.innerHTML = list.map(moveCard).join('');
    if (empty) empty.hidden = list.length > 0;
    if (!reduced) {
      grid.querySelectorAll('.mv-card').forEach((card, i) => { card.style.animationDelay = `${Math.min(i, 14) * 30}ms`; });
    }
  }

  function bindMoveControls() {
    const search = document.getElementById('mv-search');
    const filters = document.getElementById('mv-filters');
    const sort = document.getElementById('mv-sort');
    if (search && !search.dataset.bound) {
      search.dataset.bound = '1';
      search.addEventListener('input', () => { movesState.q = search.value.trim().toLowerCase(); drawMoves(); });
    }
    if (filters && !filters.dataset.bound) {
      filters.dataset.bound = '1';
      filters.addEventListener('click', (e) => {
        const btn = e.target.closest('button[data-cat]');
        if (!btn) return;
        movesState.cat = btn.dataset.cat;
        filters.querySelectorAll('button').forEach((b) => b.classList.toggle('is-active', b === btn));
        drawMoves();
      });
    }
    if (sort && !sort.dataset.bound) {
      sort.dataset.bound = '1';
      sort.addEventListener('change', () => { movesState.sort = sort.value; drawMoves(); });
    }
  }

  window.renderMoves = function (pokemon) {
    const moves = pokemon.moves || [];
    movesState = { list: moves, cat: '', sort: 'level', q: '' };
    const counts = { physical: 0, special: 0, status: 0 };
    moves.forEach((m) => { const k = (m.damage_class || 'status').toLowerCase(); if (k in counts) counts[k] += 1; });
    const strongest = moves.slice().sort((a, b) => (Number(b.power) || 0) - (Number(a.power) || 0))[0];
    const summary = document.getElementById('mv-summary');
    if (summary) {
      summary.innerHTML = moves.length ? `
        <div class="mv-sum"><strong>${moves.length}</strong><span>capacités apprises par niveau</span></div>
        <div class="mv-sum is-physical"><i class="bi bi-hammer"></i><strong>${counts.physical}</strong><span>physiques</span></div>
        <div class="mv-sum is-special"><i class="bi bi-stars"></i><strong>${counts.special}</strong><span>spéciales</span></div>
        <div class="mv-sum is-status"><i class="bi bi-shield-shaded"></i><strong>${counts.status}</strong><span>de statut</span></div>
        ${strongest && Number(strongest.power) ? `<div class="mv-sum is-best" style="--mt:${typeColor(strongest.type)}"><span>La plus puissante</span><strong>${esc(strongest.display_name || strongest.name)}</strong><em>${strongest.power} de puissance</em></div>` : ''}
      ` : '';
    }
    const filters = document.getElementById('mv-filters');
    if (filters) filters.querySelectorAll('button').forEach((b) => b.classList.toggle('is-active', !b.dataset.cat));
    const search = document.getElementById('mv-search'); if (search) search.value = '';
    const sort = document.getElementById('mv-sort'); if (sort) sort.value = 'level';
    bindMoveControls();
    if (!moves.length) {
      document.getElementById('mv-grid').innerHTML = '<p class="mv-empty"><i class="bi bi-info-circle"></i> Aucune capacité apprise par niveau pour ce Pokémon.</p>';
      return;
    }
    drawMoves();
  };

  /* =================================================================
     ÉVOLUTION — arbre par stades, avec embranchements
     ================================================================= */
  function evoNode(node, isCurrent) {
    const t = (node.types || [])[0];
    const color = t ? typeColor(t) : 'var(--t1)';
    return `
      <a href="/pokemon/${esc(node.name)}" class="ev-node${isCurrent ? ' is-current' : ''}" style="--et:${color}">
        ${isCurrent ? '<span class="ev-node__now">Actuel</span>' : ''}
        <span class="ev-node__art"><img src="${esc(node.sprite || '')}" alt="${esc(node.display_name || node.name)}" loading="lazy" onerror="this.style.opacity='.15'"></span>
        <span class="ev-node__num">${pad(node.id)}</span>
        <span class="ev-node__name">${esc(node.display_name || node.name)}</span>
        ${(node.types || []).length ? `<span class="ev-node__types">${badges(node.types)}</span>` : ''}
      </a>`;
  }

  function evoLink(condition) {
    return `
      <span class="ev-link">
        <span class="ev-link__line"><i class="bi bi-chevron-right"></i></span>
        <span class="ev-link__cond">${condition ? esc(condition) : 'Évolution'}</span>
      </span>`;
  }

  window.loadEvolutions = async function (chainId) {
    const container = document.getElementById('evo-chain');
    if (!container) return;
    const none = '<p class="ev-none"><i class="bi bi-dash-circle"></i> Ce Pokémon n\'évolue pas et n\'a pas de pré-évolution.</p>';
    if (!chainId) { container.innerHTML = none; return; }
    try {
      const response = await fetch(`/api/evolution-chain/${chainId}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const chain = await response.json();
      if (!Array.isArray(chain) || chain.length < 2) { container.innerHTML = none; return; }

      const current = (typeof currentPokemon !== 'undefined' && currentPokemon) ? currentPokemon.name : '';
      const speciesName = (typeof currentPokemon !== 'undefined' && currentPokemon && currentPokemon.mega_base_name) || current;
      const stages = {};
      chain.forEach((n) => { const s = n.stage || 1; (stages[s] = stages[s] || []).push(n); });
      const stageNums = Object.keys(stages).map(Number).sort((a, b) => a - b);
      const branching = stageNums.some((s) => stages[s].length > 2);

      const columns = stageNums.map((s, i) => {
        const nodes = stages[s].map((n) => {
          const isCurrent = n.name === current || n.name === speciesName;
          return `<div class="ev-step">${i > 0 ? evoLink(n.condition) : ''}${evoNode(n, isCurrent)}</div>`;
        }).join('');
        const label = s === 1 ? 'Base' : (s === 2 ? '1re évolution' : `${s - 1}e évolution`);
        return `<div class="ev-col${stages[s].length > 1 ? ' is-multi' : ''}" data-count="${stages[s].length}"><span class="ev-col__label">${label}</span><div class="ev-col__nodes">${nodes}</div></div>`;
      }).join('');

      container.innerHTML = `
        <div class="ev-flow${branching ? ' is-branching' : ''}">${columns}</div>
        <p class="ev-note"><i class="bi bi-info-circle"></i> ${chain.length} Pokémon dans cette famille${branching ? ', avec plusieurs évolutions possibles' : ''}.</p>`;
    } catch (error) {
      console.error('loadEvolutions error:', error);
      container.innerHTML = '<p class="ev-none"><i class="bi bi-exclamation-circle"></i> Impossible de charger les évolutions.</p>';
    }
  };

  // Cartes des formes spéciales (Alola, Gigamax, formes alternatives)
  window.buildSpecialFormCards = function (forms) {
    return (forms || []).map((form) => {
      const t = (form.types || [])[0];
      return `
        <a href="/pokemon/${esc(form.name)}" class="fm-card${form.is_current ? ' is-current' : ''}" style="--et:${t ? typeColor(t) : 'var(--t1)'}">
          ${form.is_current ? '<span class="ev-node__now">Actuel</span>' : ''}
          <span class="fm-card__art"><img src="${esc(form.sprite || '')}" alt="${esc(form.display_name)}" loading="lazy" onerror="this.style.opacity='.15'"></span>
          <span class="fm-card__num">${pad(form.id)}</span>
          <strong>${esc(form.display_name)}</strong>
          <span class="ev-node__types">${badges(form.types)}</span>
          ${form.form_label || form.is_battle_only ? `<span class="fm-card__chips">${form.form_label ? `<em>${esc(form.form_label)}</em>` : ''}${form.is_battle_only ? '<em>En combat</em>' : ''}</span>` : ''}
        </a>`;
    }).join('');
  };

  /* =================================================================
     INFORMATIONS
     ================================================================= */
  const COLOR_SWATCH = { black: '#2b2b2b', blue: '#3b82f6', brown: '#a16207', gray: '#9ca3af', green: '#22c55e', pink: '#f472b6', purple: '#a855f7', red: '#ef4444', white: '#f5f5f5', yellow: '#facc15' };

  function tile(icon, label, value, extra = '') {
    return `<div class="in-tile"><i class="bi ${icon}"></i><span>${label}</span><strong>${value}</strong>${extra}</div>`;
  }
  function meter(value, max, hint) {
    const pct = Math.max(0, Math.min(100, (Number(value) || 0) / max * 100));
    return `<i class="in-meter" title="${esc(hint)}"><em style="--w:${pct}%"></em></i>`;
  }

  window.renderInfoTab = function (pokemon) {
    const tiles = document.getElementById('in-tiles');
    if (tiles) {
      const colorKey = String(pokemon.color || '').toLowerCase();
      const capture = pokemon.capture_rate;
      const captureHint = capture == null ? '' : capture >= 190 ? 'Très facile' : capture >= 120 ? 'Facile' : capture >= 45 ? 'Moyen' : capture >= 10 ? 'Difficile' : 'Très difficile';
      tiles.innerHTML = [
        tile('bi-geo-alt', 'Région', esc(pokemon.region || pokemon.generation_label || '—')),
        tile('bi-collection', 'Génération', esc(pokemon.generation_label || '—')),
        tile('bi-tag', 'Catégorie', esc(pokemon.genus || '—')),
        tile('bi-tree', 'Habitat', esc(pokemon.habitat_label || '—')),
        tile('bi-palette', 'Couleur', `<span class="in-swatch" style="--sw:${COLOR_SWATCH[colorKey] || 'var(--line)'}"></span>${esc(pokemon.color_label || '—')}`),
        tile('bi-stars', 'Exp. de base', esc(pokemon.base_experience ?? '—')),
        tile('bi-bullseye', 'Taux de capture', `${esc(capture ?? '—')}${captureHint ? ` <small>${captureHint}</small>` : ''}`, capture == null ? '' : meter(capture, 255, captureHint)),
        tile('bi-emoji-smile', 'Bonheur de base', esc(pokemon.base_happiness ?? '—'), pokemon.base_happiness == null ? '' : meter(pokemon.base_happiness, 255, 'Bonheur')),
      ].join('');
    }

    // Échelle : le Pokémon à côté d'un dresseur de 1,70 m
    const scale = document.getElementById('in-scale');
    if (scale) {
      const h = (Number(pokemon.height) || 0) / 10;
      const w = (Number(pokemon.weight) || 0) / 10;
      const human = 1.7;
      const tallest = Math.max(h, human);
      const pct = (v) => Math.max(6, (v / tallest) * 100);
      scale.innerHTML = `
        <div class="in-scale__stage">
          <div class="in-scale__fig is-human" style="--h:${pct(human)}%"><svg viewBox="0 0 26 70" preserveAspectRatio="xMidYMax meet" aria-hidden="true"><circle cx="13" cy="7" r="6"/><path d="M6 15h14a3 3 0 0 1 3 3v19h-4V25h-1v43h-4.5V44h-1v24H8V25H7v12H3V18a3 3 0 0 1 3-3z"/></svg><span>Dresseur<br>1,70 m</span></div>
          <div class="in-scale__fig is-mon" style="--h:${pct(h)}%"><img src="${esc(pokemon.sprite || '')}" alt="" onerror="this.style.opacity='.15'"><span>${esc(pokemon.display_name || pokemon.name)}<br>${h ? h.toFixed(1).replace('.', ',') + ' m' : '—'}</span></div>
        </div>
        <div class="in-scale__facts">
          <div><i class="bi bi-arrows-vertical"></i><strong>${h ? h.toFixed(1).replace('.', ',') + ' m' : '—'}</strong><span>Taille</span></div>
          <div><i class="bi bi-box-seam"></i><strong>${w ? w.toFixed(1).replace('.', ',') + ' kg' : '—'}</strong><span>Poids</span></div>
          <div><i class="bi bi-rulers"></i><strong>${h ? (h / human < 1 ? Math.round(h / human * 100) + ' %' : '×' + (h / human).toFixed(1).replace('.', ',')) : '—'}</strong><span>par rapport à un dresseur</span></div>
        </div>`;
    }

    const flags = document.getElementById('in-flags');
    if (flags) {
      const items = [
        ['Légendaire', pokemon.is_legendary, 'bi-crown'],
        ['Mythique', pokemon.is_mythical, 'bi-stars'],
        ['Méga-Évolution', pokemon.is_mega || (pokemon.mega_evolutions || []).length > 0, 'bi-gem'],
        ['Gigamax', pokemon.is_gmax || (pokemon.gmax_forms || []).length > 0, 'bi-arrows-fullscreen'],
      ];
      flags.innerHTML = items.map(([label, on, icon]) => `<span class="in-flag${on ? ' is-on' : ''}"><i class="bi ${on ? icon : 'bi-dash'}"></i>${label}</span>`).join('');
    }

    window.renderSpriteGrid(pokemon);
    window.renderEffectiveness(pokemon.effectiveness || {});
  };

  window.renderEffectiveness = function (map) {
    const grid = document.getElementById('effectiveness-wrap');
    const legend = document.getElementById('ef-legend');
    if (!grid) return;
    const value = (t) => (map && t in map ? Number(map[t]) : 1);
    const label = (v) => (v === 0 ? '0' : v === 0.25 ? '¼' : v === 0.5 ? '½' : v === 1 ? '1' : v === 2 ? '2' : v === 4 ? '4' : String(v));
    const level = (v) => (v === 0 ? 'immune' : v < 1 ? 'resist' : v > 2 ? 'x4' : v > 1 ? 'weak' : 'neutral');
    const groups = { x4: [], weak: [], resist: [], immune: [] };
    ALL_TYPES.forEach((t) => { const lv = level(value(t)); if (lv in groups) groups[lv].push(t); });

    if (legend) {
      const chip = (cls, title, list) => list.length ? `<div class="ef-group is-${cls}"><span>${title}</span><div>${list.map(badge).join('')}</div></div>` : '';
      legend.innerHTML = chip('x4', 'Très vulnérable (×4)', groups.x4) + chip('weak', 'Vulnérable (×2)', groups.weak)
        + chip('resist', 'Résiste (×½, ×¼)', groups.resist) + chip('immune', 'Immunisé (×0)', groups.immune);
    }
    grid.innerHTML = ALL_TYPES.map((t) => {
      const v = value(t);
      return `<div class="ef-cell is-${level(v)}" style="--tc:${typeColor(t)}" title="${esc(typeName(t))} : ×${label(v)}"><span class="ef-cell__type">${esc(typeName(t))}</span><b>×${label(v)}</b></div>`;
    }).join('');
  };

  window.renderSpriteGrid = function (pokemon) {
    const grid = document.getElementById('sprite-grid');
    if (!grid) return;
    const tiles = [];
    if (pokemon.sprite) tiles.push(['Artwork', pokemon.sprite, false, false]);
    if (pokemon.sprite_shiny && pokemon.sprite_shiny !== pokemon.sprite) tiles.push(['Artwork chromatique', pokemon.sprite_shiny, true, false]);
    if (pokemon.sprite_pixel) tiles.push(['Sprite', pokemon.sprite_pixel, false, true]);
    if (pokemon.sprite_pixel_shiny && pokemon.sprite_pixel_shiny !== pokemon.sprite_pixel) tiles.push(['Sprite chromatique', pokemon.sprite_pixel_shiny, true, true]);
    grid.innerHTML = tiles.map(([label, url, shiny, pixel]) => `
      <figure class="sp-tile${shiny ? ' is-shiny' : ''}${pixel ? ' is-pixel' : ''}">
        <span class="sp-tile__frame"><img src="${esc(url)}" alt="${esc(label)}" loading="lazy" onerror="this.style.opacity='.2'"></span>
        <figcaption>${shiny ? '<i class="bi bi-stars"></i>' : ''}${esc(label)}</figcaption>
      </figure>`).join('');
  };

  /* =================================================================
     ADVERSAIRES
     ================================================================= */
  window.renderAdversaries = function (pokemon) {
    const board = document.getElementById('adversary-carousel');
    const intro = document.getElementById('ad-intro');
    if (!board) return;
    const list = Array.isArray(pokemon.adversaries) ? pokemon.adversaries : [];
    const eff = pokemon.effectiveness || {};
    const weak = ALL_TYPES.filter((t) => Number(eff[t]) > 1).sort((a, b) => Number(eff[b]) - Number(eff[a]));

    if (intro) {
      intro.innerHTML = `
        <div>
          <div class="dk-kicker">Matchups</div>
          <h3>Qui peut battre ${esc(pokemon.display_name || pokemon.name)} ?</h3>
          <p>Les Pokémon dont les types frappent le plus fort contre lui.</p>
        </div>
        ${weak.length ? `<div class="ad-weak"><span>Ses points faibles</span><div>${weak.map((t) => `<span class="ad-weak__chip" style="--tc:${typeColor(t)}">${esc(typeName(t))}<b>×${Number(eff[t]) === 4 ? 4 : 2}</b></span>`).join('')}</div></div>` : ''}`;
    }

    if (!list.length) {
      board.innerHTML = '<p class="ev-none"><i class="bi bi-shield-check"></i> Aucun adversaire marquant trouvé : ce Pokémon a peu de faiblesses.</p>';
      return;
    }

    const card = (o, rank) => {
      const t = o.best_attack_type;
      const mult = Number(o.best_multiplier) || 2;
      return `
        <a href="/pokemon/${esc(o.name)}" class="ad-card${mult >= 4 ? ' is-x4' : ''}" style="--tc:${typeColor(t)}">
          <span class="ad-card__rank">${rank}</span>
          <span class="ad-card__threat"><i class="bi bi-fire"></i>${mult >= 4 ? '×4' : '×2'}</span>
          <span class="ad-card__art"><img src="${esc(o.sprite || o.artwork_url || o.sprite_url || '')}" alt="${esc(o.display_name || o.name)}" loading="lazy" onerror="this.style.opacity='.15'"></span>
          <span class="ad-card__num">${pad(o.id)}</span>
          <strong>${esc(o.display_name || o.name)}</strong>
          <span class="ev-node__types">${badges(o.types)}</span>
          ${t ? `<span class="ad-card__how">Attaque <b>${esc(typeName(t))}</b></span>` : ''}
        </a>`;
    };
    const x4 = list.filter((o) => Number(o.best_multiplier) >= 4);
    const x2 = list.filter((o) => Number(o.best_multiplier) < 4);
    let rank = 0;
    const section = (title, items, cls) => items.length ? `
      <div class="ad-section ${cls}">
        <h4>${title} <span>${items.length}</span></h4>
        <div class="ad-grid">${items.map((o) => card(o, ++rank)).join('')}</div>
      </div>` : '';
    board.innerHTML = section('<i class="bi bi-exclamation-triangle-fill"></i> Danger extrême', x4, 'is-x4')
      + section('<i class="bi bi-lightning-charge-fill"></i> Super efficaces', x2, 'is-x2');
  };

  // Les anciens boutons de carrousel n'existent plus : on neutralise leur synchro
  window.syncAdversaryNavState = function () {};
})();
