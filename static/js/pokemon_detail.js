const DETAIL_TYPE_COLORS = window.TYPE_COLORS || {};
const DETAIL_TYPE_NAMES = window.FR_TYPE_NAMES || {};

let currentPokemon = null;
let currentImageMode = 'artwork';
let currentShinyMode = false;

function detailTypeLabel(typeName) {
  return DETAIL_TYPE_NAMES[typeName] || typeName;
}

function hexToRgba(hex, alpha) {
  const clean = String(hex || '#e8541c').replace('#', '');
  const expanded = clean.length === 3
    ? clean.split('').map(char => `${char}${char}`).join('')
    : clean;
  const r = parseInt(expanded.slice(0, 2), 16);
  const g = parseInt(expanded.slice(2, 4), 16);
  const b = parseInt(expanded.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function getTypeColor(typeName, fallback = '#e8541c') {
  return DETAIL_TYPE_COLORS[typeName] || fallback;
}

function getTypePalette(types) {
  const primaryType = (types || [])[0] || 'normal';
  const secondaryType = (types || [])[1] || primaryType;
  return {
    primaryType,
    secondaryType,
    primaryColor: getTypeColor(primaryType),
    secondaryColor: getTypeColor(secondaryType),
  };
}

function renderTypeBadge(typeName, options = {}) {
  if (!typeName) return '';

  const className = ['type-badge', `type-${typeName}`, options.extraClass || '']
    .filter(Boolean)
    .join(' ');
  const styles = [];
  if (options.fontSize) styles.push(`font-size:${options.fontSize}`);
  if (options.padding) styles.push(`padding:${options.padding}`);
  if (options.margin !== undefined) styles.push(`margin:${options.margin}`);
  if (options.whiteSpace) styles.push(`white-space:${options.whiteSpace}`);

  return `<span class="${className}"${styles.length ? ` style="${styles.join(';')}"` : ''}>${detailTypeLabel(typeName)}</span>`;
}

function detailTypeBadges(types, options = {}) {
  return (types || []).map(typeName =>
    renderTypeBadge(typeName, {
      fontSize: options.fontSize || '.82rem',
      padding: options.padding || '5px 14px',
      margin: options.margin !== undefined ? options.margin : '0',
      whiteSpace: options.whiteSpace || 'nowrap',
      extraClass: options.extraClass || '',
    })
  ).join(options.joiner || '');
}

function setAccentVariables(element, color, colorVar = '--accent-color', softVar = '--accent-soft') {
  if (!element || !color) return;
  element.style.setProperty(colorVar, color);
  element.style.setProperty(softVar, hexToRgba(color, 0.16));
}

function applyDetailAccents(pokemon) {
  const palette = getTypePalette(pokemon.types || []);
  const accentByKey = {
    height: palette.primaryColor,
    weight: palette.primaryColor,
    exp: palette.secondaryColor,
    capture: palette.secondaryColor,
  };

  document.querySelectorAll('.quick-stat-box[data-quick-accent]').forEach(card => {
    const accentColor = accentByKey[card.dataset.quickAccent] || palette.primaryColor;
    setAccentVariables(card, accentColor);
  });

  document.querySelectorAll('.info-row[data-info-accent]').forEach(row => {
    const accentColor = accentByKey[row.dataset.infoAccent] || palette.primaryColor;
    row.style.setProperty('--info-accent', accentColor);
    row.style.setProperty('--info-accent-soft', hexToRgba(accentColor, 0.14));
  });
}

function moveValuePill(value, kind, suffix = '') {
  const hasValue = value !== null && value !== undefined && value !== '';
  return `
    <span class="move-value-pill ${kind}${hasValue ? '' : ' is-empty'}">
      ${hasValue ? `${value}${suffix}` : '-'}
    </span>
  `;
}

function buildSpecialFormCards(forms, options = {}) {
  return (forms || []).map(form => {
    const chips = [];
    if (form.is_current) chips.push('<span class="special-chip signature">Actuel</span>');
    if (form.is_battle_only) chips.push('<span class="special-chip">Combat</span>');
    if (form.form_label) chips.push(`<span class="special-chip">${form.form_label}</span>`);

    return `
      <a href="/pokemon/${form.name}" class="special-card ${form.is_current ? 'is-current-special-card' : ''}" style="text-decoration:none;color:inherit">
        <div class="special-card-head">
          <div>
            <div class="special-name">${form.display_name}</div>
            <div class="special-label">#${String(form.id || '').padStart(4, '0')}</div>
          </div>
        </div>
        <div style="text-align:center;margin-bottom:12px">
          <img src="${form.sprite || ''}" alt="${form.display_name}" style="max-width:148px;max-height:148px;object-fit:contain;filter:drop-shadow(0 10px 16px rgba(0,0,0,.16))" loading="lazy" onerror="this.style.opacity='.15'">
        </div>
        <div class="special-chip-row">
          ${detailTypeBadges(form.types || [], { fontSize: '.65rem', padding: '4px 10px', margin: '0', joiner: '' })}
          ${chips.join('')}
        </div>
      </a>
    `;
  }).join('');
}

function buildAdversaryThreatBadge(opponent) {
  if (!opponent.best_attack_type) return '';

  const multiplier = Number(opponent.best_multiplier || 0);
  const flameCount = multiplier >= 4 ? 2 : 1;
  const flames = Array.from({ length: flameCount }, () => '<i class="bi bi-fire"></i>').join('');
  const title = formatMultiplierLabel(multiplier) || 'Super efficace';

  return `
    <div class="adversary-matchup">
      <span class="adversary-threat-badge" title="${title}">
        <span class="adversary-threat-flames" aria-hidden="true">${flames}</span>
        ${renderTypeBadge(opponent.best_attack_type, {
          fontSize: '.68rem',
          padding: '4px 10px',
          margin: '0',
          extraClass: 'adversary-threat-type',
        })}
      </span>
    </div>
  `;
}

function buildDetailBadges(pokemon) {
  const badges = [];
  if (pokemon.is_legendary) badges.push('<span class="badge-legendary">Legendaire</span>');
  if (pokemon.is_mythical) badges.push('<span class="badge-mythical">Mythique</span>');
  if (pokemon.is_mega) badges.push('<span class="badge-mega">Mega Evolution</span>');
  if (pokemon.is_gmax) badges.push('<span class="badge-gmax">Gigamax</span>');
  if (pokemon.is_alola) badges.push('<span class="badge-alola">Forme d\'Alola</span>');
  if (pokemon.is_alternate_form) badges.push('<span class="badge-form">Forme alternative</span>');
  if (pokemon.region) {
    badges.push(`
      <span style="background:var(--pk-section);color:var(--pk-text-soft);font-size:.68rem;font-weight:700;padding:3px 10px;border-radius:20px;letter-spacing:.5px;border:1px solid var(--pk-border)">
        ${pokemon.region}
      </span>
    `);
  }
  return badges.join('');
}

function formatMultiplierLabel(multiplier) {
  const numeric = Number(multiplier || 0);
  if (!numeric) return '';
  return `${Number.isInteger(numeric) ? numeric : numeric.toFixed(1)}x`;
}

function statRow(label, value, cssClass, maxValue) {
  const pct = Math.min(100, Math.round(((value || 0) / maxValue) * 100));
  return `
    <div class="stat-bar-wrap">
      <div class="d-flex align-items-center gap-3">
        <div class="stat-label">${label}</div>
        <div class="stat-value">${value || 0}</div>
        <div class="stat-bar flex-grow-1">
          <div class="stat-bar-fill ${cssClass}" data-pct="${pct}"></div>
        </div>
      </div>
    </div>
  `;
}

function updateArtwork() {
  if (!currentPokemon) return;

  const image = document.getElementById('pokemon-artwork');
  const artwork = currentShinyMode
    ? (currentPokemon.sprite_shiny || currentPokemon.sprite)
    : currentPokemon.sprite;
  const sprite = currentShinyMode
    ? (currentPokemon.sprite_pixel_shiny || currentPokemon.sprite_pixel || artwork)
    : (currentPokemon.sprite_pixel || artwork);

  image.src = currentImageMode === 'sprite' ? (sprite || artwork || '') : (artwork || sprite || '');
}

function bindImageToggles() {
  const shinyButton = document.getElementById('shiny-btn');
  const spriteModeButton = document.getElementById('sprite-mode-btn');

  const hasShiny = Boolean(currentPokemon.sprite_shiny && currentPokemon.sprite_shiny !== currentPokemon.sprite);
  const hasPixelSprite = Boolean(currentPokemon.sprite_pixel && currentPokemon.sprite_pixel !== currentPokemon.sprite);

  shinyButton.style.display = hasShiny ? '' : 'none';
  spriteModeButton.style.display = hasPixelSprite ? '' : 'none';

  shinyButton.onclick = () => {
    currentShinyMode = !currentShinyMode;
    shinyButton.classList.toggle('active', currentShinyMode);
    shinyButton.textContent = currentShinyMode ? 'Mode normal' : 'Shiny';
    updateArtwork();
  };

  spriteModeButton.onclick = () => {
    currentImageMode = currentImageMode === 'artwork' ? 'sprite' : 'artwork';
    spriteModeButton.textContent = currentImageMode === 'artwork' ? 'Sprite' : 'Artwork';
    updateArtwork();
  };

  if (hasShiny) shinyButton.textContent = 'Shiny';
  if (hasPixelSprite) spriteModeButton.textContent = 'Sprite';
}

function renderHero(pokemon) {
  const palette = getTypePalette(pokemon.types || []);
  const heroBg = document.getElementById('detail-hero-bg');
  const nameEn = document.getElementById('detail-name-en');
  const description = document.getElementById('detail-description');
  const megaEmblem = document.getElementById('detail-mega-emblem');

  heroBg.style.background = `radial-gradient(ellipse at 65% 50%, ${hexToRgba(palette.primaryColor, 0.1)} 0%, transparent 65%)`;

  document.getElementById('detail-breadcrumb-label').textContent = pokemon.display_name || pokemon.name;
  document.getElementById('detail-number').textContent = `#${String(pokemon.id).padStart(4, '0')}`;
  document.getElementById('detail-name').textContent = pokemon.display_name || pokemon.name;
  nameEn.textContent = pokemon.name_en || pokemon.name;
  nameEn.style.display = (pokemon.name_en && pokemon.name_en !== pokemon.display_name) ? '' : 'none';
  document.getElementById('detail-genus').textContent = pokemon.genus || '';
  document.getElementById('detail-badges').innerHTML = buildDetailBadges(pokemon);
  document.getElementById('detail-types').innerHTML = detailTypeBadges(pokemon.types || [], { margin: '0 6px 0 0' });
  renderGenerationSpotlight(pokemon);
  description.textContent = pokemon.flavor_text || 'Description non disponible.';
  description.style.borderLeftColor = palette.primaryColor;

  document.getElementById('detail-height').textContent = pokemon.height ? `${(pokemon.height / 10).toFixed(1)} m` : '-';
  document.getElementById('detail-weight').textContent = pokemon.weight ? `${(pokemon.weight / 10).toFixed(1)} kg` : '-';
  document.getElementById('detail-exp').textContent = pokemon.base_experience || '-';
  document.getElementById('detail-capture').textContent = pokemon.capture_rate ?? '-';
  megaEmblem.style.display = pokemon.is_mega ? '' : 'none';
  applyDetailAccents(pokemon);

  currentImageMode = 'artwork';
  currentShinyMode = false;
  bindImageToggles();
  updateArtwork();
  bindDetailNavigation(pokemon);
}

function renderGenerationSpotlight(pokemon) {
  const spotlight = document.getElementById('detail-generation-spotlight');
  const logo = document.getElementById('detail-generation-logo');
  const meta = document.getElementById('detail-generation-meta');

  if (!spotlight || !logo || !meta) return;

  const hasLogo = Boolean(pokemon.generation_logo);

  if (!hasLogo) {
    spotlight.style.display = 'none';
    logo.removeAttribute('src');
    meta.innerHTML = '';
    return;
  }

  logo.src = pokemon.generation_logo;
  logo.alt = pokemon.region || pokemon.generation_label || `Generation ${pokemon.generation_number || ''}`.trim();
  logo.style.display = '';
  meta.innerHTML = '';
  meta.style.display = 'none';
  spotlight.style.display = '';
}

function bindDetailNavigation(pokemon) {
  const prevLink = document.getElementById('detail-prev-link');
  const nextLink = document.getElementById('detail-next-link');
  const isStandardDexEntry = Number.isFinite(pokemon.id) && pokemon.id >= 1 && pokemon.id <= 1025 && !pokemon.is_mega && !pokemon.is_gmax;

  if (isStandardDexEntry && pokemon.id > 1) {
    prevLink.href = `/pokemon/${pokemon.id - 1}`;
    prevLink.style.display = '';
  } else {
    prevLink.style.display = 'none';
  }

  if (isStandardDexEntry && pokemon.id < 1025) {
    nextLink.href = `/pokemon/${pokemon.id + 1}`;
    nextLink.style.display = '';
  } else {
    nextLink.style.display = 'none';
  }
}

function initDetailBackLink() {
  const backLink = document.getElementById('detail-back-link');
  if (!backLink) return;

  let href = '/';
  let title = "Retour a l'accueil";
  let icon = 'bi-house';

  try {
    if (document.referrer) {
      const referrerUrl = new URL(document.referrer);
      const currentUrl = new URL(window.location.href);
      const isInternalReferrer = referrerUrl.origin === currentUrl.origin;
      const isDifferentPage = referrerUrl.pathname !== currentUrl.pathname || referrerUrl.search !== currentUrl.search;
      const isApiReferrer = referrerUrl.pathname.startsWith('/api/');

      if (isInternalReferrer && isDifferentPage && !isApiReferrer) {
        href = `${referrerUrl.pathname}${referrerUrl.search}${referrerUrl.hash}`;
        title = 'Retour a la page precedente';
        icon = 'bi-arrow-return-left';
      }
    }
  } catch (error) {
    console.error('initDetailBackLink error:', error);
  }

  backLink.href = href;
  backLink.title = title;
  backLink.setAttribute('aria-label', title);
  backLink.innerHTML = `<i class="bi ${icon}"></i>`;
}

function renderStats(pokemon) {
  const statsByName = {};
  (pokemon.stats || []).forEach(stat => {
    statsByName[stat.name] = stat.value;
  });

  document.getElementById('stats-list').innerHTML = [
    statRow('PV', statsByName.hp, 'hp', 255),
    statRow('Attaque', statsByName.attack, 'attack', 255),
    statRow('Defense', statsByName.defense, 'defense', 255),
    statRow('Att. Spe.', statsByName['special-attack'], 'sp-atk', 255),
    statRow('Def. Spe.', statsByName['special-defense'], 'sp-def', 255),
    statRow('Vitesse', statsByName.speed, 'speed', 255),
    statRow('Total', pokemon.stats_total, 'total', 720),
  ].join('');

  if (typeof window.initStatBarAnimations === 'function') {
    window.initStatBarAnimations(document);
  }
}

function renderAbilities(pokemon) {
  const container = document.getElementById('abilities-list');
  const abilities = pokemon.abilities || [];
  const types = pokemon.types || ['normal'];

  if (!abilities.length) {
    container.innerHTML = '<p style="color:var(--pk-text-muted)">Aucun talent disponible</p>';
    return;
  }

  container.innerHTML = abilities.map(ability => `
    <div class="ability-card">
      <div class="ability-card-head">
        <div class="name">${ability.display_name || ability.name}</div>
        ${ability.hidden ? '<span class="ability-hidden-badge">Cache</span>' : ''}
      </div>
      ${ability.effect ? `<div class="desc">${ability.effect}</div>` : ''}
    </div>
  `).join('');

  Array.from(container.querySelectorAll('.ability-card')).forEach((card, index) => {
    const accentType = types[index] || types[types.length - 1] || 'normal';
    const secondaryType = types.find(typeName => typeName !== accentType) || accentType;
    const primaryColor = getTypeColor(accentType);
    const secondaryColor = getTypeColor(secondaryType);
    card.style.setProperty('--ability-primary', primaryColor);
    card.style.setProperty('--ability-secondary', secondaryColor);
    card.style.setProperty('--ability-soft', hexToRgba(primaryColor, 0.15));

    const typeRow = document.createElement('div');
    typeRow.className = 'ability-card-type-row';
    typeRow.innerHTML = detailTypeBadges(pokemon.types || [], {
      fontSize: '.58rem',
      padding: '3px 8px',
      margin: '0',
      extraClass: 'ability-type-badge',
    });
    card.appendChild(typeRow);
  });
}

function renderMoves(pokemon) {
  const tbody = document.getElementById('moves-table-body');
  const moves = pokemon.moves || [];

  if (!moves.length) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--pk-text-muted)">Aucune capacite disponible</td></tr>';
    return;
  }

  tbody.innerHTML = moves.map(move => `
    <tr
      class="move-row"
      data-name="${(move.display_name || move.name || '').toLowerCase()}"
      style="--move-color:${getTypeColor(move.type)};--move-soft:${hexToRgba(getTypeColor(move.type), 0.12)}"
    >
      <td>
        <div class="move-name">${move.display_name || move.name}</div>
        <span class="move-level-chip">Niv. ${move.level || '-'}</span>
      </td>
      <td><span class="move-type-wrap">${renderTypeBadge(move.type, { fontSize: '.7rem', padding: '4px 10px', margin: '0' })}</span></td>
      <td><span class="move-category-chip ${(move.damage_class || 'status').toLowerCase()}">${move.damage_class_label || '-'}</span></td>
      <td>${moveValuePill(move.power, 'power')}</td>
      <td>${moveValuePill(move.accuracy, 'accuracy', '%')}</td>
      <td>${moveValuePill(move.pp, 'pp')}</td>
    </tr>
  `).join('');
}

function renderZMoves(pokemon) {
  const section = document.getElementById('z-moves-section');
  const grid = document.getElementById('z-moves-grid');
  const zMoves = pokemon.z_moves || [];

  if (!zMoves.length) {
    section.style.display = 'none';
    grid.innerHTML = '';
    return;
  }

  section.style.display = '';
  grid.innerHTML = zMoves.map(move => {
    const crystal = move.z_crystal || {};
    const chips = [
      `<span class="type-badge type-${move.type}">${move.type_label || detailTypeLabel(move.type)}</span>`,
      move.damage_class_label ? `<span class="special-chip">${move.damage_class_label}</span>` : '',
      move.power ? `<span class="special-chip">Puissance ${move.power}</span>` : '',
      move.accuracy ? `<span class="special-chip">Precision ${move.accuracy}</span>` : '',
      `<span class="special-chip ${move.category === 'signature' ? 'signature' : ''}">${move.category === 'signature' ? 'Signature' : 'Type'}</span>`,
    ].filter(Boolean).join('');

    return `
      <div class="special-card">
        <div class="special-card-head">
          <div class="special-crystal-wrap">
            ${crystal.sprite
              ? `<img src="${crystal.sprite}" alt="${crystal.display_name || 'Cristal Z'}" class="special-crystal" loading="lazy" onerror="this.remove()">`
              : '<span class="special-crystal-fallback">Z</span>'}
          </div>
          <div>
            <div class="special-name">${move.display_name || move.name}</div>
            <div class="special-label">${crystal.display_name || 'Cristal Z'}</div>
          </div>
        </div>
        <div class="special-chip-row">${chips}</div>
        ${move.effect ? `<div class="special-effect">${move.effect}</div>` : ''}
        ${crystal.effect ? `<div class="special-effect" style="margin-top:10px"><strong>Cristal :</strong> ${crystal.effect}</div>` : ''}
      </div>
    `;
  }).join('');
}

function renderMegaEvolutions(pokemon) {
  const section = document.getElementById('mega-section');
  const copy = document.getElementById('mega-support-copy');
  const grid = document.getElementById('mega-grid');
  const megaEvolutions = pokemon.mega_evolutions || [];

  if (!megaEvolutions.length) {
    section.style.display = 'none';
    copy.textContent = '';
    grid.innerHTML = '';
    return;
  }

  section.style.display = '';
  copy.textContent = pokemon.is_mega
    ? `${pokemon.mega_base_display_name || pokemon.display_name} est affiche ici dans sa forme Mega.`
    : `${pokemon.mega_base_display_name || pokemon.display_name} peut Mega-Evoluer tout en gardant cette nouvelle presentation.`;

  grid.innerHTML = megaEvolutions.map(mega => {
    const stone = mega.mega_stone || {};
    const inlineStyle = mega.is_current ? 'border-color:#0284c7;box-shadow:0 0 0 2px rgba(2,132,199,.15)' : '';
    return `
      <a href="/pokemon/${mega.name}" class="special-card" style="text-decoration:none;color:inherit;${inlineStyle}">
        <div class="special-card-head">
          <div class="special-crystal-wrap">
            ${stone.sprite
              ? `<img src="${stone.sprite}" alt="${stone.display_name || 'Mega Stone'}" class="special-crystal" loading="lazy" onerror="this.remove()">`
              : '<span class="special-crystal-fallback">M</span>'}
          </div>
          <div>
            <div class="special-name">${mega.display_name}</div>
            <div class="special-label">${stone.display_name || 'Mega-Evolution'}</div>
          </div>
        </div>
        <div style="text-align:center;margin-bottom:12px">
          <img src="${mega.sprite || ''}" alt="${mega.display_name}" style="max-width:132px;max-height:132px;object-fit:contain;filter:drop-shadow(0 8px 12px rgba(0,0,0,.16))" loading="lazy" onerror="this.style.opacity='.15'">
        </div>
        <div class="special-chip-row">${detailTypeBadges(mega.types || [])}</div>
        ${stone.effect ? `<div class="special-effect">${stone.effect}</div>` : ''}
      </a>
    `;
  }).join('');
}

function renderFormSection(sectionId, copyId, gridId, forms, copyText) {
  const section = document.getElementById(sectionId);
  const copy = document.getElementById(copyId);
  const grid = document.getElementById(gridId);

  if (!section || !copy || !grid) return;

  if (!forms || !forms.length) {
    section.style.display = 'none';
    copy.textContent = '';
    grid.innerHTML = '';
    return;
  }

  section.style.display = '';
  copy.textContent = copyText;
  grid.innerHTML = buildSpecialFormCards(forms);
}

function renderSpecialForms(pokemon) {
  const name = pokemon.mega_base_display_name || pokemon.display_name || pokemon.name;
  renderFormSection(
    'alola-section',
    'alola-support-copy',
    'alola-grid',
    pokemon.alola_forms || [],
    `${name} possede aussi des formes d'Alola lorsqu'elles existent dans les donnees.`
  );
  renderFormSection(
    'gmax-section',
    'gmax-support-copy',
    'gmax-grid',
    pokemon.gmax_forms || [],
    `${name} peut aussi exister en version Gigamax quand cette forme est disponible.`
  );
  renderFormSection(
    'alternate-forms-section',
    'alternate-support-copy',
    'alternate-forms-grid',
    pokemon.alternate_forms || [],
    `${name} dispose aussi d'autres formes alternatives visibles depuis cette fiche.`
  );
}

function renderInfoTab(pokemon) {
  document.getElementById('info-generation').textContent = pokemon.region || pokemon.generation_label || '-';
  document.getElementById('info-color').textContent = pokemon.color_label || '-';
  document.getElementById('info-habitat').textContent = pokemon.habitat_label || '-';
  document.getElementById('info-genus').textContent = pokemon.genus || '-';
  document.getElementById('info-happiness').textContent = pokemon.base_happiness ?? '-';
  document.getElementById('info-capture').textContent = pokemon.capture_rate ?? '-';
  document.getElementById('info-exp').textContent = pokemon.base_experience ?? '-';

  document.getElementById('info-height').textContent = pokemon.height ? `${(pokemon.height / 10).toFixed(1)} m` : '-';
  document.getElementById('info-weight').textContent = pokemon.weight ? `${(pokemon.weight / 10).toFixed(1)} kg` : '-';
  document.getElementById('info-legendary').textContent = pokemon.is_legendary ? 'Oui' : 'Non';
  document.getElementById('info-mythical').textContent = pokemon.is_mythical ? 'Oui' : 'Non';
  document.getElementById('info-mega').textContent = pokemon.is_mega ? 'Oui' : 'Non';
  document.getElementById('info-gmax').textContent = pokemon.is_gmax ? 'Oui' : 'Non';

  renderSpriteGrid(pokemon);
  renderEffectiveness(pokemon.effectiveness || {});
}

function renderSpriteGrid(pokemon) {
  const spriteGrid = document.getElementById('sprite-grid');
  const spriteTiles = [];

  if (pokemon.sprite) {
    spriteTiles.push({
      label: 'Artwork',
      url: pokemon.sprite,
      shiny: false,
    });
  }
  if (pokemon.sprite_shiny && pokemon.sprite_shiny !== pokemon.sprite) {
    spriteTiles.push({
      label: 'Artwork shiny',
      url: pokemon.sprite_shiny,
      shiny: true,
    });
  }
  if (pokemon.sprite_pixel) {
    spriteTiles.push({
      label: 'Sprite',
      url: pokemon.sprite_pixel,
      shiny: false,
    });
  }
  if (pokemon.sprite_pixel_shiny && pokemon.sprite_pixel_shiny !== pokemon.sprite_pixel) {
    spriteTiles.push({
      label: 'Sprite shiny',
      url: pokemon.sprite_pixel_shiny,
      shiny: true,
    });
  }

  spriteGrid.innerHTML = spriteTiles.map(tile => `
    <div class="sprite-tile">
      <div class="sprite-tile-frame ${tile.shiny ? 'shiny' : ''}">
        <img src="${tile.url}" alt="${tile.label}" onerror="this.style.opacity='.2'">
      </div>
      <div class="sprite-tile-label">${tile.label}</div>
    </div>
  `).join('');
}

function renderEffectiveness(effectivenessMap) {
  const container = document.getElementById('effectiveness-wrap');
  const entries = Object.entries(effectivenessMap || {})
    .filter(([, value]) => value !== 1)
    .sort((a, b) => b[1] - a[1]);

  if (!entries.length) {
    container.innerHTML = '<span style="color:var(--pk-text-muted)">Aucune faiblesse ou resistance speciale disponible.</span>';
    return;
  }

  const multiplierLabel = value => {
    if (value === 0) return '0x';
    if (value === 0.25) return '0.25x';
    if (value === 0.5) return '0.5x';
    if (value === 2) return '2x';
    return '4x';
  };

  const pillColors = value => {
    if (value === 0) return ['#374151', '#ffffff'];
    if (value < 1) return ['#dcfce7', '#166534'];
    if (value === 2) return ['#fee2e2', '#991b1b'];
    return ['#fca5a5', '#7f1d1d'];
  };

  container.innerHTML = entries.map(([typeName, value]) => {
    const [background, text] = pillColors(value);
    return `
      <span class="effectiveness-pill" style="background:${background};color:${text}">
        ${renderTypeBadge(typeName, { fontSize: '.6rem', padding: '1px 6px', margin: '0' })}
        ${multiplierLabel(value)}
      </span>
    `;
  }).join('');
}

function renderAdversaries(pokemon) {
  const carousel = document.getElementById('adversary-carousel');
  const adversaries = Array.isArray(pokemon.adversaries) ? pokemon.adversaries : [];

  if (!carousel) return;

  if (!adversaries.length) {
    carousel.innerHTML = `
      <div class="adversary-empty">
        Aucun adversaire marquant n'a ete trouve pour ce Pokemon pour le moment.
      </div>
    `;
    syncAdversaryNavState();
    return;
  }

  carousel.innerHTML = adversaries.map(opponent => {
    const types = detailTypeBadges(opponent.types || [], {
      fontSize: '.62rem',
      padding: '4px 9px',
      margin: '0',
    });
    const matchup = buildAdversaryThreatBadge(opponent);

    return `
      <a href="/pokemon/${opponent.name}" class="adversary-card">
        <div class="adversary-number">#${String(opponent.id || '').padStart(4, '0')}</div>
        <div class="adversary-art-wrap">
          <img src="${opponent.sprite || ''}" alt="${opponent.display_name || opponent.name}" class="adversary-art" loading="lazy" onerror="this.style.opacity='.18'">
        </div>
        <div class="adversary-name">${opponent.display_name || opponent.name}</div>
        <div class="adversary-types">${types}</div>
        ${matchup}
      </a>
    `;
  }).join('');

  requestAnimationFrame(syncAdversaryNavState);
}

function scrollAdversaryCarousel(direction) {
  const carousel = document.getElementById('adversary-carousel');
  if (!carousel) return;

  const distance = Math.max(carousel.clientWidth * 0.88, 260);
  carousel.scrollBy({
    left: direction * distance,
    behavior: 'smooth',
  });
}

function syncAdversaryNavState() {
  const carousel = document.getElementById('adversary-carousel');
  const buttons = document.querySelectorAll('.adversary-nav-btn');
  if (!carousel || !buttons.length) return;

  const isScrollable = carousel.scrollWidth > carousel.clientWidth + 12;
  buttons.forEach(button => {
    button.disabled = !isScrollable;
  });
}

async function loadEvolutions(chainId) {
  const container = document.getElementById('evo-chain');

  if (!chainId) {
    container.innerHTML = '<p style="color:var(--pk-text-muted);text-align:center">Aucune evolution connue</p>';
    return;
  }

  try {
    const response = await fetch(`/api/evolution-chain/${chainId}`);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const chain = await response.json();
    if (!chain.length) {
      container.innerHTML = '<p style="color:var(--pk-text-muted);text-align:center">Aucune evolution connue</p>';
      return;
    }

    let html = '<div class="evo-chain">';
    chain.forEach((node, index) => {
      if (index > 0) {
        html += `
          <div class="evo-arrow">
            <span>&rarr;</span>
            ${node.condition ? `<span class="evo-condition">${node.condition}</span>` : ''}
          </div>
        `;
      }

      html += `
        <a href="/pokemon/${node.name}" class="evo-item ${currentPokemon && currentPokemon.name === node.name ? 'is-current-evo' : ''}">
          <img src="${node.sprite || ''}" alt="${node.display_name || node.name}" onerror="this.style.opacity='.2'">
          <div class="evo-name">#${String(node.id || '').padStart(4, '0')}<br>${node.display_name || node.name}</div>
        </a>
      `;
    });
    html += '</div>';
    container.innerHTML = html;
  } catch (error) {
    console.error('loadEvolutions error:', error);
    container.innerHTML = '<p style="color:var(--pk-text-muted)">Impossible de charger les evolutions</p>';
  }
}

function initTabs() {
  document.querySelectorAll('.tab-btn').forEach(button => {
    button.addEventListener('click', () => {
      const target = button.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(item => item.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach(panel => panel.classList.remove('active'));
      button.classList.add('active');
      document.getElementById(`tab-${target}`)?.classList.add('active');
    });
  });
}

function initMoveSearch() {
  const input = document.getElementById('move-search');
  if (!input) return;

  input.addEventListener('input', () => {
    const query = input.value.trim().toLowerCase();
    document.querySelectorAll('.move-row').forEach(row => {
      row.style.display = row.dataset.name.includes(query) ? '' : 'none';
    });
  });
}

function renderPokemonDetail(pokemon) {
  currentPokemon = pokemon;
  renderHero(pokemon);
  renderStats(pokemon);
  renderAbilities(pokemon);
  renderMoves(pokemon);
  renderZMoves(pokemon);
  renderMegaEvolutions(pokemon);
  renderSpecialForms(pokemon);
  renderInfoTab(pokemon);
  renderAdversaries(pokemon);
  initMoveSearch();
  loadEvolutions(pokemon.evo_chain_id);
}

function showNotFound() {
  document.getElementById('detail-loading').innerHTML = `
    <div class="detail-loading-card">
      <h2 style="font-size:1.2rem;font-weight:800;margin:0">Pokemon introuvable</h2>
      <p style="margin:0;color:var(--pk-text-muted)">La fiche demandee n'a pas pu etre chargee.</p>
      <a href="/" class="filter-btn" style="text-decoration:none">Retour a l'accueil</a>
    </div>
  `;
}

function loadPokemon(name) {
  fetch(`/api/pokemon/${name}`)
    .then(response => {
      if (!response.ok) throw new Error('not found');
      return response.json();
    })
    .then(data => {
      renderPokemonDetail(data);
      document.getElementById('detail-loading').style.display = 'none';
      document.getElementById('detail-page').style.display = '';
      document.title = `DKmon - ${data.display_name || data.name}`;
    })
    .catch(error => {
      console.error('loadPokemon error:', error);
      showNotFound();
    });
}

document.addEventListener('DOMContentLoaded', () => {
  initDetailBackLink();
  initTabs();
  window.addEventListener('resize', syncAdversaryNavState);
});

window.scrollAdversaryCarousel = scrollAdversaryCarousel;
