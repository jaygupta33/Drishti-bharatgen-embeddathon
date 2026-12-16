"""Team-side development queries, drafted by the AI coding assistant on 2026-12-16 BEFORE any source
data was fetched (so they cannot copy source wording). They are NOT independent user observations.
Targets are given as name hints and must be resolved to place_ids after ingestion (resolve_seed.py) and
checked by a human. Non-English text needs review by fluent speakers."""
import json

Q = [
 # (lang, text, target_hint, state)
 ("en", "Caves on an island that you reach by ferry from the city, with a huge carved three-faced god inside", "Elephanta Caves", "Maharashtra"),
 ("hi", "समुद्र के बीच एक दरगाह थी, वहाँ पैदल रास्ते से जाते थे जो ज्वार आने पर डूब जाता था", "Haji Ali Dargah", "Maharashtra"),
 ("mr", "डोंगरात कोरलेली बौद्ध लेणी, भिंतींवर जुनी रंगीत चित्रे होती, घोड्याच्या नालासारख्या दरीत", "Ajanta Caves", "Maharashtra"),
 ("hi", "एक बहुत बड़ा मंदिर जो पूरी चट्टान को ऊपर से काटकर बनाया गया था, पास में और भी गुफाएँ थीं", "Kailasa temple Ellora Caves", "Maharashtra"),
 ("mr", "समुद्रातला किल्ला, बोटीने जावे लागले, कधीच कोणी जिंकू शकला नाही असे सांगितले", "Murud-Janjira", "Maharashtra"),
 ("en", "Old palace ruins in the middle of a city where only the huge fortified gate and walls remain, Peshwa history", "Shaniwar Wada", "Maharashtra"),
 ("hinglish", "pune ke paas ek kila tha, upar chadhke kanda bhaji aur dahi khaya tha, bahut hawa thi", "Sinhagad", "Maharashtra"),
 ("en", "A white marble mausoleum that looked like a smaller copy of the Taj Mahal", "Bibi Ka Maqbara", "Maharashtra"),
 ("hi", "झील के बीच में सफ़ेद महल जो अब होटल है, नाव से शहर के महल को देखा", "Lake Palace Udaipur", "Rajasthan"),
 ("hi", "एक मंदिर जहाँ हज़ारों चूहे घूमते थे और लोग उन्हें प्रसाद खिलाते थे, रेगिस्तान वाले इलाके में", "Karni Mata Temple", "Rajasthan"),
 ("en", "A pink building with hundreds of small windows so that royal women could watch the street", "Hawa Mahal", "Rajasthan"),
 ("hinglish", "pahadi pe bada sa yellow kila, neeche jheel thi aur hathi pe chadh ke upar gaye the, jaipur ke paas", "Amer Fort", "Rajasthan"),
 ("en", "A golden sandstone fort in the desert where people still live inside, near camel safaris and dunes", "Jaisalmer Fort", "Rajasthan"),
 ("hi", "पहाड़ी पर इतना ऊँचा किला कि नीचे पूरा नीला शहर दिखता था", "Mehrangarh", "Rajasthan"),
 ("hinglish", "ek holy jheel thi jiske chaaro taraf ghat aur mandir the, oont mela bhi hota hai", "Pushkar Lake", "Rajasthan"),
 ("en", "Jain temples on a hill station with unbelievably detailed white marble carvings inside", "Dilwara Temples", "Rajasthan"),
 ("ta", "ஏரிக்கரையில் கட்டுமரம் போல் பெரிய மீன்பிடி வலைகள் தொங்கிக் கொண்டிருந்தன, பழைய துறைமுக நகரம்", "Chinese fishing nets Kochi", "Kerala"),
 ("en", "We stayed on a houseboat and floated through narrow canals with coconut trees and paddy fields", "Alappuzha backwaters", "Kerala"),
 ("hi", "जंगल के बीच बहुत चौड़ा झरना, बाहुबली फिल्म वाला, केरल में", "Athirappilly Falls", "Kerala"),
 ("en", "A beach below tall red cliffs where you walk along the top of the cliff with cafes", "Varkala", "Kerala"),
 ("ta", "மலைகளில் எங்கும் தேயிலைத் தோட்டங்கள், குளிர்ச்சியான வானிலை, கேரளாவில்", "Munnar", "Kerala"),
 ("hi", "पहाड़ों में लकड़ी का पुराना मंदिर, देवदार के जंगल के बीच, एक राक्षसी देवी का मंदिर", "Hadimba Temple", "Himachal Pradesh"),
 ("hinglish", "manali se upar barf wala pass jahan bahut traffic tha aur oxygen kam lag rahi thi", "Rohtang Pass", "Himachal Pradesh"),
 ("en", "A monastery perched on a bare brown hill in a cold desert valley high in the Himalaya", "Key Monastery", "Himachal Pradesh"),
 ("en", "Hill town where the Dalai Lama lives, with Tibetan monks, prayer flags and momos", "McLeod Ganj / Dharamshala", "Himachal Pradesh"),
 ("ta", "பெரிய கோபுரங்கள் நிறைந்த கோவில், ஆயிரம் தூண்கள் மண்டபம், மீனாட்சி அம்மன்", "Meenakshi Temple", "Tamil Nadu"),
 ("ta", "கடற்கரையில் உள்ள பழைய கல் கோவில், அலைகள் அருகே, பல்லவர் காலம்", "Shore Temple", "Tamil Nadu"),
 ("hi", "समुद्र में चट्टान पर बना स्मारक, जहाँ तीन समुद्र मिलते हैं, सूर्योदय देखा", "Vivekananda Rock Memorial", "Tamil Nadu"),
 ("en", "A huge thousand-year-old Chola temple with a very tall tower built of granite", "Brihadeeswarar Temple", "Tamil Nadu"),
 ("hi", "पुराना चर्च जिसमें एक संत का शरीर रखा है, गोवा में", "Basilica of Bom Jesus", "Goa"),
 ("mr", "जंगलातून रेल्वे पुलाजवळ उंचावरून दुधासारखा पांढरा धबधबा", "Dudhsagar Falls", "Goa"),
 ("en", "Old Portuguese fort on a cliff by the sea with a lighthouse", "Fort Aguada", "Goa"),
 ("en", "Ruins of a huge empire among giant boulders, with a stone chariot and musical pillars", "Vittala Temple Hampi", "Karnataka"),
 ("hi", "रात में हज़ारों बल्बों से जगमगाता बहुत बड़ा महल, दशहरे के लिए मशहूर", "Mysore Palace", "Karnataka"),
 ("hinglish", "bahut ooncha jharna tha jo chaar dhaaron mein girta hai, monsoon mein dekha tha, karnataka", "Jog Falls", "Karnataka"),
 ("en", "A giant tomb with a dome where if you whisper on one side it can be heard on the other side", "Gol Gumbaz", "Karnataka"),
 ("mr", "डोंगरावर खूप पायऱ्या चढून गेलो, वर एका जैन संताची खूप मोठी दगडी मूर्ती होती", "Gommateshwara Shravanabelagola", "Karnataka"),
 ("hi", "गंगा किनारे शाम की आरती, हज़ारों दीये नदी में बहाए जाते थे", "Har Ki Pauri", "Uttarakhand"),
 ("hinglish", "ganga ke upar jhoolta hua pul, yoga wala sheher, beatles ashram bhi tha", "Rishikesh / Lakshman Jhula", "Uttarakhand"),
 ("en", "A lake town in the hills shaped like an eye, boating and a mall road along the lake", "Nainital", "Uttarakhand"),
 ("en", "High altitude meadow full of wild flowers that you can only trek to in the monsoon", "Valley of Flowers", "Uttarakhand"),
 ("mr", "मुंबईत समुद्रासमोर मोठे दगडी प्रवेशद्वार, समोरून बोटी सुटतात", "Gateway of India", "Maharashtra"),
]
OOC = [  # intended to be OUT of the ingested states; verify with name lookup after the build
 ("en", "A white marble mausoleum by the river built by an emperor for his wife", "Taj Mahal", "Uttar Pradesh"),
 ("hi", "सोने का मंदिर पानी के तालाब के बीच में, लंगर में खाना खाया", "Golden Temple", "Punjab"),
 ("en", "A huge stone chariot-shaped sun temple near the sea on the east coast", "Konark Sun Temple", "Odisha"),
 ("hinglish", "safed namak ka registan, full moon raat ko bahut chamakta tha", "Rann of Kutch", "Gujarat"),
 ("en", "Lake with houseboats and floating gardens surrounded by snowy mountains", "Dal Lake", "Jammu and Kashmir"),
 ("hi", "गैंडे देखने के लिए हाथी की सवारी की थी, घास के मैदान थे", "Kaziranga", "Assam"),
 ("en", "Temples covered in intricate erotic sculptures in a small town in central India", "Khajuraho", "Madhya Pradesh"),
 ("ta", "இரண்டு பெரிய மரப்பாலங்கள் வேர்களால் ஆனவை, மழை அதிகம் பெய்யும் மலைப்பகுதி", "Living root bridges", "Meghalaya"),
 ("hi", "नदी किनारे बहुत सारे घाट, नाव से सुबह जलती चिताएँ देखीं, बहुत पुराना शहर", "Varanasi ghats", "Uttar Pradesh"),
 ("en", "Monastery with a giant golden Buddha in a cold mountain town near the Chinese border, tea gardens below", "Rumtek / Sikkim", "Sikkim"),
 ("mr", "पांढऱ्या संगमरवरी खडकांमधून वाहणारी नदी, बोटीतून रात्री चांदण्यात पाहिली", "Bhedaghat Marble Rocks", "Madhya Pradesh"),
 ("en", "Toy train through tea gardens up to a hill town where you can see Kanchenjunga at sunrise", "Darjeeling", "West Bengal"),
]

rows = []
for i, (lang, text, hint, st) in enumerate(Q, 1):
    rows.append({"id": f"seed{i:03d}", "text": text, "language": lang, "target_hint": hint, "target_state": st,
                 "target_place_ids": [], "out_of_corpus": False, "origin": "team", "author": "ai-coding-assistant",
                 "split": "dev" if i % 2 else "test", "consent": True})
for j, (lang, text, hint, st) in enumerate(OOC, 1):
    rows.append({"id": f"ooc{j:03d}", "text": text, "language": lang, "target_hint": hint, "target_state": st,
                 "target_place_ids": [], "out_of_corpus": True, "origin": "team", "author": "ai-coding-assistant",
                 "split": "dev" if j % 2 else "test", "consent": True})
with open("queries_seed_unresolved.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(len(rows), "seed queries;", sum(r["out_of_corpus"] for r in rows), "out-of-corpus")
