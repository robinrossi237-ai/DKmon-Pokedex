let questions = [];
let currentQ = 0;
let score = 0;
let answered = false;
let quizCategory = 'general';

async function startQuiz(category) {
  quizCategory = category;
  document.getElementById('quiz-menu').style.display = 'none';
  document.getElementById('quiz-game').style.display = '';
  document.getElementById('quiz-result').style.display = 'none';
  score = 0;
  currentQ = 0;
  answered = false;

  try {
    const data = await fetch(`/api/quiz/questions?category=${category}&count=10`).then(r => r.json());
    if (!data || !data.length) {
      alert('Impossible de charger les questions. Réessaie !');
      document.getElementById('quiz-menu').style.display = '';
      document.getElementById('quiz-game').style.display = 'none';
      return;
    }
    questions = data;
    document.getElementById('q-total').textContent = questions.length;
    showQuestion();
  } catch (e) {
    alert('Erreur réseau. Réessaie.');
    document.getElementById('quiz-menu').style.display = '';
    document.getElementById('quiz-game').style.display = 'none';
  }
}

function showQuestion() {
  if (currentQ >= questions.length) {
    showResult();
    return;
  }
  answered = false;
  const q = questions[currentQ];
  const pct = Math.round((currentQ / questions.length) * 100);

  document.getElementById('q-current').textContent = currentQ + 1;
  document.getElementById('q-score').textContent = score;
  document.getElementById('q-progress').style.width = pct + '%';
  document.getElementById('q-text').textContent = q.question;
  document.getElementById('q-feedback').style.display = 'none';

  const sprite = document.getElementById('q-sprite');
  sprite.style.opacity = '';
  sprite.src = q.sprite || '';

  const opts = document.getElementById('q-options');
  opts.innerHTML = (q.answers || []).map(a => `
    <div class="col-6">
      <button class="quiz-option" onclick="selectAnswer('${a.replace(/'/g,"\\'")}', this)">
        ${a}
      </button>
    </div>`).join('');
}

function selectAnswer(answer, btn) {
  if (answered) return;
  answered = true;

  const q = questions[currentQ];
  const correct = q.correct;
  const isCorrect = answer.toLowerCase() === correct.toLowerCase();

  document.querySelectorAll('.quiz-option').forEach(b => {
    b.disabled = true;
    if (b.textContent.trim().toLowerCase() === correct.toLowerCase()) b.classList.add('correct');
    if (b === btn && !isCorrect) b.classList.add('wrong');
  });

  if (window.dkSound) window.dkSound.cry(q.cry);

  if (isCorrect) {
    score++;
    showFeedback(true, `Correct ! ${correct}`);
  } else {
    showFeedback(false, `Raté ! La bonne réponse était : ${correct}`);
  }

  document.getElementById('q-score').textContent = score;

  setTimeout(() => {
    currentQ++;
    showQuestion();
  }, 1600);
}

function showFeedback(correct, msg) {
  const fb = document.getElementById('q-feedback');
  fb.style.display = '';
  document.getElementById('q-feedback-icon').textContent = correct ? '✅' : '❌';
  document.getElementById('q-feedback-text').textContent = msg;
  document.getElementById('q-feedback-text').style.color = correct ? '#22c55e' : '#ef4444';
}

function showResult() {
  document.getElementById('quiz-game').style.display = 'none';
  document.getElementById('quiz-result').style.display = '';

  const total = questions.length;
  const pct = Math.round((score / total) * 100);

  let emoji = '😅', msg = 'Continue à t\'entraîner !';
  if (pct === 100) { emoji = '🏆'; msg = 'Parfait ! Tu es un vrai expert Pokémon !'; }
  else if (pct >= 80) { emoji = '🥇'; msg = 'Excellent ! Très bon score !'; }
  else if (pct >= 60) { emoji = '🥈'; msg = 'Bien joué ! Tu t\'en sors très bien !'; }
  else if (pct >= 40) { emoji = '🥉'; msg = 'Pas mal ! Continue à apprendre !'; }

  document.getElementById('result-emoji').textContent = emoji;
  document.getElementById('final-score-display').textContent = `${score} / ${total}`;
  document.getElementById('final-message').textContent = msg;

  const best = parseInt(localStorage.getItem('dk_best_quiz') || '0');
  if (score > best) localStorage.setItem('dk_best_quiz', score);

  const achievements = JSON.parse(localStorage.getItem('dk_achievements') || '[]');
  if (score === total && !achievements.includes('quiz_10')) {
    achievements.push('quiz_10');
    localStorage.setItem('dk_achievements', JSON.stringify(achievements));
  }
}
