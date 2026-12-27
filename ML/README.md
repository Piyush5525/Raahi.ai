# ML

| part | where | state |
|---|---|---|
| Note to form | `ML/src/note_reader.py`, one shared model in `ML/src/report_reader.py` | measured on few, made-up notes: [results](results/notes/README.md) |
| Arrival time | `backend/src/arrival.py`, using the old routing engine | works; **not validated for ambulances** |
| Hospital shortlist | `backend/src/arrival.py` | plain rules, not AI |
| Step delay prediction | [STEP_DELAY_PLAN.md](STEP_DELAY_PLAN.md) | not trained, no data |

`data/referral_notes.jsonl`: 30 fictional notes (10 English, 10 Hindi, 10 Hinglish) with the answers a person would
expect, for later testing. `checks` names the trap in a note, if any. Rules for the expected answers:

- `reason`, `contact_person` and `other_need` are copied from the note. "unknown" means that the note does not say.
- `needs` holds only what the note asks for, or the patient already has running (such as oxygen).
- Priority and hospital have no expected answer: the AI must never give them.

`data/check_notes.csv` is the same as a table for Excel, one row for each field, for a person to fill in the last two columns.
Make it again with `make_check_notes.py`; it never overwrites a file that exists.

The notes and answers were written by the same AI assistant that wrote the reader. A person who knows referral notes
should check them, the Hindi above all, before any accuracy is reported.
Done on 27 December 2026 for the 30 notes: 179 answers confirmed, 1 corrected (N23, reason). Never tune the reader on them.
`data/practice_notes.jsonl` (40, for improving) and `data/final_notes.jsonl` (20, used up by one test) are **not checked by a person**.
`data/blood_notes.jsonl` (15, blood words and what only sounds like blood) was used up by one test too, and is not checked by a person either.
`data/practice2_notes.jsonl` (30, for improving) and `data/final2_notes.jsonl` (20, to be run once, not run yet) are not checked by a person.
Each field the AI fills is marked `sure` or `please_check` by simple rules (`marks` in `ML/src/note_reader.py`). `sure` means only that
the note plainly says so. How often it is right: [results](results/notes/README.md).

Seven of these notes were tried while building, to see that it runs. That is not a test result.
