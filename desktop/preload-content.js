// Préchargement de la page DKmon : signale le thème courant à la barre de titre.
// Aucune API n'est exposée à la page.
const { ipcRenderer } = require('electron');

function readMode() {
  try {
    const saved = localStorage.getItem('dk-theme');
    return saved === 'dark' || saved === 'light' ? saved : 'auto';
  } catch {
    return 'auto';
  }
}

function report() {
  const theme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  ipcRenderer.send('content:theme', { theme, mode: readMode() });
}

window.addEventListener('DOMContentLoaded', () => {
  report();
  new MutationObserver(report).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme'],
  });
});
// Le mode peut changer sans que le thème affiché change (ex. « auto » alors que Windows est déjà clair)
window.addEventListener('storage', report);
ipcRenderer.on('content:report-theme', report);
