# Start here

This is a prototype. It starts **empty**: nothing is made up, so you see only what people enter. Times are estimates for cars, not tested with ambulances,
and no hospital entrance has been checked. Do not use it for a real patient, and do not type real names.

## 1. Start it

Docker Desktop must be running. Open PowerShell in this folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend
```

After about half a minute, open **<http://127.0.0.1:8000/>**. Press **Ctrl+C** in the window to stop it.
First time on a computer? See [other/docs/LOCAL_SETUP.md](other/docs/LOCAL_SETUP.md).

## 2. Sign in

| user | who it is |
|---|---|
| `sender` | hospital that sends a patient (Paras) |
| `receiver` | hospital that takes the patient (Medanta) |
| `dispatcher` | ambulance service |
| `driver` | driver of an ambulance |
| `operator` | checks road reports |
| `authority` | traffic police |

The passwords are in the file `.env` in the folder `backend`, in the lines `RAAHI_DEMO_PASSWORD_...=`.
Copy only the part after `=`. Do not show this file to anyone.

## 3. One whole transfer

Open a new private window for each user, because one window holds one sign-in.

Once, to prepare:

- `dispatcher`: **Ambulances**, **Register an ambulance**: a number plate, the account `driver`, and what is on board.
- `receiver`: **Capacity**: what Medanta can take now. It counts for 6 hours.
- `driver`: **My job**, switch on **GPS tracking**, and allow the location.

Then the transfer:

1. `sender`: **Send**. Fill in what the patient needs, choose Medanta, tick the box, **Send the request**.
2. `receiver`: **Accept the patient**.
3. `dispatcher`: choose the ambulance, **Send this ambulance**.
4. `driver`: **Accept the job**, **Start driving**, then one step after the other. The map shows where the device really is; at a desk it stands still.
5. `receiver`: **Patient received**.

To see routes, open **Routes** as any user except the driver.

**Live traffic is unavailable**, because RAAHI runs in zero-cost mode: it asks no service that could charge you. How to switch one on: [ZERO_COST_AUDIT.md](other/docs/ZERO_COST_AUDIT.md).
To try it with a phone: [PHONE_TESTING_GUIDE.md](other/docs/PHONE_TESTING_GUIDE.md).

## 4. Only want to look?

Stop the server and start `dev.ps1 demo` instead of `backend`. Everything there is SIMULATED and has its own database.

- `driver`: **Practice**. Search a hospital, look at the ways, **Start practice drive**. A made-up ambulance drives on the real roads and speaks the turns.
- `operator`: **Road reports**. Report an accident as the driver, close the road as the operator, and watch the driver get another way.
- `operator`: **Gates**. Find a gate by its road and mark it locked.
- **Simulation** opens the simulator, where you can start, pause and reset a drive and add traffic, accidents and closures. In live operation: `dev.ps1 simulator`, or the button on the same page.

A tour of three minutes: [other/docs/demo_script.md](other/docs/demo_script.md).

## If something is wrong

- **The page does not open:** check that PowerShell still runs the server.
- **An error says "only one usage of each socket address":** it is already running. Use the one that is open, or
  close that window first.
- **The report form asks which place you mean:** your words and your place do not match. Choose one.
- **"Fill the form from my words" does not work:** `dev.ps1` starts the server without the AI reader. Fill in the form by hand, or start with `.venv\Scripts\python.exe start.py`.
