"""
models/disease_catalog.py — Verified Bilingual Catalog of Bihar Crops, Diseases & Districts.

All advisory guidance follows ICAR, RPCAU Pusa (Samastipur), BAU Sabour (Bhagalpur),
and DPPQS IPM principles. Chemical pesticide dosages are intentionally omitted so the
system never supplies hallucinated or unverified chemical concentrations.
"""

from __future__ import annotations

from typing import Any, Dict, List

DISCLAIMER_EN = (
    "Preliminary AI screening only — NOT a confirmed laboratory diagnosis. "
    "Always verify with your district Krishi Vigyan Kendra (KVK), Block Agriculture Officer, "
    "or Kisan Call Centre (1800-180-1551) before applying any chemical treatment."
)

DISCLAIMER_HI = (
    "यह केवल प्रारंभिक AI जाँच है — प्रयोगशाला से प्रमाणित निदान नहीं। "
    "किसी भी रासायनिक दवा के छिड़काव से पहले अपने जिला कृषि विज्ञान केंद्र (KVK), "
    "प्रखंड कृषि पदाधिकारी या किसान कॉल सेंटर (1800-180-1551) से पुष्टि अवश्य करें।"
)

DEMO_MODE_NOTICE_EN = (
    "Running in Demo Screening Mode (no trained PyTorch checkpoint loaded). "
    "Visual leaf color/lesion metrics are computed from your uploaded photo for MVP demonstration. "
    "Train a ResNet50/MobileNetV3 model with `python training/train.py` for production inference."
)

DEMO_MODE_NOTICE_HI = (
    "डेमो जाँच मोड सक्रिय है (प्रशिक्षित PyTorch मॉडल चेकपॉइंट लोड नहीं है)। "
    "आपकी फ़ोटो से वास्तविक पत्ती रंग व धब्बों का विश्लेषण कर प्रारंभिक प्रदर्शन दिखाया जा रहा है।"
)

# Privacy-safe district center coordinates (rounded to 2 decimal places)
BIHAR_DISTRICTS: Dict[str, Dict[str, Any]] = {
    "Patna": {
        "name_en": "Patna",
        "name_hi": "पटना",
        "lat": 25.59,
        "lng": 85.14,
        "zone": "South Bihar Alluvial Plain (Zone III-B)",
        "kvk": "KVK Barh, Patna (BAU Sabour)",
        "major_crops": ["Potato", "Rice", "Wheat", "Tomato", "Lentil"],
        "baseline_temp_c": 20.5,
        "baseline_humidity": 78,
        "baseline_rain_mm": 1.2,
        "baseline_wind_kmh": 8.4,
    },
    "Nalanda": {
        "name_en": "Nalanda",
        "name_hi": "नालंदा",
        "lat": 25.14,
        "lng": 85.44,
        "zone": "South Bihar Alluvial Plain (Zone III-B)",
        "kvk": "KVK Harnaut, Nalanda (BAU Sabour)",
        "major_crops": ["Potato", "Tomato", "Rice", "Wheat", "Onion"],
        "baseline_temp_c": 18.8,
        "baseline_humidity": 84,
        "baseline_rain_mm": 2.0,
        "baseline_wind_kmh": 7.1,
    },
    "Muzaffarpur": {
        "name_en": "Muzaffarpur",
        "name_hi": "मुजफ्फरपुर",
        "lat": 26.12,
        "lng": 85.39,
        "zone": "North West Alluvial Plain (Zone I)",
        "kvk": "KVK Saraiya & ICAR-NRCL, Muzaffarpur (RPCAU Pusa)",
        "major_crops": ["Litchi", "Potato", "Maize", "Rice", "Wheat"],
        "baseline_temp_c": 19.2,
        "baseline_humidity": 83,
        "baseline_rain_mm": 1.5,
        "baseline_wind_kmh": 6.8,
    },
    "Samastipur": {
        "name_en": "Samastipur",
        "name_hi": "समस्तीपुर",
        "lat": 25.86,
        "lng": 85.78,
        "zone": "North West Alluvial Plain (Zone I)",
        "kvk": "KVK Birauli & RPCAU Pusa, Samastipur",
        "major_crops": ["Potato", "Maize", "Wheat", "Tobacco", "Rice"],
        "baseline_temp_c": 18.4,
        "baseline_humidity": 85,
        "baseline_rain_mm": 1.8,
        "baseline_wind_kmh": 7.5,
    },
    "Bhagalpur": {
        "name_en": "Bhagalpur",
        "name_hi": "भागलपुर",
        "lat": 25.24,
        "lng": 86.98,
        "zone": "South East Alluvial Plain (Zone III-A)",
        "kvk": "KVK Sabour & BAU Headquarters, Bhagalpur",
        "major_crops": ["Maize", "Rice", "Wheat", "Mango", "Tomato"],
        "baseline_temp_c": 21.8,
        "baseline_humidity": 76,
        "baseline_rain_mm": 0.8,
        "baseline_wind_kmh": 9.2,
    },
    "Gaya": {
        "name_en": "Gaya",
        "name_hi": "गया",
        "lat": 24.80,
        "lng": 85.00,
        "zone": "South Bihar Alluvial Plain (Zone III-B)",
        "kvk": "KVK Manpur, Gaya (BAU Sabour)",
        "major_crops": ["Rice", "Wheat", "Tomato", "Gram", "Lentil"],
        "baseline_temp_c": 22.1,
        "baseline_humidity": 68,
        "baseline_rain_mm": 0.4,
        "baseline_wind_kmh": 10.1,
    },
    "Purnia": {
        "name_en": "Purnia",
        "name_hi": "पूर्णिया",
        "lat": 25.78,
        "lng": 87.47,
        "zone": "North East Alluvial Plain (Zone II)",
        "kvk": "KVK Jalalgarh, Purnia (BAU Sabour)",
        "major_crops": ["Maize", "Rice", "Banana", "Potato", "Jute"],
        "baseline_temp_c": 20.1,
        "baseline_humidity": 86,
        "baseline_rain_mm": 3.4,
        "baseline_wind_kmh": 6.5,
    },
    "Darbhanga": {
        "name_en": "Darbhanga",
        "name_hi": "दरभंगा",
        "lat": 26.15,
        "lng": 85.89,
        "zone": "North West Alluvial Plain (Zone I)",
        "kvk": "KVK Jale, Darbhanga (RPCAU Pusa)",
        "major_crops": ["Rice", "Makhana", "Wheat", "Potato", "Maize"],
        "baseline_temp_c": 19.0,
        "baseline_humidity": 87,
        "baseline_rain_mm": 2.6,
        "baseline_wind_kmh": 6.2,
    },
    "Vaishali": {
        "name_en": "Vaishali",
        "name_hi": "वैशाली",
        "lat": 25.69,
        "lng": 85.21,
        "zone": "North West Alluvial Plain (Zone I)",
        "kvk": "KVK Hariharpur, Vaishali (RPCAU Pusa)",
        "major_crops": ["Potato", "Tomato", "Banana", "Litchi", "Rice"],
        "baseline_temp_c": 19.8,
        "baseline_humidity": 81,
        "baseline_rain_mm": 1.1,
        "baseline_wind_kmh": 7.8,
    },
    "Rohtas": {
        "name_en": "Rohtas",
        "name_hi": "रोहतास",
        "lat": 24.96,
        "lng": 84.02,
        "zone": "South Bihar Rice Bowl (Zone III-B)",
        "kvk": "KVK Bikramganj, Rohtas (BAU Sabour)",
        "major_crops": ["Rice", "Wheat", "Lentil", "Mustard", "Potato"],
        "baseline_temp_c": 17.6,
        "baseline_humidity": 79,
        "baseline_rain_mm": 0.9,
        "baseline_wind_kmh": 8.9,
    },
}

CROP_OPTIONS: List[Dict[str, str]] = [
    {"code": "auto", "name_en": "Auto-Detect", "name_hi": "स्वतः पहचान"},
    {"code": "Potato", "name_en": "Potato", "name_hi": "आलू"},
    {"code": "Tomato", "name_en": "Tomato", "name_hi": "टमाटर"},
    {"code": "Rice", "name_en": "Rice (Paddy)", "name_hi": "धान"},
    {"code": "Wheat", "name_en": "Wheat", "name_hi": "गेहूँ"},
    {"code": "Maize", "name_en": "Maize (Corn)", "name_hi": "मक्का"},
    {"code": "Litchi", "name_en": "Litchi", "name_hi": "लीची"},
]

DISEASE_CATALOG: Dict[str, Dict[str, Any]] = {
    "Potato___Late_blight": {
        "crop_en": "Potato",
        "crop_hi": "आलू",
        "name_en": "Potato Late Blight",
        "name_hi": "आलू का पछेती झुलसा रोग",
        "pathogen": "Phytophthora infestans (Oomycete)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": (
            "Large, irregular water-soaked dark brown to blackish blotches starting from leaf margins or tips, "
            "often bordered by a pale yellow-green halo. Faint whitish downy growth may appear underneath in humid mornings."
        ),
        "symptoms_hi": (
            "पत्तियों के किनारों या नोक से शुरू होने वाले अनियमित, पानी से भीगे गहरे भूरे-काले धब्बे, "
            "जिनके चारों ओर हल्का पीला-हरा घेरा दिखता है। सुबह अधिक नमी में निचली सतह पर हल्की सफेद फफूंद दिख सकती है।"
        ),
        "treatment_en": (
            "Remove and destroy heavily infected leaves/haulms away from the field. Stop overhead irrigation during fog. "
            "Because late blight spreads rapidly in cool humid weather, consult your district KVK or Block Agriculture Officer "
            "immediately to confirm the disease and obtain CIBRC label-approved fungicide formulation and exact dosage."
        ),
        "treatment_hi": (
            "अत्यधिक संक्रमित पत्तियों व अवशेषों को खेत से दूर सुरक्षित नष्ट करें। कोहरे के समय अधिक सिंचाई रोक दें। "
            "यह रोग ठंडे व नम मौसम में तेजी से फैलता है — तुरंत जिला KVK या प्रखंड कृषि पदाधिकारी से पुष्टि कराकर "
            "CIBRC अनुमोदित फफूंदनाशी की सटीक मात्रा व प्रतीक्षा अवधि जानें।"
        ),
        "prevention_en": (
            "Plant certified disease-free seed tubers and tolerant varieties recommended by CPRI/RPCAU Pusa. "
            "Perform proper earthing-up, maintain good field drainage, scout daily during winter fog (RH > 80%), "
            "and follow a 2–3 year rotation with non-solanaceous crops (wheat, maize, pulses)."
        ),
        "prevention_hi": (
            "प्रमाणित रोग-मुक्त बीज कंद व CPRI/RPCAU पूसा द्वारा अनुशंसित सहनशील किस्में लगाएं। "
            "समय पर मिट्टी चढ़ाएं, जल निकासी सही रखें, सर्दी के कोहरे (नमी >80%) में रोजाना निगरानी करें "
            "और गेहूँ, मक्का या दलहन के साथ 2–3 वर्ष का फसल चक्र अपनाएं।"
        ),
        "source": "ICAR-CPRI Shimla & RPCAU Pusa, Samastipur",
        "source_url": "https://cpri.icar.gov.in/",
    },
    "Potato___Early_blight": {
        "crop_en": "Potato",
        "crop_hi": "आलू",
        "name_en": "Potato Early Blight",
        "name_hi": "आलू का अगेती झुलसा रोग",
        "pathogen": "Alternaria solani (Fungus)",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": (
            "Dark brown circular to angular spots on older lower leaves with distinct concentric target-board rings, "
            "surrounded by yellow chlorotic margins."
        ),
        "symptoms_hi": (
            "पुरानी निचली पत्तियों पर गहरे भूरे गोल-कोणीय धब्बे जिनमें छल्लेदार (टारगेट बोर्ड जैसी) धारियाँ होती हैं "
            "और आसपास पीलापन फैल जाता है।"
        ),
        "treatment_en": (
            "Prune and safely destroy badly affected lower leaves. Maintain balanced nutrition (avoid nitrogen/potash deficiency) "
            "and steady soil moisture. If lesions spread upward, consult local KVK for CIBRC label-compliant fungicide guidance."
        ),
        "treatment_hi": (
            "शुरुआती संक्रमित निचली पत्तियाँ हटाकर नष्ट करें। संतुलित खाद (मृदा परीक्षण अनुसार) व नियमित हल्की सिंचाई रखें। "
            "ऊपरी पत्तियों तक फैलने पर KVK से अनुमोदित फफूंदनाशी की सलाह लें।"
        ),
        "prevention_en": (
            "Use healthy seed tubers, well-decomposed FYM, remove post-harvest plant debris, and rotate away from "
            "potato, tomato, and brinjal for 2–3 years."
        ),
        "prevention_hi": (
            "स्वस्थ बीज कंद व अच्छी सड़ी गोबर खाद का प्रयोग करें, कटाई के बाद अवशेष साफ करें और आलू/टमाटर/बैंगन के साथ 2–3 वर्ष फसल चक्र अपनाएं।"
        ),
        "source": "ICAR-CPRI Shimla & BAU Sabour, Bhagalpur",
        "source_url": "https://cpri.icar.gov.in/",
    },
    "Tomato___Early_blight": {
        "crop_en": "Tomato",
        "crop_hi": "टमाटर",
        "name_en": "Tomato Early Blight",
        "name_hi": "टमाटर का अगेती झुलसा रोग",
        "pathogen": "Alternaria solani (Fungus)",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": (
            "Brown-black circular lesions with concentric target rings starting on older lower leaves, "
            "framed by pronounced bright yellow chlorosis halo that causes leaf yellowing and drop."
        ),
        "symptoms_hi": (
            "पुरानी निचली पत्तियों पर गहरे भूरे-काले गोल धब्बे जिनमें छल्लेदार घेरे होते हैं तथा चारों ओर चमकीला पीलापन फैलकर पत्तियाँ झड़ने लगती हैं।"
        ),
        "treatment_en": (
            "Remove infected lower leaves cleanly (avoid working when foliage is wet). Stake plants and mulch with clean straw "
            "to stop soil splash. Water at the root zone. Verify any CIBRC-approved spray and pre-harvest interval (PHI) with KVK."
        ),
        "treatment_hi": (
            "गीली पत्तियों को न छुएं; सूखे समय संक्रमित निचली पत्तियाँ हटाएं। पौधों को सहारा (स्टेकिंग) दें, पुआल की मल्चिंग करें और जड़ के पास सिंचाई करें। "
            "किसी भी छिड़काव व तुड़ाई प्रतीक्षा अवधि (PHI) के लिए KVK से पुष्टि करें।"
        ),
        "prevention_en": (
            "Use clean seedlings, wide spacing for airflow, Trichoderma-enriched organic compost, and rotate crops "
            "away from solanaceous vegetables for 2–3 seasons."
        ),
        "prevention_hi": (
            "स्वस्थ नर्सरी पौध लगाएं, हवा के लिए उचित दूरी रखें, ट्राइकोडर्मा समृद्ध खाद डालें और 2–3 सीजन फसल चक्र अपनाएं।"
        ),
        "source": "ICAR-IIVR Varanasi & ICAR-IIHR Bengaluru",
        "source_url": "https://iivr.icar.gov.in/",
    },
    "Tomato___Late_blight": {
        "crop_en": "Tomato",
        "crop_hi": "टमाटर",
        "name_en": "Tomato Late Blight",
        "name_hi": "टमाटर का पछेती झुलसा रोग",
        "pathogen": "Phytophthora infestans (Oomycete)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": (
            "Large irregular greenish-black greasy water-soaked patches on leaves and stems; green fruits may show firm olive-brown blotches."
        ),
        "symptoms_hi": (
            "पत्तियों व तनों पर बड़े अनियमित हरे-काले पानी से भीगे धब्बे तथा कच्चे फलों पर सख्त भूरे-जैतूनी चकत्ते।"
        ),
        "treatment_en": (
            "Promptly uproot/destroy severely blighted plants to prevent spread across nearby plots. Avoid evening irrigation. "
            "Contact your district KVK agronomist immediately for verified intervention and official label instructions."
        ),
        "treatment_hi": (
            "अधिक प्रभावित पौधों को तुरंत हटाकर नष्ट करें ताकि अन्य खेत सुरक्षित रहें। शाम को सिंचाई न करें। "
            "तुरंत जिला KVK विशेषज्ञ से पुष्टि और अनुमोदित उपचार निर्देश प्राप्त करें।"
        ),
        "prevention_en": (
            "Avoid planting adjacent to potato plots prone to blight; ensure staking, pruning for airflow, and daily scouting in cool foggy spells."
        ),
        "prevention_hi": (
            "आलू के खेत से सटाकर टमाटर न लगाएं; स्टेकिंग, हवा का आवागमन और कोहरे के दिनों में नियमित निगरानी करें।"
        ),
        "source": "ICAR-IIVR Varanasi & RPCAU Pusa",
        "source_url": "https://iivr.icar.gov.in/",
    },
    "Tomato___Bacterial_spot": {
        "crop_en": "Tomato",
        "crop_hi": "टमाटर",
        "name_en": "Tomato Bacterial Spot",
        "name_hi": "टमाटर का जीवाणु धब्बा रोग",
        "pathogen": "Xanthomonas spp. (Bacterium)",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": "Small dark brown-black angular water-soaked spots on leaves with narrow yellow halos; raised corky scabs on fruit.",
        "symptoms_hi": "पत्तियों पर छोटे गहरे भूरे-काले कोणीय धब्बे (पीले किनारे के साथ) और फलों पर उभरे खुरदुरे दाग।",
        "treatment_en": (
            "Do not work in wet fields. Note that regular fungal fungicides do not cure bacterial infections. "
            "Remove severely affected foliage and confirm management options with your KVK specialist."
        ),
        "treatment_hi": (
            "गीले खेत में निराई-छँटाई न करें। ध्यान दें: यह जीवाणु रोग है, सामान्य फफूंदनाशी असर नहीं करते। "
            "प्रभावित पत्तियाँ हटाएं और KVK से प्रमाणित सलाह लें।"
        ),
        "prevention_en": "Use certified clean seed, raise seedlings in clean net nurseries, sanitize tools, and avoid overhead splashing.",
        "prevention_hi": "प्रमाणित बीज व नेट नर्सरी की स्वस्थ पौध लगाएं, औजार साफ रखें और ऊपर से पानी न छिड़कें।",
        "source": "ICAR-IIVR Varanasi",
        "source_url": "https://iivr.icar.gov.in/",
    },
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": {
        "crop_en": "Tomato",
        "crop_hi": "टमाटर",
        "name_en": "Tomato Yellow Leaf Curl Virus (ToLCV)",
        "name_hi": "टमाटर का पर्ण कुंचन (मरोड़िया) विषाणु रोग",
        "pathogen": "Begomovirus (transmitted by whitefly)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": "Upward curling and puckering of leaves, yellowing along leaf edges, stunted bushy growth, and reduced fruit set.",
        "symptoms_hi": "पत्तियों का ऊपर की ओर मुड़कर सिकुड़ना, किनारों पर पीलापन, पौधे का बौना व झाड़ीनुमा रहना तथा फूल झड़ना।",
        "treatment_en": (
            "No chemical cures a viral infection once present. Uproot and bury early infected plants immediately. "
            "Install yellow sticky traps to monitor/reduce whiteflies and seek KVK guidance on approved IPM vector management."
        ),
        "treatment_hi": (
            "वायरस लगने के बाद ठीक करने की कोई दवा नहीं है। शुरुआती रोगी पौधों को उखाड़कर दबा दें। "
            "सफेद मक्खी नियंत्रण हेतु पीले चिपचिपे जाल लगाएं और KVK से IPM सलाह लें।"
        ),
        "prevention_en": "Raise nursery seedlings inside 40–50 mesh nylon insect-proof nets, plant tolerant hybrids, and control bund weeds.",
        "prevention_hi": "40–50 मेश कीट-रोधी जाली में नर्सरी उगाएं, सहनशील किस्में चुनें और मेड़ के खरपतवार हटाएं।",
        "source": "ICAR-IIVR Varanasi & DPPQS",
        "source_url": "https://ppqs.gov.in/",
    },
    "Rice___Leaf_Blast": {
        "crop_en": "Rice",
        "crop_hi": "धान",
        "name_en": "Rice Leaf Blast",
        "name_hi": "धान का झोंका (ब्लास्ट) रोग",
        "pathogen": "Magnaporthe oryzae (Fungus)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": (
            "Spindle- or diamond-shaped lesions on leaves with pale grayish-white centers and sharp reddish-brown/dark brown borders. "
            "Lesions can merge and dry out the blade; can escalate to destructive neck blast."
        ),
        "symptoms_hi": (
            "पत्तियों पर आँख या नाव (तकले) के आकार के धब्बे जिनका मध्य भाग सलेटी-सफेद और किनारे गहरे लाल-भूरे होते हैं। "
            "धब्बे मिलकर पत्ती को झुलसा सकते हैं और आगे नेक ब्लास्ट (बाली की गर्दन सड़न) बन सकता है।"
        ),
        "treatment_en": (
            "Immediately stop excess urea/nitrogen top-dressing. Maintain shallow standing water in paddy fields where possible. "
            "Because blast can advance to panicle neck blast, consult your district KVK or Kisan Call Centre (1800-180-1551) "
            "for confirmed field assessment and CIBRC label-approved fungicide guidance."
        ),
        "treatment_hi": (
            "अतिरिक्त यूरिया (नाइट्रोजन) का प्रयोग तुरंत रोक दें। खेत में हल्का पानी बनाए रखें। "
            "बाली की गर्दन तक रोग फैलने का खतरा रहता है — पुष्टि और CIBRC अनुमोदित दवा की सही मात्रा के लिए "
            "जिला KVK या किसान कॉल सेंटर (1800-180-1551) से तुरंत संपर्क करें।"
        ),
        "prevention_en": (
            "Split nitrogen applications using Leaf Color Chart (LCC), use certified disease-free seed of Bihar-recommended "
            "resistant varieties, remove bund weeds, and avoid excessively dense transplanting."
        ),
        "prevention_hi": (
            "लीफ कलर चार्ट (LCC) के अनुसार किस्तों में नाइट्रोजन दें, बिहार हेतु अनुशंसित रोगरोधी किस्मों का प्रमाणित बीज चुनें "
            "और मेड़ों से खरपतवार साफ रखें।"
        ),
        "source": "ICAR-IIRR Hyderabad & RPCAU Pusa, Bihar",
        "source_url": "https://www.icar-iirr.org/",
    },
    "Rice___Bacterial_Leaf_Blight": {
        "crop_en": "Rice",
        "crop_hi": "धान",
        "name_en": "Rice Bacterial Leaf Blight (BLB)",
        "name_hi": "धान का जीवाणु झुलसा रोग (BLB)",
        "pathogen": "Xanthomonas oryzae pv. oryzae (Bacterium)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": "Water-soaked yellowish-orange wavy stripes starting at leaf tips/margins, drying to straw-white color.",
        "symptoms_hi": "पत्ती की नोक व किनारों से पीली-नारंगी लहरदार धारियाँ जो बाद में भूसे जैसी सफेद होकर सूख जाती हैं।",
        "treatment_en": (
            "Prevent infected field water from flowing into healthy plots. Halt urea top-dressing immediately. "
            "Perform simple cut-leaf water ooze check and verify with KVK — fungal fungicides will NOT treat bacterial blight."
        ),
        "treatment_hi": (
            "संक्रमित खेत का पानी स्वस्थ खेत में न जाने दें। यूरिया तुरंत बंद करें। "
            "ध्यान दें: यह जीवाणु रोग है, सामान्य फफूंदनाशी काम नहीं करते; सही पुष्टि हेतु KVK विशेषज्ञ से संपर्क करें।"
        ),
        "prevention_en": "Avoid clipping seedling tips at transplanting, apply balanced potassium, keep bunds weed-free, and drain flooded plots carefully.",
        "prevention_hi": "रोपाई में पौध की नोक न काटें, संतुलित पोटाश दें, मेड़ें साफ रखें और जल निकासी सुधारें।",
        "source": "ICAR-IIRR Hyderabad & BAU Sabour",
        "source_url": "https://www.icar-iirr.org/",
    },
    "Rice___Brown_Spot": {
        "crop_en": "Rice",
        "crop_hi": "धान",
        "name_en": "Rice Brown Spot",
        "name_hi": "धान का भूरा धब्बा रोग",
        "pathogen": "Bipolaris oryzae (Fungus)",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": "Numerous small oval sesame-seed-shaped dark brown spots with yellow halos spread across leaves.",
        "symptoms_hi": "पत्तियों पर तिल के दाने जैसे अनेक अंडाकार गहरे भूरे धब्बे जिनके चारों ओर पीला घेरा होता है।",
        "treatment_en": (
            "Address underlying nutrient and moisture stress — apply soil-test-based potassium, zinc, and balanced NPK. "
            "Avoid prolonged drought stress and consult KVK before any chemical spray."
        ),
        "treatment_hi": (
            "मिट्टी की पोषण व नमी कमी दूर करें — मृदा परीक्षण अनुसार पोटाश, जिंक व संतुलित खाद दें। "
            "सूखा तनाव न होने दें और किसी छिड़काव से पहले KVK से सलाह लें।"
        ),
        "prevention_en": "Use clean certified seeds, improve soil organic matter with FYM/compost, and remove post-harvest infected stubble.",
        "prevention_hi": "प्रमाणित बीज उपयोग करें, गोबर/कम्पोस्ट खाद से मिट्टी सुधारें और संक्रमित पराली हटाएं।",
        "source": "ICAR-IIRR Hyderabad & DPPQS",
        "source_url": "https://ppqs.gov.in/",
    },
    "Wheat___Yellow_Rust": {
        "crop_en": "Wheat",
        "crop_hi": "गेहूँ",
        "name_en": "Wheat Yellow (Stripe) Rust",
        "name_hi": "गेहूँ का पीला रतुआ रोग",
        "pathogen": "Puccinia striiformis (Fungus)",
        "default_severity": "high",
        "high_impact": True,
        "symptoms_en": (
            "Parallel linear stripes of bright yellow-orange powdery pustules along leaf veins. "
            "Gently rubbing an affected leaf leaves turmeric-like yellow dust on fingers or white paper."
        ),
        "symptoms_hi": (
            "पत्तियों की नसों के साथ समानांतर धारियों में चमकीले पीले-नारंगी पाउडर जैसे दाने। "
            "उँगली या सफेद कागज़ से हल्का रगड़ने पर हल्दी जैसा पीला पाउडर लग जाता है।"
        ),
        "treatment_en": (
            "Distinguish first from waterlogging/nutrient yellowing (which leaves NO yellow powder). "
            "Because stripe rust spreads rapidly by wind across whole villages, immediately report suspected patches "
            "to your local KVK or Block Agriculture Office for verified localized treatment per official CIBRC label."
        ),
        "treatment_hi": (
            "पहले सुनिश्चित करें कि यह जलजमाव/खाद की कमी से पीलापन नहीं है (उसमें पाउडर नहीं लगता)। "
            "पीला रतुआ हवा से पूरे गांव के खेतों में तेजी से फैलता है — पुष्टि व अनुमोदित मात्रा के लिए "
            "तुरंत स्थानीय KVK या प्रखंड कृषि कार्यालय को सूचित करें।"
        ),
        "prevention_en": (
            "Sow rust-resistant wheat cultivars recommended for Bihar (NEPZ) by ICAR-IIWBR / RPCAU / BAU. "
            "Avoid overly dense sowing and excess nitrogen; inspect shaded field borders from January onward."
        ),
        "prevention_hi": (
            "बिहार (NEPZ) के लिए ICAR-IIWBR/RPCAU द्वारा अनुशंसित रतुआ-रोधी किस्में बोएँ। "
            "अधिक सघन बुआई व अतिरिक्त यूरिया से बचें; जनवरी से ही छायादार किनारों की निगरानी करें।"
        ),
        "source": "ICAR-IIWBR Karnal & RPCAU Pusa, Bihar",
        "source_url": "https://iiwbr.icar.gov.in/",
    },
    "Corn_(maize)___Northern_Leaf_Blight": {
        "crop_en": "Maize",
        "crop_hi": "मक्का",
        "name_en": "Maize Northern (Turcicum) Leaf Blight",
        "name_hi": "मक्का का टर्सिकम पत्ती झुलसा रोग",
        "pathogen": "Exserohilum turcicum (Fungus)",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": "Long, grayish-green to tan cigar-shaped lesions running parallel to leaf veins, starting on lower leaves.",
        "symptoms_hi": "निचली पत्तियों से शुरू होने वाले लंबे, सिगार के आकार के सलेटी-हरे से भूरे धब्बे।",
        "treatment_en": "Ensure balanced potassium/zinc nutrition and proper drainage. Consult KVK if lesions spread above the ear leaf before silking.",
        "treatment_hi": "संतुलित पोटाश/जिंक और जल निकासी रखें। भुट्टा बनने से पहले ऊपरी पत्तियों तक फैलने पर KVK से संपर्क करें।",
        "prevention_en": "Grow Bihar-recommended tolerant hybrids, manage crop residue cleanly after harvest, and practice crop rotation.",
        "prevention_hi": "बिहार के लिए अनुशंसित सहनशील संकर किस्में लगाएं, फसल अवशेष का उचित प्रबंधन व फसल चक्र अपनाएं।",
        "source": "ICAR-IIMR Ludhiana & BAU Sabour, Bihar",
        "source_url": "https://iimr.icar.gov.in/",
    },
    "Litchi___Leaf_Mite_Blight": {
        "crop_en": "Litchi",
        "crop_hi": "लीची",
        "name_en": "Litchi Erinose Mite / Leaf Blight",
        "name_hi": "लीची माइट / पत्ती झुलसा",
        "pathogen": "Aceria litchii / Colletotrichum spp.",
        "default_severity": "moderate",
        "high_impact": False,
        "symptoms_en": "Chocolate-brown velvety patches on leaf underside with leaf curling/blistering, or brown necrotic leaf tips.",
        "symptoms_hi": "पत्ती की निचली सतह पर मखमली चॉकलेटी-भूरे रोएँ व मुड़ाव, या पत्तियों के सिरों का भूरा होकर सूखना।",
        "treatment_en": (
            "Prune and destroy infested twigs immediately after June harvest. NEVER spray insecticides during flowering "
            "to protect honeybee pollinators. Consult ICAR-NRCL Muzaffarpur or local KVK for verified orchard schedules."
        ),
        "treatment_hi": (
            "जून में फल तुड़ाई के तुरंत बाद प्रभावित टहनियाँ काटकर नष्ट करें। मधुमक्खियों की रक्षा हेतु फूल आने के समय छिड़काव न करें। "
            "प्रमाणित सलाह हेतु ICAR-NRCL मुजफ्फरपुर या KVK से संपर्क करें।"
        ),
        "prevention_en": "Maintain orchard sanitation, open canopy center for sunlight, and apply balanced post-harvest organic manure.",
        "prevention_hi": "बाग की सफाई रखें, धूप-हवा हेतु छतरी खुली रखें और तुड़ाई बाद संतुलित खाद दें।",
        "source": "ICAR-NRC on Litchi, Muzaffarpur (Bihar)",
        "source_url": "https://nrclitchi.icar.gov.in/",
    },
    "Tomato___healthy": {
        "crop_en": "Tomato",
        "crop_hi": "टमाटर",
        "name_en": "Healthy Crop Leaf",
        "name_hi": "स्वस्थ फसल पत्ती",
        "pathogen": "None detected",
        "default_severity": "healthy",
        "high_impact": False,
        "symptoms_en": "Uniform vibrant green foliage with negligible chlorosis, necrosis, or fungal spotting detected in the visible leaf area.",
        "symptoms_hi": "पत्ती एक समान हरी व स्वस्थ दिखाई देती है; कोई स्पष्ट पीलापन, धब्बा या झुलसन नहीं दिखा।",
        "treatment_en": "No disease treatment required based on this screening. Continue regular morning field scouting (including leaf undersides).",
        "treatment_hi": "इस जाँच के आधार पर किसी दवा की आवश्यकता नहीं है। सप्ताह में 2–3 बार सुबह पत्तियों की दोनों सतहों की नियमित निगरानी जारी रखें।",
        "prevention_en": "Apply balanced fertilizer based on Soil Health Card testing, maintain clean drainage, and follow 2–3 year crop rotation.",
        "prevention_hi": "मृदा स्वास्थ्य कार्ड के अनुसार संतुलित खाद दें, जल निकासी साफ रखें और 2–3 वर्ष का फसल चक्र अपनाएं।",
        "source": "Department of Agriculture Bihar & ICAR",
        "source_url": "https://state.bihar.gov.in/krishi/",
    },
    "Unknown___Uncertain": {
        "crop_en": "Unknown",
        "crop_hi": "अज्ञात / अस्पष्ट",
        "name_en": "Uncertain / Unrecognized Sample",
        "name_hi": "अस्पष्ट / अपरिचित नमूना — पुनः जाँच आवश्यक",
        "pathogen": "Unconfirmed (low confidence or non-leaf image)",
        "default_severity": "unknown",
        "high_impact": True,
        "symptoms_en": (
            "The model could not confidently match this photo to a known crop disease. This happens when the image is blurry, "
            "dark, too far away, shows a non-plant object, or represents an unfamiliar disorder/nutrient deficiency."
        ),
        "symptoms_hi": (
            "सिस्टम इस फ़ोटो की किसी ज्ञात फसल रोग से भरोसेमंद पहचान नहीं कर सका। यह धुंधली, कम रोशनी, दूर से ली गई फ़ोटो, "
            "गैर-पौधा वस्तु या किसी अन्य/पोषण संबंधी समस्या के कारण हो सकता है।"
        ),
        "treatment_en": (
            "Do NOT apply any chemical spray based on an uncertain reading. Retake a sharp close-up photo of a single affected leaf "
            "in natural daylight against a plain background, or consult your nearest KVK / Kisan Call Centre (1800-180-1551)."
        ),
        "treatment_hi": (
            "अस्पष्ट परिणाम के आधार पर किसी दवा का छिड़काव न करें। दिन की साफ रोशनी में सादे बैकग्राउंड पर एक प्रभावित पत्ती की "
            "करीब से साफ फ़ोटो दोबारा अपलोड करें, या KVK / किसान कॉल सेंटर (1800-180-1551) से संपर्क करें।"
        ),
        "prevention_en": "Capture both upper and lower leaf surfaces from 15–25 cm distance with clear focus and select the correct crop type.",
        "prevention_hi": "15–25 सेमी दूरी से साफ फोकस के साथ पत्ती की ऊपरी व निचली सतह की फ़ोटो लें और सही फसल चुनें।",
        "source": "AI Crop Doctor Field Screening Protocol & ICAR",
        "source_url": "https://icar.org.in/",
    },
}

SAMPLE_IMAGES: List[Dict[str, Any]] = [
    {
        "id": "potato_late_blight",
        "filename": "potato_late_blight.jpg",
        "crop": "Potato",
        "crop_hi": "आलू",
        "label_en": "Potato — Suspected Late Blight",
        "label_hi": "आलू — संभावित पछेती झुलसा",
        "description_en": "Dark water-soaked marginal blotches on potato leaflet.",
        "description_hi": "आलू की पत्ती के किनारों पर गहरे काले-भूरे झुलसन धब्बे।",
    },
    {
        "id": "rice_leaf_blast",
        "filename": "rice_leaf_blast.jpg",
        "crop": "Rice",
        "crop_hi": "धान",
        "label_en": "Rice — Suspected Leaf Blast",
        "label_hi": "धान — संभावित झोंका (ब्लास्ट)",
        "description_en": "Spindle/diamond gray-centered lesions with dark rims.",
        "description_hi": "आँख के आकार के सलेटी केंद्र व भूरे किनारे वाले धब्बे।",
    },
    {
        "id": "tomato_early_blight",
        "filename": "tomato_early_blight.jpg",
        "crop": "Tomato",
        "crop_hi": "टमाटर",
        "label_en": "Tomato — Suspected Early Blight",
        "label_hi": "टमाटर — संभावित अगेती झुलसा",
        "description_en": "Concentric brown target spots with bright yellow halos.",
        "description_hi": "चमकीले पीले घेरे के साथ छल्लेदार भूरे धब्बे।",
    },
    {
        "id": "wheat_yellow_rust",
        "filename": "wheat_yellow_rust.jpg",
        "crop": "Wheat",
        "crop_hi": "गेहूँ",
        "label_en": "Wheat — Suspected Yellow Rust",
        "label_hi": "गेहूँ — संभावित पीला रतुआ",
        "description_en": "Parallel linear yellow-orange rust stripes on blade.",
        "description_hi": "पत्ती की नसों के साथ पीली-नारंगी पाउडरयुक्त धारियाँ।",
    },
    {
        "id": "healthy_crop_leaf",
        "filename": "healthy_crop_leaf.jpg",
        "crop": "Tomato",
        "crop_hi": "टमाटर",
        "label_en": "Healthy Tomato Leaf",
        "label_hi": "स्वस्थ टमाटर की पत्ती",
        "description_en": "Vibrant uniform green leaf with no visible lesions.",
        "description_hi": "बिना धब्बे वाली हरी और स्वस्थ पत्ती।",
    },
]


def get_disease_info(disease_key: str, crop_hint: str | None = None) -> Dict[str, Any]:
    """Retrieve structured bilingual metadata for any disease key (with graceful healthy/generic fallback)."""
    if disease_key in DISEASE_CATALOG:
        info = dict(DISEASE_CATALOG[disease_key])
        if disease_key == "Tomato___healthy" and crop_hint and crop_hint.lower() not in {"auto", "unknown", ""}:
            crop_match = next(
                (c for c in CROP_OPTIONS if c["code"].lower() == crop_hint.lower()),
                None,
            )
            if crop_match:
                info["crop_en"] = crop_match["name_en"]
                info["crop_hi"] = crop_match["name_hi"]
                info["name_en"] = f"Healthy {crop_match['name_en']} Leaf"
                info["name_hi"] = f"स्वस्थ {crop_match['name_hi']} की पत्ती"
        return info

    if "healthy" in disease_key.lower():
        crop_name = disease_key.split("___")[0].replace("_", " ").strip()
        info = dict(DISEASE_CATALOG["Tomato___healthy"])
        info["crop_en"] = crop_name
        info["name_en"] = f"Healthy {crop_name} Leaf"
        info["name_hi"] = f"स्वस्थ {crop_name} पत्ती"
        return info

    # Generic fallback for PlantVillage classes without custom Hindi entry
    parts = disease_key.split("___")
    crop_name = parts[0].replace("_", " ").strip() if parts else "Crop"
    disease_label = parts[1].replace("_", " ").strip() if len(parts) > 1 else disease_key
    return {
        "crop_en": crop_name,
        "crop_hi": crop_name,
        "name_en": f"{crop_name} — {disease_label}",
        "name_hi": f"{crop_name} — {disease_label}",
        "pathogen": "Verify with plant pathology lab / KVK",
        "default_severity": "moderate",
        "high_impact": True,
        "symptoms_en": f"Visual indicators aligned with {disease_label} on {crop_name}. Confirm physical symptoms on both leaf surfaces.",
        "symptoms_hi": f"{crop_name} पर {disease_label} के संभावित लक्षण। पत्ती की दोनों सतहों की जाँच करें।",
        "treatment_en": (
            "Remove severely affected foliage safely and consult your local KVK or Kisan Call Centre (1800-180-1551) "
            "before applying any crop protection chemical."
        ),
        "treatment_hi": (
            "अत्यधिक प्रभावित पत्तियाँ सुरक्षित हटाएं और किसी भी दवा के छिड़काव से पहले स्थानीय KVK या किसान कॉल सेंटर (1800-180-1551) से सलाह लें।"
        ),
        "prevention_en": "Maintain field sanitation, certified seed, balanced nutrition, and 2–3 year crop rotation.",
        "prevention_hi": "खेत की सफाई, प्रमाणित बीज, संतुलित पोषण और 2–3 वर्ष का फसल चक्र अपनाएं।",
        "source": "PlantVillage Taxonomy & ICAR IPM Guidelines",
        "source_url": "https://icar.org.in/",
    }
