# How good is the AI at reading referral notes? (27 December 2026)

**Too few notes to be sure, and all of them are made up.** Real notes will be messier. Staff must check every field.
Model: Qwen3-4B on this computer. Made with `ml/measure_notes.py`; the scoring rules are at its top and were fixed before the first run.

| notes | answers checked by | AI version | right fields | dangerous mistakes | "sure" but not right |
|---|---|---|---|---|---|
| 30 (`check_notes.csv`), run once | a person | before changes | **173 of 180** (96%) | 0 | 5 of 68 |
| 40 practice, used for improving | **not checked by a person** | before / after | 223 / 232 of 240 | 1 / 0 | 3 of 92 / 0 of 80 |
| 20 final, unseen, run once after commit `242f4c9` | **not checked by a person** | after changes | **106 of 120** (88%) | **1** | 1 of 38 |
| the same 20, same model answers, old rules | not checked by a person | before changes | 103 of 120 | 2 | 5 of 49 |

The 30 notes were not used for improving. With the new rules their saved answers give 175 of 180; that is only a check that nothing broke.

## Per field and language, right answers

30 checked notes (10 each language), before changes:

| field | English | Hindi | Hinglish | all | keywords |
|---|---|---|---|---|---|
| Reason | 8 | 8 | 9 | 25 of 30 | 20 |
| What is needed | 9 | 10 | 10 | 29 of 30 | 26 |
| Other need | 9 | 10 | 10 | 29 of 30 | 30 |
| Ambulance type | 10 | 10 | 10 | 30 of 30 | 30 |
| Age group (a fixed rule, not AI) | 10 | 10 | 10 | 30 of 30 | 30 |
| Contact person | 10 | 10 | 10 | 30 of 30 | 28 |
| all | 56 of 60 | 58 of 60 | 59 of 60 | **173 of 180** | **164 of 180** |

20 unseen notes, after changes:

| field | English (7) | Hindi (7) | Hinglish (6) | all | keywords |
|---|---|---|---|---|---|
| Reason | 5 | 5 | 4 | 14 of 20 | 5 |
| What is needed | 5 | 7 | 4 | 16 of 20 | 14 |
| Other need | 5 | 7 | 4 | 16 of 20 | 17 |
| Ambulance type | 7 | 7 | 6 | 20 of 20 | 20 |
| Age group (a fixed rule) | 7 | 7 | 6 | 20 of 20 | 20 |
| Contact person | 7 | 7 | 6 | 20 of 20 | 18 |
| all | 36 of 42 | 40 of 42 | 30 of 36 | **106 of 120** | **94 of 120** |

| | 30 checked notes | 20 unseen notes |
|---|---|---|
| "unknown" said correctly | 77 of 77 | 45 of 46 |
| values made up | 0 | 1 (F04 "platelets" as other need; the word is in the note) |
| needs missed | 1 of 36 (NICU) | 3 of 26 (blood, cath lab, EEG) |
| needs too many | 0 | 3 |

## Dangerous mistakes

- 30 checked notes: none by the agreed list (ventilator, oxygen, ICU bed, blood, ambulance type). But N07 lost **NICU**, an intensive care bed for a
  newborn, which is as serious. It was marked "please check".
- F04, "Please arrange platelets": **blood was missed**; platelets were put under "other need". Marked "please check". **Still open.**
- F05, "Our ventilator is out of order, so shift him": the model **missed the ventilator**. The new safety net put it back.
- P26, "एएलएस एम्बुलेंस" (practice): the type was left empty by our own check. Marked "please check". Mended.
- While improving, longer instructions made the model miss a ventilator (P02) and oxygen (P40). They were thrown away.

The agreed list can only be missed 19 times in the 30 notes. None missed in 19 still allows a true rate of up to about 1 in 7.

## What was changed (from the practice notes only)

1. Safety net: ventilator, oxygen, ICU bed, blood, OT, cath lab, and units such as NICU or burn unit are filled in when the note names them,
   also if the model missed them. Always "please check".
2. A need is taken away only if the note says plainly that it is not needed. "No ventilator here" does not count as that.
3. "Reason" is "sure" only if no other part of the note could belong to it. एएलएस, बीएलएस and "paediatrician" are known now.

The model and its instructions are the same as before.

## Speed and memory

About 9 to 10 seconds a note (slowest 14.5 s on the 30, **18.9 s** on the last 20; at 20 s the app gives up and staff fill the form by hand).
Loading takes about 30 seconds, once. Memory: 2.8 GB on the graphics card, 2.4 GB of RAM. The keyword method takes no noticeable time.

## Why these numbers may look better than real life

- The same AI assistant wrote the notes, the expected answers, the reader and the keyword method. A person checked only the 30.
- Seven of the 30 notes had been tried while building, and three of the reader's own four examples are close to N01, N10 and N15.
- The needs and ambulance types also lean on word lists written with such notes in mind; so does the keyword method.
