"""Rule-based recommendation engine over a CURATED knowledge base.

Safety policy (enforced in code, see validate_kb):
* No generative model writes advice. Only reviewed KB entries are emitted.
* No chemical product names, dosages or mixing instructions in the KB.
  Chemical control is always a REFERRAL to an extension officer / label.
* Translations are only sent when sw_reviewed=True; otherwise English.
KB text below is a DRAFT for agronomist review (requires_review=True).
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Optional, Sequence

from .risk import Hazard, LEVELS

DOSAGE_PATTERN = re.compile(
    r"\d+(\.\d+)?\s*(ml|mls|g|kg|l|litre|litres|liter|liters|ppm|%|cc|tsp|tbsp|per\s+(acre|hectare|ha|litre))\b",
    re.IGNORECASE)
FORBIDDEN_WORDS = ("mix ", "dilute", "spray with", "apply at a rate", "dosage")


@dataclass(frozen=True)
class KBEntry:
    id: str
    hazard: str
    min_level: str
    stages: Optional[tuple[str, ...]]
    en: str
    sw: str
    sw_reviewed: bool = False
    requires_review: bool = True
    category: str = "cultural"      # monitoring | cultural | refer


KB: tuple[KBEntry, ...] = (
    KBEntry("DIS-01", "disease", "HIGH", None,
            "Walk your field and check lower leaves for spots or lesions. Take clear photos and send them in.",
            "Tembea shambani uangalie majani ya chini kwa madoa. Piga picha na utume.",
            category="monitoring"),
    KBEntry("DIS-02", "disease", "HIGH", None,
            "If disease signs are confirmed, speak to your extension officer or a registered agrodealer about options approved for maize and follow the product label.",
            "Ugonjwa ukithibitishwa, zungumza na afisa ugani au muuzaji wa pembejeo aliyesajiliwa.",
            category="refer"),
    KBEntry("DRO-01", "drought", "HIGH", None,
            "Prioritise weeding so weeds do not compete with maize for the remaining soil water.",
            "Pa kipaumbele palizi ili magugu yasishindane na mahindi kwa maji ya udongo.",
            category="cultural"),
    KBEntry("DRO-02", "drought", "HIGH", ("flowering", "grain_fill"),
            "Flowering and grain filling are very sensitive to water stress. If you can irrigate, prioritise this field.",
            "Kipindi cha maua na kujaza punje ni nyeti kwa ukame. Ukiweza kumwagilia, anza na shamba hili.",
            category="cultural"),
    KBEntry("FLO-01", "flood", "HIGH", None,
            "Open drainage channels so water does not stand around the maize roots.",
            "Fungua mifereji ili maji yasisimame kwenye mizizi ya mahindi.",
            category="cultural"),
    KBEntry("HEA-01", "heat", "MEDIUM", ("flowering",),
            "Very hot days during flowering can reduce pollination. Tell your extension officer if silks look dry.",
            "Joto kali wakati wa maua linaweza kupunguza uchavushaji. Mwambie afisa ugani.",
            category="monitoring"),
    KBEntry("PES-01", "pest", "MEDIUM", ("emergence", "early_vegetative", "late_vegetative"),
            "Scout your maize for chewed leaves and fresh droppings in the whorl. Report what you find.",
            "Kagua mahindi kwa majani yaliyoliwa na kinyesi kipya kwenye shina. Toa ripoti.",
            category="monitoring"),
    KBEntry("STR-01", "crop_stress", "HIGH", None,
            "Satellite data suggests your crop is greener or weaker than usual for this stage. Visit the field and note what you see.",
            "Setilaiti inaonyesha mazao yako ni tofauti na kawaida. Tembelea shamba uangalie.",
            category="monitoring"),
)

ESCALATE = ("A high risk was detected. Please contact your extension officer.",
            "Hatari kubwa imegunduliwa. Tafadhali wasiliana na afisa ugani.")


def validate_kb(kb: Sequence[KBEntry] = KB) -> None:
    """Raise ValueError if any entry looks like a dosage / treatment recipe."""
    for e in kb:
        for text in (e.en, e.sw):
            if DOSAGE_PATTERN.search(text):
                raise ValueError(f"{e.id}: dosage-like text is forbidden")
            low = text.lower()
            for w in FORBIDDEN_WORDS:
                if w in low:
                    raise ValueError(f"{e.id}: forbidden phrase '{w}'")
        if e.min_level not in LEVELS:
            raise ValueError(f"{e.id}: bad level")


def _rank(level: str) -> int:
    return LEVELS.index(level) if level in LEVELS else -1


def recommend(hazards: Sequence[Hazard], stage_name: str,
              language: str = "en", max_items: int = 3) -> list[dict]:
    validate_kb()
    out: list[dict] = []
    for h in sorted((x for x in hazards if x.score is not None), key=lambda x: -x.score):  # type: ignore[arg-type]
        for e in KB:
            if e.hazard != h.name or _rank(h.level) < _rank(e.min_level):
                continue
            if e.stages and stage_name not in e.stages:
                continue
            use_sw = language == "sw" and e.sw_reviewed
            out.append({"id": e.id, "hazard": h.name, "level": h.level,
                        "text": e.sw if use_sw else e.en,
                        "language": "sw" if use_sw else "en",
                        "category": e.category,
                        "requires_review": e.requires_review})
    out = out[:max_items]
    if any(_rank(h.level) >= _rank("HIGH") for h in hazards):
        use_sw = language == "sw" and False   # ESCALATE text not yet reviewed
        out.append({"id": "ESC-01", "hazard": "any", "level": "HIGH",
                    "text": ESCALATE[1] if use_sw else ESCALATE[0],
                    "language": "en", "category": "refer", "requires_review": True})
    return out
