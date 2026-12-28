# Things only a person can do

| what | why | needed for |
|---|---|---|
| Free space on drive C: (under 3 GB left) | Docker keeps its data there and stops when it is full | now |
| Check the Cesium key at ion.cesium.com: only public reading, only our own addresses | browsers can see this key. The program could not read its rights | before anyone else uses the map |
| Limit the Google key to the Routes API and set a daily limit | avoids costs if the key leaks | before anyone else uses the app |
| Written permission from TomTom | the terms exclude live navigation and health-critical use (`tomtom_terms.md`) | showing or using live traffic |
| Visit or call the five hospitals: entry gate, exit gate, drop-off, approach road, height limit, opening hours | 0 of 20 are verified; map data cannot prove them | any real ambulance route |
| Ask the hospitals about beds and transfers | always shown as unknown | real transfers |
| Keep a copy of the hospital files | `backend/data/hospitals` is not in Git | a new computer |
| A real phone for the ambulance position | none was tried | live tracking |
| Cesium paid plan | the free plan is not for commercial use | selling the product |

The list for each hospital is at the end of `backend/results/v1/access_verification.md`. After a visit, sign in as `operator`, choose the hospital and press "Check or correct". A source and a date are needed.
