/* =====================================================================
   DKmon — couche d'interactions de la fiche Pokémon
   Se greffe après renderPokemonDetail (pokemon_detail.js) sans le modifier :
   couleurs du type, radar de stats, cri, étincelles shiny, onglets animés,
   parallax de l'artwork.
   ===================================================================== */
(function () {
  'use strict';

  const reduced = document.documentElement.classList.contains('dk-reduced');
  const $ = (id) => document.getElementById(id);
  const pad = (n) => `#${String(n).padStart(4, '0')}`;

  const STAT_ORDER = [
    ['hp', 'PV'],
    ['attack', 'Attaque'],
    ['defense', 'Défense'],
    ['speed', 'Vitesse'],
    ['special-defense', 'Déf. Spé.'],
    ['special-attack', 'Att. Spé.'],
  ];

  /* ---------- Couleurs du type sur toute la page ---------- */
  function applyTheme(pokemon) {
    const palette = typeof getTypePalette === 'function' ? getTypePalette(pokemon.types || []) : { primaryColor: '#3b4cca', secondaryColor: '#3b4cca' };
    const page = $('detail-page');
    if (!page) return;
    page.style.setProperty('--t1', palette.primaryColor);
    page.style.setProperty('--t2', palette.secondaryColor);
    const num = $('pd-hero-num');
    if (num) num.textContent = pad(pokemon.id || 0);
    const heroBg = $('detail-hero-bg');
    if (heroBg) heroBg.style.background = '';
    const desc = $('detail-description');
    if (desc) desc.style.borderLeftColor = '';
  }

  /* ---------- Libellés précédent / suivant ---------- */
  function labelSteps(pokemon) {
    const prev = $('pd-prev-label');
    const next = $('pd-next-label');
    if (prev) prev.textContent = pad((pokemon.id || 0) - 1);
    if (next) next.textContent = pad((pokemon.id || 0) + 1);
  }

  /* ---------- Radar des statistiques (SVG) ---------- */
  function renderRadar(pokemon) {
    const host = $('pd-radar');
    if (!host) return;
    const byName = {};
    (pokemon.stats || []).forEach((s) => { byName[s.name] = s.value || 0; });

    const size = 320;
    const c = size / 2;
    const r = 112;
    const peak = Math.max(...(pokemon.stats || []).map((s) => s.value || 0), 0);
    const max = Math.max(150, Math.ceil(peak / 25) * 25);
    const n = STAT_ORDER.length;
    const point = (i, ratio) => {
      const a = (Math.PI * 2 * i) / n - Math.PI / 2;
      return [c + Math.cos(a) * r * ratio, c + Math.sin(a) * r * ratio];
    };

    const rings = [0.25, 0.5, 0.75, 1].map((k) =>
      `<polygon class="pd-radar__ring" points="${STAT_ORDER.map((_, i) => point(i, k).join(',')).join(' ')}"></polygon>`
    ).join('');
    const axes = STAT_ORDER.map((_, i) => {
      const [x, y] = point(i, 1);
      return `<line class="pd-radar__axis" x1="${c}" y1="${c}" x2="${x}" y2="${y}"></line>`;
    }).join('');
    const values = STAT_ORDER.map(([key]) => Math.min(1, (byName[key] || 0) / max));
    const shape = values.map((v, i) => point(i, Math.max(v, 0.04)).join(',')).join(' ');
    const dots = values.map((v, i) => {
      const [x, y] = point(i, Math.max(v, 0.04));
      return `<circle class="pd-radar__dot" cx="${x}" cy="${y}" r="4.5" style="--i:${i}"></circle>`;
    }).join('');
    const labels = STAT_ORDER.map(([key, label], i) => {
      const [x, y] = point(i, 1.22);
      const anchor = Math.abs(x - c) < 4 ? 'middle' : (x > c ? 'start' : 'end');
      return `<text class="pd-radar__label" x="${x}" y="${y}" text-anchor="${anchor}" dominant-baseline="middle">${label}<tspan class="pd-radar__val" x="${x}" dy="15">${byName[key] || 0}</tspan></text>`;
    }).join('');

    // Point fort / point faible
    const ranked = STAT_ORDER.map(([key, label]) => ({ label, v: byName[key] || 0 })).sort((a, b) => b.v - a.v);
    const best = ranked[0];
    const worst = ranked[ranked.length - 1];

    host.innerHTML = `
      <svg viewBox="-40 -10 ${size + 80} ${size + 20}" role="img" aria-label="Radar des statistiques">
        <defs>
          <linearGradient id="pd-radar-grad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="var(--t1)" stop-opacity=".75"></stop>
            <stop offset="100%" stop-color="var(--t2)" stop-opacity=".45"></stop>
          </linearGradient>
        </defs>
        ${rings}${axes}
        <polygon class="pd-radar__shape" points="${shape}" fill="url(#pd-radar-grad)"></polygon>
        ${dots}${labels}
      </svg>
      <div class="pd-radar__facts">
        <span><i class="bi bi-arrow-up-circle-fill"></i>Point fort <b>${best.label}</b></span>
        <span><i class="bi bi-arrow-down-circle"></i>Point faible <b>${worst.label}</b></span>
        <span><i class="bi bi-sigma"></i>Total <b>${pokemon.stats_total || 0}</b></span>
      </div>`;

    const svgShape = host.querySelector('.pd-radar__shape');
    if (!reduced && 'IntersectionObserver' in window && svgShape) {
      host.classList.remove('is-in');
      const io = new IntersectionObserver((entries) => {
        if (!entries[0].isIntersecting) return;
        host.classList.add('is-in');
        io.disconnect();
      }, { threshold: 0.3 });
      io.observe(host);
    } else {
      host.classList.add('is-in');
    }
  }

  /* ---------- Cri du Pokémon ---------- */
  let cryAudio = null;
  function setupCry(pokemon) {
    const btn = $('pd-cry-btn');
    if (!btn) return;
    // Cri local uniquement (téléchargé par scripts/sync_offline_data.py)
    const url = pokemon.cry || '';
    if (!url) { btn.style.display = 'none'; return; }
    btn.style.display = '';
    btn.onclick = () => {
      try {
        if (!cryAudio || cryAudio.dataset.src !== url) {
          cryAudio = new Audio(url);
          cryAudio.dataset.src = url;
          cryAudio.volume = 0.45;
          cryAudio.addEventListener('error', () => { btn.style.display = 'none'; }, { once: true });
          cryAudio.addEventListener('ended', () => btn.classList.remove('is-playing'));
        }
        cryAudio.currentTime = 0;
        btn.classList.add('is-playing');
        const playing = cryAudio.play();
        if (playing && playing.catch) playing.catch(() => btn.classList.remove('is-playing'));
        const shell = $('pd-artwork-shell');
        if (shell && !reduced) { shell.classList.remove('is-shouting'); void shell.offsetWidth; shell.classList.add('is-shouting'); }
      } catch (e) {
        btn.style.display = 'none';
      }
    };
  }

  /* ---------- Étincelles shiny ---------- */
  function burstSparkles() {
    const host = $('pd-sparkles');
    if (!host || reduced) return;
    host.innerHTML = '';
    for (let i = 0; i < 16; i += 1) {
      const s = document.createElement('i');
      const angle = (Math.PI * 2 * i) / 16 + Math.random() * 0.4;
      const dist = 90 + Math.random() * 110;
      s.style.setProperty('--x', `${Math.cos(angle) * dist}px`);
      s.style.setProperty('--y', `${Math.sin(angle) * dist}px`);
      s.style.setProperty('--d', `${Math.random() * 0.15}s`);
      s.style.setProperty('--s', `${0.6 + Math.random() * 0.9}`);
      host.appendChild(s);
    }
    host.classList.remove('is-on'); void host.offsetWidth; host.classList.add('is-on');
  }
  function bindShiny() {
    const btn = $('shiny-btn');
    if (!btn || btn.dataset.pdBound) return;
    btn.dataset.pdBound = '1';
    btn.addEventListener('click', () => {
      document.getElementById('detail-page')?.classList.toggle('is-shiny', btn.classList.contains('active'));
      if (btn.classList.contains('active')) burstSparkles();
    });
  }

  /* ---------- Transition de l'artwork ---------- */
  function bindArtworkFade() {
    const img = $('pokemon-artwork');
    if (!img || img.dataset.pdBound) return;
    img.dataset.pdBound = '1';
    img.addEventListener('load', () => {
      img.classList.remove('is-swapping');
      img.classList.add('is-ready');
    });
    const observer = new MutationObserver(() => img.classList.add('is-swapping'));
    observer.observe(img, { attributes: true, attributeFilter: ['src'] });
  }

  /* ---------- Parallax de l'artwork ---------- */
  function bindParallax() {
    const hero = document.querySelector('.pd-hero');
    const shell = $('pd-artwork-shell');
    if (!hero || !shell || reduced || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    hero.addEventListener('pointermove', (e) => {
      const r = hero.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      shell.style.setProperty('--px', `${x * 22}px`);
      shell.style.setProperty('--py', `${y * 16}px`);
      shell.style.setProperty('--rot', `${x * 6}deg`);
    });
    hero.addEventListener('pointerleave', () => {
      ['--px', '--py'].forEach((p) => shell.style.setProperty(p, '0px'));
      shell.style.setProperty('--rot', '0deg');
    });
  }

  /* ---------- Onglets : indicateur glissant ---------- */
  function syncInk() {
    const tabs = document.querySelector('.pd-tabs');
    const ink = document.querySelector('.pd-tabs__ink');
    const active = tabs && tabs.querySelector('.tab-btn.active');
    if (!ink || !active) return;
    ink.style.width = `${active.offsetWidth}px`;
    ink.style.transform = `translateX(${active.offsetLeft}px)`;
  }
  function bindTabs() {
    const tabs = document.querySelector('.pd-tabs');
    if (!tabs || tabs.dataset.pdBound) return;
    tabs.dataset.pdBound = '1';
    tabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.tab-btn');
      if (!btn) return;
      requestAnimationFrame(syncInk);
      btn.scrollIntoView({ block: 'nearest', inline: 'center', behavior: reduced ? 'auto' : 'smooth' });
      const panel = document.getElementById(`tab-${btn.dataset.tab}`);
      if (panel && !reduced) { panel.classList.remove('pd-panel-in'); void panel.offsetWidth; panel.classList.add('pd-panel-in'); }
      // L'onglet ouvert est gardé dans l'adresse (#capacites, #evolution…) pour pouvoir le partager
      try { history.replaceState(null, '', btn.dataset.tab === 'stats' ? location.pathname + location.search : '#' + btn.dataset.tab); } catch (err) {}
      if (btn.dataset.tab === 'stats') renderRadar(window.__pdPokemon || {});
    });
    window.addEventListener('resize', syncInk);
  }

  /* ---------- Raccourcis clavier ← → ---------- */
  function bindKeys() {
    document.addEventListener('keydown', (e) => {
      const tag = (e.target.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (e.key === 'ArrowLeft') { const a = $('detail-prev-link'); if (a && a.style.display !== 'none') a.click(); }
      if (e.key === 'ArrowRight') { const a = $('detail-next-link'); if (a && a.style.display !== 'none') a.click(); }
    });
  }

  /* ---------- Greffe sur le rendu existant ---------- */
  if (typeof window.renderPokemonDetail === 'function') {
    const original = window.renderPokemonDetail;
    window.renderPokemonDetail = function (pokemon) {
      original(pokemon);
      window.__pdPokemon = pokemon;
      try {
        applyTheme(pokemon);
        labelSteps(pokemon);
        setupCry(pokemon);
        if (window.DKFav) window.DKFav.mountDetail(pokemon);
        bindShiny();
        bindArtworkFade();
        bindParallax();
        bindTabs();
        // le rendu est fait alors que la page est encore masquée : on attend son affichage
        setTimeout(() => {
          renderRadar(pokemon);
          // Ouverture directe d'un onglet depuis l'adresse (ex. /pokemon/eevee#evolution)
          const wanted = (location.hash || '').slice(1);
          const btn = wanted && document.querySelector(`.pd-tabs .tab-btn[data-tab="${CSS.escape(wanted)}"]`);
          if (btn && !btn.classList.contains('active')) btn.click();
          syncInk();
        }, 60);
      } catch (error) {
        console.error('pokemon_detail_ui error:', error);
      }
    };
  }
  bindKeys();
})();
