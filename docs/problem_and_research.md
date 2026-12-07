# Phase 1: Problem Identification, Validation & Bihar MVP Definition

## 1. Problem Statement
- **Global context:** ~500 million smallholder farmers worldwide face limited access to timely plant-pathology diagnostics; crop pests and diseases cause an estimated 20–40% annual yield loss (FAO).
- **India & Bihar focus:** Over 146 million operational farm holdings in India, with Bihar characterized by predominantly small and marginal landholdings, high winter humidity/fog in the Gangetic plains, and vulnerability to destructive outbreaks such as **Potato/Tomato Late Blight**, **Rice Leaf Blast & BLB**, **Wheat Yellow Rust**, **Maize Turcicum Leaf Blight**, and **Litchi Erinose Mite**.
- **Existing gaps:** Many commercial AgriTech apps are expensive, English-heavy, assume fast continuous mobile connectivity, or expose unsafe chemical advice without local KVK supervision.

## 2. Core Farmer Pain Points
1. *"मुझे रोग का नाम और सही पहचान नहीं पता चलती"* — Distinguishing fungal vs bacterial vs viral vs nutrient yellowing early.
2. *"कृषि विशेषज्ञ से मिलने के लिए प्रखंड या शहर जाना पड़ता है"* — Delayed access to agronomists costs critical days during fog/monsoon outbreaks.
3. *"इंटरनेट धीमा है और अंग्रेज़ी समझना कठिन है"* — Need lightweight, mobile-first, **Hindi-first** UI with small bundle size.
4. Risk of over-spraying or mixing unverified chemical cocktails from informal dealers.

## 3. Target Bihar Regions & Priority Crops (v1.0 MVP)
- **Agro-Climatic Zones covered:** Zone I (North West), Zone II (North East / Seemanchal), Zone III-A (South East), Zone III-B (South West Alluvial Plains).
- **Initial 10 Districts:** Patna, Nalanda, Muzaffarpur, Samastipur, Bhagalpur, Gaya, Purnia, Darbhanga, Vaishali, Rohtas.
- **Priority Crops:** Rice (धान), Wheat (गेहूँ), Potato (आलू), Tomato (टमाटर), Maize (मक्का), Litchi (लीची).
- **Key Institutional Partners (Knowledge Sources):** ICAR research institutes (CPRI, IIRR, IIWBR, IIVR, IIMR, NRC Litchi), **RPCAU Pusa (Samastipur)**, **BAU Sabour (Bhagalpur)**, **ATARI Zone-IV Patna**, and **DPPQS** (Ministry of Agriculture, GoI).

## 4. MVP Scope (Implemented in v1.0)
- **In Scope:**
  - Mobile-first Hindi + English web application (8 pages + fixed mobile bottom nav)
  - Crop leaf upload & camera capture with EXIF/GPS stripping and type/size validation
  - Computer vision pipeline: PlantVillage ETL (`data_preprocessing.py`), classical ML baseline (`baseline_ml.py`), ResNet50 / MobileNetV3 / CustomCNN training pipeline (`models/cnn_model.py`, `training/train.py`), unknown-disease rejection, and honest **Demo Mode** visual analyzer
  - Bilingual Hindi/English RAG assistant backed by FAISS + ICAR/RPCAU/BAU documents with citations and dosage safety guardrails
  - 5-Agent LangGraph monitoring workflow with conditional routing and human-in-the-loop KVK verification queue
  - District weather & crop disease risk matrix + alert feed
  - Detection history, authentication (JWT), rate limiting, PostgreSQL schema + Alembic migrations, Docker Compose
- **Future Phases (v2 / v3):**
  - Additional regional languages (Bhojpuri, Maithili, Magahi, Bengali, Marathi)
  - Offline on-device ONNX / TFLite quantized MobileNetV3-Small inference
  - Production Twilio SMS & WhatsApp Business webhook bot
  - Sentinel-2 / drone field-scale vegetation monitoring & IoT weather stations
