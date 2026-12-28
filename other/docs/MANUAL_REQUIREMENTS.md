# Accounts, keys and permissions that only you can arrange

28 December 2026. For the owner. The list of all other work for a person is in `REMAINING_MANUAL_WORK.md`.

| | What | Where | Why |
|---|---|---|---|
| 1 | Add this computer's public address to the key's allowed list | Mappls console | Mappls refused us part of the day |
| 2 | Limit the browser key to `http://127.0.0.1:8000/*` and `http://localhost:8000/*` and to the Maps JavaScript API; limit the other key to the Routes API | Google console | a browser key can be read by anybody who sees the page |
| 3 | A daily limit for both, and a budget warning | Google console | Google charges by itself above the free amount |
| 4 | Limit the key to the same addresses | Mapbox account | the same |
| 5 | Only public reading, and only our addresses | Cesium ion | the same |
| 6 | Ask in writing whether use with ambulances is allowed | Google, Mapbox, Mappls, TomTom | Google's terms exclude emergency response; free Mapbox use is for trying out only |
| 7 | A Map ID of your own (free) | Google console | real 3D buildings on the Google map |
| 8 | Written permission for its road data | GMDA, by mail | `GOVERNMENT_DATA_REQUIREMENTS.md` |
| 9 | Read the licence of the hospital directory and download it | AIKosh | a second source for hospital places |

**No new key is needed** for what works today. `route_traffic` of Mappls and an incident feed would be extras and may cost money.

The free plan of Cesium is not for commercial use.
