# For the person building the screens

Raahi.ai helps an ambulance move a patient from one hospital to the next in less time. The backend is ready to connect.
**Everything in it is SIMULATED demo data. The backend has been tested with made-up cases only, never with real patients, ambulances or hospitals.**

Read in this order:

1. [SCREENS.md](SCREENS.md): the five users, their screens and the one main button at each step.
2. [API.md](API.md): every call, with real examples.
3. [EVENTS.md](EVENTS.md): live updates.
4. [SETUP.md](SETUP.md): run the backend on your computer.
5. [CHANGELOG.md](CHANGELOG.md): what changed. Look here when something stops working.

To start without the backend, use [types.ts](types.ts) and the JSON files in [examples/](examples/). `case_for_driver.json`
is a whole case as the driver sees it, and so on. `openapi.json` can be opened in Postman or Swagger Editor.

## Always

- Show SIMULATED where `simulated` is true, and "estimate" beside every arrival time.
- Never ask for a patient's name, phone number, address or ID. Use the `patient_code`.
- Mark fields filled by AI, and let staff check them before sending.
- Nothing here may call, text or alert a real person. The phone alert is only a preview on our own screen.
