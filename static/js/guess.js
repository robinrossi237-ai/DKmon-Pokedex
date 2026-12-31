let currentPokemon = null;
let score = 0;
let streak = 0;
let hintsUsed = 0;
let maxHints = 4;
let gameActive = false;
let suggestionsBound = false;
let currentMegaIndex = -1;
let currentStepIndex = 0;
let stepAnimating = false;
let currentRound = 0;
let correctCount = 0;
let wrongCount = 0;
let bestCombo = 0;
let totalHintsUsed = 0;
let totalPenaltyPoints = 0;
let remainingSeconds = 15;
let timerHandle = null;
let sessionFinished = false;

const guessRegions = Array.isArray(window.__GUESS_REGION_DEFAULTS__) ? window.__GUESS_REGION_DEFAULTS__ : [];
const guessRegionLookup = new Map(
  guessRegions.map((region) => [String(region.slug || '').trim().toLowerCase(), region])
);
const guessConfig = {
  regions: guessRegions.map((region) => String(region.slug || '').trim().toLowerCase()).filter(Boolean),
  timeLimit: 15,
  roundCount: 10,
};
const usedPokemonSlugs = new Set();

const correctPoints = 10;
const wrongPenalty = 5;

const guessTypeColors = {
  normal: '#9da0aa',
  fire: '#ff4d4d',
  water: '#4d9dff',
  electric: '#f5c518',
  grass: '#4ade80',
  ice: '#7ed6ff',
  fighting: '#e85d2a',
  poison: '#b45eff',
  ground: '#d4a55a',
  flying: '#7eb8ff',
  psychic: '#ff6baa',
  bug: '#91c61d',
  rock: '#b8a038',
  ghost: '#7b62a3',
  dragon: '#6c4ff0',
  dark: '#5a5a78',
  steel: '#9eb8c4',
  fairy: '#ff9eee',
};

function normalizeGuessValue(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/['\u2019]/g, ' ')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
    .replace(/\s+/g, ' ');
}

function escapeGuessHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function getStepSlides() {
  return Array.from(document.querySelectorAll('.guess-step-slide'));
}

function getActivePrepSlide() {
  const slides = getStepSlides();
  return slides.find((slide) => slide.classList.contains('is-active')) || slides[currentStepIndex] || null;
}

function syncPrepTrackHeight() {
  const track = document.getElementById('guess-step-track');
  const activeSlide = getActivePrepSlide();
  if (!track || !activeSlide) return;

  window.requestAnimationFrame(() => {
    track.style.height = '';
  });
}

function setDifficultyBadge() {
  const badge = document.getElementById('difficulty-badge');
  if (!badge) return;

  const regionLabel = summarizeRegionSelection();
  badge.textContent = `${regionLabel} · ${guessConfig.timeLimit} s · ${guessConfig.roundCount} Pokémon`;
}

function summarizeRegionSelection() {
  const regionNames = getSelectedRegionNames();
  if (!regionNames.length) return 'Aucune région';
  if (regionNames.length === guessRegions.length) return 'Toutes les régions';
  if (regionNames.length <= 3) return regionNames.join(', ');
  return `${regionNames.slice(0, 2).join(', ')} + ${regionNames.length - 2}`;
}

function updateConfigPreview() {
  const previewRegions = document.getElementById('guess-preview-regions');
  const previewTimer = document.getElementById('guess-preview-timer');
  const previewRounds = document.getElementById('guess-preview-rounds');

  if (previewRegions) previewRegions.textContent = summarizeRegionSelection();
  if (previewTimer) previewTimer.textContent = `${guessConfig.timeLimit} s`;
  if (previewRounds) previewRounds.textContent = `${guessConfig.roundCount} Pokémon`;
  setDifficultyBadge();
  syncPrepTrackHeight();
}

function showConfigError(message) {
  const errorBox = document.getElementById('guess-config-error');
  if (!errorBox) return;
  errorBox.textContent = message;
  errorBox.style.display = '';
}

function hideConfigError() {
  const errorBox = document.getElementById('guess-config-error');
  if (!errorBox) return;
  errorBox.textContent = '';
  errorBox.style.display = 'none';
}

function switchSetupStep(targetIndex, options = {}) {
  const slides = getStepSlides();
  if (!slides.length || targetIndex < 0 || targetIndex >= slides.length) return;

  const instant = Boolean(options.instant);
  if (stepAnimating && !instant) return;
  if (targetIndex === currentStepIndex && !instant) return;

  const currentSlide = slides[currentStepIndex];
  const nextSlide = slides[targetIndex];

  if (!currentSlide || !nextSlide) return;

  if (instant) {
    slides.forEach((slide, index) => {
      slide.classList.remove(
        'is-active',
        'is-entering',
        'is-leaving',
        'from-next',
        'from-prev',
        'to-next',
        'to-prev'
      );
      if (index === targetIndex) {
        slide.classList.add('is-active');
      }
    });
    currentStepIndex = targetIndex;
    syncPrepTrackHeight();
    return;
  }

  stepAnimating = true;
  const direction = targetIndex > currentStepIndex ? 'next' : 'prev';

  nextSlide.classList.remove('is-entering', 'is-leaving', 'from-next', 'from-prev', 'to-next', 'to-prev');
  currentSlide.classList.remove('is-entering', 'is-leaving', 'from-next', 'from-prev', 'to-next', 'to-prev');

  nextSlide.classList.add('is-active', 'is-entering', direction === 'next' ? 'from-next' : 'from-prev');
  currentSlide.classList.add('is-leaving', direction === 'next' ? 'to-next' : 'to-prev');

  window.setTimeout(() => {
    slides.forEach((slide, index) => {
      slide.classList.remove('is-entering', 'is-leaving', 'from-next', 'from-prev', 'to-next', 'to-prev');
      slide.classList.toggle('is-active', index === targetIndex);
    });
    currentStepIndex = targetIndex;
    stepAnimating = false;
    syncPrepTrackHeight();
  }, 620);
}

function openSetupStep() {
  switchSetupStep(1);
}

function backToRulesStep() {
  switchSetupStep(0);
}

function openSetupStepFromGame() {
  stopRoundTimer();
  hideGameArea();
  showPreparationShell(0);
}

function getSelectedRegionNames() {
  return guessConfig.regions
    .map((slug) => guessRegionLookup.get(slug))
    .filter(Boolean)
    .map((region) => region.name || region.slug || '');
}

function refreshRegionButtons() {
  document.querySelectorAll('[data-region-slug]').forEach((button) => {
    const slug = String(button.dataset.regionSlug || '').trim().toLowerCase();
    button.classList.toggle('is-active', guessConfig.regions.includes(slug));
  });
}

function toggleGuessRegion(slug) {
  const normalizedSlug = String(slug || '').trim().toLowerCase();
  if (!normalizedSlug) return;

  if (guessConfig.regions.includes(normalizedSlug)) {
    guessConfig.regions = guessConfig.regions.filter((entry) => entry !== normalizedSlug);
  } else {
    guessConfig.regions = [...guessConfig.regions, normalizedSlug];
  }

  refreshRegionButtons();
  updateConfigPreview();
  hideConfigError();
}

function selectAllGuessRegions() {
  guessConfig.regions = guessRegions
    .map((region) => String(region.slug || '').trim().toLowerCase())
    .filter(Boolean);
  refreshRegionButtons();
  updateConfigPreview();
  hideConfigError();
}

function setGuessTimer(seconds) {
  guessConfig.timeLimit = Number(seconds) || 15;
  document.querySelectorAll('[data-timer-value]').forEach((button) => {
    button.classList.toggle('is-active', Number(button.dataset.timerValue) === guessConfig.timeLimit);
  });
  updateConfigPreview();
}

function setGuessRounds(rounds) {
  guessConfig.roundCount = Number(rounds) || 10;
  document.querySelectorAll('[data-rounds-value]').forEach((button) => {
    button.classList.toggle('is-active', Number(button.dataset.roundsValue) === guessConfig.roundCount);
  });
  updateConfigPreview();
}

function getCurrentRevealVariant() {
  if (!currentPokemon) return null;

  const megaForms = Array.isArray(currentPokemon.mega_evolutions) ? currentPokemon.mega_evolutions : [];
  if (currentMegaIndex >= 0 && megaForms[currentMegaIndex]) {
    const mega = megaForms[currentMegaIndex];
    return {
      id: currentPokemon.id,
      slug: mega.name || currentPokemon.name,
      display_name: mega.display_name || currentPokemon.display_name || currentPokemon.name,
      sprite: mega.sprite || currentPokemon.sprite || '',
      types: Array.isArray(mega.types) ? mega.types : [],
      type_labels: Array.isArray(mega.type_labels) ? mega.type_labels : [],
      generation: currentPokemon.generation || '',
      generation_logo: currentPokemon.generation_logo || '',
      is_mega: true,
    };
  }

  return {
    id: currentPokemon.id,
    slug: currentPokemon.name,
    display_name: currentPokemon.display_name || currentPokemon.name,
    sprite: currentPokemon.sprite || '',
    types: Array.isArray(currentPokemon.types) ? currentPokemon.types : [],
    type_labels: Array.isArray(currentPokemon.type_labels) ? currentPokemon.type_labels : [],
    generation: currentPokemon.generation || '',
    generation_logo: currentPokemon.generation_logo || '',
    is_mega: false,
  };
}

function refreshMegaTrigger() {
  const megaTrigger = document.getElementById('guess-mega-trigger');
  if (!megaTrigger) return;

  const megaForms = Array.isArray(currentPokemon?.mega_evolutions) ? currentPokemon.mega_evolutions : [];
  if (!megaForms.length || gameActive) {
    megaTrigger.style.display = 'none';
    megaTrigger.classList.remove('is-active');
    return;
  }

  megaTrigger.style.display = '';
  megaTrigger.classList.toggle('is-active', currentMegaIndex >= 0);

  if (currentMegaIndex >= 0) {
    const nextIndex = currentMegaIndex + 1;
    megaTrigger.title = nextIndex < megaForms.length
      ? 'Voir la Mega-Evolution suivante'
      : 'Revenir a la forme normale';
  } else {
    megaTrigger.title = megaForms.length > 1
      ? 'Declencher la Mega-Evolution'
      : 'Afficher la Mega-Evolution';
  }
}

function applyMegaAura(variant) {
  const container = document.querySelector('.silhouette-container');
  if (!container) return;

  const types = Array.isArray(variant?.types) ? variant.types : [];
  const primary = guessTypeColors[types[0] || 'normal'] || '#38bdf8';
  const secondary = guessTypeColors[types[1] || 'dragon'] || '#8b5cf6';

  container.style.setProperty('--guess-mega-glow', primary);
  container.style.setProperty('--guess-mega-secondary', secondary);
  container.classList.toggle('guess-mega-active', Boolean(variant?.is_mega));
}

function applyRevealVariant(options = {}) {
  const variant = getCurrentRevealVariant();
  if (!variant || !currentPokemon) return;

  const silhouette = document.getElementById('silhouette-img');
  const detailLink = document.getElementById('result-detail-link');
  const revealName = document.getElementById('guess-reveal-name');
  const revealTypes = document.getElementById('guess-reveal-types');
  const revealMeta = document.getElementById('guess-reveal-meta');

  if (revealMeta) {
    const accent = guessTypeColors[(variant.types || [])[0] || 'normal'] || '#111827';
    revealMeta.style.setProperty('--guess-accent', accent);
  }

  if (silhouette) {
    if (options.animate) {
      silhouette.classList.remove('guess-mega-transforming');
      void silhouette.offsetWidth;
      silhouette.classList.add('guess-mega-transforming');
      window.setTimeout(() => silhouette.classList.remove('guess-mega-transforming'), 920);
    }
    silhouette.src = variant.sprite || currentPokemon.sprite || '';
  }

  if (revealName) {
    revealName.textContent = variant.display_name || currentPokemon.display_name || currentPokemon.name || 'Pokémon';
  }

  if (revealTypes) {
    revealTypes.innerHTML = (variant.types || [])
      .map((typeName, index) => {
        const label = (variant.type_labels || [])[index] || typeName;
        return `<span class="type-badge type-${escapeGuessHtml(typeName)}">${escapeGuessHtml(label)}</span>`;
      })
      .join('');
  }

  if (detailLink) {
    detailLink.href = `/pokemon/${variant.slug || currentPokemon.name}`;
  }

  applyMegaAura(variant);
  refreshMegaTrigger();
}

function resetRevealMeta() {
  const revealMeta = document.getElementById('guess-reveal-meta');
  const generationBurst = document.getElementById('guess-generation-burst');
  const generationLogo = document.getElementById('guess-generation-logo');
  const revealNumber = document.getElementById('guess-reveal-number');
  const revealName = document.getElementById('guess-reveal-name');
  const revealTypes = document.getElementById('guess-reveal-types');
  const megaTrigger = document.getElementById('guess-mega-trigger');
  const silhouetteContainer = document.querySelector('.silhouette-container');

  if (revealMeta) {
    revealMeta.style.display = 'none';
    revealMeta.style.removeProperty('--guess-accent');
  }
  if (generationBurst) {
    generationBurst.classList.remove('is-visible');
    generationBurst.style.display = '';
  }
  if (generationLogo) {
    generationLogo.src = '';
    generationLogo.alt = '';
  }
  if (revealNumber) revealNumber.textContent = '';
  if (revealName) revealName.textContent = '';
  if (revealTypes) revealTypes.innerHTML = '';
  if (megaTrigger) {
    megaTrigger.style.display = 'none';
    megaTrigger.classList.remove('is-active');
  }
  if (silhouetteContainer) {
    silhouetteContainer.classList.remove('guess-mega-active');
    silhouetteContainer.style.removeProperty('--guess-mega-glow');
    silhouetteContainer.style.removeProperty('--guess-mega-secondary');
  }
  currentMegaIndex = -1;
}

function renderRevealMeta(pokemon) {
  if (!pokemon) return;

  const revealMeta = document.getElementById('guess-reveal-meta');
  const generationBurst = document.getElementById('guess-generation-burst');
  const generationLogo = document.getElementById('guess-generation-logo');
  const revealNumber = document.getElementById('guess-reveal-number');
  const pokemonId = Number(pokemon.id || 0);

  if (revealMeta) {
    revealMeta.style.display = '';
  }

  if (generationLogo) {
    generationLogo.src = pokemon.generation_logo || '';
    generationLogo.alt = pokemon.generation || 'Generation';
  }

  if (generationBurst) {
    generationBurst.classList.remove('is-visible');
    void generationBurst.offsetWidth;
    if (pokemon.generation_logo) {
      generationBurst.style.display = '';
      generationBurst.classList.add('is-visible');
    } else {
      generationBurst.style.display = 'none';
    }
  }

  if (revealNumber) {
    revealNumber.textContent = pokemonId ? `#${String(pokemonId).padStart(4, '0')}` : '';
  }

  applyRevealVariant();
}

function buildHintBadge(label, text) {
  return `<span class="gs-hint"><em>${escapeGuessHtml(label)}</em>${escapeGuessHtml(text)}</span>`;
}

function bindSuggestions() {
  if (suggestionsBound) return;
  const input = document.getElementById('answer-input');
  const suggestions = document.getElementById('answer-suggestions');
  if (!input || !suggestions) return;

  input.addEventListener('input', () => {
    if (input.value.trim().length < 1) {
      suggestions.innerHTML = '';
    }
  });

  suggestionsBound = true;
}

function bindMegaTrigger() {
  const megaTrigger = document.getElementById('guess-mega-trigger');
  if (!megaTrigger || megaTrigger.dataset.bound === '1') return;

  megaTrigger.addEventListener('click', () => {
    const megaForms = Array.isArray(currentPokemon?.mega_evolutions) ? currentPokemon.mega_evolutions : [];
    if (!megaForms.length || gameActive) return;

    if (currentMegaIndex < 0) {
      currentMegaIndex = 0;
    } else if (currentMegaIndex + 1 < megaForms.length) {
      currentMegaIndex += 1;
    } else {
      currentMegaIndex = -1;
    }

    applyRevealVariant({ animate: true });
  });

  megaTrigger.dataset.bound = '1';
}

function updateTimerDisplay() {
  const timerDisplay = document.getElementById('timer-display');
  if (!timerDisplay) return;

  timerDisplay.textContent = String(remainingSeconds);
  timerDisplay.classList.remove('is-warning', 'is-danger');
  if (remainingSeconds <= 5) {
    timerDisplay.classList.add('is-danger');
  } else if (remainingSeconds <= 8) {
    timerDisplay.classList.add('is-warning');
  }
}

function stopRoundTimer() {
  if (timerHandle) {
    window.clearInterval(timerHandle);
    timerHandle = null;
  }
}

function startRoundTimer() {
  stopRoundTimer();
  remainingSeconds = guessConfig.timeLimit;
  updateTimerDisplay();

  timerHandle = window.setInterval(() => {
    remainingSeconds -= 1;
    updateTimerDisplay();
    if (remainingSeconds <= 0) {
      stopRoundTimer();
      resolveRound(false, { timedOut: true });
    }
  }, 1000);
}

function updateProgress() {
  const answeredCount = correctCount + wrongCount;
  const remainingCount = Math.max(guessConfig.roundCount - answeredCount, 0);
  const displayRound = gameActive ? currentRound : answeredCount;
  const progressPercent = guessConfig.roundCount
    ? Math.min(100, (answeredCount / guessConfig.roundCount) * 100)
    : 0;

  const progressLabel = document.getElementById('round-progress-label');
  const progressFill = document.getElementById('guess-progress-fill');
  const progressBar = document.querySelector('.guess-progress-bar');
  const remainingDisplay = document.getElementById('remaining-display');
  const correctDisplay = document.getElementById('correct-display');

  if (progressLabel) {
    progressLabel.textContent = `${displayRound} / ${guessConfig.roundCount}`;
  }
  if (progressFill) {
    progressFill.style.width = `${progressPercent}%`;
  }
  if (progressBar) {
    progressBar.setAttribute('aria-valuenow', String(Math.round(progressPercent)));
  }
  if (remainingDisplay) {
    remainingDisplay.textContent = `${remainingCount} Pokémon restant${remainingCount > 1 ? 's' : ''}`;
  }
  if (correctDisplay) {
    correctDisplay.textContent = `${correctCount} réussi${correctCount > 1 ? 's' : ''}`;
  }
}

function updateScores() {
  const scoreDisplay = document.getElementById('score-display');
  const streakDisplay = document.getElementById('streak-display');
  const revealStatus = document.getElementById('reveal-status');

  if (scoreDisplay) scoreDisplay.textContent = String(score);
  if (streakDisplay) streakDisplay.textContent = String(streak);
  if (gameActive && revealStatus) {
    revealStatus.textContent = 'Identifie ce Pokémon !';
  }
  updateProgress();
}

function checkAchievements() {
  const achievements = JSON.parse(localStorage.getItem('dk_achievements') || '[]');
  if (streak >= 5 && !achievements.includes('guess_5')) {
    achievements.push('guess_5');
    localStorage.setItem('dk_achievements', JSON.stringify(achievements));
  }
}

function showPreparationShell(stepIndex = 0) {
  const prepShell = document.getElementById('guess-prep-shell');
  if (prepShell) prepShell.style.display = '';
  switchSetupStep(stepIndex, { instant: true });
  syncPrepTrackHeight();
}

function hidePreparationShell() {
  const prepShell = document.getElementById('guess-prep-shell');
  if (prepShell) prepShell.style.display = 'none';
}

function hideGameArea() {
  const gameArea = document.getElementById('game-area');
  if (gameArea) gameArea.style.display = 'none';
}

function showGameArea() {
  const gameArea = document.getElementById('game-area');
  if (gameArea) gameArea.style.display = '';
}

function resetRoundInterface() {
  const resultArea = document.getElementById('result-area');
  const answerSection = document.getElementById('answer-section');
  const answerInput = document.getElementById('answer-input');
  const revealStatus = document.getElementById('reveal-status');
  const hintsContainer = document.getElementById('hints-container');
  const hintButton = document.getElementById('hint-btn');
  const suggestions = document.getElementById('answer-suggestions');
  const silhouette = document.getElementById('silhouette-img');
  const nextButton = document.getElementById('next-round-btn');
  const sessionSummary = document.getElementById('guess-session-summary');

  if (resultArea) resultArea.style.display = 'none';
  if (sessionSummary) sessionSummary.style.display = 'none';
  if (answerSection) answerSection.style.display = '';
  if (answerInput) {
    answerInput.value = '';
    answerInput.disabled = false;
  }
  if (revealStatus) revealStatus.textContent = 'Identifie ce Pokémon !';
  if (hintsContainer) {
    hintsContainer.innerHTML = '<span class="gs-muted">Le chrono continue pendant les indices.</span>';
  }
  if (hintButton) {
    hintButton.disabled = false;
    hintButton.innerHTML = '<i class="bi bi-lightbulb"></i>Voir un indice';
  }
  if (suggestions) suggestions.innerHTML = '';
  if (nextButton) {
    nextButton.innerHTML = 'Pokémon suivant <i class="bi bi-arrow-right dk-arrow"></i>';
    nextButton.onclick = nextRound;
  }

  resetRevealMeta();

  if (silhouette) {
    silhouette.classList.remove('revealed', 'guess-mega-transforming');
    silhouette.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
    silhouette.alt = 'Pokémon mystère';
  }
}

function buildGuessApiUrl() {
  const params = new URLSearchParams();
  if (guessConfig.regions.length) {
    params.set('regions', guessConfig.regions.join(','));
  }
  if (usedPokemonSlugs.size) {
    params.set('exclude', Array.from(usedPokemonSlugs).join(','));
  }
  return `/api/guess/pokemon?${params.toString()}`;
}

async function nextRound() {
  if (currentRound >= guessConfig.roundCount) {
    finishSession();
    return;
  }

  hintsUsed = 0;
  gameActive = true;
  currentMegaIndex = -1;
  currentRound += 1;

  stopRoundTimer();
  resetRoundInterface();
  updateScores();

  const revealStatus = document.getElementById('reveal-status');
  const silhouette = document.getElementById('silhouette-img');

  try {
    const response = await fetch(buildGuessApiUrl());
    const data = await response.json();
    if (!response.ok || !data || !data.name) {
      throw new Error(data?.error || 'Erreur de chargement');
    }

    currentPokemon = data;
    usedPokemonSlugs.add(String(data.name || '').trim().toLowerCase());

    if (silhouette) {
      silhouette.src = data.sprite || '';
      silhouette.alt = 'Pokémon mystère';
      silhouette.onerror = () => {};
    }

    bindSuggestions();
    bindMegaTrigger();
    startRoundTimer();
    updateScores();

    const answerInput = document.getElementById('answer-input');
    if (answerInput) answerInput.focus();
  } catch (error) {
    gameActive = false;
    currentRound = Math.max(0, currentRound - 1);
    if (revealStatus) revealStatus.textContent = 'Erreur de chargement. Réessaie.';
    if (silhouette) silhouette.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
    updateScores();
  }
}

function renderSessionSummary() {
  const summaryCard = document.getElementById('guess-session-summary');
  const summaryText = document.getElementById('guess-summary-text');
  const summaryScore = document.getElementById('guess-summary-score');
  const summaryCorrect = document.getElementById('guess-summary-correct');
  const summaryWrong = document.getElementById('guess-summary-wrong');
  const summaryTimer = document.getElementById('guess-summary-timer');
  const summaryBestCombo = document.getElementById('guess-summary-best-combo');
  const summaryHints = document.getElementById('guess-summary-hints');
  const summaryPenalties = document.getElementById('guess-summary-penalties');

  if (summaryText) {
    summaryText.textContent = `${summarizeRegionSelection()} · ${guessConfig.roundCount} Pokémon · ${guessConfig.timeLimit} s par Pokémon`;
  }
  if (summaryScore) summaryScore.textContent = String(score);
  if (summaryCorrect) summaryCorrect.textContent = String(correctCount);
  if (summaryWrong) summaryWrong.textContent = String(wrongCount);
  if (summaryTimer) summaryTimer.textContent = `${guessConfig.timeLimit} s`;
  if (summaryBestCombo) summaryBestCombo.textContent = String(bestCombo);
  if (summaryHints) summaryHints.textContent = String(totalHintsUsed);
  if (summaryPenalties) summaryPenalties.textContent = `${totalPenaltyPoints} pts`;
  if (summaryCard) summaryCard.style.display = '';
}

function finishSession() {
  stopRoundTimer();
  gameActive = false;
  sessionFinished = true;
  renderSessionSummary();

  const nextButton = document.getElementById('next-round-btn');
  if (nextButton) {
    nextButton.innerHTML = '<i class="bi bi-arrow-counterclockwise"></i>Rejouer';
    nextButton.onclick = restartGame;
  }

  updateScores();
  refreshMegaTrigger();
}

function resolveRound(isCorrect, options = {}) {
  if (!currentPokemon || !gameActive) return;

  const timedOut = Boolean(options.timedOut);
  const silhouette = document.getElementById('silhouette-img');
  const resultArea = document.getElementById('result-area');
  const resultIcon = document.getElementById('result-icon');
  const resultText = document.getElementById('result-text');
  const revealStatus = document.getElementById('reveal-status');
  const answerSection = document.getElementById('answer-section');
  const detailLink = document.getElementById('result-detail-link');

  stopRoundTimer();
  gameActive = false;

  if (silhouette) silhouette.classList.add('revealed');
  renderRevealMeta(currentPokemon);
  if (window.dkSound) window.dkSound.cry(currentPokemon.cry || currentPokemon.id);

  if (resultArea) resultArea.style.display = '';
  if (answerSection) answerSection.style.display = 'none';

  const best = parseInt(localStorage.getItem('dk_best_guess') || '0', 10);
  const displayName = currentPokemon.display_name || currentPokemon.name || 'Pokémon';
  if (resultArea) resultArea.classList.toggle('is-win', isCorrect);
  if (resultArea) resultArea.classList.toggle('is-lose', !isCorrect);

  if (isCorrect) {
    streak += 1;
    bestCombo = Math.max(bestCombo, streak);
    const comboBonus = streak;
    const roundPoints = correctPoints + comboBonus;
    score += roundPoints;
    correctCount += 1;

    if (resultIcon) resultIcon.innerHTML = '<i class="bi bi-check-lg"></i>';
    if (resultText) {
      resultText.innerHTML = `<strong>Bien vu, c'est ${escapeGuessHtml(displayName)} !</strong><span>+${correctPoints} pts · bonus combo +${comboBonus}</span>`;
    }
    if (revealStatus) {
      revealStatus.textContent = 'Mystère résolu !';
    }
    if (score > best) localStorage.setItem('dk_best_guess', String(score));
    checkAchievements();
  } else {
    score -= wrongPenalty;
    streak = 0;
    wrongCount += 1;
    totalPenaltyPoints += wrongPenalty;

    if (resultIcon) resultIcon.innerHTML = '<i class="bi bi-x-lg"></i>';
    if (resultText) {
      resultText.innerHTML = `<strong>${timedOut ? 'Temps écoulé' : 'Raté'} : c'était ${escapeGuessHtml(displayName)}</strong><span>−${wrongPenalty} pts</span>`;
    }
    if (revealStatus) {
      revealStatus.textContent = timedOut ? 'Chrono terminé' : 'Pokémon révélé';
    }
  }

  if (detailLink) {
    detailLink.href = `/pokemon/${currentPokemon.name}`;
  }

  updateScores();
  refreshMegaTrigger();

  if (currentRound >= guessConfig.roundCount) {
    finishSession();
  }
}

function revealHint() {
  if (!currentPokemon || !gameActive) return;

  hintsUsed += 1;
  totalHintsUsed += 1;

  const container = document.getElementById('hints-container');
  const button = document.getElementById('hint-btn');
  if (!container) return;

  container.innerHTML = '';

  for (let index = 1; index <= hintsUsed; index += 1) {
    let text = '';

    let label = '';
    if (index === 1) { label = 'Type'; text = (currentPokemon.type_labels || currentPokemon.types || []).join(', '); }
    else if (index === 2) { label = 'Génération'; text = String(currentPokemon.generation || '?'); }
    else if (index === 3) { label = 'Initiale'; text = String(currentPokemon.first_letter || '?').toUpperCase(); }
    else if (index === 4) { label = 'Lettres'; text = String(currentPokemon.name_length || '?'); }

    container.innerHTML += buildHintBadge(label, text);
  }

  if (button && hintsUsed >= maxHints) {
    button.disabled = true;
    button.innerHTML = '<i class="bi bi-lightbulb-off"></i>Plus d\'indices';
  }
}

function submitAnswer() {
  if (!currentPokemon || !gameActive) return;

  const input = document.getElementById('answer-input');
  const answer = normalizeGuessValue(input?.value);
  if (!answer) {
    if (input) input.focus();
    return;
  }

  const displayName = currentPokemon.display_name || currentPokemon.name || 'Pokémon';
  const acceptedAnswers = new Set(
    [
      currentPokemon.name,
      currentPokemon.name ? currentPokemon.name.replace(/-/g, ' ') : '',
      displayName,
      ...(currentPokemon.accepted_answers || []),
    ]
      .map(normalizeGuessValue)
      .filter(Boolean)
  );

  resolveRound(acceptedAnswers.has(answer), { timedOut: false });
}

function resetSessionState() {
  score = 0;
  streak = 0;
  hintsUsed = 0;
  currentRound = 0;
  correctCount = 0;
  wrongCount = 0;
  bestCombo = 0;
  totalHintsUsed = 0;
  totalPenaltyPoints = 0;
  remainingSeconds = guessConfig.timeLimit;
  currentPokemon = null;
  currentMegaIndex = -1;
  sessionFinished = false;
  usedPokemonSlugs.clear();
  stopRoundTimer();
  resetRevealMeta();
  updateScores();
  updateTimerDisplay();
}

function startConfiguredGame() {
  if (!guessConfig.regions.length) {
    showConfigError('Sélectionne au moins une région pour lancer la partie.');
    return;
  }

  hideConfigError();
  resetSessionState();
  hidePreparationShell();
  showGameArea();
  setDifficultyBadge();
  nextRound();
}

function restartGame() {
  resetSessionState();
  hidePreparationShell();
  showGameArea();
  setDifficultyBadge();
  nextRound();
}

function quitGame() {
  resetSessionState();
  hideGameArea();
  showPreparationShell(0);
}

function initializeGuessGame() {
  refreshRegionButtons();
  setGuessTimer(guessConfig.timeLimit);
  setGuessRounds(guessConfig.roundCount);
  updateConfigPreview();
  bindSuggestions();
  bindMegaTrigger();
  updateTimerDisplay();
  updateProgress();
  syncPrepTrackHeight();
  window.addEventListener('resize', syncPrepTrackHeight);
}

window.openSetupStep = openSetupStep;
window.backToRulesStep = backToRulesStep;
window.openSetupStepFromGame = openSetupStepFromGame;
window.toggleGuessRegion = toggleGuessRegion;
window.selectAllGuessRegions = selectAllGuessRegions;
window.setGuessTimer = setGuessTimer;
window.setGuessRounds = setGuessRounds;
window.startConfiguredGame = startConfiguredGame;
window.nextRound = nextRound;
window.submitAnswer = submitAnswer;
window.revealHint = revealHint;
window.quitGame = quitGame;
window.restartGame = restartGame;

initializeGuessGame();
