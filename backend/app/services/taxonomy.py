"""Rule-based category assignment, geo thresholds and the fixed P0 clue-question bank.

Everything here is ordinary keyword matching and fixed strings written by hand: no model.
"""
from __future__ import annotations

import re

DEST_CATEGORY = "destination"
WORSHIP = {"temple", "mosque", "dargah", "church", "gurudwara", "monastery"}

# Ordered: first match wins. Patterns are applied to Wikidata P31 class labels first, then the name.
RULES: list[tuple[str, str]] = [
    ("waterfall", r"waterfall|\bfalls?\b|dhabdhaba|jharna"),
    ("beach", r"\bbeach"),
    ("dam", r"\bdam\b|barrage"),
    ("lake", r"\blake\b|\btal\b|\btalao\b|\btalav\b|sarovar|reservoir|\bpond\b|lagoon|backwater"),
    ("stepwell", r"stepwell|baori|bawdi|baoli|\bvav\b"),
    ("fort", r"\bfort\b|fortress|\bqila\b|\bkila\b|\bkilla\b|\bdurg\b|castle|citadel"),
    ("palace", r"palace|\bmahal\b|haveli"),
    ("gurudwara", r"gurudwara|gurdwara|gurudwara"),
    ("mosque", r"mosque|masjid"),
    ("dargah", r"dargah|\bdurgah\b|sufi shrine"),
    ("church", r"church|cathedral|basilica|chapel"),
    ("monastery", r"monastery|gompa|vihara|\bstupa\b|buddhist"),
    ("temple", r"temple|\bmandir\b|\bmandira\b|devasthan|\bkovil\b|\bkoil\b|devalaya|\bjain\b|basadi|derasar|\bmath\b|\bmutt\b|hindu shrine"),
    ("cave", r"\bcaves?\b|\bgufa|\bleni\b|\blena\b"),
    ("museum", r"museum|art gallery"),
    ("tomb", r"\btomb|mausoleum|maqbara|chhatri|cenotaph"),
    ("wildlife", r"national park|sanctuary|tiger reserve|wildlife|biosphere|\bzoo\b|bird"),
    ("viewpoint", r"viewpoint|view point|\bpoint\b|sunset|sunrise"),
    ("peak", r"\bpeak\b|mountain|\bhill\b|\bhills\b|\bpass\b|\bla\b"),
    ("island", r"island|\bdweep"),
    ("river", r"\briver\b|confluence|sangam|\bghats?\b"),
    ("park", r"\bpark\b|garden|\bbagh\b|udyan"),
    ("market", r"market|bazaa?r"),
    ("monument", r"memorial|monument|\bgate\b|darwaza|minar|tower|statue|archaeological site|ruins"),
    ("trek", r"\btrek|\bhike\b|hiking|trail"),
]
_COMPILED = [(c, re.compile(p, re.I)) for c, p in RULES]

CATEGORY_LABELS = {
    "destination": "travel destination", "attraction": "attraction", "activity": "activity",
    "waterfall": "waterfall", "beach": "beach", "dam": "dam", "lake": "lake", "stepwell": "stepwell",
    "fort": "fort", "palace": "palace", "gurudwara": "gurudwara", "mosque": "mosque", "dargah": "dargah",
    "church": "church", "monastery": "Buddhist monastery", "temple": "temple", "cave": "cave site",
    "museum": "museum", "tomb": "tomb or memorial", "wildlife": "wildlife or nature reserve",
    "viewpoint": "viewpoint", "peak": "hill or peak", "island": "island", "river": "river or riverfront",
    "park": "park or garden", "market": "market", "monument": "monument", "trek": "trek or trail",
    "forest": "forest area", "protected_area": "protected nature area", "coastline": "coastline",
    "railway_station": "railway station", "place_of_worship": "place of worship", "bay": "bay",
    "cliff": "cliff", "water": "water body",
}

# "Nearby" thresholds per mapped feature type (metres). Configurable engineering choices, not measured.
GEO_THRESHOLDS_M = {
    "lake": 1000, "water": 500, "river": 1000, "waterfall": 2000, "beach": 1500, "coastline": 1500,
    "bay": 1500, "peak": 3000, "cliff": 1000, "forest": 1500, "protected_area": 2000, "fort": 2000,
    "railway_station": 2000, "park": 800, "viewpoint": 1000, "cave": 1500,
}


def classify(name: str, p31_labels: list[str], listing_type: str, is_destination: bool) -> tuple[str, str]:
    if is_destination:
        return DEST_CATEGORY, "wikivoyage_destination_page"
    for cat, rx in _COMPILED:
        if any(lab and rx.search(lab) for lab in p31_labels):
            return cat, "wikidata_P31"
    for cat, rx in _COMPILED:
        if rx.search(name or ""):
            return cat, "name_keyword"
    return ("activity" if listing_type == "do" else "attraction"), "wikivoyage_listing_type"


# Fixed P0 question bank. Hand-written localized strings (no machine translation).
QUESTIONS = [
    {"key": "worship", "text": {"en": "Was it a place of worship (temple, mosque, church, gurudwara, monastery)?",
                                "hi": "क्या वह कोई पूजा-स्थल था (मंदिर, मस्जिद, चर्च, गुरुद्वारा, मठ)?",
                                "mr": "ते एखादे प्रार्थनास्थळ होते का (मंदिर, मशीद, चर्च, गुरुद्वारा, मठ)?"}},
    {"key": "fort", "text": {"en": "Was it a fort or a palace?", "hi": "क्या वह कोई किला या महल था?",
                             "mr": "ते एखादा किल्ला किंवा राजवाडा होता का?"}},
    {"key": "lake", "text": {"en": "Was there a lake or reservoir nearby?", "hi": "क्या पास में कोई झील या जलाशय था?",
                             "mr": "जवळ एखादा तलाव किंवा जलाशय होता का?"}},
    {"key": "river", "text": {"en": "Was there a river nearby?", "hi": "क्या पास में कोई नदी थी?",
                              "mr": "जवळ एखादी नदी होती का?"}},
    {"key": "waterfall", "text": {"en": "Was there a waterfall?", "hi": "क्या वहाँ कोई झरना था?",
                                  "mr": "तिथे धबधबा होता का?"}},
    {"key": "sea", "text": {"en": "Was it by the sea or a beach?", "hi": "क्या वह समुद्र या बीच के पास था?",
                            "mr": "ते समुद्र किंवा किनाऱ्याजवळ होते का?"}},
    {"key": "hills", "text": {"en": "Were there hills or mountains right around it?", "hi": "क्या उसके आसपास पहाड़ या पहाड़ियाँ थीं?",
                              "mr": "त्याच्या आसपास डोंगर किंवा टेकड्या होत्या का?"}},
    {"key": "forest", "text": {"en": "Was it in or next to a forest or wildlife area?", "hi": "क्या वह जंगल या वन्यजीव क्षेत्र में या उसके पास था?",
                               "mr": "ते जंगल किंवा अभयारण्यात किंवा जवळ होते का?"}},
    {"key": "cave", "text": {"en": "Was it a cave or rock-cut site?", "hi": "क्या वह कोई गुफा या चट्टान में बना स्थल था?",
                             "mr": "ते लेणी किंवा गुहा होते का?"}},
    {"key": "museum", "text": {"en": "Was it a museum?", "hi": "क्या वह कोई संग्रहालय था?", "mr": "ते संग्रहालय होते का?"}},
]
from .questions_more import merge as _merge_more_questions  # noqa: E402
_merge_more_questions(QUESTIONS)
QUESTION_KEYS = [q["key"] for q in QUESTIONS]


# ---- record kind: what the record IS (a town, a physical place, or an activity/experience) ----
RECORD_KINDS = ("destination", "place", "activity")
_ACTIVITY_NAME = re.compile(
    r"^(take|stay|walk|watch|climb(ing)?|jog|go|visit|explore|ride|hike|trek|cycle|cycling|boat(ing)?|cruise|"
    r"kayak(ing)?|rafting|paragliding|swim(ming)?|enjoy|try|learn|see the|do a|join|attend|shop(ping)?)\b"
    r"|\b(walk|tour|cruise|ride|safari|trek|trail|hike|rafting|kayaking|paragliding|course|class|workshop|"
    r"festival|show|camping|stay)s?\b(?!.*\b(fort|temple|lake|falls?|palace|beach|cave|museum)\b)", re.I)
_DO_IMPERATIVE = re.compile(r"^(watch|climb|photo session|picnic|walk|take|go|ride|hike|trek|swim|enjoy|explore|visit|"
                            r"see|try|learn|join|attend|stroll|relax|experience)\b", re.I)
_VENUE_NAME = re.compile(r"\b(stadium|maidan|ground|sports complex|club|gymkhana|promenade|esplanade|race ?course|"
                         r"cinema|theatre|theater|auditorium|planetarium)\b", re.I)
PHYSICAL_CATEGORIES = {"waterfall", "beach", "dam", "lake", "stepwell", "fort", "palace", "gurudwara", "mosque",
                       "dargah", "church", "monastery", "temple", "cave", "museum", "tomb", "wildlife", "viewpoint",
                       "peak", "island", "river", "park", "market", "monument"}


def record_kind(name: str, category: str, listing_type: str, is_destination: bool) -> str:
    """Deterministic: Wikivoyage destination pages are towns/areas; activity listings, treks and names that
    describe doing something are activities; everything else is a physical place."""
    if is_destination:
        return "destination"
    if _VENUE_NAME.search(name or ""):
        return "place"  # stadiums, grounds, complexes: physical venues even when listed under "Do"
    if category == "trek" or category == "activity":
        return "activity"
    if listing_type == "do" and category not in PHYSICAL_CATEGORIES:
        return "activity"
    # "Do" listings phrased as an action ("Watch the sunset", "Climb ... by steps", "Picnic @ ...") are activities
    # even when their category is physical; "Sunset Point" (a noun) stays a place.
    if listing_type == "do" and (_DO_IMPERATIVE.search(name or "") or " @ " in (name or "")):
        return "activity"
    if _ACTIVITY_NAME.search(name or "") and category not in PHYSICAL_CATEGORIES:
        return "activity"
    return "place"


# ---- conservative "No" facts ----
# Categories are NOT mutually exclusive in reality (cave temples, temples inside forts, palace museums,
# shrines on hilltops). A "No" is asserted only where the record's own category makes the feature
# implausible for the record itself. Everything else stays Unknown. Audited 2026-12-16.
NATURAL_UNBUILT = {"waterfall", "beach", "lake", "dam", "river", "island", "wildlife", "viewpoint", "peak"}
NEGATIVE_FACTS = {
    # question key: categories for which the answer is "No" for the record itself
    "museum": NATURAL_UNBUILT | {"temple", "mosque", "dargah", "church", "gurudwara", "market", "stepwell"},
    "cave": {"lake", "dam", "museum", "church", "mosque", "gurudwara", "palace", "market", "stepwell"},
    "fort": {"waterfall", "dam", "wildlife", "market", "stepwell"},
    "worship": {"waterfall", "beach", "dam", "wildlife", "museum", "market", "viewpoint"},
}
