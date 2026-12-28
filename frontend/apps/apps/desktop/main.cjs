/* One desktop app for Windows and Mac. It shows the pages of the RAAHI server itself, so the sign-in, the maps and the security rules are the same as
   in the browser. Without the server there is nothing true to show: a waiting page says so and tries again. */
const { app, BrowserWindow, Menu, net, session, shell } = require('electron');
const fs = require('node:fs');

/* This computer by default. Another server must use https: plain http would send the password in the open. */
const HOME = new URL(process.env.RAAHI_SERVER || 'http://127.0.0.1:8000/'), HERE = ['127.0.0.1', 'localhost'];
if (HOME.protocol !== 'https:' && !HERE.includes(HOME.hostname)) throw new Error('RAAHI_SERVER must start with https:// unless it is this computer.');
const WAIT = `data:text/html;charset=utf-8,${encodeURIComponent(`<!doctype html><title>RAAHI</title><style>body{font:18px/1.5 "Segoe UI",system-ui;display:grid;place-content:center;height:100vh;margin:0;padding:24px;background:#eceefc;color:#1d2147;max-width:34em;margin:auto}h1{font-size:28px;margin:0}</style><h1>The RAAHI server is not running</h1><p>Nothing is shown, because nothing would be up to date.</p><p>Start it on this computer: <b>backend\\scripts\\dev.ps1 backend</b>. This window opens it by itself.</p><p role="status">Looking for ${HOME.host}</p>`)}`;
const ours = url => { try { return new URL(url).origin === HOME.origin; } catch { return false; } };
const answers = async () => { try { return (await net.fetch(new URL('/health', HOME).href, { signal: AbortSignal.timeout(3000) })).ok; } catch { return false; } };

function open() {
  const win = new BrowserWindow({ width: 1360, height: 860, minWidth: 480, minHeight: 560, title: 'RAAHI', backgroundColor: '#dde1fb', autoHideMenuBar: true, webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false } }), page = win.webContents;
  /* Links open in the normal browser; the window itself never leaves the server's pages. */
  page.setWindowOpenHandler(({ url }) => { if (url.startsWith('https://')) void shell.openExternal(url); return { action: 'deny' }; });
  page.on('will-navigate', e => { if (!ours(e.url)) e.preventDefault(); });
  let looking = false;
  const look = async () => {
    if (looking || win.isDestroyed()) return;
    looking = true;
    if (!(await answers())) { if (!win.isDestroyed()) await win.loadURL(WAIT); do await new Promise(r => setTimeout(r, 2000)); while (!win.isDestroyed() && !(await answers())); }
    looking = false;
    if (!win.isDestroyed()) win.loadURL(HOME.href).catch(() => {});
  };
  page.on('did-fail-load', (_e, code, _why, url, main) => { if (main && code !== -3 && ours(url)) void look(); });
  void look();
  return win;
}
app.whenReady().then(() => {
  /* Only the full-screen button of our own pages. No place, camera, microphone or notifications: a driver shares the place from a phone. */
  const may = (permission, url) => permission === 'fullscreen' && ours(url);
  session.defaultSession.setPermissionRequestHandler((_page, permission, allow, about) => allow(may(permission, about.requestingUrl)));
  session.defaultSession.setPermissionCheckHandler((_page, permission, origin) => may(permission, origin));
  if (process.platform === 'darwin') Menu.setApplicationMenu(Menu.buildFromTemplate([{ role: 'appMenu' }, { role: 'editMenu' }, { role: 'viewMenu' }, { role: 'windowMenu' }]));
  const win = open();
  app.on('activate', () => { if (!BrowserWindow.getAllWindows().length) open(); });
  /* Used by the automated check only. */
  if (process.env.RAAHI_SCREENSHOT) setTimeout(async () => { fs.writeFileSync(process.env.RAAHI_SCREENSHOT, (await win.webContents.capturePage()).toPNG()); app.quit(); }, Number(process.env.RAAHI_SCREENSHOT_MS || 6000));
});
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
