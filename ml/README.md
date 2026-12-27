# ML

| part | where | state |
|---|---|---|
| Note to form | `src/note_reader.py`, one shared model in `src/report_reader.py` | works; accuracy **not measured** |
| Arrival time | `src/arrival.py`, using the old routing engine | works; **not validated for ambulances** |
| Hospital shortlist | `src/arrival.py` | plain rules, not AI |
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
**Not done yet (27 December 2026): the last two columns of `check_notes.csv` are still empty, so the AI has not been measured.**
Each field the AI fills is marked `sure` or `please_check` by simple rules (`marks` in `src/note_reader.py`). `sure` means only that
the note plainly says so. How often it is right is not measured either.

Seven of these notes were tried while building, to see that it runs. That is not a test result.
