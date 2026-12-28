# Changes to the screens

28 December 2026. Written for the owner and the friend who builds the screens. Colours, fonts, cards and the bottom menu stayed as they were.

Pictures are on this computer only: before in `data/phase5/before`, after in `data/phase5/after`. They are not in Git, because some show the map companies' content.

## Repaired

| Fault | Now |
|---|---|
| Hospital marks under the buttons on the right and under the bottom menu | the map keeps both hospitals and all routes in the free part |
| Long hospital names cut off | names are written in full, on two lines if needed |
| The two ends of the route left the picture after turning or resizing a phone | the map fits them again by itself, unless you moved the map yourself |
| Another hospital's mark covered the destination | the two chosen hospitals lie on top |
| No fixed warning about the entrances | **"Hospital access unverified — Route preview only."** is always in sight, in every size |
| On a phone, the time was far down | time and distance are in the title of the panel, also when it is folded |
| On a phone held sideways, the map menu opened under the panel | it opens on top (found and repaired in this round) |
| Long explanations between the numbers | behind a small "i" |

## Words

| Before | Now |
|---|---|
| Ways | Route alternatives |
| From and to | Route planner |
| Least time now | Fastest estimated route |
| About the chosen way | Selected route details |
| Worked out | Calculated at |
| Ask again now | Refresh route |
| Ambulances without a job | Unassigned ambulances |
| Drivers sharing their place | Active GPS tracking |
| Report | Report incident |
| Log | Activity log |

## Overview

Seven groups: Fleet, Transfers, Hospitals, Traffic, Incidents, GPS, System health. A number that is not known says "Not known" and why. System health shows database, live connection, each traffic service, incident data, GPS and the age of the newest record separately.

## 3D view

Repaired in the code: buildings were black in the evening, the ground was bare, and a part that failed was not named. **In zero-cost mode the ground heights, aerial pictures and buildings are off**, so the 3D view shows our own roads on flat ground. No building is made up. The flat map is always there if 3D fails.

## Checked in the browser

| Size | Result |
|---|---|
| Phones 360x800, 390x844, 412x915: normal, panel folded and fully open, keyboard open and closed, turned | no fault |
| Tablet 820x1180, and turned | no fault |
| Phone sideways 844x390 | no fault after the repair of the menu |
| Desktop 1440x900 and 1920x1080, with zoom 125%, 150% and 200% | no fault |

Each time a program checked that the warning is in sight and not covered, the time is in sight, nothing is cut off, and nothing leaves the screen. The keyboard was imitated by making the window 300 points lower; a real keyboard was not tested.

**Not checked:** the Google and Mapbox maps, and Cesium with aerial pictures, after these changes. Opening them would have sent requests that can cost money. Look at them first if you approve one of these services.
