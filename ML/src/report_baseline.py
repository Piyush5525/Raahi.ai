"""The simple keyword reader the AI reader has to beat. No model: word lists, and names looked up in the map."""
import re

from report_reader import directions_in
from road_match import KINDS, normal

TYPE_WORDS = {
    "signal_fault": r"signal|traffic light|सिग्नल|लाल बत्ती",
    "breakdown": r"broke ?down|breakdown|stalled|kharab|खराब",
    "accident": r"accident|crash|collision|collid|skid|overturn|takkar|palat|ulta|टक्कर|दुर्घटना|हादसा|एक्सीडेंट|पलट|टकरा",
    "congestion": r"\bjam\b|jaam|slow|traffic jam|heavy traffic|जाम|भीड़|ट्रैफिक",
    "blockage": r"tree|fallen|pole|water|protest|road ?work|barricad|\bped\b|khamba|juloos|dharna|पेड़|पानी|धरना|जुलूस",
}


class Keywords:
    name, state = "keywords", "ready"

    def __init__(self, gazetteer):
        self.gazetteer = gazetteer

    def load(self):
        pass

    def _named(self, words, names):
        """The longest run of words that is, whole, a name in the map."""
        for size in range(min(6, len(words)), 0, -1):
            for start in range(len(words) - size + 1):
                run = " ".join(words[start:start + size])
                if len(run) >= 4 and names.match(run)[0] == "one":
                    return run
        return "unknown"

    def extract(self, text):
        said = normal(text)
        words = said.split()
        kind = next((t for t, pattern in TYPE_WORDS.items() if re.search(pattern, said)), "unknown")
        road = self._named(words, self.gazetteer.roads)
        if road == "unknown":  # "<two words> marg" that the map does not know whole
            at = next((i for i, w in enumerate(words) if KINDS.get(w) == "road" and i), None)
            road = " ".join(words[max(0, at - 2):at + 1]) if at else "unknown"
        if re.search(r"pata nahi|not sure|पता नहीं", said):
            passability = "unsure"
        elif re.search(r"not closed|band nahi|बंद नहीं|\bopen\b|khula|खुला|खुली", said) and not \
                re.search(r"lane|लेन", said):
            passability = "open"
        elif re.search(r"lane|one side|half|ek taraf|एक तरफ|आधी|लेन", said):
            passability = "partial"
        elif re.search(r"closed|blocked|shut|cannot pass|\bband\b|\bbandh\b|बंद|बन्द", said):
            passability = "closed"
        else:
            passability = "unknown"
        found = directions_in(said)
        return {"type": kind, "road_words": road, "place_words": self._named(words, self.gazetteer.places),
                "direction": max(found, key=len) if found else "unknown", "passability": passability, "note": ""}
