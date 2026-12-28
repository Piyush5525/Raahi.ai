"""The AI writes several words at once. It must stay inside the form exactly as it does one word at a time. No model is needed here."""
import json
import random

import pytest

from note_reader import SCHEMA
from report_reader import finished

ANSWER = {"reason": "chest pain", "needs": ["icu_bed"], "other_need": "unknown", "ambulance_type": "unknown", "age_words": "62 yr", "contact_person": "Dr Rao", "note": "on oxygen, since morning"}


def test_only_the_very_last_field_may_be_cut_off():
    whole = json.dumps(ANSWER)
    assert finished(whole, SCHEMA) == ANSWER
    for end in range(whole.index('"note"') + 6, len(whole) - 1):
        assert finished(whole[:end], SCHEMA) == {**ANSWER, "note": ""}, whole[:end]
    for end in range(0, whole.index(', "note"'), 5):
        with pytest.raises(ValueError):
            finished(whole[:end], SCHEMA)
    with pytest.raises(ValueError):
        finished("rubbish", SCHEMA)


def test_guessing_ahead_allows_the_same_words_as_one_at_a_time():
    xgrammar, torch = pytest.importorskip("xgrammar"), pytest.importorskip("torch")
    from report_reader import Held

    words = ["<end>", "{", "}", '"a"', '"b"', ": ", ", ", '"x', "y", '"', "1"]
    info = xgrammar.TokenizerInfo(words, stop_token_ids=[0])
    schema = {"type": "object", "additionalProperties": False, "properties": {"a": {"type": "string"}, "b": {"enum": [1]}}, "required": ["a", "b"]}
    grammar = xgrammar.GrammarCompiler(info).compile_json_schema(json.dumps(schema))
    right, prompt = [1, 3, 5, 7, 8, 9, 6, 4, 5, 10, 2, 0], [8, 8, 8]

    def allowed(held, made):
        return torch.isfinite(held(torch.tensor([prompt + made]), torch.zeros(1, len(words)))).tolist()[0]

    wanted = {n: allowed(Held(grammar, 3), right[:n]) for n in range(len(right))}
    assert all(wanted[n][right[n]] for n in wanted) and not all(wanted[0])
    held, chance = Held(grammar, 3), random.Random(1)
    for _ in range(400):  # on, back, and along wrong guesses, in any order
        n = chance.randrange(len(right))
        if chance.random() < 0.3:
            allowed(held, right[:n] + [chance.randrange(len(words)) for _ in range(3)])
        assert allowed(held, right[:n]) == wanted[n]


def test_two_callers_at_once_load_the_model_once(tmp_path, monkeypatch):
    import threading
    import time

    import report_reader

    reader, loads = report_reader.LocalModel(tmp_path), []
    monkeypatch.setattr(reader, "_short_of_memory", lambda: None)
    monkeypatch.setattr(reader, "_load", lambda: (loads.append(1), time.sleep(0.2)))
    callers = [threading.Thread(target=reader.load) for _ in range(2)]
    for caller in callers:
        caller.start()
    for caller in callers:
        caller.join()
    assert loads == [1] and reader.state == "ready"
