"""Match the words a person typed to road and place names of our own map. Nothing else can come out.

Spelling is compared by a consonant outline ("Aurbindo", "Aurobindo" and "अरबिंदो" share one), so common mistakes
and Devanagari still match. When more than one name fits, or only part of a name was typed, the person is asked.
"""
import math
import re
import unicodedata

DEVANAGARI = {
    **dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह",
               "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split())),
    **dict(zip("अआइईउऊएऐओऔऑ", "a aa i ee u oo e ai o au o".split())),
    **dict(zip("ािीुूेैोौॉृ", "aa i ee u oo e ai o au o ri".split())),
    "ं": "n", "ँ": "n", "ः": "h", "्": "", "़": "",
}
VOWEL_SIGNS = set("ािीुूेैोौॉृ्")
CONSONANTS = set("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह")
# words that say what kind of thing it is, not which one
KINDS = {"road": "road", "rd": "road", "marg": "road", "path": "road", "रोड": "road", "मार्ग": "road",
         "पथ": "road", "सड़क": "road", "lane": "lane", "लेन": "lane", "flyover": "flyover", "फ्लाईओवर": "flyover",
         "avenue": "road", "street": "road"}
FILLER = {"the", "a", "on", "near", "at", "wali", "wala", "wale", "vali", "वाली", "वाला", "पर", "पे", "के",
          "पास", "pe", "par", "ke", "paas"}


def normal(text):
    text = unicodedata.normalize("NFC", text).lower().replace("’", "'").replace("'", "")
    # Devanagari vowel signs are not "word" characters to re, so they are kept by range
    return " ".join(re.sub(r"[^\wऀ-ॿ]+|[।॥]", " ", text).split())


def latin(word):
    out, chars = [], unicodedata.normalize("NFD", word)
    for i, c in enumerate(chars):
        if c in DEVANAGARI:
            out.append(DEVANAGARI[c])
            following = chars[i + 1:i + 2].replace("़", "")
            if c in CONSONANTS and following and following not in VOWEL_SIGNS:
                out.append("a")
        elif not unicodedata.combining(c):
            out.append(c)
    return "".join(out)


def outline(word):
    """First sound, then the consonants: what survives a spelling mistake."""
    word = latin(word)
    if word.isdigit():
        return word
    for old, new in (("chh", "c"), ("ph", "f"), ("bh", "b"), ("dh", "d"), ("th", "t"), ("kh", "k"), ("gh", "g"),
                     ("sh", "s"), ("ch", "c"), ("jh", "j"), ("q", "k"), ("w", "v"), ("z", "j"), ("x", "ks")):
        word = word.replace(old, new)
    if not word:
        return ""
    first = "a" if word[0] in "aeiou" else word[0]
    return re.sub(r"(.)\1+", r"\1", first + re.sub(r"[aeiouyh]", "", word[1:]))


def parts(name):
    """(outlines of the telling words, kind of thing or None)."""
    words = normal(re.sub(r"\(.*?\)|['’]s\b", " ", name)).split()
    kind = next((KINDS[w] for w in reversed(words) if w in KINDS), None)
    core = [outline(w) for w in words if w not in KINDS and w not in FILLER]
    if len(core) > 1 and core[-1] == "gardns":
        core[-1] = "gardn"
    return [("gardn" if c == "gardns" else c) for c in core if c], kind


class Names:
    def __init__(self, names):
        self.entries = [(name, *parts(name)) for name in sorted(set(names))]

    def match(self, words):
        """("unknown" nothing typed | "one" | "ask", names). "ask" with no names: nothing in our map fits."""
        if not words or not normal(words):
            return "unknown", []
        core, kind = parts(words)
        if not core:
            return "ask", []
        joined = "".join(core)
        full = [(name, k) for name, c, k in self.entries if "".join(c) == joined]
        if full:
            same = [name for name, k in full if kind and k == kind]
            if not kind and len(full) == 1:
                return "one", [full[0][0]]
            if len(same) == 1:
                return "one", same
            return "ask", (same or [name for name, _ in full])
        part = [name for name, c, _ in self.entries if all(x in c for x in core)]
        return "ask", sorted(part, key=lambda n: (len(n), n))[:8]


class Places(Names):
    """Mapped places. One name mapped several times close together (a station and its stops) is one place."""

    def __init__(self, places, same_m=500):
        groups = {}
        for name, xy in places:
            key = normal(re.sub(r"\(.*?\)", " ", name))
            if len(key) >= 3:
                groups.setdefault(key, (name, []))[1].append(xy)
        self.at = {}
        for name, points in groups.values():
            apart = []
            for p in points:
                if all(math.dist(p, q) > same_m for q in apart):
                    apart.append(p)
            name = re.sub(r"\s*\(.*?\)", "", name)
            for n, p in enumerate(apart):
                self.at[name if len(apart) == 1 else f"{name} ({n + 1})"] = p
        super().__init__(self.at)

    def match(self, words):
        state, names = super().match(words)
        same = [n for n, _, _ in self.entries if words and normal(n) == normal(words)]
        return ("one", same) if len(same) == 1 else (state, names)
