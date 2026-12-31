// DKmon — application de bureau.
// Démarre le serveur Flask empaqueté (dkmon-server.exe), attend qu'il réponde,
// puis l'affiche dans une fenêtre sans cadre avec une barre de titre DKmon.
const { app, BaseWindow, WebContentsView, Menu, Tray, Notification, dialog, ipcMain, shell } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');

const PREFERRED_PORT = 47823; // port fixe : le localStorage (favoris, équipe, badges) est lié au port
const TITLEBAR_HEIGHT = 40;
const COLORS = { navy: '#0a0838', yellow: '#ffcb05' };
const IS_DEV = !app.isPackaged;
const SMOKE = process.env.DKMON_SMOKE === '1'; // test automatique : capture puis quitte
const APP_ID = 'com.dkmon.app'; // identique à build.appId (notifications Windows)
// electron-builder n'embarque pas le dossier build/ : l'icône est copiée à côté de l'app (extraResources)
const ICON_PATH = app.isPackaged
  ? path.join(process.resourcesPath, 'icon.ico')
  : path.join(__dirname, 'build', 'icon.ico');

let win = null;
let titlebar = null;
let content = null;
let server = null;
let serverPort = null;
let quitting = false;
let tray = null;
let dailyTimer = null;
let activeNotice = null; // gardée en mémoire, et fermée à la sortie (sinon Windows bloque la fermeture)

/* ---------------- Instance unique ---------------- */
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (!win) return;
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  });
}

/* ---------------- Fichiers ---------------- */
function serverExecutable() {
  if (process.env.DKMON_SERVER_EXE) return process.env.DKMON_SERVER_EXE;
  return app.isPackaged
    ? path.join(process.resourcesPath, 'server', 'dkmon-server.exe')
    : path.join(__dirname, '..', 'dist', 'dkmon-server', 'dkmon-server.exe');
}

const stateFile = () => path.join(app.getPath('userData'), 'window-state.json');

function loadWindowState() {
  try {
    return JSON.parse(fs.readFileSync(stateFile(), 'utf8'));
  } catch {
    return { width: 1360, height: 860, maximized: false };
  }
}

/* Préférences de l'appli (zoom…) */
const prefsFile = () => path.join(app.getPath('userData'), 'preferences.json');
let prefs = { zoom: 1, closeToTray: true };
function loadPrefs() {
  try { prefs = { ...prefs, ...JSON.parse(fs.readFileSync(prefsFile(), 'utf8')) }; } catch { /* valeurs par défaut */ }
}
function savePrefs() {
  try { fs.writeFileSync(prefsFile(), JSON.stringify(prefs)); } catch { /* non vital */ }
}

function saveWindowState() {
  if (!win || win.isDestroyed()) return;
  const bounds = win.isMaximized() || win.isFullScreen() ? win.getNormalBounds() : win.getBounds();
  try {
    fs.writeFileSync(stateFile(), JSON.stringify({ ...bounds, maximized: win.isMaximized() }));
  } catch { /* état non vital */ }
}

/* ---------------- Serveur ---------------- */
function isPortFree(port) {
  return new Promise((resolve) => {
    const probe = net.createServer();
    probe.once('error', () => resolve(false));
    probe.once('listening', () => probe.close(() => resolve(true)));
    probe.listen(port, '127.0.0.1');
  });
}

async function choosePort() {
  if (await isPortFree(PREFERRED_PORT)) return PREFERRED_PORT;
  return new Promise((resolve) => {
    const probe = net.createServer();
    probe.listen(0, '127.0.0.1', () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

function startServer(port) {
  const exe = serverExecutable();
  if (!fs.existsSync(exe)) throw new Error(`Serveur introuvable :\n${exe}`);

  const logDir = app.getPath('logs');
  fs.mkdirSync(logDir, { recursive: true });
  const log = fs.createWriteStream(path.join(logDir, 'server.log'), { flags: 'w' });

  server = spawn(exe, [], {
    env: {
      ...process.env,
      PORT: String(port),
      DKMON_USER_DATA: app.getPath('userData'),
      DKMON_DESKTOP: '1',
      DKMON_OFFLINE: '1',
    },
    windowsHide: true,
  });
  server.stdout.pipe(log);
  server.stderr.pipe(log);
  server.on('exit', (code) => {
    server = null;
    if (!quitting) {
      dialog.showErrorBox('DKmon', `Le serveur DKmon s'est arrêté (code ${code}).\nJournal : ${path.join(logDir, 'server.log')}`);
      app.quit();
    }
  });
}

function ping(port) {
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port, path: '/api/healthz', timeout: 2000 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

async function waitForServer(port, timeoutMs = 90000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (!server) return false;
    if (await ping(port)) return true;
    await new Promise((r) => setTimeout(r, 300));
  }
  return false;
}

function stopServer() {
  if (!server) return;
  const pid = server.pid;
  server = null;
  // child.kill() ne tue pas les sous-processus sous Windows
  spawn('taskkill', ['/pid', String(pid), '/T', '/F'], { windowsHide: true });
}

/* ---------------- Fenêtre ---------------- */
function isLocalUrl(url) {
  return serverPort !== null && url.startsWith(`http://127.0.0.1:${serverPort}`);
}

function layout() {
  if (!win || win.isDestroyed()) return;
  const { width, height } = win.getContentBounds();
  const top = win.isFullScreen() ? 0 : TITLEBAR_HEIGHT;
  titlebar.setBounds({ x: 0, y: 0, width, height: top });
  content.setBounds({ x: 0, y: top, width, height: Math.max(0, height - top) });
}

function sendNavState() {
  if (!titlebar || titlebar.webContents.isDestroyed()) return;
  const history = content.webContents.navigationHistory;
  titlebar.webContents.send('nav-state', {
    canGoBack: history.canGoBack(),
    canGoForward: history.canGoForward(),
    title: content.webContents.getTitle(),
    loading: content.webContents.isLoading(),
  });
}

/* ---------------- Zoom ---------------- */
const ZOOM_STEPS = [0.5, 0.67, 0.75, 0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];

function sendZoomState() {
  if (!titlebar || titlebar.webContents.isDestroyed()) return;
  titlebar.webContents.send('zoom-state', { factor: prefs.zoom });
}

function applyZoom() {
  if (!content || content.webContents.isDestroyed()) return;
  content.webContents.setZoomFactor(prefs.zoom);
  sendZoomState();
}

function setZoom(action) {
  const current = prefs.zoom;
  let next = 1;
  if (action === 'in') next = ZOOM_STEPS.find((z) => z > current + 0.001) || ZOOM_STEPS[ZOOM_STEPS.length - 1];
  else if (action === 'out') next = [...ZOOM_STEPS].reverse().find((z) => z < current - 0.001) || ZOOM_STEPS[0];
  prefs.zoom = next;
  savePrefs();
  applyZoom();
}

/* ---------------- Thème et recherche ---------------- */
let themeState = { theme: 'light', mode: 'auto' };

function sendThemeState() {
  if (!titlebar || titlebar.webContents.isDestroyed()) return;
  titlebar.webContents.send('theme-state', themeState);
}

function setThemeMode(mode) {
  if (!content || !['light', 'dark', 'auto'].includes(mode)) return;
  const wc = content.webContents;
  wc.executeJavaScript(`window.dkTheme && window.dkTheme.set(${JSON.stringify(mode)})`)
    .then(() => wc.send('content:report-theme'))
    .catch(() => {});
}

function openSearch() {
  if (!content) return;
  content.webContents.focus();
  content.webContents.executeJavaScript('window.dkOpenSearch && window.dkOpenSearch()').catch(() => {});
}

function createWindow() {
  const state = loadWindowState();
  win = new BaseWindow({
    x: state.x,
    y: state.y,
    width: state.width || 1360,
    height: state.height || 860,
    minWidth: 1024,
    minHeight: 640,
    title: 'DKmon',
    icon: ICON_PATH,
    backgroundColor: COLORS.navy,
    titleBarStyle: 'hidden',
    titleBarOverlay: { color: COLORS.navy, symbolColor: '#ffffff', height: TITLEBAR_HEIGHT },
    show: false,
  });
  if (state.maximized) win.maximize();

  titlebar = new WebContentsView({
    webPreferences: {
      preload: path.join(__dirname, 'preload-titlebar.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  content = new WebContentsView({
    webPreferences: {
      preload: path.join(__dirname, 'preload-content.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  titlebar.setBackgroundColor(COLORS.navy);
  content.setBackgroundColor(COLORS.navy);
  win.contentView.addChildView(content);
  win.contentView.addChildView(titlebar);
  layout();

  titlebar.webContents.loadFile(path.join(__dirname, 'titlebar.html'));
  content.webContents.loadFile(path.join(__dirname, 'splash.html'));

  win.on('resize', layout);
  win.on('maximize', layout);
  win.on('unmaximize', layout);
  win.on('enter-full-screen', layout);
  win.on('leave-full-screen', layout);
  win.on('close', (event) => {
    saveWindowState();
    // Fermer la fenêtre la range dans la zone de notification (sauf « Quitter » ou arrêt de Windows)
    if (!quitting && !SMOKE && tray && prefs.closeToTray) {
      event.preventDefault();
      win.hide();
      showTrayHintOnce();
    }
  });
  win.on('session-end', () => { quitting = true; }); // arrêt / déconnexion de Windows : ne rien bloquer
  win.on('closed', () => { win = null; app.quit(); });
  titlebar.webContents.once('did-finish-load', () => win && win.show());
  titlebar.webContents.on('did-finish-load', () => { sendZoomState(); sendThemeState(); });

  const wc = content.webContents;
  // Liens externes : navigateur par défaut, jamais dans l'app
  wc.setWindowOpenHandler(({ url }) => {
    if (isLocalUrl(url)) wc.loadURL(url);
    else if (/^https?:/i.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  wc.on('will-navigate', (event, url) => {
    if (url.startsWith('file:') || isLocalUrl(url)) return;
    event.preventDefault();
    if (/^https?:/i.test(url)) shell.openExternal(url);
  });
  ['did-navigate', 'did-navigate-in-page', 'page-title-updated', 'did-start-loading', 'did-stop-loading']
    .forEach((evt) => wc.on(evt, sendNavState));
  wc.on('did-finish-load', applyZoom);
  // Ctrl + molette
  wc.on('zoom-changed', (_event, direction) => setZoom(direction === 'in' ? 'in' : 'out'));

  // Raccourcis clavier
  const onKey = (event, input) => {
    if (input.type !== 'keyDown') return;
    const key = input.key;
    if (key === 'F5' || (input.control && key.toLowerCase() === 'r')) { wc.reload(); event.preventDefault(); }
    else if (key === 'F11') { win.setFullScreen(!win.isFullScreen()); event.preventDefault(); }
    else if (input.alt && key === 'ArrowLeft') { if (wc.navigationHistory.canGoBack()) wc.navigationHistory.goBack(); event.preventDefault(); }
    else if (input.alt && key === 'ArrowRight') { if (wc.navigationHistory.canGoForward()) wc.navigationHistory.goForward(); event.preventDefault(); }
    else if (input.alt && key === 'Home') { if (serverPort) wc.loadURL(`http://127.0.0.1:${serverPort}/`); event.preventDefault(); }
    else if (input.control && !input.alt && (key === '+' || key === '=' || input.code === 'NumpadAdd')) { setZoom('in'); event.preventDefault(); }
    else if (input.control && !input.alt && (key === '-' || key === '_' || input.code === 'NumpadSubtract')) { setZoom('out'); event.preventDefault(); }
    else if (input.control && !input.alt && (input.code === 'Digit0' || input.code === 'Numpad0' || key === '0' || key === 'à')) { setZoom('reset'); event.preventDefault(); }
    else if (input.control && !input.alt && key.toLowerCase() === 'k' && !content.webContents.isFocused()) { openSearch(); event.preventDefault(); }
    else if (IS_DEV && input.control && input.shift && key.toLowerCase() === 'i') { wc.toggleDevTools(); event.preventDefault(); }
  };
  wc.on('before-input-event', onKey);
  titlebar.webContents.on('before-input-event', onKey);
}

ipcMain.on('titlebar:nav', (_event, action) => {
  if (!content) return;
  const wc = content.webContents;
  const history = wc.navigationHistory;
  if (action === 'back' && history.canGoBack()) history.goBack();
  else if (action === 'forward' && history.canGoForward()) history.goForward();
  else if (action === 'reload') wc.reload();
  else if (action === 'home' && serverPort) wc.loadURL(`http://127.0.0.1:${serverPort}/`);
});

ipcMain.on('titlebar:zoom', (_event, action) => setZoom(action));
ipcMain.on('titlebar:theme', (_event, mode) => setThemeMode(mode));
ipcMain.on('titlebar:search', openSearch);
ipcMain.on('content:theme', (event, state) => {
  if (!content || event.sender !== content.webContents) return;
  themeState = {
    theme: state && state.theme === 'dark' ? 'dark' : 'light',
    mode: state && ['light', 'dark'].includes(state.mode) ? state.mode : 'auto',
  };
  sendThemeState();
});

ipcMain.on('titlebar:toggle-maximize', () => {
  if (!win) return;
  if (win.isMaximized()) win.unmaximize();
  else win.maximize();
});

/* ---------------- Icône de la zone de notification ---------------- */
function showWindow() {
  if (!win) return;
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
  if (content) content.webContents.focus();
}

function openPage(pagePath) {
  if (!content || !serverPort) return;
  content.webContents.loadURL(`http://127.0.0.1:${serverPort}${pagePath}`);
  showWindow();
}

function showNotice(options, onClick) {
  if (!Notification.isSupported()) return null;
  const notice = new Notification({ icon: ICON_PATH, ...options });
  if (onClick) notice.on('click', onClick);
  notice.on('close', () => { if (activeNotice === notice) activeNotice = null; });
  if (activeNotice) activeNotice.close();
  activeNotice = notice;
  notice.show();
  return notice;
}

function showTrayHintOnce() {
  if (prefs.trayHintShown) return;
  prefs.trayHintShown = true;
  savePrefs();
  showNotice({
    title: 'DKmon reste ouvert',
    body: 'DKmon continue dans la zone de notification. Clic droit sur son icône pour le quitter.',
    silent: true,
  }, showWindow);
}

function buildTrayMenu() {
  return Menu.buildFromTemplate([
    { label: 'Ouvrir DKmon', click: showWindow },
    { type: 'separator' },
    { label: 'Accueil', click: () => openPage('/') },
    { label: 'Pokédex', click: () => openPage('/pokedex') },
    { label: 'Défi du jour', click: () => openPage('/mini-jeux#daily') },
    { label: 'Mini-jeux', click: () => openPage('/mini-jeux') },
    { label: 'Mes favoris', click: () => openPage('/favoris') },
    { type: 'separator' },
    { label: 'Rechercher…', click: () => { showWindow(); openSearch(); } },
    { type: 'separator' },
    {
      label: 'Rester en arrière-plan à la fermeture',
      type: 'checkbox',
      checked: prefs.closeToTray !== false,
      click: (item) => { prefs.closeToTray = item.checked; savePrefs(); },
    },
    { label: 'Quitter DKmon', click: () => app.quit() },
  ]);
}

function createTray() {
  try {
    tray = new Tray(ICON_PATH);
  } catch {
    tray = null;
    return;
  }
  tray.setToolTip('DKmon');
  tray.setContextMenu(buildTrayMenu());
  tray.on('click', showWindow);
}

/* ---------------- Rappel du défi du jour ---------------- */
const localDate = () => new Date().toLocaleDateString('sv'); // AAAA-MM-JJ, heure locale

async function dailyStatus() {
  if (!content || content.webContents.isDestroyed()) return null;
  const today = localDate();
  try {
    return await content.webContents.executeJavaScript(`(() => {
      try {
        const all = JSON.parse(localStorage.getItem('dk_daily') || '{}');
        const entry = all[${JSON.stringify(today)}];
        return entry ? entry.status || 'playing' : 'none';
      } catch (e) { return 'none'; }
    })()`);
  } catch {
    return null;
  }
}

async function checkDaily(force = false) {
  const today = localDate();
  if (!force && prefs.lastDailyNotice === today) return { shown: false, reason: 'déjà prévenu' };
  const status = await dailyStatus();
  if (status === null) return { shown: false, reason: 'page indisponible' };
  if (status === 'won' || status === 'lost') return { shown: false, reason: `défi ${status}` };
  if (!Notification.isSupported()) return { shown: false, reason: 'notifications non prises en charge' };

  showNotice({
    title: 'Défi du jour',
    body: 'Un nouveau Pokémon mystère t\'attend. Garde ta série en vie !',
    silent: false,
  }, () => openPage('/mini-jeux#daily'));
  prefs.lastDailyNotice = today;
  savePrefs();
  return { shown: true, status };
}

function scheduleDailyReminder() {
  clearInterval(dailyTimer);
  // Premier rappel peu après le démarrage, puis vérification toutes les 30 min (changement de jour)
  setTimeout(() => checkDaily().catch(() => {}), 20000);
  dailyTimer = setInterval(() => checkDaily().catch(() => {}), 30 * 60 * 1000);
}

/* ---------------- Test automatique (DKMON_SMOKE=1) ---------------- */
async function smokeCapture() {
  const out = process.env.DKMON_SMOKE_OUT || path.join(app.getPath('temp'), 'dkmon-smoke');
  fs.mkdirSync(out, { recursive: true });
  // Capture tolérante : Chromium renvoie parfois UnknownVizError, on réessaie
  const capture = async (view, file) => {
    for (let i = 0; i < 5; i++) {
      try { fs.writeFileSync(path.join(out, file), (await view.webContents.capturePage()).toPNG()); return true; } catch { await new Promise((r) => setTimeout(r, 500)); }
    }
    return false;
  };
  try {
    await new Promise((r) => setTimeout(r, 6000));
    const shots = { titlebar: await capture(titlebar, 'titlebar.png'), content: await capture(content, 'content.png') };
    fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({
      port: serverPort,
      url: content.webContents.getURL(),
      title: content.webContents.getTitle(),
      bounds: win.getBounds(),
      shots,
      tray: Boolean(tray),
      notifications: Notification.isSupported(),
      daily: await dailyStatus(),
      dailyNotice: process.env.DKMON_SMOKE_NOTIFY === '1' ? await checkDaily(true) : null,
    }, null, 2));
  } catch (error) {
    fs.writeFileSync(path.join(out, 'error.txt'), String(error && error.stack || error));
  } finally {
    app.quit();
  }
}

/* ---------------- Cycle de vie ---------------- */
app.whenReady().then(async () => {
  Menu.setApplicationMenu(null);
  app.setAppUserModelId(APP_ID);
  loadPrefs();
  createWindow();
  createTray();
  try {
    serverPort = await choosePort();
    startServer(serverPort);
    if (!(await waitForServer(serverPort))) throw new Error("Le serveur DKmon n'a pas démarré à temps.");
    await content.webContents.loadURL(`http://127.0.0.1:${serverPort}/`);
    if (SMOKE) smokeCapture();
    else scheduleDailyReminder();
  } catch (error) {
    if (quitting) return;
    dialog.showErrorBox('DKmon', `${error.message}\n\nJournal : ${path.join(app.getPath('logs'), 'server.log')}`);
    app.quit();
  }
});

app.on('before-quit', () => {
  quitting = true;
  clearInterval(dailyTimer);
  if (activeNotice) { activeNotice.removeAllListeners(); activeNotice.close(); activeNotice = null; }
  if (tray) { tray.destroy(); tray = null; }
  saveWindowState();
  stopServer();
});
app.on('window-all-closed', () => app.quit());
process.on('exit', stopServer);
