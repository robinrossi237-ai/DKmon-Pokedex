/* =====================================================================
   DKmon — Favoris (stockés dans le navigateur, sans compte)
   - Ajoute un bouton ❤ sur toutes les cartes Pokémon (même chargées plus tard)
   - Compteur dans le header, notification, synchro entre onglets
   - API : window.DKFav.{all, has, toggle, add, remove, clear, mountDetail, onChange}
   ===================================================================== */
(function () {
  'use strict';

  const KEY = 'dk-favorites';
  const listeners = new Set();
  let memory = {};

  /* ---------- Stockage ---------- */
  function read() {
    try {
      const raw = localStorage.getItem(KEY);
      const parsed = raw ? JSON.parse(raw) : {};
      memory = parsed && typeof parsed === 'object' ? parsed : {};
    } catch (e) { /* stockage indisponible : on garde la mémoire */ }
    return memory;
  }
  function write(data) {
    memory = data;
    try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (e) { /* ignore */ }
    emit();
  }
  function emit() {
    syncUi();
    listeners.forEach((fn) => { try { fn(all()); } catch (e) { console.error(e); } });
  }

  function all() {
    return Object.values(read()).sort((a, b) => (b.added_at || 0) - (a.added_at || 0));
  }
  function has(name) { return Boolean(read()[String(name || '').toLowerCase()]); }
  function add(entry) {
    const name = String(entry && entry.name || '').toLowerCase();
    if (!name) return false;
    const data = read();
    data[name] = { ...entry, name, added_at: Date.now() };
    write(data);
    return true;
  }
  function remove(name) {
    const data = read();
    delete data[String(name || '').toLowerCase()];
    write(data);
  }
  function toggle(entry) {
    if (has(entry.name)) { remove(entry.name); return false; }
    add(entry); return true;
  }
  function clear() { write({}); }

  /* ---------- Extraction des infos d'une carte ---------- */
  function entryFromCard(card) {
    const href = card.getAttribute('href') || '';
    const match = href.match(/^\/pokemon\/([^/?#]+)/);
    if (!match) return null;
    const name = decodeURIComponent(match[1]).toLowerCase();
    const img = card.querySelector('img.pokemon-image, img.legendary-card-image, img.pokemon-sprite, img');
    const label = card.querySelector('.pokemon-name, .legendary-card-name');
    const num = card.querySelector('.pokemon-number');
    const types = Array.from(card.querySelectorAll('.type-badge'))
      .map((b) => (Array.from(b.classList).find((c) => c.startsWith('type-') && c !== 'type-badge') || '').slice(5))
      .filter(Boolean);
    const idMatch = num ? num.textContent.match(/\d+/) : null;
    return {
      name,
      display_name: label ? label.textContent.trim() : name,
      image: img ? img.getAttribute('src') : '',
      id: idMatch ? parseInt(idMatch[0], 10) : null,
      types: Array.from(new Set(types)).slice(0, 2),
    };
  }

  /* ---------- Boutons ❤ ---------- */
  const CARD_SELECTOR = 'a.pokemon-card[href^="/pokemon/"], a.legendary-slide-card[href^="/pokemon/"]';

  function heartMarkup(active) {
    return `<i class="bi ${active ? 'bi-heart-fill' : 'bi-heart'}"></i>`;
  }

  function enhance(root) {
    const scope = root && root.querySelectorAll ? root : document;
    const cards = scope.matches && scope.matches(CARD_SELECTOR) ? [scope] : Array.from(scope.querySelectorAll(CARD_SELECTOR));
    cards.forEach((card) => {
      if (card.querySelector(':scope > .dk-fav')) return;
      const entry = entryFromCard(card);
      if (!entry) return;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'dk-fav';
      btn.dataset.fav = entry.name;
      const on = has(entry.name);
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.setAttribute('aria-label', `${on ? 'Retirer' : 'Ajouter'} ${entry.display_name} des favoris`);
      btn.innerHTML = heartMarkup(on);
      card.appendChild(btn);
    });
  }

  function syncUi() {
    const data = read();
    document.querySelectorAll('[data-fav]').forEach((btn) => {
      const on = Boolean(data[btn.dataset.fav]);
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      const icon = btn.querySelector('i');
      if (icon) icon.className = `bi ${on ? 'bi-heart-fill' : 'bi-heart'}`;
      const label = btn.querySelector('[data-fav-label]');
      if (label) label.textContent = on ? 'Favori' : 'Ajouter aux favoris';
    });
    const count = Object.keys(data).length;
    document.querySelectorAll('[data-fav-count]').forEach((el) => {
      el.textContent = count > 99 ? '99+' : String(count);
      el.hidden = count === 0;
    });
  }

  /* ---------- Notification ---------- */
  let toastTimer = null;
  function toast(message, image, undo) {
    let el = document.getElementById('dk-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'dk-toast';
      el.className = 'dk-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.innerHTML = `
      ${image ? `<img src="${image}" alt="">` : '<i class="bi bi-heart-fill"></i>'}
      <span>${message}</span>
      ${undo ? '<button type="button" data-toast-undo>Annuler</button>' : ''}
      <a href="/favoris">Voir</a>`;
    if (undo) el.querySelector('[data-toast-undo]').onclick = () => { undo(); el.classList.remove('is-on'); };
    el.classList.remove('is-on'); void el.offsetWidth; el.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-on'), 3200);
  }

  function burst(btn) {
    if (document.documentElement.classList.contains('dk-reduced')) return;
    btn.classList.remove('is-pop'); void btn.offsetWidth; btn.classList.add('is-pop');
  }

  /* ---------- Clic (phase de capture : passe avant la navigation de la carte) ---------- */
  document.addEventListener('click', (event) => {
    const btn = event.target.closest('.dk-fav, [data-fav-detail]');
    if (!btn) return;
    event.preventDefault();
    event.stopPropagation();

    let entry = null;
    if (btn.matches('[data-fav-detail]')) {
      entry = btn._favEntry || null;
    } else {
      const card = btn.closest(CARD_SELECTOR);
      entry = card ? entryFromCard(card) : null;
    }
    if (!entry) return;

    const added = toggle(entry);
    if (added) {
      burst(btn);
      toast(`<b>${entry.display_name}</b> ajouté aux favoris`, entry.image);
    } else {
      const snapshot = { ...entry };
      toast(`<b>${entry.display_name}</b> retiré des favoris`, entry.image, () => add(snapshot));
    }
  }, true);

  /* ---------- Bouton de la fiche Pokémon ---------- */
  function mountDetail(pokemon) {
    const btn = document.getElementById('pd-fav-btn');
    if (!btn || !pokemon) return;
    btn._favEntry = {
      name: String(pokemon.name || '').toLowerCase(),
      display_name: pokemon.display_name || pokemon.name,
      image: pokemon.sprite || pokemon.sprite_pixel || '',
      id: pokemon.id || null,
      types: (pokemon.types || []).slice(0, 2),
    };
    btn.dataset.fav = btn._favEntry.name;
    btn.style.display = '';
    syncUi();
  }

  /* ---------- Observation des cartes ajoutées dynamiquement ---------- */
  let pending = false;
  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; enhance(document); });
  }

  function boot() {
    enhance(document);
    syncUi();
    new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.addedNodes && m.addedNodes.length) { schedule(); break; }
      }
    }).observe(document.body, { childList: true, subtree: true });
    window.addEventListener('storage', (e) => { if (e.key === KEY) emit(); });
  }

  window.DKFav = { all, has, add, remove, toggle, clear, mountDetail, onChange: (fn) => listeners.add(fn), toast };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
