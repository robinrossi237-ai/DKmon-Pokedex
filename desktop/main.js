// DKmon — application de bureau.
// Démarre le serveur Flask empaqueté (dkmon-server.exe), attend qu'il réponde,
// puis l'affiche dans une fenêtre sans cadre avec une barre de titre DKmon.
const { app, BaseWindow, WebContentsView, Menu, dialog, ipcMain, shell } = require('electron');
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

let win = null;
let titlebar = null;
let content = null;
let server = null;
let serverPort = null;
let quitting = false;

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
    icon: path.join(__dirname, 'build', 'icon.ico'),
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
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true },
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
  win.on('close', saveWindowState);
  win.on('closed', () => { win = null; app.quit(); });
  titlebar.webContents.once('did-finish-load', () => win && win.show());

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

  // Raccourcis clavier
  const onKey = (event, input) => {
    if (input.type !== 'keyDown') return;
    const key = input.key;
    if (key === 'F5' || (input.control && key.toLowerCase() === 'r')) { wc.reload(); event.preventDefault(); }
    else if (key === 'F11') { win.setFullScreen(!win.isFullScreen()); event.preventDefault(); }
    else if (input.alt && key === 'ArrowLeft') { if (wc.navigationHistory.canGoBack()) wc.navigationHistory.goBack(); event.preventDefault(); }
    else if (input.alt && key === 'ArrowRight') { if (wc.navigationHistory.canGoForward()) wc.navigationHistory.goForward(); event.preventDefault(); }
    else if (input.alt && key === 'Home') { if (serverPort) wc.loadURL(`http://127.0.0.1:${serverPort}/`); event.preventDefault(); }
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

ipcMain.on('titlebar:toggle-maximize', () => {
  if (!win) return;
  if (win.isMaximized()) win.unmaximize();
  else win.maximize();
});

/* ---------------- Test automatique (DKMON_SMOKE=1) ---------------- */
async function smokeCapture() {
  const out = process.env.DKMON_SMOKE_OUT || path.join(app.getPath('temp'), 'dkmon-smoke');
  fs.mkdirSync(out, { recursive: true });
  await new Promise((r) => setTimeout(r, 6000));
  fs.writeFileSync(path.join(out, 'titlebar.png'), (await titlebar.webContents.capturePage()).toPNG());
  fs.writeFileSync(path.join(out, 'content.png'), (await content.webContents.capturePage()).toPNG());
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({
    port: serverPort,
    url: content.webContents.getURL(),
    title: content.webContents.getTitle(),
    bounds: win.getBounds(),
  }, null, 2));
  app.quit();
}

/* ---------------- Cycle de vie ---------------- */
app.whenReady().then(async () => {
  Menu.setApplicationMenu(null);
  createWindow();
  try {
    serverPort = await choosePort();
    startServer(serverPort);
    if (!(await waitForServer(serverPort))) throw new Error("Le serveur DKmon n'a pas démarré à temps.");
    await content.webContents.loadURL(`http://127.0.0.1:${serverPort}/`);
    if (SMOKE) smokeCapture();
  } catch (error) {
    if (quitting) return;
    dialog.showErrorBox('DKmon', `${error.message}\n\nJournal : ${path.join(app.getPath('logs'), 'server.log')}`);
    app.quit();
  }
});

app.on('before-quit', () => {
  quitting = true;
  saveWindowState();
  stopServer();
});
app.on('window-all-closed', () => app.quit());
process.on('exit', stopServer);
