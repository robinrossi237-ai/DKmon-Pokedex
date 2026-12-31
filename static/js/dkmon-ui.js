/* =====================================================================
   DKmon UI — interactions globales
   Header intelligent, tiroir, recherche plein écran, préchargeur,
   transitions de page, révélations au scroll, compteurs, slider hero,
   FAQ, parallax, progression de lecture.
   ===================================================================== */
(function () {
  'use strict';

  const root = document.documentElement;
  const reduced = root.classList.contains('dk-reduced');
  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));
  const safeSession = (fn) => { try { return fn(); } catch (e) { return null; } };

  /* ---------- Préchargeur ---------- */
  function initPreloader() {
    const pre = $('#dk-preloader');
    if (!pre || root.classList.contains('dk-no-preload')) return;
    document.body.classList.add('is-locked');
    const start = performance.now();
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      const wait = Math.max(0, 1100 - (performance.now() - start));
      setTimeout(() => {
        pre.classList.add('is-done');
        document.body.classList.remove('is-locked');
        safeSession(() => sessionStorage.setItem('dk-visited', '1'));
        document.dispatchEvent(new CustomEvent('dk:ready'));
      }, wait);
    };
    if (document.readyState === 'complete') finish();
    else window.addEventListener('load', finish, { once: true });
    setTimeout(finish, 2600);
  }

  /* ---------- Transitions de page ---------- */
  function initPageTransitions() {
    const curtain = $('.dk-curtain');
    if (!curtain) return;

    if (root.classList.contains('dk-arriving')) {
      requestAnimationFrame(() => requestAnimationFrame(() => curtain.classList.add('is-lifting')));
      setTimeout(() => root.classList.remove('dk-arriving'), 1000);
    }

    if (reduced) return;

    document.addEventListener('click', (event) => {
      if (event.defaultPrevented || event.button !== 0) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = event.target.closest('a[href]');
      if (!link || link.target === '_blank' || link.hasAttribute('download') || link.dataset.noTransition !== undefined) return;
      const url = new URL(link.href, location.href);
      if (url.origin !== location.origin) return;
      if (url.pathname === location.pathname && url.search === location.search) return;
      if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/static/')) return;
      event.preventDefault();
      safeSession(() => sessionStorage.setItem('dk-transition', '1'));
      curtain.classList.add('is-leaving');
      setTimeout(() => { window.location.href = url.href; }, 520);
    });

    window.addEventListener('pageshow', (event) => {
      if (event.persisted) {
        curtain.classList.remove('is-leaving', 'is-lifting');
        root.classList.remove('dk-arriving');
      }
    });
  }

  /* ---------- Header + progression + retour en haut ---------- */
  function initScrollChrome() {
    const header = $('#dk-header');
    const bar = $('#dk-progress-bar');
    const toTop = $('#dk-totop');
    let lastY = window.scrollY;
    let ticking = false;

    const update = () => {
      const y = window.scrollY;
      const max = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const ratio = Math.min(1, y / max);

      if (header) {
        header.classList.toggle('is-solid', y > 40);
        const goingDown = y > lastY + 4;
        const goingUp = y < lastY - 4;
        const menuOpen = document.querySelector('.dk-nav__item:hover, .dk-nav__item:focus-within');
        if (goingDown && y > 420 && !menuOpen) header.classList.add('is-hidden');
        else if (goingUp || y < 200) header.classList.remove('is-hidden');
      }
      if (bar) bar.style.transform = `scaleX(${ratio})`;
      if (toTop) {
        toTop.classList.toggle('is-visible', y > 600);
        toTop.style.setProperty('--p', String(100 - ratio * 100));
      }
      lastY = y;
      ticking = false;
    };

    window.addEventListener('scroll', () => {
      if (!ticking) { requestAnimationFrame(update); ticking = true; }
    }, { passive: true });
    update();

    if (toTop) toTop.addEventListener('click', () => window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' }));
  }

  /* ---------- Tiroir mobile (complète main.js) ---------- */
  function initDrawer() {
    const drawer = $('#navMenu');
    const closeBtn = $('#nav-drawer-close');
    if (!drawer || !closeBtn) return;
    $$('[data-drawer-close]').forEach((el) => el.addEventListener('click', () => closeBtn.click()));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && drawer.classList.contains('drawer-open')) closeBtn.click();
    });
    const img = $('#nav-drawer-legendary-img');
    if (img) img.addEventListener('load', () => img.parentElement.setAttribute('aria-hidden', 'false'));
  }

  /* ---------- Recherche plein écran ---------- */
  function initSearchOverlay() {
    const overlay = $('#dk-search');
    const input = $('#nav-search');
    if (!overlay || !input) return;

    const open = () => {
      const drawerClose = $('#nav-drawer-close');
      if ($('#navMenu')?.classList.contains('drawer-open') && drawerClose) drawerClose.click();
      overlay.classList.add('is-open');
      overlay.setAttribute('aria-hidden', 'false');
      document.body.classList.add('is-locked');
      setTimeout(() => input.focus(), 120);
    };
    const close = () => {
      overlay.classList.remove('is-open');
      overlay.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('is-locked');
      const dd = $('#nav-autocomplete');
      if (dd) { dd.style.display = 'none'; }
    };

    $$('[data-search-open]').forEach((b) => b.addEventListener('click', open));
    $$('[data-search-close]').forEach((b) => b.addEventListener('click', close));
    overlay.addEventListener('click', (e) => { if (e.target === overlay) close(); });

    document.addEventListener('keydown', (e) => {
      const tag = (e.target.tagName || '').toLowerCase();
      const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable;
      if (e.key === 'Escape' && overlay.classList.contains('is-open')) { close(); return; }
      const ctrlK = (e.ctrlKey || e.metaKey) && !e.altKey && (e.key || '').toLowerCase() === 'k';
      if (ctrlK || (!typing && e.key === '/')) {
        e.preventDefault();
        if (overlay.classList.contains('is-open')) input.focus();
        else open();
      }
    });
    window.dkOpenSearch = () => { if (overlay.classList.contains('is-open')) input.focus(); else open(); };
  }

  /* ---------- Révélations au scroll ---------- */
  const AUTO_REVEAL = [
    '.dk-head', '.section-title', '.dk-feature', '.dk-stat', '.dk-faq__item',
    '.home-editorial-shell', '.region-card', '.game-card', '.rounded-card',
    '.detail-section', '.card-bg', '.dk-split > *', '.dk-skill', '.daily-card',
    '.home-region-carousel-shell', '.legendary-carousel-shell', '.type-chart-wrap'
  ].join(',');

  let revealObserver = null;
  function observeReveal(el) {
    if (!revealObserver) { el.classList.add('is-in'); return; }
    revealObserver.observe(el);
  }

  function initReveal() {
    if (reduced || !('IntersectionObserver' in window)) {
      $$('.reveal, .dk-skill, .dk-head').forEach((el) => el.classList.add('is-in'));
      return;
    }
    revealObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-in');
        revealObserver.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });

    // Ajout automatique sur les blocs structurels existants (hors hero/sections fixes)
    $$(AUTO_REVEAL).forEach((el) => {
      if (el.closest('.dk-hero, .dk-drawer, .dk-search, .modal, [data-no-reveal]')) return;
      if (el.closest('.reveal') && !el.matches('.dk-head, .dk-skill')) return;
      if (!el.classList.contains('dk-skill')) el.classList.add('reveal');
    });

    // Décalage en cascade pour les éléments frères
    $$('[data-stagger]').forEach((group) => {
      const step = parseFloat(group.dataset.stagger) || 0.08;
      Array.from(group.children).forEach((child, i) => {
        child.classList.add('reveal');
        child.style.setProperty('--d', `${(i % 8) * step}s`);
      });
    });

    $$('.reveal, .dk-skill, .dk-head').forEach(observeReveal);

    // Filet de sécurité : si l'observateur tarde (page lourde, onglet en arrière-plan…),
    // on révèle directement ce qui est dans l'écran. Un contenu ne doit jamais rester invisible.
    let pending = false;
    const revealVisibleNow = () => {
      pending = false;
      const vh = window.innerHeight || document.documentElement.clientHeight;
      $$('.reveal:not(.is-in), .dk-skill:not(.is-in), .dk-head:not(.is-in)').forEach((el) => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return; // masqué (onglet inactif…)
        if (r.top < vh * 0.95 && r.bottom > 0) {
          el.classList.add('is-in');
          revealObserver.unobserve(el);
        }
      });
    };
    const schedule = () => { if (!pending) { pending = true; requestAnimationFrame(revealVisibleNow); } };
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    window.addEventListener('load', () => setTimeout(revealVisibleNow, 150));
    setTimeout(revealVisibleNow, 1200);
    setTimeout(revealVisibleNow, 2600);
  }

  /* ---------- Compteurs ---------- */
  function animateCount(el) {
    const target = parseFloat(el.dataset.count) || 0;
    const suffix = el.dataset.suffix || '';
    const decimals = parseInt(el.dataset.decimals, 10) || 0;
    const duration = 1800;
    const start = performance.now();
    const fmt = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 4);
      el.textContent = fmt.format(target * eased) + suffix;
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
  function initCounters() {
    const els = $$('[data-count]');
    if (!els.length) return;
    if (reduced || !('IntersectionObserver' in window)) {
      els.forEach((el) => {
        const d = parseInt(el.dataset.decimals, 10) || 0;
        el.textContent = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d }).format(+el.dataset.count) + (el.dataset.suffix || '');
      });
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        animateCount(e.target);
        io.unobserve(e.target);
      });
    }, { threshold: 0.4 });
    els.forEach((el) => io.observe(el));
  }

  /* ---------- Slider hero (accueil) ---------- */
  function initHeroSlider() {
    const hero = $('[data-hero]');
    if (!hero) return;
    const slides = $$('.dk-hero__slide', hero);
    const texts = $$('.dk-hero__text', hero);
    const dots = $$('.dk-hero__dots button', hero);
    const current = $('[data-hero-current]', hero);
    const barSpan = $('.dk-hero__bar span', hero);
    const duration = parseInt(hero.dataset.duration, 10) || 7000;
    if (!slides.length) return;

    let index = 0;
    let timer = null;
    if (barSpan) barSpan.style.setProperty('--dur', `${duration}ms`);

    const go = (next) => {
      index = (next + slides.length) % slides.length;
      slides.forEach((s, i) => s.classList.toggle('is-active', i === index));
      texts.forEach((t, i) => {
        const on = i === index;
        t.classList.toggle('is-active', on);
        t.setAttribute('aria-hidden', on ? 'false' : 'true');
        $$('a, button', t).forEach((a) => { a.tabIndex = on ? 0 : -1; });
      });
      dots.forEach((d, i) => d.classList.toggle('is-active', i === index));
      if (current) current.textContent = String(index + 1).padStart(2, '0');
      if (barSpan) {
        barSpan.classList.remove('is-running');
        void barSpan.offsetWidth;
        if (!reduced && slides.length > 1) barSpan.classList.add('is-running');
      }
      restart();
    };
    const restart = () => {
      clearTimeout(timer);
      if (reduced || slides.length < 2 || hero.dataset.paused === '1') return;
      timer = setTimeout(() => go(index + 1), duration);
    };

    $('[data-hero-prev]', hero)?.addEventListener('click', () => go(index - 1));
    $('[data-hero-next]', hero)?.addEventListener('click', () => go(index + 1));
    dots.forEach((d, i) => d.addEventListener('click', () => go(i)));

    // Pause quand on tape dans la recherche du hero
    const heroInput = $('input', hero);
    if (heroInput) {
      heroInput.addEventListener('focus', () => { hero.dataset.paused = '1'; clearTimeout(timer); barSpan?.classList.remove('is-running'); });
      heroInput.addEventListener('blur', () => { hero.dataset.paused = '0'; go(index); });
    }

    // Swipe tactile
    let sx = null;
    hero.addEventListener('touchstart', (e) => { sx = e.touches[0].clientX; }, { passive: true });
    hero.addEventListener('touchend', (e) => {
      if (sx === null) return;
      const dx = e.changedTouches[0].clientX - sx;
      if (Math.abs(dx) > 60) go(index + (dx < 0 ? 1 : -1));
      sx = null;
    });

    // Pause hors écran
    document.addEventListener('visibilitychange', () => { if (document.hidden) clearTimeout(timer); else restart(); });

    const startSlider = () => go(0);
    if (root.classList.contains('dk-no-preload') || !$('#dk-preloader')) startSlider();
    else document.addEventListener('dk:ready', startSlider, { once: true });
  }

  /* ---------- FAQ ---------- */
  function initFaq() {
    $$('.dk-faq__q').forEach((q) => {
      q.addEventListener('click', () => {
        const item = q.closest('.dk-faq__item');
        const wasOpen = item.classList.contains('is-open');
        $$('.dk-faq__item', item.parentElement).forEach((i) => {
          i.classList.remove('is-open');
          i.querySelector('.dk-faq__q')?.setAttribute('aria-expanded', 'false');
        });
        if (!wasOpen) {
          item.classList.add('is-open');
          q.setAttribute('aria-expanded', 'true');
        }
      });
    });
  }

  /* ---------- Parallax léger ---------- */
  function initParallax() {
    if (reduced) return;
    const els = $$('[data-parallax]');
    if (!els.length) return;
    let ticking = false;
    const update = () => {
      els.forEach((el) => {
        const speed = parseFloat(el.dataset.parallax) || 0.25;
        const rect = el.parentElement.getBoundingClientRect();
        if (rect.bottom < 0 || rect.top > window.innerHeight) return;
        el.style.transform = `translate3d(0, ${(-rect.top * speed).toFixed(1)}px, 0)`;
      });
      ticking = false;
    };
    window.addEventListener('scroll', () => { if (!ticking) { requestAnimationFrame(update); ticking = true; } }, { passive: true });
    update();
  }

  /* ---------- Effet magnétique sur les boutons principaux ---------- */
  function initMagnetic() {
    if (reduced || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    $$('[data-magnetic]').forEach((el) => {
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left - r.width / 2) * 0.25;
        const y = (e.clientY - r.top - r.height / 2) * 0.35;
        el.style.transform = `translate(${x}px, ${y}px)`;
      });
      el.addEventListener('pointerleave', () => { el.style.transform = ''; });
    });
  }

  /* ---------- Comparateur avant / après (Méga-Évolution) ---------- */
  function initCompare() {
    $$('[data-compare]').forEach((box) => {
      const range = $('input[type="range"]', box);
      if (!range) return;
      const set = (v) => box.style.setProperty('--pos', `${v}%`);
      let flashed = false;
      range.addEventListener('input', () => {
        box.classList.remove('is-animating');
        set(range.value);
        if (!flashed && range.value < 12) {
          flashed = true;
          box.classList.remove('is-flash'); void box.offsetWidth; box.classList.add('is-flash');
          setTimeout(() => { flashed = false; }, 1200);
        }
      });
      // Petite démo automatique à l'apparition : balayage vers la forme Méga puis retour
      if (reduced || !('IntersectionObserver' in window)) return;
      const io = new IntersectionObserver((entries) => {
        if (!entries[0].isIntersecting) return;
        io.disconnect();
        box.classList.add('is-animating');
        setTimeout(() => { set(8); range.value = 8; box.classList.add('is-flash'); }, 500);
        setTimeout(() => { set(50); range.value = 50; }, 2100);
        setTimeout(() => box.classList.remove('is-animating', 'is-flash'), 3400);
      }, { threshold: 0.5 });
      io.observe(box);
    });
  }

  /* ---------- Carte holographique inclinable ---------- */
  function initTilt() {
    if (reduced || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    $$('[data-tilt]').forEach((card) => {
      card.addEventListener('pointermove', (e) => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width;
        const y = (e.clientY - r.top) / r.height;
        card.classList.add('is-tilting');
        card.style.setProperty('--ry', `${(x - 0.5) * 18}deg`);
        card.style.setProperty('--rx', `${(0.5 - y) * 18}deg`);
        card.style.setProperty('--mx', `${x * 100}%`);
        card.style.setProperty('--my', `${y * 100}%`);
      });
      card.addEventListener('pointerleave', () => {
        card.classList.remove('is-tilting');
        ['--rx', '--ry'].forEach((p) => card.style.setProperty(p, '0deg'));
        ['--mx', '--my'].forEach((p) => card.style.setProperty(p, '50%'));
      });
    });
  }

  /* ---------- Frise des régions ---------- */
  function initRegions() {
    const root = $('[data-regions]');
    if (!root) return;
    const slides = $$('[data-region]', root);
    const bgs = $$('.hx-regions__bg', root);
    const tabs = $$('.hx-regions__timeline button', root);
    const duration = parseInt(root.dataset.duration, 10) || 6500;
    if (!slides.length) return;
    let index = 0;
    let timer = null;
    let visible = false;
    let hovering = false;

    const go = (next, focusTab = false) => {
      index = (next + slides.length) % slides.length;
      slides.forEach((s, i) => {
        const on = i === index;
        s.classList.toggle('is-active', on);
        s.setAttribute('aria-hidden', on ? 'false' : 'true');
        $$('a', s).forEach((a) => { if (!a.classList.contains('hx-region__visual')) a.tabIndex = on ? 0 : -1; });
      });
      bgs.forEach((b, i) => b.classList.toggle('is-active', i === index));
      tabs.forEach((t, i) => {
        t.classList.toggle('is-active', i === index);
        t.classList.toggle('is-done', i < index);
        t.classList.remove('is-running');
        t.setAttribute('aria-selected', i === index ? 'true' : 'false');
        t.tabIndex = i === index ? 0 : -1;
      });
      const tab = tabs[index];
      if (tab) {
        tab.style.setProperty('--dur', `${duration}ms`);
        void tab.offsetWidth;
        if (!reduced && visible && !hovering) tab.classList.add('is-running');
        if (focusTab) tab.focus();
        const strip = tab.parentElement;
        if (strip.scrollWidth > strip.clientWidth) strip.scrollTo({ left: tab.offsetLeft - strip.clientWidth / 2 + tab.offsetWidth / 2, behavior: 'smooth' });
      }
      schedule();
    };
    const schedule = () => {
      clearTimeout(timer);
      if (reduced || !visible || hovering) return;
      timer = setTimeout(() => go(index + 1), duration);
    };

    tabs.forEach((t, i) => {
      t.addEventListener('click', () => go(i));
      t.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight') { e.preventDefault(); go(index + 1, true); }
        if (e.key === 'ArrowLeft') { e.preventDefault(); go(index - 1, true); }
      });
    });
    const stage = $('.hx-regions__stage', root);
    stage.addEventListener('mouseenter', () => { hovering = true; clearTimeout(timer); tabs[index]?.classList.remove('is-running'); });
    stage.addEventListener('mouseleave', () => { hovering = false; go(index); });

    let sx = null;
    stage.addEventListener('touchstart', (e) => { sx = e.touches[0].clientX; }, { passive: true });
    stage.addEventListener('touchend', (e) => {
      if (sx === null) return;
      const dx = e.changedTouches[0].clientX - sx;
      if (Math.abs(dx) > 60) go(index + (dx < 0 ? 1 : -1));
      sx = null;
    });

    if ('IntersectionObserver' in window) {
      new IntersectionObserver((entries) => {
        visible = entries[0].isIntersecting;
        if (visible) go(index); else { clearTimeout(timer); tabs[index]?.classList.remove('is-running'); }
      }, { threshold: 0.3 }).observe(root);
    }
    go(0);
  }

  /* ---------- Onglets avec indicateur glissant (toutes les fiches) ---------- */
  function initInkTabs() {
    $$('.pd-tabs').forEach((tabs) => {
      const ink = $('.pd-tabs__ink', tabs);
      if (!ink) return;
      const sync = () => {
        const active = $('.tab-btn.active', tabs);
        if (!active || !active.offsetWidth) return;
        ink.style.width = `${active.offsetWidth}px`;
        ink.style.transform = `translateX(${active.offsetLeft}px)`;
      };
      tabs.addEventListener('click', (e) => {
        const btn = e.target.closest('.tab-btn');
        if (!btn) return;
        requestAnimationFrame(sync);
        btn.scrollIntoView({ block: 'nearest', inline: 'center', behavior: reduced ? 'auto' : 'smooth' });
        const key = btn.dataset.tab || btn.dataset.characterTab || btn.dataset.panel;
        const panel = key && (document.getElementById(`tab-${key}`) || document.getElementById(`character-tab-${key}`) || document.getElementById(`panel-${key}`));
        if (panel && !reduced) { panel.classList.remove('pd-panel-in'); void panel.offsetWidth; panel.classList.add('pd-panel-in'); }
      });
      if ('ResizeObserver' in window) new ResizeObserver(sync).observe(tabs);
      window.addEventListener('resize', sync);
      sync();
    });
  }

  /* ---------- Texte miroir (ex. nom géant détouré en fond de hero) ---------- */
  function initMirrors() {
    $$('[data-mirror]').forEach((el) => {
      const source = document.getElementById(el.dataset.mirror);
      if (!source) return;
      const copy = () => {
        const text = (source.textContent || '').trim();
        el.textContent = el.dataset.mirrorUpper !== undefined ? text.toUpperCase() : text;
      };
      new MutationObserver(copy).observe(source, { childList: true, characterData: true, subtree: true });
      copy();
    });
  }

  /* ---------- Son des jeux (cris des Pokémon) ---------- */
  function initSound() {
    const KEY = 'dk-sound';
    const enabled = () => safeSession(() => localStorage.getItem(KEY)) !== 'off';
    let current = null;
    const sync = () => {
      const on = enabled();
      $$('[data-sound-toggle]').forEach((btn) => {
        btn.classList.toggle('is-muted', !on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.setAttribute('aria-label', on ? 'Couper le son' : 'Activer le son');
        btn.title = on ? 'Son activé (cris des Pokémon)' : 'Son coupé';
      });
    };
    $$('[data-sound-toggle]').forEach((btn) => btn.addEventListener('click', () => {
      safeSession(() => localStorage.setItem(KEY, enabled() ? 'off' : 'on'));
      if (!enabled() && current) current.pause();
      sync();
    }));
    sync();

    window.dkSound = {
      enabled,
      // Accepte un numéro de Pokédex ou une URL de cri locale
      cry(idOrUrl, volume = 0.4) {
        if (!enabled() || idOrUrl === undefined || idOrUrl === null || idOrUrl === '') return;
        const id = parseInt(idOrUrl, 10);
        const url = /^\d+$/.test(String(idOrUrl)) && id > 0 ? `/static/audio/cries/${id}.ogg` : String(idOrUrl);
        if (!url.startsWith('/static/audio/')) return;
        try {
          if (current) current.pause();
          current = new Audio(url);
          current.volume = volume;
          const p = current.play();
          if (p && p.catch) p.catch(() => {});
        } catch (e) { /* son indisponible */ }
      },
    };
  }

  /* ---------- Mode sombre / clair ---------- */
  function initTheme() {
    const apply = (theme) => {
      root.setAttribute('data-theme', theme);
      const dark = theme === 'dark';
      $$('[data-theme-toggle]').forEach((btn) => btn.setAttribute('aria-label', dark ? 'Activer le mode clair' : 'Activer le mode sombre'));
      $$('[data-theme-label]').forEach((el) => { el.textContent = dark ? 'Mode clair' : 'Mode sombre'; });
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.setAttribute('content', dark ? '#05031f' : '#0a0838');
    };
    const media = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
    const saved = () => safeSession(() => localStorage.getItem('dk-theme'));
    const systemTheme = () => (media && media.matches ? 'dark' : 'light');
    const animate = (theme) => {
      root.classList.add('dk-theme-anim');
      apply(theme);
      setTimeout(() => root.classList.remove('dk-theme-anim'), 450);
    };

    apply(root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light');
    $$('[data-theme-toggle]').forEach((btn) => btn.addEventListener('click', () => {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      animate(next);
      safeSession(() => localStorage.setItem('dk-theme', next));
    }));

    // Mode « auto » : suit le thème de Windows / du système tant qu'aucun choix n'est enregistré
    if (media) {
      const onSystem = () => { if (!saved()) animate(systemTheme()); };
      if (media.addEventListener) media.addEventListener('change', onSystem);
      else if (media.addListener) media.addListener(onSystem);
    }

    // API utilisée par l'application de bureau (bouton de thème de la barre de titre)
    window.dkTheme = {
      mode: () => { const s = saved(); return s === 'dark' || s === 'light' ? s : 'auto'; },
      set: (mode) => {
        if (mode === 'auto') safeSession(() => localStorage.removeItem('dk-theme'));
        else safeSession(() => localStorage.setItem('dk-theme', mode));
        animate(mode === 'auto' ? systemTheme() : mode);
      },
    };
  }

  /* ---------- Divers ---------- */
  function initMisc() {
    $$('[data-year]').forEach((el) => { el.textContent = String(new Date().getFullYear()); });
  }

  window.DKUI = { observeReveal };

  const boot = () => {
    initPreloader();
    initPageTransitions();
    initScrollChrome();
    initDrawer();
    initSearchOverlay();
    initReveal();
    initCounters();
    initHeroSlider();
    initFaq();
    initParallax();
    initMagnetic();
    initCompare();
    initTilt();
    initRegions();
    initInkTabs();
    initMirrors();
    initTheme();
    initSound();
    initMisc();
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
