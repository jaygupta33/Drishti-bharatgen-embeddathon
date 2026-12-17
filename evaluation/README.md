# Evaluation

We tested Drishti with **test queries written as people describe places**, recorded **what Drishti returned** for each,
measured **how often it was right**, and compared it with **simple keyword search** on exactly the same places.

**How to read the scores.** For each query we know the correct place and look at where it appears in Drishti's results.
**Hit@1** = the correct place is the first result; **Hit@3 / Hit@5 / Hit@10** = it is in the top 3 / 5 / 10;
**MRR** = 1 if first, ½ if second, ⅓ if third… averaged. All run from 0 to 1; higher is better.

## 1. Results at a glance

| Test set | Queries | Languages | Drishti Hit@1 | Drishti Hit@5 | Drishti MRR | Keyword Hit@1 | Keyword MRR |
|---|---|---|---|---|---|---|---|
| **Mumbai test queries** (section 2) | 32 | English, Hindi, Marathi, Hinglish | **0.66** | **0.91** | **0.78** | 0.31 | 0.40 |
| **All 22 Indian languages** (section 3) | 220 | 22 scheduled languages | **0.51** | 0.78 (Hit@3) | **0.66** | 0.09 | 0.14 |
| **Harder mixed set** (section 4) | 62 | English, Hindi, Marathi, Tamil, Hinglish | **0.24** | **0.48** | **0.35** | 0.11 (BM25) | 0.16 (BM25) |

In Mumbai, Drishti put the correct place **first for 21 of 32 queries** and in the **top 10 for 31 of 32**. Keyword
search found **nothing at all** for any Hindi or Marathi query.

## 2. Mumbai test queries: what Drishti returned

32 queries, run exactly as the live website does: Mumbai pilot, default filter (places and towns), 172 places.
✅ = correct place first, 🟡 = 2nd or 3rd, ❌ = lower (rank shown). "Keyword" = rank of the correct place with keyword search
("not found" = keyword search could not find it at all).

| # | Language | Query (as typed) | English meaning | Correct place | Drishti returned (top 3) | Drishti: rank | Keyword: rank |
|---|---|---|---|---|---|---|---|
| 1 | English | A white mosque and tomb out in the sea that you reach by walking along a narrow path which goes under water at high tide |  | Haji Ali Dargah | Haji Ali Dargah, Raudat Tahera, Ambu Island | ✅ 1 | 1 |
| 2 | Hindi | समुद्र के बीच एक दरगाह जहाँ तक एक पतले रास्ते से पैदल जाते हैं, ज्वार आने पर रास्ता डूब जाता है | A dargah in the middle of the sea, reached on foot by a thin path that goes under water when the tide comes in | Haji Ali Dargah | Haji Ali Dargah, Gorai Beach, Marvé Beach | ✅ 1 | not found |
| 3 | Marathi | समुद्राजवळच्या टेकडीच्या पायथ्याशी पायऱ्या असलेला जुना पवित्र तलाव, भोवती लहान देवळं आणि बदकं | An old holy tank with steps at the foot of a hill near the sea, small temples and ducks around it | Banganga Tank | Bandra Talao, Gorai Beach, Jama Masjid | ❌ not searchable* | not found |
| 4 | English | Buddhist caves cut into the rock inside a forest within the city, with monks' cells and a big pillared prayer hall; we walked up through the national park |  | Kanheri Caves | Kanheri Caves, Mandapeshwar Caves, Mahakali Caves | ✅ 1 | 2 |
| 5 | Hinglish | jungle ke andar pahadi pe purani gufaayein thi, Buddh bhikshuon ke rehne ke kamre aur ek bada stupa wala hall | Old caves on a hill inside a jungle, with rooms where Buddhist monks lived and a big hall with a stupa | Kanheri Caves | Kanheri Caves, Mandapeshwar Caves, Mahakali Caves | ✅ 1 | 1 |
| 6 | English | Small ancient Buddhist rock-cut caves in the middle of a crowded suburb, surrounded by buildings and slums |  | Mahakali Caves | Mahakali Caves, Kanheri Caves, Mandapeshwar Caves | ✅ 1 | 2 |
| 7 | Hindi | शहर के बीच ज़मीन के नीचे बनी पुरानी हिंदू गुफा, अंदर शिव और देवी की मूर्तियाँ, ऊपर से घर और सड़कें | An old Hindu cave under the ground in the middle of the city, Shiva and goddess statues inside, houses and roads above | Jogeshwari Caves | Mandapeshwar Caves, Jogeshwari Caves, Mahakali Caves | 🟡 2 | not found |
| 8 | English | A huge stone archway on the waterfront where tourist boats leave for an island |  | Gateway of India | Gateway of India, Ferry Wharf, Bandstand Promenade | ✅ 1 | 1 |
| 9 | Hindi | बहुत बड़ा गोथिक शैली का पुराना रेलवे स्टेशन जो विश्व धरोहर स्थल है | A very big, old Gothic-style railway station that is a World Heritage Site | Chhatrapati Shivaji Maharaj Terminus | Western Railway Headquarters, Chhatrapati Shivaji Maharaj Terminus, Victorian Gothic and Art Deco Ensembles of Mumbai | 🟡 2 | not found |
| 10 | Marathi | विद्यापीठाच्या आवारातील उंच घड्याळाचा मनोरा, गॉथिक शैलीची दगडी इमारत | A tall clock tower on a university campus, a Gothic-style stone building | Rajabai Clock Tower | Rajabai Clock Tower, Cowasji Jehangir Convocation Hall, Victorian Gothic and Art Deco Ensembles of Mumbai | ✅ 1 | not found |
| 11 | English | A long curved seafront road where people sit on the sea wall in the evening and the street lights look like a necklace at night |  | Marine Drive | Marine Drive, Bandstand Promenade, Coastal Road Promenade | ✅ 1 | 1 |
| 12 | Hinglish | sham ko beach pe bhel puri khane aur sunset dekhne wali jagah, sheher ke beech | A place in the city to eat bhel puri on the beach and watch the sunset in the evening | Juhu Beach, Girgaon Chowpatty | Juhu Beach, Manori Beach, Marvé Beach | ✅ 1 | 1 |
| 13 | Hindi | समुद्र किनारे चट्टानों पर एक पुराना पुर्तगाली किला, वहाँ से समुद्र पर बना लंबा पुल दिखता है | An old Portuguese fort on rocks by the sea, from where you can see a long bridge built over the sea | Bandra Fort | Bandra Fort, Bandstand Promenade, Sion Hillock Fort | ✅ 1 | not found |
| 14 | English | A hilltop church where a big fair happens in September and people bring wax offerings shaped like body parts |  | Basilica of Our Lady of the Mount | Ramakrishna Mission, Khar, Basilica of Our Lady of the Mount, Tiphaereth Israel Synagogue | 🟡 2 | 1 |
| 15 | English | A very famous Ganesh temple in the city where people queue for hours, especially on Tuesdays |  | Shri Siddhivinayak Temple | Ghanteshwar Temple, Shri Siddhivinayak Temple, Walkeshwar Temple | 🟡 2 | 1 |
| 16 | Marathi | दक्षिण मुंबईतील टेकडीवरचे जुने शंकराचे मंदिर, पायऱ्या चढून वर जावे लागते | An old Shiva temple on a hill in South Mumbai that you reach by climbing steps | Babulnath Mandir | Babulnath Mandir, Walkeshwar Temple, Tower of Silence | ✅ 1 | not found |
| 17 | English | A lake inside the city with green hills around it, crocodiles in the water and a promenade for walks |  | Powai Lake | Tulsi Lake, Coastal Road Promenade, Vihar Lake | ❌ 4 | 2 |
| 18 | Hindi | शहर के अंदर बड़ा जंगल वाला राष्ट्रीय उद्यान जहाँ पुरानी बौद्ध गुफाएँ भी हैं | A big forested national park inside the city that also has old Buddhist caves | Kanheri Caves, Sanjay Gandhi National Park | Kanheri Caves, Joseph Baptista Gardens, Colaba Woods | ✅ 1 | not found |
| 19 | English | A hilltop garden with hedges cut into animal shapes, across the road from a children's park |  | Hanging Gardens, Kamala Nehru Park | Hanging Gardens, Joseph Baptista Gardens, Colaba Woods | ✅ 1 | 1 |
| 20 | Hinglish | bachpan mein ek park gaye the jahan bachchon ke khelne ke liye ek bahut bada joota bana tha, pahadi ke upar | As a child we went to a park on a hill with a very big shoe built for children to play in | Kamala Nehru Park | Shivaji Park, Jogger's Park, Hakone Games Park | ❌ 9 | 22 |
| 21 | English | A big museum in an Indo-Saracenic building with a dome, ancient sculptures and miniature paintings, set in a garden |  | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya, Dr. Bhau Daji Lad Mumbai City Museum, Jehangir Art Gallery | ✅ 1 | 1 |
| 22 | Marathi | शहरातील सर्वात जुने संग्रहालय, व्हिक्टोरियन इमारत, प्राणीसंग्रहालयाच्या बागेच्या आवारात | The oldest museum in the city, a Victorian building, inside the zoo garden | Dr. Bhau Daji Lad Mumbai City Museum | Veermata Jijabai Bhosale Udyan, Dr. Bhau Daji Lad Mumbai City Museum, Victorian Gothic and Art Deco Ensembles of Mumbai | 🟡 2 | not found |
| 23 | English | A small art gallery where contemporary artists hold exhibitions, next to the big city museum |  | Jehangir Art Gallery | Jehangir Art Gallery, National Gallery of Modern Art, Sir Cowasji Jehangir Public Hall | ✅ 1 | 9 |
| 24 | Hindi | एक विशाल सुनहरी पगोडा जैसी गुंबद वाली इमारत, ध्यान केंद्र, शहर के उत्तर में समुद्र के पास | A huge golden pagoda-like domed building, a meditation centre, by the sea in the north of the city | Global Vipassana Pagoda | Global Vipassana Pagoda, Raudat Tahera, Antilia | ✅ 1 | not found |
| 25 | English | An old ornate fountain with a statue of a Roman goddess at a busy junction in the business district |  | Flora Fountain | Flora Fountain, Wellington Fountain, Hutatma Chowk | ✅ 1 | 2 |
| 26 | Hinglish | samundar kinare purane kile ke khandhar jahan se lamba pul dikhta hai, sunset ke liye | Ruins of an old fort by the sea from where a long bridge is visible, a place for sunsets | Mahim Fort, Bandra Fort, Worli Fort | Bandstand Promenade, Marine Drive, Sassoon Docks | ❌ 10 | 4 |
| 27 | Marathi | समुद्राजवळच्या टेकडीवरचे जुने शिवमंदिर, श्रीरामांनी वाळूचे लिंग केले अशी कथा | An old Shiva temple on a hill near the sea, with the story that Lord Rama made a lingam of sand | Walkeshwar Temple | Walkeshwar Temple, Khar Danda, Lalbaugcha Raja | ✅ 1 | not found |
| 28 | English | A market of narrow lanes full of antiques, old gramophones, brass items and second-hand everything |  | Chor Bazaar, Mumbai | Chor Bazaar, Mumbai, Crawford Market, Dava Bazaar | ✅ 1 | 1 |
| 29 | Hindi | पुराना बड़ा बाज़ार जहाँ नक्काशी वाली पत्थर की ब्रिटिश इमारत में फल, सब्ज़ी और पक्षी बिकते हैं | An old big market in a carved stone British building where fruit, vegetables and birds are sold | Crawford Market | Chor Bazaar, Mumbai, Crawford Market, Dava Bazaar | 🟡 2 | not found |
| 30 | English | A quiet beach in the far north-west of the city with rocks and tide pools, less crowded than the famous ones |  | Aksa Beach, Gorai Beach, Marvé Beach | Manori Beach, Juhu Beach, Marvé Beach | 🟡 3 | 2 |
| 31 | Marathi | शहराच्या नावाशी जोडलेले जुने देवीचे मंदिर, गर्दीच्या बाजारपेठेत | An old goddess temple linked to the city's name, in a crowded market area | Mumba Devi Temple | Mumba Devi Temple, Shree Marubai Gavdevi Mandir, Chor Bazaar, Mumbai | ✅ 1 | not found |
| 32 | Hindi | एक पुरानी हवेली जो अब संग्रहालय है, जहाँ गांधीजी मुंबई आने पर ठहरते थे | An old mansion that is now a museum, where Gandhi stayed when he came to Mumbai | Mani Bhavan Gandhi Sangrahalaya | Mani Bhavan Gandhi Sangrahalaya, Lok Bhavan, Gowalia Tank | ✅ 1 | not found |

\* Banganga Tank is in our data but not searchable: its source text is under 160 characters (a coverage gap).

![Mumbai test queries: Drishti vs keyword search](charts/mumbai_scores.svg)

| Language | Queries | Drishti Hit@1 | Drishti Hit@5 | Drishti MRR | Keyword Hit@1 | Keyword MRR |
|---|---|---|---|---|---|---|
| English | 14 | 0.71 | 1.00 | 0.83 | 0.57 | 0.76 |
| Hindi | 8 | 0.62 | 1.00 | 0.81 | 0.00 | 0.00 |
| Marathi | 6 | 0.67 | 0.83 | 0.75 | 0.00 | 0.00 |
| Hinglish | 4 | 0.50 | 0.50 | 0.55 | 0.50 | 0.57 |

Raw results: [`test_queries_results.json`](test_queries_results.json). Queries: [`mumbai/benchmark_v1.jsonl`](mumbai/benchmark_v1.jsonl).

## 3. All 22 languages

Ten Mumbai queries, each written in English and in all 22 scheduled languages of India (230 queries), searched over the
185 Mumbai places. **Every query in every language, with its English meaning and Drishti's top 3, is in
[`languages22/QUERIES_AND_RESULTS.md`](languages22/QUERIES_AND_RESULTS.md).**

| # | Query (English meaning) | Correct place |
|---|---|---|
| A | Buddhist caves cut into the rock inside a forest in the city, with monks' rooms and a big prayer hall | Kanheri Caves |
| B | A huge stone archway on the waterfront where tourist boats leave for an island | Gateway of India |
| C | A long curved road by the sea where people sit on the sea wall in the evening; at night the lights look like a necklace | Marine Drive |
| D | A very famous Ganesh temple where people stand in long queues, especially on Tuesdays | Shri Siddhivinayak Temple |
| E | A lake in the city with green hills around it, crocodiles in the water and a path for walking | Powai Lake |
| F | A big museum in an old domed building, with ancient sculptures and miniature paintings, in a garden | CSMVS museum |
| G | A market of narrow lanes full of antiques, old gramophones and brass items | Chor Bazaar |
| H | An old house that is now a museum, where Gandhi used to stay | Mani Bhavan |
| P1 | A popular beach with many food stalls | Juhu Beach or Girgaon Chowpatty |
| P2 | A white dargah in the sea, reached by a narrow walkway that goes under water at high tide | Haji Ali Dargah |

![22 languages: average scores](charts/languages22_average.svg)

![MRR per language](charts/languages22_mrr.svg)

| Language | Drishti Hit@1 | Drishti Hit@3 | Drishti MRR | Keyword Hit@1 | Keyword MRR |
|---|---|---|---|---|---|
| English | 0.8 | 1.0 | 0.88 | 0.9 | 0.93 |
| Hindi | 0.7 | 0.9 | 0.80 | 0.0 | 0.05 |
| Marathi | 0.4 | 0.9 | 0.67 | 0.0 | 0.06 |
| Tamil | 0.5 | 0.8 | 0.68 | 0.0 | 0.05 |
| Telugu | 0.6 | 0.8 | 0.70 | 0.1 | 0.17 |
| Kannada | 0.5 | 0.7 | 0.64 | 0.0 | 0.06 |
| Malayalam | 0.5 | 0.8 | 0.66 | 0.1 | 0.13 |
| Bengali | 0.5 | 0.8 | 0.66 | 0.2 | 0.22 |
| Gujarati | 0.6 | 0.9 | 0.76 | 0.1 | 0.13 |
| Punjabi | 0.6 | 0.9 | 0.72 | 0.1 | 0.17 |
| Odia | 0.5 | 0.8 | 0.64 | 0.2 | 0.22 |
| Assamese | 0.4 | 0.8 | 0.60 | 0.1 | 0.17 |
| Nepali | 0.6 | 0.8 | 0.69 | 0.0 | 0.08 |
| Urdu | 0.6 | 0.9 | 0.74 | 0.1 | 0.21 |
| Sanskrit | 0.7 | 0.7 | 0.77 | 0.1 | 0.14 |
| Konkani | 0.4 | 0.8 | 0.62 | 0.0 | 0.08 |
| Maithili | 0.6 | 0.8 | 0.72 | 0.0 | 0.05 |
| Dogri | 0.5 | 0.9 | 0.68 | 0.0 | 0.08 |
| Sindhi | 0.5 | 0.8 | 0.65 | 0.3 | 0.32 |
| Kashmiri | 0.3 | 0.7 | 0.50 | 0.3 | 0.32 |
| Bodo | 0.4 | 0.5 | 0.50 | 0.0 | 0.10 |
| Manipuri (Bengali script) | 0.6 | 0.8 | 0.71 | 0.1 | 0.13 |
| Santali (Ol Chiki) | 0.2 | 0.4 | 0.37 | 0.1 | 0.13 |

**Average over the 22 languages:** Drishti Hit@1 0.51, Hit@3 0.78, MRR 0.66; keyword Hit@1 0.09, MRR 0.14.
Hardest targets: Powai Lake (in the top 3 in only 2 of 22 languages; Tulsi and Vihar lakes also have hills and crocodiles)
and Gateway of India (6 of 22; the Ferry Wharf next to it, where the island boats leave, often wins). Siddhivinayak and
Marine Drive are usually 2nd or 3rd rather than first. Raw results: [`languages22/eval_results.json`](languages22/eval_results.json).

## 4. Comparison with keyword search

Same places, same filters, same queries; only the scoring changes.

![Mumbai test queries by language](charts/mumbai_by_language.svg)

![Drishti vs non-AI search methods](charts/methods_mrr.svg)

| Method | Mumbai set MRR (32) | 22 languages MRR (220) | Mixed set MRR (62) |
|---|---|---|---|
| **Drishti (Param 2 Embedding)** | **0.78** | **0.66** | **0.35** |
| Keyword search (TF-IDF word overlap) | 0.40 | 0.14 | 0.15 |
| BM25 (standard search-engine ranking) | – | – | 0.16 |
| Fuzzy character matching | – | – | 0.09 |
| Regex name matching | – | – | 0.00 |

- **Indian languages:** keyword search only matches words that also appear in the English place descriptions, so it
  almost never finds the right place in Hindi, Marathi, Tamil or any other Indian language. Drishti matches meaning
  across scripts.
- **English:** keyword search is close to Drishti and sometimes slightly better (Mumbai English MRR 0.76 vs
  0.83), because the query and the description share words.
- The mixed set is harder: half are real travel memories paraphrased from public blogs, many about places that are not
  in our data. Drishti ranked the correct place higher than BM25 in 36 of 62 queries; BM25 was higher in 8.
  Details: [`baseline_comparison.json`](baseline_comparison.json).

## 5. Re-run it

```bash
.venv/bin/python evaluation/run_test_queries.py                 # section 2 (32 Param 2 calls)
.venv/bin/python scripts/experiments/languages22_eval.py         # section 3 (230 Param 2 calls)
.venv/bin/python -m scripts.experiments.baselines_compare        # section 4, mixed set (no new calls)
.venv/bin/python evaluation/make_charts.py                       # redraw the charts from the result files
bash evaluation/run_evals.sh                                     # everything, plus an index integrity check
```

**Caveats:** the test queries were written by the team with AI help and were not checked by native speakers; there was
no independent user study. More detail (how the sets were built, index integrity checks, gibberish handling, why
searches fail): [`METHOD.md`](METHOD.md).
