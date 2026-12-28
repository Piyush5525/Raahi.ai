/* One desktop app for Windows and Mac. It shows the same dashboard as the website. */
const { app, BrowserWindow, Menu, net, protocol, session, shell } = require('electron');
const fs = require('node:fs'), path = require('node:path'), { pathToFileURL } = require('node:url');

const packed = path.join(__dirname, 'dashboard'), root = fs.existsSync(packed) ? packed : path.join(__dirname, '../dashboard/dist'), HOME = 'app://raahi/index.html';
protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } }]);

function open() {
  const win = new BrowserWindow({ width: 1360, height: 860, minWidth: 480, minHeight: 560, title: 'RAAHI', backgroundColor: '#dde1fb', autoHideMenuBar: true, webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false } });
  /* Links open in the normal browser; the window itself never leaves the dashboard. */
  win.webContents.setWindowOpenHandler(({ url }) => { if (url.startsWith('https://')) void shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('app://raahi/')) e.preventDefault(); });
  void win.loadURL(HOME);
  return win;
}
app.whenReady().then(() => {
  protocol.handle('app', req => {
    const file = path.normalize(path.join(root, decodeURIComponent(new URL(req.url).pathname)));
    if (file !== root && !file.startsWith(root + path.sep)) return new Response('Not found', { status: 404 });
    return net.fetch(pathToFileURL(file).toString());
  });
  session.defaultSession.setPermissionRequestHandler((_wc, _permission, allow) => allow(false));
  if (process.platform === 'darwin') Menu.setApplicationMenu(Menu.buildFromTemplate([{ role: 'appMenu' }, { role: 'editMenu' }, { role: 'viewMenu' }, { role: 'windowMenu' }]));
  const win = open();
  app.on('activate', () => { if (!BrowserWindow.getAllWindows().length) open(); });
  /* Used by the automated check only. */
  if (process.env.RAAHI_SCREENSHOT) setTimeout(async () => { fs.writeFileSync(process.env.RAAHI_SCREENSHOT, (await win.webContents.capturePage()).toPNG()); app.quit(); }, 4000);
});
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
