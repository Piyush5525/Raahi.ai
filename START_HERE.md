# Start here

**Newest: the Gurugram hospital map (V1).** How to start it: [other/docs/LOCAL_SETUP.md](other/docs/LOCAL_SETUP.md).

**New: patient transfers (backend only, no screens yet).** To see one whole SIMULATED transfer run by itself, about a minute:

```powershell
.\.venv\Scripts\python.exe backend\scripts\run_workflow.py
```

To run the backend for the new screens, use `backend\src\api_run.py`. The person building the screens starts with
[frontend/handoff/README.md](frontend/handoff/README.md). Everything below is about the **old** routing demo.

This is a practice system. The ambulance is **SIMULATED**. Times are guesses, not tested on real ambulances.
Do not use it for a real patient.

## 1. Start it

Open PowerShell in this folder. Type this and press Enter:

```powershell
.\.venv\Scripts\python.exe start.py
```

Wait until you see two addresses. The first time can take a few minutes.
To stop it, press **Ctrl+C** in that window.

## 2. Open the two screens

| screen | address | who signs in |
|---|---|---|
| Driver (make the window narrow, like a phone) | <http://127.0.0.1:8000/drive/> | `driver` |
| Operator (make the window wide) | <http://127.0.0.1:8000/ops/> | `operator` |

## 3. Passwords

They are in the file named `.env` in the folder `backend`. Open it in Notepad.

- Driver: the line `RAAHI_DEMO_PASSWORD_DRIVER=`
- Operator: the line `RAAHI_DEMO_PASSWORD_OPERATOR=`

Copy only the part after `=`. Do not show this file to anyone.

## 4. What to click

On the **driver** screen:

1. Sign in.
2. At "Start from", choose **North of AIIMS**.
3. Press **AIIMS Emergency**.
4. Press **Start navigation**. The blue line is your route.
5. Press **Demo controls** to make pretend traffic, or **Report incident** to report a problem.

On the **operator** screen:

1. Sign in.
2. Press a report in the list on the left.
3. Press **Closed**. Choose the road, then the direction. Type a reason and press the red button.
4. Look at the driver screen. It takes another way and says so.

The full 3 minute show is in [other/docs/demo_script.md](other/docs/demo_script.md).

## If something is wrong

- **The page does not open:** check that PowerShell still shows the two addresses.
- **An error says "only one usage of each socket address":** it is already running. Use the one that is open, or
  close that window first.
- **The report form asks "Which road is it?":** your words and your place do not match. Choose one.
- **The box "Fill the form from my text" does not work:** fill the form by hand. It works without it.
