"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bot,
  Camera,
  CloudSun,
  LayoutDashboard,
  MessageCircle,
  Phone,
  ShieldCheck,
  Sparkles,
  Sprout,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import type { HealthStatus, SampleImageItem } from "@/lib/types";

const BIHAR_CROPS = [
  { code: "Rice", hi: "धान", en: "Rice (Paddy)", beltHi: "रोहतास · पूर्णिया · गया", beltEn: "Rohtas · Purnia · Gaya" },
  { code: "Wheat", hi: "गेहूँ", en: "Wheat", beltHi: "रोहतास · समस्तीपुर · पटना", beltEn: "Rohtas · Samastipur · Patna" },
  { code: "Potato", hi: "आलू", en: "Potato", beltHi: "नालंदा · वैशाली · पटना", beltEn: "Nalanda · Vaishali · Patna" },
  { code: "Tomato", hi: "टमाटर", en: "Tomato", beltHi: "पटना · नालंदा · भागलपुर", beltEn: "Patna · Nalanda · Bhagalpur" },
  { code: "Maize", hi: "मक्का", en: "Maize", beltHi: "पूर्णिया · खगड़िया · समस्तीपुर", beltEn: "Purnia · Khagaria · Samastipur" },
  { code: "Litchi", hi: "लीची", en: "Litchi", beltHi: "मुजफ्फरपुर · वैशाली", beltEn: "Muzaffarpur · Vaishali" },
];

export default function HomePage() {
  const { lang, t } = useApp();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [samples, setSamples] = useState<SampleImageItem[]>([]);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => {});
    api.getSamples().then((r) => setSamples(r.items.slice(0, 4))).catch(() => {});
  }, []);

  return (
    <div className="space-y-10">
      {/* Editorial Hero Section */}
      <section className="relative overflow-hidden rounded-3xl border border-earth-200 bg-paddy-900 shadow-card">
        <div className="grid grid-cols-1 lg:grid-cols-12">
          <div className="relative z-10 flex flex-col justify-center p-6 sm:p-10 lg:col-span-6 lg:p-12">
            <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-950/60 px-3 py-1 text-xs font-semibold text-amber-300">
              <Sprout className="h-3.5 w-3.5" />
              {t("heroBadge")}
            </span>

            <h1 className="mt-4 text-3xl font-extrabold leading-tight tracking-tight text-white sm:text-4xl lg:text-[2.6rem]">
              {t("heroTitle")}
            </h1>

            <p className="mt-4 text-sm leading-relaxed text-emerald-100/90 sm:text-base">
              {t("heroDesc")}
            </p>

            <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
              <Link
                href="/upload"
                className="inline-flex min-h-[50px] items-center justify-center gap-2 rounded-xl bg-harvest-500 px-6 py-3 text-base font-bold text-white shadow-lg transition hover:bg-harvest-600"
              >
                <Camera className="h-5 w-5" />
                {t("ctaScan")}
              </Link>
              <Link
                href="/chat"
                className="inline-flex min-h-[50px] items-center justify-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-base font-semibold text-white backdrop-blur transition hover:bg-white/20"
              >
                <MessageCircle className="h-5 w-5" />
                {t("ctaChat")}
              </Link>
              <Link
                href="/dashboard"
                className="inline-flex min-h-[50px] items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-emerald-100 hover:bg-white/10"
              >
                <LayoutDashboard className="h-4 w-4" />
                {t("ctaDashboard")}
              </Link>
            </div>

            {/* Grounded Live System Indicators */}
            <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/15 pt-4 text-xs text-emerald-100/85">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                {health?.status === "healthy"
                  ? lang === "hi"
                    ? "सिस्टम सक्रिय"
                    : "API Online"
                  : lang === "hi"
                  ? "कनेक्ट हो रहा है..."
                  : "Connecting..."}
              </span>
              <span>
                {health
                  ? `${health.rag.documents_indexed} ${
                      lang === "hi" ? "सत्यापित ICAR दस्तावेज़" : "Verified ICAR Docs"
                    }`
                  : "ICAR · RPCAU · BAU"}
              </span>
              <span>
                {health?.model_mode === "demo"
                  ? lang === "hi"
                    ? "मोड: डेमो विज़ुअल जाँच"
                    : "Mode: Demo Visual Screening"
                  : lang === "hi"
                  ? "मोड: प्रशिक्षित CNN"
                  : "Mode: Trained CNN"}
              </span>
            </div>
          </div>

          <div className="relative min-h-[280px] sm:min-h-[360px] lg:col-span-6 lg:min-h-[480px]">
            <img
              src="/images/hero-bihar-farm.jpg"
              alt={
                lang === "hi"
                  ? "बिहार के खेत में फ़सल की पत्ती व मोबाइल के साथ किसान"
                  : "Farmer in Bihar inspecting a crop leaf with a smartphone"
              }
              className="h-full w-full object-cover object-center"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-paddy-900/80 via-paddy-900/15 to-transparent lg:bg-gradient-to-r lg:from-paddy-900 lg:via-paddy-900/20 lg:to-transparent" />
            <div className="absolute bottom-4 left-4 right-4 rounded-2xl border border-white/20 bg-paddy-900/80 p-3.5 text-xs text-white backdrop-blur-md sm:left-auto sm:max-w-xs">
              <div className="font-bold text-amber-300">
                {lang === "hi" ? "5-एजेंट स्मार्ट सुरक्षा" : "5-Agent Field Safety"}
              </div>
              <p className="mt-0.5 text-emerald-100/90">
                {lang === "hi"
                  ? "छवि जाँच → रोग पहचान → मौसम जोखिम → ICAR सलाह → KVK पुष्टि अलर्ट"
                  : "Image check → Classification → Weather risk → ICAR RAG → KVK alert"}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 3 Simple Steps for Farmers */}
      <section className="space-y-4">
        <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-paddy-700">
              {lang === "hi" ? "कैसे उपयोग करें" : "How It Works"}
            </p>
            <h2 className="text-2xl font-extrabold text-paddy-900">
              {lang === "hi" ? "सिर्फ़ 3 आसान चरणों में फसल जाँच" : "Crop screening in 3 simple steps"}
            </h2>
          </div>
          <Link href="/upload" className="inline-flex items-center gap-1 text-sm font-bold text-paddy-700 hover:underline">
            {lang === "hi" ? "अभी शुरू करें" : "Start now"}
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            {
              step: "01",
              icon: Camera,
              titleHi: "पत्ती की साफ फ़ोटो लें",
              titleEn: "Snap a clear leaf photo",
              descHi: "दिन की रोशनी में प्रभावित पत्ती की करीब से तस्वीर अपलोड करें। आपकी GPS लोकेशन स्वतः हटा दी जाती है।",
              descEn: "Take a daylight close-up of a single affected leaf. EXIF/GPS coordinates are stripped automatically.",
            },
            {
              step: "02",
              icon: Bot,
              titleHi: "AI व मौसम जोखिम विश्लेषण",
              titleEn: "AI & Bihar weather check",
              descHi: "OpenCV/CNN मॉडल धब्बों का आकलन करता है और अस्पष्ट फ़ोटो को सुरक्षित रूप से अस्वीकृत करता है।",
              descEn: "Computer vision measures lesions, rejects non-leaf/blurry photos, and fuses your district weather risk.",
            },
            {
              step: "03",
              icon: ShieldCheck,
              titleHi: "सत्यापित ICAR सलाह पाएँ",
              titleEn: "Verified ICAR guidance",
              descHi: "हिन्दी या अंग्रेजी में जैविक/सस्य प्रबंधन व बचाव जानें — बिना किसी काल्पनिक दवा मात्रा के।",
              descEn: "Receive Hindi/English cultural & IPM steps with source citations — zero fabricated chemical dosages.",
            },
          ].map((card) => (
            <div key={card.step} className="agri-card p-6">
              <div className="flex items-center justify-between">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-sage-100 text-paddy-800">
                  <card.icon className="h-5 w-5" />
                </div>
                <span className="text-2xl font-black text-earth-200">{card.step}</span>
              </div>
              <h3 className="mt-4 text-lg font-bold text-paddy-900">
                {lang === "hi" ? card.titleHi : card.titleEn}
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-earth-600">
                {lang === "hi" ? card.descHi : card.descEn}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Try with Curated Sample Bihar Crop Photos */}
      {samples.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-harvest-600">
                {lang === "hi" ? "त्वरित परीक्षण" : "Instant Evaluation"}
              </p>
              <h2 className="text-2xl font-extrabold text-paddy-900">
                {lang === "hi" ? "नमूना फ़सल फ़ोटो से 1 क्लिक में जाँचें" : "Try with real sample Bihar leaf photos"}
              </h2>
            </div>
            <Link href="/upload" className="inline-flex items-center gap-1 text-sm font-bold text-paddy-700 hover:underline">
              {lang === "hi" ? "सभी नमूने देखें" : "View all samples"}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {samples.map((s) => (
              <Link
                key={s.id}
                href={`/upload?sample=${encodeURIComponent(s.id)}&crop=${encodeURIComponent(s.crop)}`}
                className="agri-card group overflow-hidden transition hover:-translate-y-0.5 hover:border-paddy-600/50"
              >
                <div className="aspect-[16/10] w-full overflow-hidden bg-earth-100">
                  <img
                    src={s.image_url}
                    alt={lang === "hi" ? s.label_hi : s.label_en}
                    className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                  />
                </div>
                <div className="p-4">
                  <span className="inline-block rounded-full bg-sage-100 px-2.5 py-0.5 text-[11px] font-bold text-paddy-800">
                    {lang === "hi" ? s.crop_hi : s.crop}
                  </span>
                  <h3 className="mt-2 text-sm font-bold text-paddy-900">
                    {lang === "hi" ? s.label_hi : s.label_en}
                  </h3>
                  <p className="mt-1 text-xs text-earth-600 line-clamp-2">
                    {lang === "hi" ? s.description_hi : s.description_en}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Priority Bihar Crops Strip */}
      <section className="rounded-3xl border border-sage-200 bg-sage-50 p-6 sm:p-8">
        <div className="mb-5 flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-xl font-extrabold text-paddy-900 sm:text-2xl">
              {lang === "hi" ? "बिहार की प्रमुख लक्षित फसलें" : "Priority Crops Across Bihar"}
            </h2>
            <p className="text-sm text-earth-600">
              {lang === "hi"
                ? "10 प्रमुख जिलों के मौसम जोखिम और ICAR ज्ञानकोष सहित"
                : "Backed by regional weather risk scoring across 10 Bihar districts"}
            </p>
          </div>
          <Link href="/weather" className="btn-secondary text-sm">
            <CloudSun className="h-4 w-4 text-paddy-700" />
            {lang === "hi" ? "जिला मौसम व अलर्ट" : "District Weather"}
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {BIHAR_CROPS.map((crop) => (
            <Link
              key={crop.code}
              href={`/chat?crop=${encodeURIComponent(crop.code)}`}
              className="rounded-2xl border border-earth-200 bg-white p-4 transition hover:border-paddy-600/50 hover:shadow-sm"
            >
              <div className="text-lg font-extrabold text-paddy-900">
                {lang === "hi" ? crop.hi : crop.en}
              </div>
              <div className="text-xs font-medium text-paddy-700">
                {lang === "hi" ? crop.en : crop.hi}
              </div>
              <div className="mt-2 text-[11px] text-earth-600">
                {lang === "hi" ? crop.beltHi : crop.beltEn}
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Platform Pillars & Helpline Banner */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="agri-card p-6 lg:col-span-8">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-paddy-700">
            <Sparkles className="h-4 w-4" />
            {lang === "hi" ? "विश्वसनीय कृषि स्रोतों पर आधारित" : "Trusted Knowledge & Safety Guardrails"}
          </div>
          <h2 className="mt-2 text-xl font-extrabold text-paddy-900">
            {lang === "hi"
              ? "जिम्मेदार AI — किसान की सुरक्षा सर्वोपरि"
              : "Responsible AI built for rural reliability"}
          </h2>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 text-sm text-earth-800">
            <div className="rounded-xl bg-canvas p-3.5 border border-earth-200">
              <div className="font-bold text-paddy-900">ICAR · RPCAU Pusa · BAU Sabour</div>
              <p className="mt-1 text-xs text-earth-600">
                {lang === "hi"
                  ? "हर सलाह के साथ सत्यापित शोध संस्थान का स्रोत व लिंक।"
                  : "Every RAG advisory cites its verified Indian agricultural institute source."}
              </p>
            </div>
            <div className="rounded-xl bg-canvas p-3.5 border border-earth-200">
              <div className="font-bold text-paddy-900">
                {lang === "hi" ? "मानव विशेषज्ञ समीक्षा (KVK)" : "Human-in-the-Loop Review"}
              </div>
              <p className="mt-1 text-xs text-earth-600">
                {lang === "hi"
                  ? "उच्च जोखिम या अस्पष्ट जाँच को विशेषज्ञ पुष्टि के लिए रोका जाता है।"
                  : "High-severity & low-confidence scans escalate to KVK agronomist review."}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-paddy-700 bg-paddy-800 p-6 text-white lg:col-span-4">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-amber-200">
              <Phone className="h-3.5 w-3.5" />
              {lang === "hi" ? "निःशुल्क सहायता" : "24×7 Toll-Free Support"}
            </div>
            <h3 className="mt-3 text-xl font-extrabold">
              {lang === "hi" ? "किसान कॉल सेंटर" : "Kisan Call Centre"}
            </h3>
            <p className="mt-1 text-3xl font-black tracking-wide text-amber-300">1800-180-1551</p>
            <p className="mt-2 text-xs text-emerald-100/90">
              {lang === "hi"
                ? "सुबह 6 बजे से रात 10 बजे तक, हिन्दी व क्षेत्रीय भाषाओं में भारत सरकार की निःशुल्क सेवा।"
                : "6 AM – 10 PM daily in Hindi and regional dialects across all 38 districts of Bihar."}
            </p>
          </div>
          <Link
            href="/chat"
            className="mt-5 inline-flex items-center justify-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-paddy-900 hover:bg-emerald-50"
          >
            <MessageCircle className="h-4 w-4" />
            {lang === "hi" ? "AI चैट सहायक खोलें" : "Open AI Assistant"}
          </Link>
        </div>
      </section>
    </div>
  );
}
