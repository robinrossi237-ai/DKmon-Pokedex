/* DKmon — site vitrine : interactions, Pokémon du jour et mini Pokédex (données PokeAPI). */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const REPO = 'robinrossi237-ai/DKmon-Pokedex';
  const ASSET = 'DKmon-Setup.exe';
  const API = 'https://pokeapi.co/api/v2';
  const ART = (id, shiny) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${shiny ? 'shiny/' : ''}${id}.png`;
  const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const TYPES = {
    normal: 'Normal', fire: 'Feu', water: 'Eau', electric: 'Électrik', grass: 'Plante', ice: 'Glace',
    fighting: 'Combat', poison: 'Poison', ground: 'Sol', flying: 'Vol', psychic: 'Psy', bug: 'Insecte',
    rock: 'Roche', ghost: 'Spectre', dragon: 'Dragon', dark: 'Ténèbres', steel: 'Acier', fairy: 'Fée',
  };
  const TYPE_GLOW = {
    normal: '#c9c9a8', fire: '#ff8a3d', water: '#5b9bff', electric: '#ffd23d', grass: '#6fd35b', ice: '#7fe6e6',
    fighting: '#ff5a62', poison: '#c56ae0', ground: '#f0bb5a', flying: '#a9b8ff', psychic: '#ff7aa6', bug: '#b8cc33',
    rock: '#d6c27a', ghost: '#8a73d6', dragon: '#8a6bff', dark: '#8a7466', steel: '#b9c6d6', fairy: '#ffa6e8',
  };
  const STATS = { hp: 'PV', attack: 'Attaque', defense: 'Défense', 'special-attack': 'Att. Spé.', 'special-defense': 'Déf. Spé.', speed: 'Vitesse' };
  const GENS = [[1, 'Kanto'], [2, 'Johto'], [3, 'Hoenn'], [4, 'Sinnoh'], [5, 'Unys'], [6, 'Kalos'], [7, 'Alola'], [8, 'Galar'], [9, 'Paldea']];

  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (id) => '#' + String(id).padStart(4, '0');
  const fr = (n) => n.toLocaleString('fr-FR');
  const typeChip = (t) => `<span class="type t-${t}">${TYPES[t] || t}</span>`;
  const norm = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();

  /* ---------------- Thème ---------------- */
  $('#btn-theme').addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('dk-site-theme', next); } catch (e) { /* navigation privée */ }
  });

  /* ---------------- En-tête ---------------- */
  const hd = $('#hd');
  const onScroll = () => hd.classList.toggle('is-solid', scrollY > 20);
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  const burger = $('#btn-menu');
  burger.addEventListener('click', () => {
    const open = hd.classList.toggle('is-menu');
    burger.setAttribute('aria-expanded', String(open));
  });
  $$('.hd__nav a').forEach((a) => a.addEventListener('click', () => { hd.classList.remove('is-menu'); burger.setAttribute('aria-expanded', 'false'); }));

  const navLinks = new Map($$('.hd__nav a:not(.hd__nav-dl)').map((a) => [a.getAttribute('href').slice(1), a]));
  const spy = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      navLinks.forEach((a, id) => a.classList.toggle('is-on', id === e.target.id));
    });
  }, { rootMargin: '-45% 0px -50% 0px' });
  $$('main > section[id]').forEach((s) => spy.observe(s));

  /* ---------------- Révélations au scroll ---------------- */
  const reveal = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-in');
      reveal.unobserve(e.target);
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
  const watchReveal = (root = document) => {
    const groups = new Map();
    $$('.rv:not(.is-in)', root).forEach((el) => {
      const p = el.parentElement;
      const i = groups.get(p) || 0;
      groups.set(p, i + 1);
      el.style.setProperty('--d', `${Math.min(i, 6) * 0.07}s`);
      reveal.observe(el);
    });
  };
  watchReveal();

  /* ---------------- Compteurs ---------------- */
  const counter = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      counter.unobserve(e.target);
      const end = Number(e.target.dataset.count);
      if (REDUCED) return;
      const t0 = performance.now();
      const tick = (t) => {
        const k = Math.min(1, (t - t0) / 1400);
        e.target.textContent = fr(Math.round(end * (1 - Math.pow(1 - k, 3))));
        if (k < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }, { threshold: 0.6 });
  $$('[data-count]').forEach((el) => counter.observe(el));

  /* ---------------- Pokémon du hero ---------------- */
  const HERO = [[25, 'electric'], [6, 'fire'], [150, 'psychic'], [448, 'fighting'], [384, 'dragon'], [94, 'ghost'], [133, 'normal'], [249, 'psychic'], [658, 'water'], [778, 'ghost']];
  const heroMon = $('#hero-mon');
  const heroChip = $('.chip-float--a');
  let heroI = 0;
  if (!REDUCED) {
    setInterval(() => {
      if (document.hidden) return;
      heroI = (heroI + 1) % HERO.length;
      const [id, t] = HERO[heroI];
      const img = new Image();
      img.onload = () => {
        heroMon.style.opacity = '0';
        setTimeout(() => {
          heroMon.src = img.src;
          heroChip.className = `chip-float chip-float--a t-${t}`;
          heroChip.textContent = TYPES[t];
          heroMon.style.opacity = '1';
        }, 450);
      };
      img.src = ART(id);
    }, 4500);
  }

  /* ---------------- Galerie ---------------- */
  (() => {
    const tabs = $$('#gal [role="tab"]');
    const stage = $('.gal__stage');
    const cap = $('#gal-cap');
    const prog = $('.gal__prog');
    const MS = 6000;
    let i = 0;
    let timer = null;
    const imgs = new Map([['accueil', $('.gal__img', stage)]]);
    const show = (k, user) => {
      i = k;
      const name = tabs[k].dataset.shot;
      tabs.forEach((t, j) => t.setAttribute('aria-selected', String(j === k)));
      let img = imgs.get(name);
      if (!img) {
        img = new Image();
        img.className = 'gal__img';
        img.alt = `Capture : ${tabs[k].textContent} de DKmon`;
        img.width = 1280; img.height = 672;
        img.src = `img/${name}.webp`;
        stage.appendChild(img);
        imgs.set(name, img);
      }
      requestAnimationFrame(() => imgs.forEach((el, n) => el.classList.toggle('is-on', n === name)));
      cap.textContent = tabs[k].dataset.cap;
      if (user) stop();
      else run();
    };
    const run = () => {
      if (REDUCED) return;
      clearTimeout(timer);
      prog.classList.remove('is-run'); void prog.offsetWidth; prog.classList.add('is-run');
      prog.style.setProperty('--gal-ms', `${MS}ms`);
      timer = setTimeout(() => show((i + 1) % tabs.length), MS);
    };
    const stop = () => { clearTimeout(timer); prog.classList.remove('is-run'); };
    tabs.forEach((t, k) => t.addEventListener('click', () => show(k, true)));
    $('#gal').addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      const k = (i + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length;
      show(k, true); tabs[k].focus();
    });
    const vis = new IntersectionObserver(([e]) => (e.isIntersecting ? run() : stop()), { threshold: 0.4 });
    vis.observe($('#gal'));
  })();

  /* ---------------- Données PokeAPI ---------------- */
  const cache = new Map();
  const getJSON = (url) => {
    if (!cache.has(url)) {
      cache.set(url, fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
        .catch((err) => { cache.delete(url); throw err; }));
    }
    return cache.get(url);
  };
  const clean = (s) => (s || '').replace(/[\f\n\r\u00ad]+/g, ' ').replace(/\s+/g, ' ').trim();
  async function loadMon(id) {
    const [p, s] = await Promise.all([getJSON(`${API}/pokemon/${id}`), getJSON(`${API}/pokemon-species/${id}`)]);
    const frName = (s.names.find((n) => n.language.name === 'fr') || {}).name || p.name;
    const genus = (s.genera.find((g) => g.language.name === 'fr') || {}).genus || '';
    const flav = s.flavor_text_entries.filter((f) => f.language.name === 'fr');
    return {
      id, name: frName, genus,
      flavor: clean((flav[flav.length - 1] || {}).flavor_text),
      types: p.types.sort((a, b) => a.slot - b.slot).map((t) => t.type.name),
      height: p.height / 10, weight: p.weight / 10,
      stats: p.stats.map((x) => [x.stat.name, x.base_stat]),
      cry: (p.cries && (p.cries.latest || p.cries.legacy)) || '',
      gen: Number((s.generation.url.match(/(\d+)\/?$/) || [])[1] || 0),
      legendary: s.is_legendary, mythical: s.is_mythical,
    };
  }
  const playCry = (url) => { if (!url) return; const a = new Audio(url); a.volume = 0.45; a.play().catch(() => {}); };

  /* ---------------- Pokémon du jour (même tirage que l'appli) ----------------
     L'appli fait random.Random(date.toordinal()).randint(1, 898) en Python :
     on reproduit ici Mersenne Twister et le tirage de CPython. */
  function pyRandint1To898(seed) {
    const N = 624; const mt = new Uint32Array(N); let mti;
    const initGenrand = (s) => {
      mt[0] = s >>> 0;
      for (mti = 1; mti < N; mti++) { const p = mt[mti - 1] ^ (mt[mti - 1] >>> 30); mt[mti] = (Math.imul(1812433253, p) + mti) >>> 0; }
    };
    const key = []; let a = Math.abs(seed);
    do { key.push(a % 4294967296); a = Math.floor(a / 4294967296); } while (a > 0);
    initGenrand(19650218);
    let i = 1; let j = 0;
    for (let k = Math.max(N, key.length); k; k--) {
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = ((mt[i] ^ Math.imul(p, 1664525)) + key[j] + j) >>> 0;
      i++; j++;
      if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
      if (j >= key.length) j = 0;
    }
    for (let k = N - 1; k; k--) {
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = ((mt[i] ^ Math.imul(p, 1566083941)) - i) >>> 0;
      i++;
      if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
    }
    mt[0] = 0x80000000; mti = N;
    const genrand = () => {
      if (mti >= N) {
        let kk = 0; let y;
        const mag = (v) => (v & 1 ? 0x9908b0df : 0);
        for (; kk < N - 397; kk++) { y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7fffffff); mt[kk] = mt[kk + 397] ^ (y >>> 1) ^ mag(y); }
        for (; kk < N - 1; kk++) { y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7fffffff); mt[kk] = mt[kk - 227] ^ (y >>> 1) ^ mag(y); }
        y = (mt[N - 1] & 0x80000000) | (mt[0] & 0x7fffffff); mt[N - 1] = mt[396] ^ (y >>> 1) ^ mag(y);
        mti = 0;
      }
      let y = mt[mti++];
      y ^= y >>> 11; y ^= (y << 7) & 0x9d2c5680; y ^= (y << 15) & 0xefc60000; y ^= y >>> 18;
      return y >>> 0;
    };
    // _randbelow(898) : 898 tient sur 10 bits -> getrandbits(10) jusqu'à r < 898
    let r;
    do { r = genrand() >>> 22; } while (r >= 898);
    return 1 + r;
  }
  const ordinal = (d) => Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000) + 719163;
  const dailyId = (offset = 0) => { const d = new Date(); d.setDate(d.getDate() + offset); return pyRandint1To898(ordinal(d)); };
  window.__dkDailyId = dailyId; // pour vérification

  async function renderDays() {
    const past = $('#day-past');
    const today = $('#day-today');
    const idT = dailyId(0);
    const idY = dailyId(-1);
    try {
      const [t, y] = await Promise.all([loadMon(idT), loadMon(idY)]);
      today.style.setProperty('--tc', TYPE_GLOW[t.types[0]]);
      today.innerHTML = `
        <span class="day__lbl">Aujourd'hui · ${num(t.id)}</span>
        <div class="day__media"><img src="${ART(t.id)}" alt="${esc(t.name)}" width="250" height="250"></div>
        <h3 class="day__title">${esc(t.name)}</h3>
        <div class="day__types">${t.types.map(typeChip).join(' ')}</div>
        ${t.flavor ? `<p class="day__quote">« ${esc(t.flavor)} »</p>` : ''}
        <div class="day__facts"><span>Génération ${t.gen}</span><span>${fr(t.height)} m</span><span>${fr(t.weight)} kg</span></div>
        <div class="day__actions">
          <button class="btn btn--y" type="button" data-open="${t.id}">Voir la fiche <span class="arr">→</span></button>
          ${t.cry ? '<button class="btn btn--ghost" type="button" data-cry>🔊 Cri</button>' : ''}
        </div>`;
      const cryBtn = $('[data-cry]', today);
      if (cryBtn) cryBtn.addEventListener('click', () => playCry(t.cry));
      past.innerHTML = `
        <span class="day__lbl">Hier</span>
        <span class="day__media"><img src="${ART(y.id)}" alt="" width="170" height="170" loading="lazy"></span>
        <span class="day__name">${esc(y.name)}</span>
        <span class="day__num">${num(y.id)}</span>`;
      past.setAttribute('aria-label', `Voir ${y.name}, le Pokémon d'hier`);
      past.onclick = () => openSheet(y.id);
    } catch (e) {
      today.innerHTML = '<span class="day__lbl">Aujourd\'hui</span><h3 class="day__title">Connexion à PokeAPI impossible</h3><p class="day__quote">Réessaie dans un instant.</p>';
    }
  }
  function countdown() {
    const out = $('#day-count');
    let day = new Date().getDate();
    const tick = () => {
      const now = new Date();
      if (now.getDate() !== day) { day = now.getDate(); renderDays(); }
      const mid = new Date(now); mid.setHours(24, 0, 0, 0);
      const s = Math.max(0, Math.floor((mid - now) / 1000));
      out.textContent = [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map((n) => String(n).padStart(2, '0')).join(':');
    };
    tick(); setInterval(tick, 1000);
  }
  // Charge le Pokémon du jour quand la section approche
  const dayObs = new IntersectionObserver(([e]) => { if (e.isIntersecting) { dayObs.disconnect(); renderDays(); } }, { rootMargin: '400px' });
  dayObs.observe($('#days'));
  countdown();

  /* ---------------- Mini Pokédex ---------------- */
  let INDEX = [];
  const state = { q: '', gen: 1, type: '', shown: 0 };
  const PAGE = 30;
  const dexEl = $('#dex');
  const moreBtn = $('#dex-more');
  const indexReady = fetch('pokedex.json').then((r) => r.json()).then((rows) => {
    INDEX = rows.map(([id, name, t1, t2, gen, flag]) => ({ id, name, types: t2 ? [t1, t2] : [t1], gen, flag, key: norm(name) }));
    return INDEX;
  });

  const gensEl = $('#dex-gens');
  gensEl.innerHTML = ['<button class="pill" type="button" data-gen="0" aria-pressed="false">Toutes</button>',
    ...GENS.map(([g, r]) => `<button class="pill" type="button" data-gen="${g}" aria-pressed="${g === 1}">${g} · ${r}</button>`)].join('');
  const typesEl = $('#dex-types');
  typesEl.innerHTML = Object.keys(TYPES).map((t) => `<button class="type t-${t}" type="button" data-type="${t}" aria-pressed="false">${TYPES[t]}</button>`).join('');

  const filtered = () => {
    const q = norm(state.q);
    const qn = Number(q.replace('#', ''));
    return INDEX.filter((p) => {
      if (q) {
        if (qn) return String(p.id).startsWith(String(qn));
        return p.key.includes(q);
      }
      return (!state.gen || p.gen === state.gen) && (!state.type || p.types.includes(state.type));
    }).filter((p) => !q || !state.type || p.types.includes(state.type));
  };
  const card = (p, i) => `
    <button class="mon" type="button" data-open="${p.id}" style="animation-delay:${(i % PAGE) * 22}ms" aria-label="${esc(p.name)}, ${num(p.id)}">
      <span class="mon__num">${num(p.id)}</span>
      ${p.flag ? `<span class="mon__fav" title="${p.flag === 2 ? 'Mythique' : 'Légendaire'}">★</span>` : ''}
      <span class="mon__img"><img src="${ART(p.id)}" alt="" loading="lazy" width="112" height="112"></span>
      <span class="mon__name">${esc(p.name)}</span>
      <span class="mon__types">${p.types.map(typeChip).join('')}</span>
    </button>`;
  let current = [];
  function renderDex(reset = true) {
    if (reset) { current = filtered(); state.shown = 0; dexEl.innerHTML = ''; }
    const next = current.slice(state.shown, state.shown + PAGE);
    if (!current.length) dexEl.innerHTML = '<p class="dex-empty">Aucun Pokémon ne correspond. Essaie un autre nom ou numéro.</p>';
    else dexEl.insertAdjacentHTML('beforeend', next.map((p, i) => card(p, state.shown + i)).join(''));
    state.shown += next.length;
    moreBtn.hidden = state.shown >= current.length;
    moreBtn.textContent = `Afficher plus (${current.length - state.shown} restants)`;
    $('#dex-count').textContent = current.length ? `${fr(current.length)} Pokémon` : '';
  }
  let dexStarted = false;
  const startDex = () => { if (dexStarted) return; dexStarted = true; indexReady.then(() => renderDex()); };
  const dexObs = new IntersectionObserver(([e]) => { if (e.isIntersecting) { dexObs.disconnect(); startDex(); } }, { rootMargin: '500px' });
  dexObs.observe(dexEl);

  gensEl.addEventListener('click', (e) => {
    const b = e.target.closest('[data-gen]'); if (!b) return;
    state.gen = Number(b.dataset.gen);
    $$('[data-gen]', gensEl).forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    renderDex();
  });
  typesEl.addEventListener('click', (e) => {
    const b = e.target.closest('[data-type]'); if (!b) return;
    state.type = state.type === b.dataset.type ? '' : b.dataset.type;
    $$('[data-type]', typesEl).forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.type === state.type)));
    renderDex();
  });
  let qTimer;
  $('#dex-q').addEventListener('input', (e) => {
    clearTimeout(qTimer);
    qTimer = setTimeout(() => { state.q = e.target.value; indexReady.then(() => renderDex()); }, 160);
  });
  moreBtn.addEventListener('click', () => renderDex(false));
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-open]');
    if (b) openSheet(Number(b.dataset.open));
  });

  /* ---------------- Fiche ---------------- */
  const sheet = $('#sheet');
  const sheetIn = $('#sheet-in');
  let sheetId = 0;
  async function openSheet(id) {
    sheetId = id;
    const base = INDEX.find((p) => p.id === id);
    sheetIn.innerHTML = `
      <div class="sheet__art"><span class="sheet__ghost">${num(id)}</span><img src="${ART(id)}" alt=""></div>
      <div class="sheet__body"><span class="sheet__num">${num(id)}</span><h2 class="sheet__name" id="sheet-name">${esc(base ? base.name : 'Chargement…')}</h2>
      <span class="sk" style="height:18px;width:50%;margin:10px 0 20px"></span><span class="sk" style="height:160px"></span></div>`;
    if (!sheet.open) { sheet.showModal(); document.body.style.overflow = 'hidden'; }
    let p;
    try { p = await loadMon(id); } catch (e) {
      $('.sheet__body', sheetIn).insertAdjacentHTML('beforeend', '<p>Impossible de charger la fiche (PokeAPI). Réessaie dans un instant.</p>');
      return;
    }
    if (sheetId !== id) return;
    const total = p.stats.reduce((s, [, v]) => s + v, 0);
    const prev = id > 1 ? id - 1 : 1025;
    const next = id < 1025 ? id + 1 : 1;
    sheetIn.innerHTML = `
      <button class="ic-btn sheet__close" type="button" data-close aria-label="Fermer la fiche">
        <svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
      <div class="sheet__art" style="--tc:${TYPE_GLOW[p.types[0]]}">
        <div class="sheet__tools">
          <button class="btn btn--ghost" type="button" data-shiny aria-pressed="false">✦ Chromatique</button>
          ${p.cry ? '<button class="btn btn--ghost" type="button" data-cry>🔊 Cri</button>' : ''}
        </div>
        <span class="sheet__ghost">${num(p.id)}</span>
        <img src="${ART(p.id)}" alt="${esc(p.name)}" width="330" height="330">
      </div>
      <div class="sheet__body">
        <span class="sheet__num">${num(p.id)} · Génération ${p.gen}${p.mythical ? ' · Mythique' : p.legendary ? ' · Légendaire' : ''}</span>
        <h2 class="sheet__name" id="sheet-name">${esc(p.name)}</h2>
        ${p.genus ? `<p class="sheet__genus">${esc(p.genus)}</p>` : ''}
        <div class="sheet__types">${p.types.map(typeChip).join('')}</div>
        ${p.flavor ? `<p class="sheet__flavor">${esc(p.flavor)}</p>` : ''}
        <div class="sheet__facts">
          <div><small>Taille</small><b>${fr(p.height)} m</b></div>
          <div><small>Poids</small><b>${fr(p.weight)} kg</b></div>
          <div><small>Région</small><b>${(GENS.find(([g]) => g === p.gen) || [0, '—'])[1]}</b></div>
        </div>
        <h4>Statistiques de base</h4>
        <div class="bars">
          ${p.stats.map(([k, v]) => `<div class="bar"><span>${STATS[k] || k}</span><b>${v}</b><i><span data-w="${Math.min(100, v / 1.8)}"></span></i></div>`).join('')}
          <div class="bar bar--total"><span>Total</span><b>${total}</b><i><span data-w="${Math.min(100, total / 7.2)}"></span></i></div>
        </div>
        <div class="sheet__cta"><span>Évolutions, talents et attaques : dans l'appli.</span>
          <a class="btn btn--y btn--sm" href="#telecharger" data-close>Télécharger DKmon</a></div>
        <div class="sheet__nav">
          <button class="btn btn--ghost" type="button" data-open="${prev}">← ${num(prev)}</button>
          <button class="btn btn--ghost" type="button" data-open="${next}">${num(next)} →</button>
        </div>
      </div>`;
    requestAnimationFrame(() => requestAnimationFrame(() => $$('.bar i span', sheetIn).forEach((s) => { s.style.width = s.dataset.w + '%'; })));
    const img = $('.sheet__art img', sheetIn);
    $('[data-shiny]', sheetIn).addEventListener('click', (e) => {
      const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
      e.currentTarget.setAttribute('aria-pressed', String(on));
      img.style.opacity = '0';
      setTimeout(() => { img.src = ART(p.id, on); img.onload = () => { img.style.opacity = '1'; }; }, 200);
    });
    const cryBtn = $('[data-cry]', sheetIn);
    if (cryBtn) cryBtn.addEventListener('click', () => playCry(p.cry));
  }
  const closeSheet = () => { if (sheet.open) sheet.close(); };
  sheet.addEventListener('close', () => { document.body.style.overflow = ''; sheetId = 0; });
  sheet.addEventListener('click', (e) => { if (e.target === sheet || e.target.closest('[data-close]')) closeSheet(); });
  document.addEventListener('keydown', (e) => {
    if (!sheet.open || !sheetId) return;
    if (e.key === 'ArrowRight') openSheet(sheetId < 1025 ? sheetId + 1 : 1);
    if (e.key === 'ArrowLeft') openSheet(sheetId > 1 ? sheetId - 1 : 1025);
  });

  /* ---------------- Recherche rapide (Ctrl+K) ---------------- */
  const qs = $('#qs');
  const qsIn = $('#qs-q');
  const qsRes = $('#qs-res');
  let qsSel = 0; let qsList = [];
  const openQs = () => { indexReady.then(() => { if (!qs.open) qs.showModal(); qsIn.value = ''; drawQs(); qsIn.focus(); }); };
  const drawQs = () => {
    const q = norm(qsIn.value);
    const qn = Number(q.replace('#', ''));
    qsList = (q ? INDEX.filter((p) => (qn ? String(p.id).startsWith(String(qn)) : p.key.includes(q)))
      .sort((a, b) => (a.key.startsWith(q) ? 0 : 1) - (b.key.startsWith(q) ? 0 : 1) || a.id - b.id)
      : [25, 6, 150, 448, 133, 94, dailyId(0)].map((id) => INDEX.find((p) => p.id === id))).slice(0, 8);
    qsSel = 0;
    qsRes.innerHTML = qsList.length ? qsList.map((p, i) => `<li role="option" aria-selected="${i === 0}" data-i="${i}"><img src="${ART(p.id)}" alt="" loading="lazy">${esc(p.name)}<small>${num(p.id)}</small></li>`).join('')
      : '<li class="qs__empty">Aucun résultat</li>';
  };
  const pickQs = (i) => { const p = qsList[i]; if (!p) return; qs.close(); openSheet(p.id); };
  qsIn.addEventListener('input', drawQs);
  qsIn.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      qsSel = (qsSel + (e.key === 'ArrowDown' ? 1 : qsList.length - 1)) % Math.max(1, qsList.length);
      $$('li', qsRes).forEach((li, i) => li.setAttribute('aria-selected', String(i === qsSel)));
    }
    if (e.key === 'Enter') { e.preventDefault(); pickQs(qsSel); }
  });
  qsRes.addEventListener('click', (e) => { const li = e.target.closest('[data-i]'); if (li) pickQs(Number(li.dataset.i)); });
  qs.addEventListener('click', (e) => { if (e.target === qs) qs.close(); });
  $('#btn-search').addEventListener('click', openQs);
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); if (sheet.open) sheet.close(); openQs(); }
    else if (e.key === '/' && !/input|textarea/i.test(document.activeElement.tagName) && !qs.open && !sheet.open) { e.preventDefault(); openQs(); }
  });

  /* ---------------- Dernière version (GitHub) ---------------- */
  fetch(`https://api.github.com/repos/${REPO}/releases/latest`).then((r) => (r.ok ? r.json() : null)).then((rel) => {
    if (!rel) return;
    const asset = (rel.assets || []).find((a) => a.name === ASSET);
    const v = String(rel.tag_name || '').replace(/^v/, '');
    if (v) $$('[data-version]').forEach((el) => { el.textContent = v; });
    if (asset) $$('[data-size]').forEach((el) => { el.textContent = fr(Math.round(asset.size / 1048576)); });
  }).catch(() => {});
})();
