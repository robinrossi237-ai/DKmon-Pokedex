// Pont sécurisé entre la barre de titre et le processus principal.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('dkTitlebar', {
  nav: (action) => ipcRenderer.send('titlebar:nav', action),
  toggleMaximize: () => ipcRenderer.send('titlebar:toggle-maximize'),
  onState: (callback) => ipcRenderer.on('nav-state', (_event, state) => callback(state)),
  zoom: (action) => ipcRenderer.send('titlebar:zoom', action),
  onZoom: (callback) => ipcRenderer.on('zoom-state', (_event, state) => callback(state)),
  setTheme: (mode) => ipcRenderer.send('titlebar:theme', mode),
  onTheme: (callback) => ipcRenderer.on('theme-state', (_event, state) => callback(state)),
  search: () => ipcRenderer.send('titlebar:search'),
});
