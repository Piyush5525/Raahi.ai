# Run the backend on your computer

You need **Python 3.12**, about 3 GB of free disk and internet for the first setup. No GPU, no Google key, no Node.js.
Commands are for Windows PowerShell. On Mac or Linux write `python3.12` for `py -3.12` and
`.venv/bin/python` for `.\.venv\Scripts\python.exe`.

## Once

1. Unpack the project and open a terminal in its folder.
2. Install the packages (a few minutes):

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-backend.txt
   ```

3. Make your settings file. If your screens do not run on port 5173, change the address in it:

   ```powershell
   Copy-Item .env.example .env
   ```

4. Download the road map from OpenStreetMap (a few minutes; if it says that the server is busy, wait and run it again):

   ```powershell
   .\.venv\Scripts\python.exe src\roads.py
   .\.venv\Scripts\python.exe src\route_map.py fetch
   ```

## Every time

```powershell
.\.venv\Scripts\python.exe src\api_run.py
```

Wait for the addresses. Check it: <http://127.0.0.1:8000/health> shows `{"status":"ok"}`. Stop it with Ctrl+C.
"No bus recording yet" and "THE RECORDER IS NOT RUNNING" are normal on your computer: arrival times then use assumed speeds.

**Passwords** are made at the first start and written to `.env`, for example `RAAHI_DEMO_PASSWORD_SENDER`.
Users: `sender`, `sender2`, `dispatcher`, `driver` to `driver4`, `receiver` to `receiver4`, `authority`.
Which hospital or ambulance each one has is in `config/demo_transfer.yaml`.

## Useful

| what | command |
|---|---|
| Does it all work? One whole transfer, about a minute | `.\.venv\Scripts\python.exe scripts\run_workflow.py` |
| The same, when the hospital forgets to confirm, or with a basic ambulance | add `--scenario forgot` or `--scenario basic` |
| Start again with clean demo data (the backend may stay on) | `.\.venv\Scripts\python.exe scripts\reset_demo.py` |

## If something is wrong

- **The browser says "blocked by CORS":** the address of your screens must be in `RAAHI_FRONTEND_ORIGINS` exactly, with the
  port and without a `/` at the end. `localhost` and `127.0.0.1` count as different. Restart the backend.
- **401 on every call:** send `Authorization: Bearer <token>`. After a deleted database, sign in again.
- **"only one usage of each socket address":** the backend is already running, or use `--port 8001`.
- **The AI says "off":** that is right without the model. Use `examples/post_referrals_from_note.json` to build that screen.
- The backend answers only on your own computer (127.0.0.1), so a real phone cannot reach it. Use the browser's phone view.
