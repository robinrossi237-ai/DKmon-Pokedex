/* =====================================================================
   DKmon — défi du jour, séries et badges (hub des mini-jeux)
   Tout est stocké dans le navigateur (localStorage), sans compte.
   ===================================================================== */
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const read = (key, fallback) => { try { const v = JSON.parse(localStorage.getItem(key)); return v ?? fallback; } catch (e) { return fallback; } };
  const write = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* stockage indisponible */ } };
  const num = (key) => parseInt(localStorage.getItem(key) || '0', 10) || 0;

  /* ---------- Historique du défi du jour ---------- */
  const DAILY_KEY = 'dk_daily';
  const daily = () => read(DAILY_KEY, {});
  function saveDay(date, entry) {
    const all = daily();
    all[date] = entry;
    const keys = Object.keys(all).sort();
    while (keys.length > 400) delete all[keys.shift()];
    write(DAILY_KEY, all);
  }

  const dayOffset = (iso, delta) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + delta); return d.toISOString().slice(0, 10); };

  function streaks(today) {
    const all = daily();
    const won = (d) => all[d] && all[d].status === 'won';
    // Série en cours : jusqu'à aujourd'hui, ou hier si le défi du jour n'est pas encore gagné
    let cursor = won(today) ? today : dayOffset(today, -1);
    let current = 0;
    while (won(cursor)) { current += 1; cursor = dayOffset(cursor, -1); }
    let best = 0, run = 0, prev = null;
    Object.keys(all).sort().forEach((d) => {
      if (!won(d)) { run = 0; prev = d; return; }
      run = prev && dayOffset(prev, 1) === d && won(prev) ? run + 1 : 1;
      best = Math.max(best, run);
      prev = d;
    });
    const wins = Object.values(all).filter((e) => e.status === 'won');
    return { current, best: Math.max(best, current), wins: wins.length, perfect: wins.some((e) => e.attempts === 1) };
  }

  /* ---------- Badges ---------- */
  function stats(today) {
    const s = streaks(today);
    const achievements = read('dk_achievements', []);
    return {
      ...s,
      quiz: num('dk_best_quiz'),
      guess: num('dk_best_guess'),
      battles: num('dk_battle_wins'),
      favorites: Object.keys(read('dk-favorites', {}) || {}).length,
      teams: (read('dk_saved_teams', []) || []).length,
      achievements,
    };
  }

  const BADGES = [
    { id: 'first_daily', icon: 'bi-calendar-check', name: 'Premier défi', desc: 'Réussir un défi du jour', value: (s) => s.wins, goal: 1 },
    { id: 'perfect_daily', icon: 'bi-eye', name: 'Coup d\'œil', desc: 'Trouver le Pokémon du jour du premier coup', value: (s) => (s.perfect ? 1 : 0), goal: 1 },
    { id: 'streak_3', icon: 'bi-fire', name: 'En forme', desc: '3 jours de série', value: (s) => s.best, goal: 3 },
    { id: 'streak_7', icon: 'bi-fire', name: 'Une semaine', desc: '7 jours de série', value: (s) => s.best, goal: 7 },
    { id: 'streak_30', icon: 'bi-lightning-charge-fill', name: 'Inarrêtable', desc: '30 jours de série', value: (s) => s.best, goal: 30 },
    { id: 'daily_10', icon: 'bi-trophy', name: 'Habitué', desc: 'Réussir 10 défis du jour', value: (s) => s.wins, goal: 10 },
    { id: 'quiz_7', icon: 'bi-mortarboard', name: 'Bon élève', desc: 'Faire 7/10 au PokéQuiz', value: (s) => s.quiz, goal: 7 },
    { id: 'quiz_10', icon: 'bi-award', name: 'Quiz Master', desc: 'Faire un sans-faute au PokéQuiz', value: (s) => (s.achievements.includes('quiz_10') ? 10 : s.quiz), goal: 10 },
    { id: 'guess_5', icon: 'bi-search', name: 'Détective', desc: 'Score de 5 à « Quel est ce Pokémon ? »', value: (s) => (s.achievements.includes('guess_5') ? 5 : s.guess), goal: 5 },
    { id: 'battle_1', icon: 'bi-lightning', name: 'Premier combat', desc: 'Vaincre un boss légendaire', value: (s) => s.battles, goal: 1 },
    { id: 'battle_10', icon: 'bi-shield-fill-check', name: 'Champion', desc: 'Vaincre 10 boss légendaires', value: (s) => s.battles, goal: 10 },
    { id: 'hunter', icon: 'bi-crown', name: 'Chasseur de légendes', desc: 'Débloquer un légendaire en mode Hunter', value: (s) => (s.achievements.includes('hunter') ? 1 : 0), goal: 1 },
    { id: 'collector', icon: 'bi-heart-fill', name: 'Collectionneur', desc: 'Avoir 10 Pokémon en favoris', value: (s) => s.favorites, goal: 10 },
    { id: 'strategist', icon: 'bi-people-fill', name: 'Stratège', desc: 'Sauvegarder une équipe dans le Team Builder', value: (s) => s.teams, goal: 1 },
  ];

  let toastTimer = null;
  function toast(html) {
    let el = $('pg-toast');
    if (!el) { el = document.createElement('div'); el.id = 'pg-toast'; el.className = 'dk-toast'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
    el.innerHTML = html;
    el.classList.remove('is-on'); void el.offsetWidth; el.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-on'), 3600);
  }

  function renderProgress(today) {
    const s = stats(today);
    const unlocked = BADGES.filter((b) => b.value(s) >= b.goal);

    if ($('hero-streak')) $('hero-streak').textContent = s.current;
    if ($('hero-badges')) $('hero-badges').textContent = unlocked.length;

    const statsEl = $('pg-stats');
    if (statsEl) {
      statsEl.innerHTML = [
        ['bi-fire', 'Série en cours', `${s.current} j`, 'is-hot'],
        ['bi-graph-up-arrow', 'Meilleure série', `${s.best} j`, ''],
        ['bi-calendar-check', 'Défis réussis', s.wins, ''],
        ['bi-mortarboard', 'Meilleur PokéQuiz', s.quiz ? `${s.quiz}/10` : '—', ''],
        ['bi-search', 'Meilleur score Guess', s.guess || '—', ''],
        ['bi-lightning', 'Boss vaincus', s.battles, ''],
      ].map(([icon, label, value, cls]) => `<div class="pg-stat ${cls}"><i class="bi ${icon}"></i><strong>${esc(value)}</strong><span>${label}</span></div>`).join('');
    }

    const badgesEl = $('pg-badges');
    if (badgesEl) {
      badgesEl.innerHTML = `<div class="pg-badges__head"><strong>${unlocked.length}</strong> / ${BADGES.length} badges débloqués<i class="pg-badges__bar"><em style="--w:${(unlocked.length / BADGES.length) * 100}%"></em></i></div>`
        + BADGES.map((b) => {
          const v = Math.min(b.value(s), b.goal);
          const on = v >= b.goal;
          return `<div class="pg-badge${on ? ' is-on' : ''}" title="${esc(b.desc)}">
            <span class="pg-badge__icon"><i class="bi ${on ? b.icon : 'bi-lock-fill'}"></i></span>
            <strong>${esc(b.name)}</strong>
            <span class="pg-badge__desc">${esc(b.desc)}</span>
            ${on ? '<span class="pg-badge__done"><i class="bi bi-check2"></i> Débloqué</span>'
              : `<span class="pg-badge__prog"><i><em style="--w:${(v / b.goal) * 100}%"></em></i>${v}/${b.goal}</span>`}
          </div>`;
        }).join('');
    }

    // Notification des badges débloqués depuis la dernière visite
    const seen = read('dk_badges_seen', []);
    const fresh = unlocked.filter((b) => !seen.includes(b.id));
    if (fresh.length) {
      toast(`<i class="bi bi-award-fill"></i><span>Badge débloqué : <b>${esc(fresh.map((b) => b.name).join(', '))}</b></span>`);
      write('dk_badges_seen', unlocked.map((b) => b.id));
    }
  }

  /* ---------- Défi du jour ---------- */
  let challenge = null;

  function renderDaily(entry) {
    const max = challenge.max_attempts;
    const used = entry.attempts || 0;
    const finished = entry.status === 'won' || entry.status === 'lost';
    $('dc-date').textContent = new Date(challenge.date + 'T12:00:00').toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
    $('dc-tries-left').textContent = finished ? 'Défi terminé pour aujourd\'hui' : `${max - used} essai${max - used > 1 ? 's' : ''} restant${max - used > 1 ? 's' : ''}`;

    $('dc-attempts').innerHTML = Array.from({ length: max }, (_, i) => {
      const guess = (entry.guesses || [])[i];
      const won = entry.status === 'won' && i === used - 1;
      const cls = guess ? (won ? 'is-win' : 'is-miss') : (i === used && !finished ? 'is-next' : '');
      return `<span class="dc-try ${cls}">${guess ? esc(guess) : i + 1}</span>`;
    }).join('');

    $('dc-hints').innerHTML = (entry.hints || challenge.hints || []).map((h) => `<div class="dc-hint"><i class="bi ${h.icon}"></i><span>${esc(h.label)}</span><strong>${esc(h.value)}</strong></div>`).join('');

    const img = $('dc-img');
    img.classList.toggle('is-hidden', !finished);
    img.classList.toggle('is-revealed', finished);
    $('dc-qmark').hidden = finished;
    $('dc-form').hidden = finished;

    const result = $('dc-result');
    if (finished && entry.answer) {
      const a = entry.answer;
      result.hidden = false;
      result.className = `dc-result ${entry.status === 'won' ? 'is-win' : 'is-lost'}`;
      result.innerHTML = `
        <div class="dc-result__title">${entry.status === 'won' ? `<i class="bi bi-trophy-fill"></i> Bravo, trouvé en ${used} essai${used > 1 ? 's' : ''} !` : '<i class="bi bi-emoji-frown"></i> Raté pour aujourd\'hui…'}</div>
        <p>C'était <a href="${esc(a.link)}"><b>${esc(a.display_name)}</b></a> (#${String(a.id).padStart(4, '0')}).</p>
        <p class="dc-result__next">Nouveau défi demain. Reviens pour garder ta série !</p>`;
    } else {
      result.hidden = true;
    }
  }

  function bindAutocomplete() {
    const input = $('dc-guess');
    const box = $('dc-auto');
    let timer = null;
    const hide = () => { box.style.display = 'none'; box.innerHTML = ''; };
    input.addEventListener('input', () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) { hide(); return; }
      timer = setTimeout(async () => {
        const results = await fetch(`/api/search?q=${encodeURIComponent(q)}`).then((r) => (r.ok ? r.json() : [])).catch(() => []);
        const list = (Array.isArray(results) ? results : []).filter((r) => (r.entity || 'pokemon') !== 'character').slice(0, 6);
        if (!list.length) { hide(); return; }
        // Pas d'image dans les suggestions : elle donnerait la réponse
        box.innerHTML = list.map((r) => `<div class="autocomplete-item" data-value="${esc(r.display_name || r.name)}"><div class="autocomplete-copy"><span class="autocomplete-title">${esc(r.display_name || r.name)}</span></div></div>`).join('');
        box.style.display = 'block';
      }, 180);
    });
    box.addEventListener('mousedown', (e) => {
      const item = e.target.closest('[data-value]');
      if (!item) return;
      e.preventDefault();
      input.value = item.dataset.value;
      hide();
    });
    input.addEventListener('blur', () => setTimeout(hide, 150));
  }

  async function submitGuess(e) {
    e.preventDefault();
    const input = $('dc-guess');
    const guess = input.value.trim();
    if (!guess || !challenge) return;
    const entry = daily()[challenge.date] || { status: 'playing', attempts: 0, guesses: [] };
    if (entry.status === 'won' || entry.status === 'lost') return;
    $('dc-submit').disabled = true;
    try {
      const res = await fetch('/api/daily-challenge/guess', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ guess, attempt: entry.attempts + 1 }),
      }).then((r) => r.json());
      entry.attempts = res.attempt;
      entry.guesses = [...(entry.guesses || []), guess];
      entry.hints = res.hints;
      if (res.finished) { entry.status = res.correct ? 'won' : 'lost'; entry.answer = res.answer; }
      saveDay(challenge.date, entry);
      input.value = '';
      if (!res.correct && !res.finished) {
        const form = $('dc-form');
        form.classList.remove('is-shake'); void form.offsetWidth; form.classList.add('is-shake');
      }
      renderDaily(entry);
      renderProgress(challenge.date);
    } catch (err) {
      toast('<i class="bi bi-exclamation-circle-fill"></i><span>Impossible de vérifier la réponse.</span>');
    } finally {
      $('dc-submit').disabled = false;
    }
  }

  async function initDaily() {
    if (!$('daily')) return;
    const todayGuess = new Date().toISOString().slice(0, 10);
    const stored = daily()[todayGuess];
    try {
      challenge = await fetch(`/api/daily-challenge?attempts=${stored ? stored.attempts || 0 : 0}`).then((r) => r.json());
    } catch (e) { return; }
    if (!challenge || !challenge.date) return;
    $('dc-img').src = challenge.image;
    const entry = daily()[challenge.date] || { status: 'playing', attempts: 0, guesses: [], hints: challenge.hints };
    renderDaily(entry);
    bindAutocomplete();
    $('dc-form').addEventListener('submit', submitGuess);
    renderProgress(challenge.date);
  }

  document.addEventListener('DOMContentLoaded', () => {
    renderProgress(new Date().toISOString().slice(0, 10));
    initDaily();
  });
})();
