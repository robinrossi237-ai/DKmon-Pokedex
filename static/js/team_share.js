/* =====================================================================
   DKmon — partage du Team Builder
   Lien partageable · export Pokémon Showdown · image PNG de l'équipe
   S'appuie sur team_builder.js (variable globale `team`, renderTeamSlots, analyzeTeam).
   ===================================================================== */
(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const filled = () => (typeof team !== 'undefined' ? team.filter(Boolean) : []);

  /* ---------- Notification ---------- */
  let toastTimer = null;
  function toast(message, icon = 'bi-check-circle-fill') {
    let el = $('tb-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'tb-toast';
      el.className = 'dk-toast';
      el.setAttribute('role', 'status');
      document.body.appendChild(el);
    }
    el.innerHTML = `<i class="bi ${icon}"></i><span>${message}</span>`;
    el.classList.remove('is-on'); void el.offsetWidth; el.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-on'), 2800);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
      // Repli : sélection d'un champ temporaire
      const area = document.createElement('textarea');
      area.value = text;
      area.style.position = 'fixed';
      area.style.opacity = '0';
      document.body.appendChild(area);
      area.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (err) { ok = false; }
      area.remove();
      return ok;
    }
  }

  function download(name, href) {
    const a = document.createElement('a');
    a.href = href;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  /* ---------- Fiches complètes (nom français, nom anglais) ---------- */
  const cardCache = {};
  async function fetchCard(name) {
    if (cardCache[name]) return cardCache[name];
    const card = await fetch(`/api/pokemon-card/${encodeURIComponent(name)}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (card && card.id) cardCache[name] = card;
    return card;
  }

  /* ---------- 1. Lien partageable ---------- */
  function shareUrl() {
    const names = filled().map((p) => p.name);
    return `${location.origin}/team-builder?team=${names.map(encodeURIComponent).join(',')}`;
  }

  async function shareLink() {
    if (!filled().length) { toast("Ton équipe est vide : ajoute d'abord un Pokémon.", 'bi-exclamation-circle-fill'); return; }
    const url = shareUrl();
    if (navigator.share && window.matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ title: 'Mon équipe DKmon', url }); return; } catch (e) { /* annulé : on copie */ }
    }
    toast((await copyText(url)) ? 'Lien de l\'équipe copié !' : url, 'bi-link-45deg');
  }

  async function loadFromUrl() {
    const params = new URLSearchParams(location.search);
    const raw = params.get('team');
    if (!raw) return;
    const names = raw.split(',').map((n) => decodeURIComponent(n).trim().toLowerCase()).filter(Boolean).slice(0, 6);
    if (!names.length) return;
    if (filled().length && !confirm('Remplacer ton équipe actuelle par l\'équipe partagée ?')) {
      history.replaceState(null, '', location.pathname);
      return;
    }
    const cards = await Promise.all(names.map(fetchCard));
    const next = Array(6).fill(null);
    cards.forEach((data, i) => {
      if (!data) return;
      const stats = Array.isArray(data.stats) ? Object.fromEntries(data.stats.map((s) => [s.name, s.value])) : (data.stats || {});
      next[i] = { name: data.name, sprite: data.sprite, types: data.types, rarity_class: data.rarity_class,
        is_legendary: data.is_legendary, is_mythical: data.is_mythical, stats };
    });
    team = next;
    localStorage.setItem('dk_team', JSON.stringify(team));
    if (typeof renderTeamSlots === 'function') renderTeamSlots();
    if (filled().length >= 2 && typeof analyzeTeam === 'function') analyzeTeam();
    history.replaceState(null, '', location.pathname);
    toast(`Équipe partagée chargée (${filled().length} Pokémon)`, 'bi-people-fill');
  }

  /* ---------- 2. Export Pokémon Showdown ---------- */
  const SHOWDOWN_SPECIAL = {
    'mr-mime': 'Mr. Mime', 'mr-rime': 'Mr. Rime', 'mime-jr': 'Mime Jr.', 'ho-oh': 'Ho-Oh', 'porygon-z': 'Porygon-Z',
    'jangmo-o': 'Jangmo-o', 'hakamo-o': 'Hakamo-o', 'kommo-o': 'Kommo-o', 'type-null': 'Type: Null',
    'farfetchd': "Farfetch'd", 'sirfetchd': "Sirfetch'd", 'nidoran-f': 'Nidoran-F', 'nidoran-m': 'Nidoran-M',
    'flabebe': 'Flabébé', 'tapu-koko': 'Tapu Koko', 'tapu-lele': 'Tapu Lele', 'tapu-bulu': 'Tapu Bulu', 'tapu-fini': 'Tapu Fini',
  };
  function showdownName(slug) {
    const key = String(slug || '').toLowerCase();
    if (SHOWDOWN_SPECIAL[key]) return SHOWDOWN_SPECIAL[key];
    // charizard-mega-x -> Charizard-Mega-X (format des formes sur Showdown)
    return key.split('-').map((part) => (part.length <= 1 ? part.toUpperCase() : part[0].toUpperCase() + part.slice(1))).join('-');
  }

  function showdownText() {
    return filled().map((p) => `${showdownName(p.name)}\nLevel: 50\n`).join('\n');
  }

  function openShowdown() {
    if (!filled().length) { toast("Ton équipe est vide : ajoute d'abord un Pokémon.", 'bi-exclamation-circle-fill'); return; }
    const panel = $('tb-showdown');
    const area = $('tb-showdown-text');
    if (!panel || !area) return;
    area.value = showdownText();
    panel.hidden = false;
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    area.focus();
    area.select();
  }

  /* ---------- 3. Image PNG de l'équipe ---------- */
  function loadImage(src) {
    return new Promise((resolve) => {
      if (!src) { resolve(null); return; }
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = src;
    });
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  async function exportImage() {
    const members = filled();
    if (!members.length) { toast("Ton équipe est vide : ajoute d'abord un Pokémon.", 'bi-exclamation-circle-fill'); return; }
    toast('Création de l\'image…', 'bi-image');
    const W = 1200, H = 630;
    const canvas = document.createElement('canvas');
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext('2d');
    const font = getComputedStyle(document.body).fontFamily || 'sans-serif';
    const colors = window.TYPE_COLORS || {};
    const names = window.FR_TYPE_NAMES || {};

    // Fond
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, '#13105a'); bg.addColorStop(1, '#0a0838');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(255,203,5,0.10)';
    ctx.beginPath(); ctx.arc(W - 120, 90, 230, 0, Math.PI * 2); ctx.fill();

    // Titre
    ctx.fillStyle = '#ffcb05';
    ctx.font = `800 20px ${font}`;
    ctx.fillText('DKMON · TEAM BUILDER', 60, 70);
    ctx.fillStyle = '#ffffff';
    ctx.font = `800 46px ${font}`;
    ctx.fillText('Mon équipe Pokémon', 60, 122);

    // Cartes (2 lignes de 3)
    const cards = await Promise.all(members.map((p) => fetchCard(p.name)));
    const images = await Promise.all(members.map((p, i) => loadImage((cards[i] && (cards[i].artwork_url || cards[i].sprite)) || p.sprite)));
    const cw = 340, ch = 200, gap = 30, x0 = 60, y0 = 160;
    members.forEach((p, i) => {
      const col = i % 3, row = Math.floor(i / 3);
      const x = x0 + col * (cw + gap), y = y0 + row * (ch + gap);
      const main = colors[(p.types || [])[0]] || '#3b4cca';
      ctx.fillStyle = 'rgba(255,255,255,0.07)';
      roundRect(ctx, x, y, cw, ch, 18); ctx.fill();
      ctx.fillStyle = main;
      roundRect(ctx, x, y, 8, ch, 4); ctx.fill();
      // halo + image
      const halo = ctx.createRadialGradient(x + 95, y + 100, 10, x + 95, y + 100, 95);
      halo.addColorStop(0, main + 'aa'); halo.addColorStop(1, main + '00');
      ctx.fillStyle = halo; ctx.fillRect(x, y, 200, ch);
      if (images[i]) ctx.drawImage(images[i], x + 18, y + 22, 156, 156);
      // texte
      const label = (cards[i] && cards[i].display_name) || p.name;
      ctx.fillStyle = '#ffffff';
      ctx.font = `800 24px ${font}`;
      ctx.fillText(label.length > 13 ? label.slice(0, 12) + '…' : label, x + 185, y + 72);
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      ctx.font = `700 16px ${font}`;
      ctx.fillText(`#${String((cards[i] && cards[i].id) || '').padStart(4, '0')}`, x + 185, y + 46);
      (p.types || []).slice(0, 2).forEach((t, k) => {
        const tx = x + 185, ty = y + 92 + k * 38;
        ctx.fillStyle = colors[t] || '#888';
        roundRect(ctx, tx, ty, 120, 28, 14); ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.font = `800 14px ${font}`;
        ctx.fillText(String(names[t] || t).toUpperCase(), tx + 14, ty + 19);
      });
    });

    ctx.fillStyle = 'rgba(255,255,255,0.45)';
    ctx.font = `700 15px ${font}`;
    ctx.fillText(`${members.length} Pokémon · créé avec DKmon`, 60, H - 34);

    canvas.toBlob((blob) => {
      if (!blob) { toast('Impossible de créer l\'image.', 'bi-exclamation-circle-fill'); return; }
      download('mon-equipe-dkmon.png', URL.createObjectURL(blob));
      toast('Image de l\'équipe téléchargée', 'bi-image');
    }, 'image/png');
  }

  /* ---------- Branchements ---------- */
  function bind() {
    $('tb-share-link')?.addEventListener('click', shareLink);
    $('tb-share-showdown')?.addEventListener('click', openShowdown);
    $('tb-share-image')?.addEventListener('click', exportImage);
    $('tb-showdown-copy')?.addEventListener('click', async () => {
      toast((await copyText($('tb-showdown-text').value)) ? 'Équipe copiée : colle-la dans Showdown (Teambuilder → Import).' : 'Copie impossible : sélectionne le texte.', 'bi-clipboard-check');
    });
    $('tb-showdown-download')?.addEventListener('click', () => {
      const blob = new Blob([$('tb-showdown-text').value], { type: 'text/plain;charset=utf-8' });
      download('mon-equipe-showdown.txt', URL.createObjectURL(blob));
    });
    $('tb-showdown-close')?.addEventListener('click', () => { $('tb-showdown').hidden = true; });
    loadFromUrl();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind);
  else bind();
})();
