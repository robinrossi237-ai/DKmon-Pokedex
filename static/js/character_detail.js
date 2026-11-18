const CHARACTER_TYPE_NAMES = window.FR_TYPE_NAMES || {};

let currentCharacterData = null;
let activeCharacterTeamFilter = 'all';

function escapeCharacterHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function characterTypeLabel(typeName) {
  return CHARACTER_TYPE_NAMES[typeName] || typeName;
}

function formatCharacterPokemonNumber(value) {
  const numeric = Number(value || 0);
  if (!numeric) return '';
  return `#${String(numeric).padStart(4, '0')}`;
}

function renderCharacterTypeBadge(type) {
  if (!type || !type.name) return '';
  return `<span class="type-badge type-${escapeCharacterHtml(type.name)}">${escapeCharacterHtml(type.label || characterTypeLabel(type.name))}</span>`;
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

function applyCharacterTheme(character) {
  const shell = document.getElementById('character-detail-page');
  if (!shell) return;
  shell.setAttribute('style', `${characterThemeStyle(character.theme || {})};display:block`);
}

function renderCharacterParagraphs(text) {
  const blocks = String(text || '')
    .split(/\n{2,}/)
    .map(item => item.trim())
    .filter(Boolean);

  if (!blocks.length) {
    return '<p class="character-copy-text">Information non disponible pour le moment.</p>';
  }

  return blocks.map(block => `<p class="character-copy-text">${escapeCharacterHtml(block)}</p>`).join('');
}

function buildCharacterBadges(character) {
  const badges = [
    `<span class="character-role-pill">${escapeCharacterHtml(character.role || 'Personnage')}</span>`,
  ];

  if (character.region) {
    badges.push(`<span class="character-region-pill">${escapeCharacterHtml(character.region)}</span>`);
  }
  if (character.games) {
    badges.push('<span class="character-media-dot is-games">Jeux</span>');
  }
  if (character.anime) {
    badges.push('<span class="character-media-dot is-anime">Anime</span>');
  }
  if (character.manga) {
    badges.push('<span class="character-media-dot is-manga">Manga</span>');
  }
  if (Number(character.team_count || 0) > 0) {
    badges.push(`<span class="character-stat-pill"><i class="bi bi-collection"></i> ${Number(character.team_count || 0)} equipes</span>`);
  }
  if (Number(character.quote_count || 0) > 0) {
    badges.push(`<span class="character-stat-pill"><i class="bi bi-chat-left-quote"></i> ${Number(character.quote_count || 0)} citations</span>`);
  }

  return badges.join('');
}

function buildCharacterInfoRows(character) {
  const rows = [
    ['Role', character.role || 'Personnage'],
    ['Region', character.region || '-'],
    ['Genre', character.gender || '-'],
    ['Age', character.age || '-'],
    ['Origine', character.hometown || '-'],
    ['Premiere apparition', character.first_appearance || '-'],
  ];

  return rows.map(([label, value]) => `
    <div class="character-info-row">
      <span class="label">${escapeCharacterHtml(label)}</span>
      <span class="value">${escapeCharacterHtml(value)}</span>
    </div>
  `).join('');
}

function renderCharacterGenerationSpotlight(character) {
  const spotlight = document.getElementById('character-generation-spotlight');
  const logo = document.getElementById('character-generation-logo');

  if (!spotlight || !logo) return;

  if (!character.generation_logo) {
    spotlight.style.display = 'none';
    logo.removeAttribute('src');
    return;
  }

  logo.src = character.generation_logo;
  logo.alt = character.region || `Generation ${character.generation_number || ''}`.trim();
  spotlight.style.display = '';
}

function renderCharacterHero(character) {
  applyCharacterTheme(character);
  document.getElementById('character-breadcrumb-label').textContent = character.display_name || character.name;
  document.getElementById('character-role-kicker').textContent = character.role || 'Personnage';
  document.getElementById('character-detail-name').textContent = character.display_name || character.name;
  document.getElementById('character-detail-subcopy').textContent = [
    character.region || null,
    character.hometown || null,
  ].filter(Boolean).join(' • ');
  document.getElementById('character-badges').innerHTML = buildCharacterBadges(character);
  document.getElementById('character-hero-copy').textContent = character.description || character.biography || 'Information non disponible.';
  document.getElementById('character-portrait').src = character.image || character.portrait || '';
  document.getElementById('character-portrait').alt = character.display_name || character.name;
  renderCharacterGenerationSpotlight(character);

  const portraitSignature = document.getElementById('character-portrait-signature');
  if (portraitSignature && character.signature_pokemon?.image) {
    portraitSignature.style.display = '';
    portraitSignature.innerHTML = `
      <img src="${escapeCharacterHtml(character.signature_pokemon.image)}" alt="${escapeCharacterHtml(character.signature_pokemon.display_name || 'Pokemon signature')}" loading="lazy" onerror="this.style.opacity='.15'">
    `;
  } else if (portraitSignature) {
    portraitSignature.style.display = 'none';
    portraitSignature.innerHTML = '';
  }

  document.getElementById('character-quick-region').textContent = character.region || '-';
  document.getElementById('character-quick-hometown').textContent = character.hometown || '-';
  document.getElementById('character-quick-teams').textContent = String(Number(character.team_count || 0));
  document.getElementById('character-quick-first-appearance').textContent = character.first_appearance || '-';

  const signatureSpotlight = document.getElementById('character-hero-signature-spotlight');
  if (signatureSpotlight && character.signature_pokemon) {
    const signature = character.signature_pokemon;
    signatureSpotlight.style.display = '';
    signatureSpotlight.innerHTML = `
      <div class="special-card-head">
        <div class="special-crystal-wrap">
          ${signature.image ? `<img src="${escapeCharacterHtml(signature.image)}" alt="${escapeCharacterHtml(signature.display_name)}" class="special-crystal" loading="lazy" onerror="this.style.opacity='.15'">` : '<i class="bi bi-stars"></i>'}
        </div>
        <div>
          <div class="special-label">Partenaire signature</div>
          <div class="special-name">${escapeCharacterHtml(signature.display_name)}</div>
        </div>
      </div>
      ${Array.isArray(signature.types) && signature.types.length ? `<div class="special-chip-row">${signature.types.map(renderCharacterTypeBadge).join('')}</div>` : ''}
      <div class="special-effect">Le ton visuel de cette fiche reprend les types du Pokemon signature pour rester coherent avec le Pokedex.</div>
    `;
  } else if (signatureSpotlight) {
    signatureSpotlight.style.display = 'none';
    signatureSpotlight.innerHTML = '';
  }

  const sourceSpotlight = document.getElementById('character-hero-source-spotlight');
  if (sourceSpotlight) {
    const source = character.source || {};
    sourceSpotlight.innerHTML = `
      <div class="special-label">Source principale</div>
      <div class="special-name">${escapeCharacterHtml(source.page_title || 'Bulbapedia')}</div>
      <div class="special-effect">${escapeCharacterHtml(character.first_appearance || 'Fiche encyclopedique synchronisee et reliee aux equipes en base.')}</div>
      ${source.page_url ? `<a href="${escapeCharacterHtml(source.page_url)}" target="_blank" rel="noopener noreferrer" class="character-hero-source-link">Ouvrir la source</a>` : ''}
    `;
  }
}

function renderCharacterOverview(character) {
  const copyBlocks = [
    character.description ? `
      <div class="character-copy-card">
        <div class="character-copy-label">Description</div>
        ${renderCharacterParagraphs(character.description)}
      </div>
    ` : '',
    character.personality ? `
      <div class="character-copy-card">
        <div class="character-copy-label">Personnalite</div>
        ${renderCharacterParagraphs(character.personality)}
      </div>
    ` : '',
    character.appearance ? `
      <div class="character-copy-card">
        <div class="character-copy-label">Apparence</div>
        ${renderCharacterParagraphs(character.appearance)}
      </div>
    ` : '',
  ].filter(Boolean);

  document.getElementById('character-overview-copy').innerHTML = `
    <div class="character-copy-stack">
      ${copyBlocks.length ? copyBlocks.join('') : `
        <div class="character-copy-card">
          <div class="character-copy-label">Apercu</div>
          <p class="character-copy-text">Aucun portrait detaille n'est disponible pour ce personnage pour le moment.</p>
        </div>
      `}
    </div>
  `;

  document.getElementById('character-info-list').innerHTML = buildCharacterInfoRows(character);

  const signatureBlock = document.getElementById('character-signature-block');
  const signatureCard = document.getElementById('character-signature-card');
  if (character.signature_pokemon) {
    signatureBlock.style.display = '';
    const signature = character.signature_pokemon;
    signatureCard.innerHTML = `
      <a href="${escapeCharacterHtml(signature.link || '#')}" class="character-signature-card" style="display:block;text-decoration:none;color:inherit;${characterThemeStyle(character.theme || {})}">
        <div class="character-signature-card-body">
          ${signature.image ? `<img src="${escapeCharacterHtml(signature.image)}" alt="${escapeCharacterHtml(signature.display_name)}" loading="lazy" onerror="this.style.opacity='.15'">` : ''}
          <div>
            <div class="character-source-label">Partenaire cle</div>
            <span>${escapeCharacterHtml(signature.display_name)}</span>
            ${Array.isArray(signature.types) && signature.types.length ? `<div class="character-signature-type-row">${signature.types.map(renderCharacterTypeBadge).join('')}</div>` : ''}
          </div>
        </div>
      </a>
    `;
  } else {
    signatureBlock.style.display = 'none';
    signatureCard.innerHTML = '';
  }

  const relationsBlock = document.getElementById('character-relations-block');
  const relationsWrap = document.getElementById('character-relations');
  const relations = Array.isArray(character.relations) ? character.relations : [];
  const relationLabels = relations.map(item => {
    if (typeof item === 'string') return item;
    if (item && typeof item === 'object') {
      const main = item.name || item.character || item.relation || item.type || '';
      const extra = item.relationship || item.label || '';
      return [main, extra].filter(Boolean).join(' • ');
    }
    return '';
  }).filter(Boolean);

  if (relationLabels.length) {
    relationsBlock.style.display = '';
    relationsWrap.innerHTML = relationLabels.map(label => `<span class="character-chip">${escapeCharacterHtml(label)}</span>`).join('');
  } else {
    relationsBlock.style.display = 'none';
    relationsWrap.innerHTML = '';
  }
}

function renderCharacterBio(character) {
  document.getElementById('character-biography').innerHTML = renderCharacterParagraphs(character.biography || character.description);

  const aliasBlock = document.getElementById('character-alias-block');
  const aliasWrap = document.getElementById('character-aliases');
  const aliases = Array.isArray(character.aliases) ? character.aliases : [];
  if (aliases.length) {
    aliasBlock.style.display = '';
    aliasWrap.innerHTML = aliases.map(alias => `
      <span class="character-chip">${escapeCharacterHtml(alias.alias || '')}</span>
    `).join('');
  } else {
    aliasBlock.style.display = 'none';
    aliasWrap.innerHTML = '';
  }

  const source = character.source || {};
  document.getElementById('character-source-panel').innerHTML = `
    <div class="character-source-label">Source principale</div>
    <div style="font-weight:800;color:var(--pk-text);margin-bottom:8px">${escapeCharacterHtml(source.page_title || 'Bulbapedia')}</div>
    <div class="character-copy-text" style="margin-bottom:8px">Cette fiche publique est alignee sur les donnees personnages synchronisees en base.</div>
    ${source.page_url ? `<a href="${escapeCharacterHtml(source.page_url)}" target="_blank" rel="noopener noreferrer">Ouvrir la page source</a>` : '<div class="character-copy-text">Source non disponible.</div>'}
  `;
}

function renderCharacterTeamMember(member) {
  const types = Array.isArray(member.types) ? member.types.map(renderCharacterTypeBadge).join('') : '';
  const pokedexNumber = formatCharacterPokemonNumber(member.pokedex_number);

  const nameContent = member.link
    ? `<a href="${escapeCharacterHtml(member.link)}" style="color:inherit;text-decoration:none">${escapeCharacterHtml(member.display_name || member.pokemon_name)}</a>`
    : escapeCharacterHtml(member.display_name || member.pokemon_name);

  return `
    <div class="character-member-card">
      <div class="character-member-top">
        <div class="character-member-image-wrap">
          ${member.image ? `<img src="${escapeCharacterHtml(member.image)}" alt="${escapeCharacterHtml(member.display_name || member.pokemon_name)}" class="character-member-image" loading="lazy" onerror="this.style.opacity='.15'">` : ''}
        </div>
        <div style="min-width:0">
          ${pokedexNumber ? `<div class="character-member-number">${escapeCharacterHtml(pokedexNumber)}</div>` : ''}
          <div class="character-member-name">${nameContent}</div>
        </div>
      </div>
      ${types ? `<div class="character-card-topline">${types}</div>` : ''}
    </div>
  `;
}

function renderCharacterTeams(character) {
  const filterWrap = document.getElementById('character-team-filters');
  const teamsWrap = document.getElementById('character-teams-wrap');
  const filters = ['all', ...(Array.isArray(character.game_filters) ? character.game_filters : [])];
  const teams = Array.isArray(character.teams) ? character.teams : [];

  filterWrap.innerHTML = filters.map(filter => `
    <button class="filter-btn ${filter === activeCharacterTeamFilter ? 'active' : ''}" type="button" onclick="setCharacterTeamFilter('${escapeCharacterHtml(filter)}')">
      ${escapeCharacterHtml(filter === 'all' ? 'Tous les jeux' : filter)}
    </button>
  `).join('');

  const filteredTeams = activeCharacterTeamFilter === 'all'
    ? teams
    : teams.filter(team => team.game_label === activeCharacterTeamFilter);

  if (!filteredTeams.length) {
    teamsWrap.innerHTML = `
      <div class="character-empty-state">
        <div style="font-weight:800;color:var(--pk-text-soft);margin-bottom:6px">Aucune equipe pour ce filtre</div>
        <div>Essaie un autre jeu ou reviens a la vue complete.</div>
      </div>
    `;
    return;
  }

  teamsWrap.innerHTML = filteredTeams.map(team => `
    <section class="character-team-card">
      <div class="character-team-head">
        <div>
          <div class="character-team-kicker">${escapeCharacterHtml(team.game_label || 'Equipe')}</div>
          <h4 class="character-team-title">${escapeCharacterHtml(team.battle_label || 'Equipe Pokemon')}</h4>
          <div class="character-team-meta">
            ${team.location_label ? `<div>${escapeCharacterHtml(team.location_label)}</div>` : ''}
            ${team.notes ? `<div>${escapeCharacterHtml(team.notes)}</div>` : ''}
            ${team.prize_text ? `<div>${escapeCharacterHtml(team.prize_text)}</div>` : ''}
          </div>
        </div>
        <div class="character-team-count">${Number(team.members?.length || team.team_size || 0)} membres</div>
      </div>
      <div class="character-member-grid">
        ${(team.members || []).map(renderCharacterTeamMember).join('')}
      </div>
    </section>
  `).join('');
}

function renderCharacterQuotes(character) {
  const quotes = Array.isArray(character.quotes) ? character.quotes : [];
  const wrap = document.getElementById('character-quotes-grid');

  if (!quotes.length) {
    wrap.innerHTML = `
      <div class="character-empty-state">
        <div style="font-weight:800;color:var(--pk-text-soft);margin-bottom:6px">Aucune citation en base</div>
        <div>La source est bien chargee, mais aucune citation structuree n'a ete detectee pour ce personnage.</div>
      </div>
    `;
    return;
  }

  wrap.innerHTML = quotes.map(quote => `
    <article class="character-quote-card">
      <p class="character-quote-text">"${escapeCharacterHtml(quote.quote_text || '')}"</p>
      ${quote.source_label ? `<div class="character-quote-source">${escapeCharacterHtml(quote.source_label)}</div>` : ''}
    </article>
  `).join('');
}

function initCharacterTabs() {
  document.querySelectorAll('[data-character-tab]').forEach(button => {
    button.addEventListener('click', () => {
      const target = button.dataset.characterTab;
      document.querySelectorAll('[data-character-tab]').forEach(item => item.classList.remove('active'));
      document.querySelectorAll('.character-tab-panel').forEach(panel => panel.classList.remove('active'));
      button.classList.add('active');
      document.getElementById(`character-tab-${target}`)?.classList.add('active');
    });
  });
}

function renderCharacterDetail(character) {
  currentCharacterData = character;
  renderCharacterHero(character);
  renderCharacterOverview(character);
  renderCharacterBio(character);
  renderCharacterTeams(character);
  renderCharacterQuotes(character);
}

function showCharacterNotFound() {
  document.getElementById('character-detail-loading').innerHTML = `
    <div class="detail-loading-card">
      <h2 style="font-size:1.2rem;font-weight:800;margin:0">Personnage introuvable</h2>
      <p style="margin:0;color:var(--pk-text-muted)">La fiche demandee n'a pas pu etre chargee.</p>
      <a href="/personnages" class="filter-btn" style="text-decoration:none">Retour au catalogue</a>
    </div>
  `;
}

function loadCharacterDetail(slug) {
  fetch(`/api/characters/${encodeURIComponent(slug)}`)
    .then(response => {
      if (!response.ok) throw new Error('not found');
      return response.json();
    })
    .then(data => {
      renderCharacterDetail(data);
      document.getElementById('character-detail-loading').style.display = 'none';
      document.getElementById('character-detail-page').style.display = '';
      document.title = `DKmon - ${data.display_name || data.name}`;
    })
    .catch(error => {
      console.error('loadCharacterDetail error:', error);
      showCharacterNotFound();
    });
}

function setCharacterTeamFilter(filterName) {
  activeCharacterTeamFilter = filterName;
  if (currentCharacterData) {
    renderCharacterTeams(currentCharacterData);
  }
}

document.addEventListener('DOMContentLoaded', initCharacterTabs);

window.loadCharacterDetail = loadCharacterDetail;
window.setCharacterTeamFilter = setCharacterTeamFilter;
