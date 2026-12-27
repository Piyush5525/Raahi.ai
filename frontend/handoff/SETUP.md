# Run the backend on your computer

You need **Python 3.12**, about 3 GB of free disk and internet for the first setup. No GPU, no Google key, no Node.js.
Commands are for Windows PowerShell. On Mac or Linux write `python3.12` for `py -3.12` and
`.venv/bin/python` for `.\.venv\Scripts\python.exe`.

## Once

1. Unpack the project and open a terminal in its folder.
2. Install the packages (a few minutes):

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements-backend.txt
   ```

3. Make your settings file. If your screens do not run on port 5173, change the address in it:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```

4. Download the road map from OpenStreetMap (a few minutes; if it says that the server is busy, wait and run it again):

   ```powershell
   .\.venv\Scripts\python.exe backend\src\roads.py
   .\.venv\Scripts\python.exe backend\src\route_map.py fetch
   ```

## Every time

```powershell
.\.venv\Scripts\python.exe backend\src\api_run.py
```

Wait for the addresses. Check it: <http://127.0.0.1:8000/health> shows `{"status":"ok"}`. Stop it with Ctrl+C.
"No bus recording yet" and "THE RECORDER IS NOT RUNNING" are normal on your computer: arrival times then use assumed speeds.

**Passwords** are made at the first start and written to `backend\.env`, for example `RAAHI_DEMO_PASSWORD_SENDER`.
Users: `sender`, `sender2`, `dispatcher`, `driver` to `driver4`, `receiver` to `receiver4`, `authority`.
Which hospital or ambulance each one has is in `backend/config/demo_transfer.yaml`.

## Useful

| what | command |
|---|---|
| Does it all work? One whole transfer, about a minute | `.\.venv\Scripts\python.exe backend\scripts\run_workflow.py` |
| The same, when the hospital forgets to confirm, or with a basic ambulance | add `--scenario forgot` or `--scenario basic` |
| Start again with clean demo data (the backend may stay on) | `.\.venv\Scripts\python.exe backend\scripts\reset_demo.py` |

## On a real phone

A phone browser gives its position (GPS) only to a page on **https**, or on `http://localhost`. A page on
`http://192.168.x.x` gets no GPS, whatever you allow. So there are two ways, and neither puts anything on the internet.
These steps follow the documentation of Chrome, MDN, Vite and mkcert. **Nobody has tried them on a phone with this project yet.**

### With GPS, on Android: a USB cable (simplest and safest)

The phone opens your computer's pages as its own `localhost`. No certificate, no open port, nothing to allow in Windows.

1. On the phone: turn on Developer options, then **USB debugging**. Connect the cable.
2. Start the backend as always (**without** `--same-wifi`) and your screens on port 5173.
3. On the computer, in Chrome: open `chrome://inspect#devices`, tick **Discover USB devices**. On the phone, tap **Allow**.
4. Click **Port forwarding** and add these two lines, tick **Enable port forwarding**, then **Done**:

   | port | address |
   |---|---|
   | 5173 | localhost:5173 |
   | 8000 | 127.0.0.1:8000 |

5. In Chrome on the phone, open `http://localhost:5173`, sign in and allow the location.

If the phone is not listed, Windows needs the phone maker's USB driver. Afterwards turn USB debugging off.

### Without GPS: the same Wi-Fi

Good for looking at screens and buttons. Only in a network you trust, such as at home: it is not encrypted, so others in
the same network could read the passwords. Use the demo passwords only.

1. Start `.\.venv\Scripts\python.exe backend\src\api_run.py --same-wifi`. It prints your computer's address, for example `192.168.1.5`.
2. Put the address of your screens in `backend\.env`, for example
   `RAAHI_FRONTEND_ORIGINS=http://localhost:5173,http://192.168.1.5:5173`, and start it again. Browser pages from any other address are refused.
3. Let your screens call `http://192.168.1.5:8000` instead of `127.0.0.1`, and serve them to the network too (Vite: `npx vite --host 192.168.1.5`).
4. If Windows asks about **Python** or **Node.js**: tick **Private networks** only, leave **Public networks** empty, click **Allow access**.
   It does not reach the phone? In Settings > Network & internet > Wi-Fi > your network, choose **Private network**.
5. When done: Ctrl+C, and start without `--same-wifi`.

Login is needed as always. Five wrong passwords for one user lock that user for a minute; 20 from one device lock it for a minute.

### With GPS, on an iPhone: https inside your Wi-Fi

More work, so only if you need an iPhone. The backend stays closed: your dev server passes the calls on.

1. Install [mkcert](https://github.com/FiloSottile/mkcert), then run `mkcert -install` and `mkcert 192.168.1.5` with your computer's address.
2. In `vite.config.ts`, with those two files, and let the screens call `/api` on their own address:

   ```ts
   server: {
     host: "192.168.1.5",
     https: { key: fs.readFileSync("192.168.1.5-key.pem"), cert: fs.readFileSync("192.168.1.5.pem") },
     proxy: { "/api": { target: "http://127.0.0.1:8000", ws: true } },
   }
   ```

3. Send `rootCA.pem` (its folder: `mkcert -CAROOT`) to the iPhone, install it, and trust it under Settings > General > About > Certificate Trust Settings.
4. Open `https://192.168.1.5:5173`.

**Never share or commit `rootCA-key.pem` or the `-key.pem` file.** Afterwards remove the certificate from the iPhone and run `mkcert -uninstall`.

## If something is wrong

- **The browser says "blocked by CORS":** the address of your screens must be in `RAAHI_FRONTEND_ORIGINS` exactly, with the
  port and without a `/` at the end. `localhost` and `127.0.0.1` count as different. Restart the backend.
- **401 on every call:** send `Authorization: Bearer <token>`. After a deleted database, sign in again.
- **"only one usage of each socket address":** the backend is already running, or use `--port 8001`.
- **The AI says "off":** that is right without the model. Use `examples/post_referrals_from_note.json` to build that screen.
- **A phone cannot reach the backend:** that is right at first. See [On a real phone](#on-a-real-phone).
