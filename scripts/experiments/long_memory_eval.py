"""Priority 5 diagnostic: short vs detailed (long, multi-paragraph) memories in Recall.

No naturally long memories with ground truth were available (all web-sourced Recall queries are short paraphrases,
<= 192 chars, one per target). So this is a SYNTHETIC DIAGNOSTIC of one realistic risk: long memories are mostly
personal narrative that does not identify the place. Each real Recall query (seed + web, all splits, answerable and
searchable) is kept verbatim and surrounded by GENERIC, place-neutral narrative sentences written for this test in
the query's language (no place names, no facts about any place; nothing taken from the index). Variants:
  short        : the original query
  clue_first   : query + ~N tokens of generic narrative          (N = 300; clue_last also at 1000)
  clue_middle  : narrative + query + narrative
  clue_last    : narrative + query
Production configuration: production index, documented query instruction, product default filters, direct cosine.
Output: docs/evidence/long_memory_results.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS  # noqa: E402
from scripts.experiments.instruction_eval import load_queries, metrics  # noqa: E402

NOISE = {
    "en": ["We went there during the school holidays with my parents and my younger brother.",
           "It took most of the day to get there and we stopped twice for tea on the way.",
           "My father kept saying we should have started earlier.",
           "There were a lot of other families and the children were running around everywhere.",
           "We ate a simple lunch that my mother had packed in steel boxes.",
           "I remember being tired and a little bored for the first hour.",
           "My brother bought a toy that broke before we reached home.",
           "Someone took photographs with an old film camera but I have never seen them.",
           "It was the first long trip after my grandfather passed away.",
           "On the way back everyone fell asleep except the driver."],
    "hi": ["हम स्कूल की छुट्टियों में अपने माता-पिता और छोटे भाई के साथ वहाँ गए थे।",
           "वहाँ पहुँचने में लगभग पूरा दिन लग गया और रास्ते में हम दो बार चाय के लिए रुके।",
           "पापा बार-बार कह रहे थे कि हमें और जल्दी निकलना चाहिए था।",
           "वहाँ बहुत सारे दूसरे परिवार थे और बच्चे हर तरफ़ दौड़ रहे थे।",
           "हमने सादा खाना खाया जो माँ ने स्टील के डिब्बों में बाँधा था।",
           "मुझे याद है कि पहले घंटे में मैं थका हुआ और थोड़ा ऊबा हुआ था।",
           "मेरे भाई ने एक खिलौना ख़रीदा जो घर पहुँचने से पहले ही टूट गया।",
           "किसी ने पुराने कैमरे से तस्वीरें खींचीं पर मैंने वे कभी नहीं देखीं।",
           "दादाजी के जाने के बाद यह हमारी पहली लंबी यात्रा थी।",
           "लौटते समय ड्राइवर के अलावा सब सो गए।"],
    "mr": ["आम्ही शाळेच्या सुट्टीत आई-वडील आणि धाकट्या भावासोबत तिथे गेलो होतो.",
           "तिथे पोहोचायला जवळजवळ पूर्ण दिवस लागला आणि वाटेत आम्ही दोनदा चहासाठी थांबलो.",
           "बाबा सारखे म्हणत होते की आपण आणखी लवकर निघायला हवे होते.",
           "तिथे बरीच कुटुंबे होती आणि मुले सगळीकडे धावत होती.",
           "आईने स्टीलच्या डब्यांत बांधून दिलेले साधे जेवण आम्ही खाल्ले.",
           "मला आठवते की पहिल्या तासात मी थकलो होतो आणि थोडा कंटाळलो होतो.",
           "माझ्या भावाने एक खेळणे घेतले जे घरी पोहोचण्याआधीच तुटले.",
           "कुणीतरी जुन्या कॅमेऱ्याने फोटो काढले पण मी ते कधीच पाहिले नाहीत.",
           "आजोबा गेल्यानंतरची ही आमची पहिली लांबची सहल होती.",
           "परत येताना ड्रायव्हर सोडून सगळे झोपले."],
    "ta": ["பள்ளி விடுமுறையில் அம்மா அப்பா மற்றும் தம்பியுடன் நாங்கள் அங்கே சென்றோம்.",
           "அங்கே போய்ச் சேர கிட்டத்தட்ட ஒரு நாள் முழுவதும் ஆனது, வழியில் இரண்டு முறை டீ குடிக்க நின்றோம்.",
           "இன்னும் சீக்கிரம் கிளம்பியிருக்க வேண்டும் என்று அப்பா திரும்பத் திரும்பச் சொன்னார்.",
           "நிறைய குடும்பங்கள் வந்திருந்தன, குழந்தைகள் எங்கும் ஓடிக்கொண்டிருந்தனர்.",
           "அம்மா எவர்சில்வர் டப்பாக்களில் கட்டிக்கொடுத்த எளிய சாப்பாட்டைச் சாப்பிட்டோம்.",
           "முதல் ஒரு மணி நேரம் நான் களைப்பாகவும் கொஞ்சம் சலிப்பாகவும் இருந்தது நினைவிருக்கிறது.",
           "தம்பி ஒரு பொம்மை வாங்கினான், அது வீடு சேரும் முன்பே உடைந்துவிட்டது.",
           "யாரோ பழைய கேமராவில் படங்கள் எடுத்தார்கள், ஆனால் நான் அவற்றைப் பார்த்ததே இல்லை.",
           "தாத்தா இறந்த பிறகு நாங்கள் சென்ற முதல் நீண்ட பயணம் அது.",
           "திரும்பி வரும்போது ஓட்டுநரைத் தவிர எல்லோரும் தூங்கிவிட்டோம்."],
    "hinglish": ["Hum school ki chhuttiyon mein mummy papa aur chhote bhai ke saath wahan gaye the.",
                 "Wahan pahunchne mein lagbhag poora din lag gaya aur raste mein do baar chai ke liye ruke.",
                 "Papa baar baar keh rahe the ki humein aur jaldi nikalna chahiye tha.",
                 "Wahan bahut saari families thi aur bachche har taraf bhaag rahe the.",
                 "Humne simple khana khaya jo mummy ne steel ke dabbon mein pack kiya tha.",
                 "Mujhe yaad hai pehle ghante mein main thaka hua aur thoda bore ho raha tha.",
                 "Mere bhai ne ek khilona kharida jo ghar pahunchne se pehle hi toot gaya.",
                 "Kisi ne purane camera se photos li par maine wo kabhi nahi dekhi.",
                 "Dadaji ke jaane ke baad ye hamari pehli lambi trip thi.",
                 "Wapas aate waqt driver ke alawa sab so gaye."],
}
CPT = {"en": 3.36, "hi": 3.43, "mr": 3.53, "ta": 3.54, "hinglish": 2.52}


def narrative(lang, tokens, offset=0):
    sents = NOISE.get(lang, NOISE["en"])
    out, i = [], offset
    while len(" ".join(out)) < tokens * CPT.get(lang, 3.36):
        out.append(sents[i % len(sents)])
        i += 1
    return " ".join(out)


def variants(q):
    lang = q["language"] if q["language"] in NOISE else "en"
    t = q["text"]
    v = {"short": t}
    n = 300  # all three positions at ~300 tokens of narrative; the hardest case (clue last) also at ~1000 (budget)
    v[f"clue_first_{n}"] = t + "\n\n" + narrative(lang, n)
    v[f"clue_middle_{n}"] = narrative(lang, n // 2) + "\n\n" + t + "\n\n" + narrative(lang, n // 2, offset=5)
    v[f"clue_last_{n}"] = narrative(lang, n) + "\n\n" + t
    v["clue_last_1000"] = narrative(lang, 1000) + "\n\n" + t
    return v


def main():
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    instr = config.PARAM2_QUERY_INSTRUCTION
    qs = [q for q in load_queries(set(ids)) if q.get("mode", "recall") == "recall" and q.get("target_place_ids")
          and not q.get("out_of_corpus") and set(q["target_place_ids"]) & set(ids)]
    if "--dry-run" in sys.argv:
        tot = sum(len(t) / CPT.get(q["language"], 3.36) for q in qs for k, t in variants(q).items() if k != "short")
        print(f"{len(qs)} queries, est tokens {int(tot)}")
        return
    client = Param2Client(db_path=ROOT / "data" / "pata.sqlite")
    cache = EmbeddingCache(ROOT / "evaluation/private/query_vectors.sqlite")
    rows = []
    for q in qs:
        fd = dict(q.get("filters") or {})
        fd.setdefault("kinds", list(PRODUCT_DEFAULT_KINDS))
        mask, _ = INDEX.eligible(Filters(**fd))
        t = set(q["target_place_ids"])
        for vn, text in variants(q).items():
            h = text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + text)
            v = cache.get(h)
            tokens = None
            if v is None:
                v, tokens = client.embed_query_checked(text, purpose="experiment_long_memory", instruction=instr)
                cache.put(h, v)
            s = INDEX.vecs @ v
            s[~mask] = -9.0
            order = np.lexsort((id_rank, -s))[:50]
            rows.append({"id": q["id"], "set": q["set"], "split": q.get("split"), "lang": q["language"], "variant": vn,
                         "chars": len(text), "api_tokens": tokens,
                         "rank": next((k + 1 for k, j in enumerate(order) if ids[j] in t), None)})
    vns = list(variants(qs[0]))
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
           "label": "SYNTHETIC DIAGNOSTIC: real Recall queries + generic place-neutral narrative written for this test",
           "query_instruction": instr, "n_queries": len(qs),
           "by_variant": {vn: metrics([r["rank"] for r in rows if r["variant"] == vn]) for vn in vns},
           "by_variant_language": {vn: {l: metrics([r["rank"] for r in rows if r["variant"] == vn and r["lang"] == l])
                                        for l in sorted({r["lang"] for r in rows})} for vn in vns},
           "median_chars": {vn: int(np.median([r["chars"] for r in rows if r["variant"] == vn])) for vn in vns},
           "rows": rows}
    (ROOT / "docs/evidence" / "long_memory_results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for vn in vns:
        print(f"{vn:17s} chars~{out['median_chars'][vn]:5d} {out['by_variant'][vn]}")


if __name__ == "__main__":
    main()
