# Mumbai pilot: showcase examples (real Param 2 requests)

Run 17 Dec 2026 13:30 IST against `http://127.0.0.1:8765`, scope **Mumbai pilot** (Greater Mumbai boundary as an eligibility filter, then direct cosine). Results are exactly what the API returned; nothing is pinned or hard-coded. These are **showcase examples, not an evaluation** (the diagnostic benchmark is `evaluation/mumbai/`). Queries were written by the team (constructed).

Index `v20261217T063519Z`, 2129 vectors.

## Discover · en

> A seaside promenade for an evening walk where people sit on the sea wall and watch the sunset

1. Bandstand Promenade (activity, Mumbai › Western Suburbs)
2. Carter Road Promenade (activity, Mumbai › Western Suburbs)
3. Marine Drive (activity, Mumbai › South)
4. Juhu Beach (beach, Mumbai › Western Suburbs)
5. Girgaon Chowpatty (beach, Mumbai › South)

## Discover · hi

> शाम को समुद्र किनारे टहलने की जगह, जहाँ लोग दीवार पर बैठकर सूरज डूबता देखते हैं

1. Bandstand Promenade (activity, Mumbai › Western Suburbs)
2. Juhu Beach (beach, Mumbai › Western Suburbs)
3. Marvé Beach (beach, Mumbai › North)
4. Manori Beach (beach, Mumbai › North)
5. Girgaon Chowpatty (beach, Mumbai › South)

## Recall · en

> A white mosque out in the sea that you reach by walking along a narrow causeway; at high tide the path goes under water

Param 2 input: 36 tokens of 2048.

1. Jama Masjid, Mumbai (mosque, Mumbai › Fort)
2. Haji Ali Dargah (dargah, Mumbai › South)
3. Bandstand Promenade (activity, Mumbai › Western Suburbs)
4. Marine Drive (activity, Mumbai › South)
5. Gorai Beach (beach, Mumbai › North)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 136 → 136. Top 3 now: Jama Masjid, Mumbai (mosque, Mumbai › Fort); Haji Ali Dargah (dargah, Mumbai › South); Bandstand Promenade (activity, Mumbai › Western Suburbs)

## Recall · mr

> समुद्रात एक दर्गा होता, तिथे जायला अरुंद रस्ता होता आणि भरतीच्या वेळी तो पाण्याखाली जातो

Param 2 input: 33 tokens of 2048.

1. Haji Ali Dargah (dargah, Mumbai › South)
2. Marine Drive (activity, Mumbai › South)
3. Gorai Beach (beach, Mumbai › North)
4. Bandra Fort (fort, Mumbai › Western Suburbs)
5. Sassoon Docks (attraction, Mumbai › South)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 136 → 136. Top 3 now: Haji Ali Dargah (dargah, Mumbai › South); Marine Drive (activity, Mumbai › South); Gorai Beach (beach, Mumbai › North)

## Recall · hinglish

> jungle ke beech pahadi pe purani Buddh gufaayein thi, pathar kaat ke banaye kamre aur ek bada hall

Param 2 input: 47 tokens of 2048.

1. Kanheri Caves (cave site, Sanjay Gandhi National Park)
2. Mandapeshwar Caves (cave site, Mumbai › North)
3. Mahakali Caves (cave site, Mumbai › Western Suburbs)
4. Global Vipassana Pagoda (attraction, Mumbai › North)
5. Hanging Gardens (park or garden, Mumbai › South)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 136 → 136. Top 3 now: Kanheri Caves (cave site, Sanjay Gandhi National Park); Mandapeshwar Caves (cave site, Mumbai › North); Mahakali Caves (cave site, Mumbai › Western Suburbs)

## Discover · en

> Heritage buildings with Gothic architecture, stone arches and a clock tower

1. Rajabai Clock Tower (monument, Mumbai › Fort)
2. Maneckji Seth Agiary (temple, Mumbai › Fort)
3. Tower of Silence (monument, Mumbai › South)
4. Mumbai/Fort (travel destination, Mumbai › Fort)
5. Esplanade Mansion (attraction, Mumbai › Fort)

## Discover · mr

> गॉथिक शैलीतील जुन्या दगडी इमारती आणि घड्याळाचा मनोरा

1. Rajabai Clock Tower (monument, Mumbai › Fort)
2. Mumbai/Fort (travel destination, Mumbai › Fort)
3. Maneckji Seth Agiary (temple, Mumbai › Fort)
4. Esplanade Mansion (attraction, Mumbai › Fort)
5. Western Railway Headquarters (attraction, Mumbai › South)

## Recall · en

> When I was about ten, my uncle took us on a long local train ride to the north of the city. We got off and walked for a long time through a forest; there were monkeys everywhere and it was very hot. > > At the top of a hill there were many caves cut into the black rock. One was a huge hall with pillars and a round dome-like shape at the end, and there were small rooms where, my uncle said, monks used to live and study. > > I remember water tanks cut into the rock and steps everywhere. I don't remember the name at all.

Param 2 input: 144 tokens of 2048.

1. Kanheri Caves (cave site, Sanjay Gandhi National Park)
2. Mahakali Caves (cave site, Mumbai › Western Suburbs)
3. Mandapeshwar Caves (cave site, Mumbai › North)
4. North Mumbai (travel destination, Mumbai › North)
5. Colaba Woods (park or garden, Mumbai › South)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 136 → 136. Top 3 now: Kanheri Caves (cave site, Sanjay Gandhi National Park); Mahakali Caves (cave site, Mumbai › Western Suburbs); Mandapeshwar Caves (cave site, Mumbai › North)

## Place Twin · places like Juhu Beach

(stored Param 2 vector of the reference place; no new model call)

1. Girgaon Chowpatty (beach, Mumbai › South)
2. Marvé Beach (beach, Mumbai › North)
3. Manori Beach (beach, Mumbai › North)
4. Madh Island (travel destination, Mumbai › Western Suburbs)
5. North Mumbai (travel destination, Mumbai › North)
