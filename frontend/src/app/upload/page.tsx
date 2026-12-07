"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Bot,
  Camera,
  CheckCircle2,
  Loader2,
  Lock,
  Sparkles,
  Upload,
  X,
  Zap,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { BIHAR_DISTRICT_LIST, CROP_LIST } from "@/lib/i18n";
import type { SampleImageItem } from "@/lib/types";

const AGENT_STEPS = [
  { hi: "एजेंट 1: पत्ती छवि व स्पष्टता विश्लेषण (EXIF हटाना)", en: "Agent 1: Image validation & leaf segmentation (EXIF stripped)" },
  { hi: "एजेंट 2: रोग वर्गीकरण व अस्पष्टता जाँच", en: "Agent 2: Disease classification & uncertainty check" },
  { hi: "एजेंट 3: बिहार जिला मौसम व रोग जोखिम", en: "Agent 3: Bihar district weather & risk scoring" },
  { hi: "एजेंट 4: ICAR सत्यापित RAG सलाह", en: "Agent 4: ICAR-grounded RAG advisory retrieval" },
  { hi: "एजेंट 5: किसान अलर्ट व KVK समीक्षा कतार", en: "Agent 5: Farmer alert & KVK review escalation" },
];

function UploadPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { lang, district, setDistrict, token, refreshUnreadAlerts } = useApp();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);

  const [samples, setSamples] = useState<SampleImageItem[]>([]);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null);
  const [cropHint, setCropHint] = useState<string>("auto");
  const [pipelineMode, setPipelineMode] = useState<"agent" | "quick">("agent");
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSamples()
      .then((res) => {
        setSamples(res.items);
        const paramSample = searchParams.get("sample");
        const paramCrop = searchParams.get("crop");
        const paramMode = searchParams.get("mode");
        if (paramMode === "quick" || paramMode === "agent") {
          setPipelineMode(paramMode);
        }
        if (paramSample) {
          const match = res.items.find((s) => s.id === paramSample);
          if (match) {
            setSelectedSampleId(match.id);
            setPreviewUrl(match.image_url);
            setCropHint(paramCrop || match.crop);
          }
        }
      })
      .catch(() => {});
  }, [searchParams]);

  const handleFilePick = (file: File | undefined) => {
    if (!file) return;
    setError(null);
    const allowed = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      setError(
        lang === "hi"
          ? "केवल JPEG, PNG या WEBP फ़ोटो ही अपलोड करें।"
          : "Only JPEG, PNG, or WEBP crop images are supported."
      );
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError(
        lang === "hi"
          ? "फ़ोटो का आकार 10 MB से कम होना चाहिए।"
          : "Image size must be under 10 MB."
      );
      return;
    }
    setSelectedFile(file);
    setSelectedSampleId(null);
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
  };

  const handleSampleSelect = (sample: SampleImageItem) => {
    setError(null);
    setSelectedFile(null);
    setSelectedSampleId(sample.id);
    setPreviewUrl(sample.image_url);
    setCropHint(sample.crop);
  };

  const clearSelection = () => {
    setSelectedFile(null);
    setSelectedSampleId(null);
    setPreviewUrl(null);
    setError(null);
  };

  const handleAnalyze = async () => {
    if (!selectedFile && !selectedSampleId) {
      setError(
        lang === "hi"
          ? "कृपया फ़सल की पत्ती की फ़ोटो चुनें या नीचे से कोई नमूना चुनें।"
          : "Please upload a crop leaf photo or choose a sample image below."
      );
      return;
    }

    setError(null);
    setSubmitting(true);
    setActiveStep(0);

    const timer = window.setInterval(() => {
      setActiveStep((prev) => (prev < AGENT_STEPS.length - 1 ? prev + 1 : prev));
    }, 320);

    try {
      const form = new FormData();
      if (selectedFile) {
        form.append(pipelineMode === "agent" ? "image" : "file", selectedFile);
      } else if (selectedSampleId) {
        form.append("sample_id", selectedSampleId);
      }
      form.append("crop_hint", cropHint);
      form.append("district", district);
      form.append("language", lang);

      if (pipelineMode === "agent") {
        const res = await api.monitorField(form, token);
        if (typeof window !== "undefined") {
          window.sessionStorage.setItem(
            `advisory_${res.detection.id}`,
            res.advisory_text || ""
          );
        }
        await refreshUnreadAlerts();
        router.push(`/results/${res.detection.id}`);
      } else {
        const rec = await api.detectDisease(form, token);
        await refreshUnreadAlerts();
        router.push(`/results/${rec.id}`);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Screening request failed.");
      setSubmitting(false);
    } finally {
      window.clearInterval(timer);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
          {lang === "hi" ? "फ़सल रोग जाँच" : "Crop Disease Screening"}
        </span>
        <h1 className="mt-1 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
          {lang === "hi" ? "फ़सल की पत्ती की फ़ोटो अपलोड करें" : "Upload a crop leaf photograph"}
        </h1>
        <p className="mt-1 text-sm text-earth-600">
          {lang === "hi"
            ? "दिन की साफ रोशनी में एक प्रभावित पत्ती की करीब से फ़ोटो लें। सटीक परिणाम के लिए अपनी फसल चुनें।"
            : "Shoot a single affected leaf in bright daylight. Select your crop type for best screening quality."}
        </p>
      </div>

      {/* Mode Selector: 5-Agent LangGraph vs Quick Screening */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => setPipelineMode("agent")}
          className={`flex items-start gap-3 rounded-2xl border p-4 text-left transition ${
            pipelineMode === "agent"
              ? "border-paddy-700 bg-sage-50 ring-2 ring-paddy-700/20"
              : "border-earth-200 bg-white hover:bg-earth-100/50"
          }`}
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-paddy-700 text-white">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-1.5 text-sm font-bold text-paddy-900">
              {lang === "hi" ? "5-एजेंट पूर्ण निगरानी (अनुशंसित)" : "5-Agent LangGraph Monitor"}
              <span className="rounded bg-harvest-100 px-1.5 py-0.5 text-[10px] font-bold text-harvest-700">
                LangGraph
              </span>
            </div>
            <p className="mt-0.5 text-xs text-earth-600">
              {lang === "hi"
                ? "छवि जाँच + रोग पहचान + मौसम जोखिम + ICAR RAG सलाह + अलर्ट विवरण।"
                : "Image check + classification + weather risk + RAG advisory + alert trace."}
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setPipelineMode("quick")}
          className={`flex items-start gap-3 rounded-2xl border p-4 text-left transition ${
            pipelineMode === "quick"
              ? "border-paddy-700 bg-sage-50 ring-2 ring-paddy-700/20"
              : "border-earth-200 bg-white hover:bg-earth-100/50"
          }`}
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-earth-200 text-paddy-900">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-paddy-900">
              {lang === "hi" ? "त्वरित रोग जाँच" : "Quick Disease Detection"}
            </div>
            <p className="mt-0.5 text-xs text-earth-600">
              {lang === "hi"
                ? "तेज़ फ़ोटो स्कैन और तुरंत लक्षण, प्रबंधन व बचाव कार्ड।"
                : "Direct `/api/v1/detect-disease` screening with citations."}
            </p>
          </div>
        </button>
      </div>

      {/* Main Upload Card */}
      <div className="agri-card p-5 sm:p-6 space-y-5">
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => handleFilePick(e.target.files?.[0])}
        />
        <input
          ref={cameraInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          className="hidden"
          onChange={(e) => handleFilePick(e.target.files?.[0])}
        />

        {!previewUrl ? (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              handleFilePick(e.dataTransfer.files?.[0]);
            }}
            className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition ${
              dragActive
                ? "border-paddy-700 bg-sage-50"
                : "border-earth-300 bg-canvas hover:border-paddy-600/60"
            }`}
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-sage-100 text-paddy-800">
              <Upload className="h-8 w-8" />
            </div>
            <p className="mt-4 text-base font-bold text-paddy-900">
              {lang === "hi"
                ? "फ़ोटो यहाँ छोड़ें या नीचे बटन दबाएँ"
                : "Drop a crop leaf photo here, or tap below"}
            </p>
            <p className="mt-1 text-xs text-earth-600">
              JPEG, PNG, WEBP · {lang === "hi" ? "अधिकतम 10 MB" : "Max 10 MB"}
            </p>
            <div className="mt-5 flex w-full max-w-md flex-col gap-2.5 sm:flex-row">
              <button
                type="button"
                onClick={() => cameraInputRef.current?.click()}
                className="btn-primary flex-1"
              >
                <Camera className="h-4 w-4" />
                {lang === "hi" ? "कैमरा खोलें" : "Take Photo"}
              </button>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="btn-secondary flex-1"
              >
                <Upload className="h-4 w-4" />
                {lang === "hi" ? "गैलरी से चुनें" : "Choose File"}
              </button>
            </div>
          </div>
        ) : (
          <div className="relative overflow-hidden rounded-2xl border border-earth-200 bg-earth-100">
            <img
              src={previewUrl}
              alt="Selected crop leaf preview"
              className="max-h-[340px] w-full object-contain bg-[#1b221a]"
            />
            <button
              type="button"
              onClick={clearSelection}
              aria-label="Remove image"
              className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-xl bg-black/70 px-3 py-1.5 text-xs font-semibold text-white hover:bg-black"
            >
              <X className="h-4 w-4" />
              {lang === "hi" ? "बदलें" : "Change"}
            </button>
            <div className="bg-white px-4 py-2.5 text-xs font-medium text-earth-700 flex items-center justify-between">
              <span className="truncate">
                {selectedFile
                  ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(0)} KB)`
                  : lang === "hi"
                  ? `चयनित नमूना: ${selectedSampleId}`
                  : `Selected sample: ${selectedSampleId}`}
              </span>
              <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold shrink-0">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {lang === "hi" ? "तैयार" : "Ready"}
              </span>
            </div>
          </div>
        )}

        {/* Crop & District Selectors */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-earth-600">
              {lang === "hi" ? "फसल चुनें" : "Crop Type"}
            </label>
            <select
              value={cropHint}
              onChange={(e) => setCropHint(e.target.value)}
              className="agri-input"
            >
              {CROP_LIST.map((c) => (
                <option key={c.code} value={c.code}>
                  {lang === "hi" ? `${c.hi} (${c.en})` : `${c.en} (${c.hi})`}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-earth-600">
              {lang === "hi" ? "बिहार जिला (मौसम संदर्भ)" : "Bihar District (Weather Risk)"}
            </label>
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              className="agri-input"
            >
              {BIHAR_DISTRICT_LIST.map((d) => (
                <option key={d.code} value={d.code}>
                  {lang === "hi" ? `${d.hi} (${d.en})` : d.en}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800">
            {error}
          </div>
        )}

        {/* Active Multi-Agent Progress Stepper */}
        {submitting && (
          <div className="rounded-2xl border border-sage-200 bg-sage-50 p-4 space-y-2.5">
            <div className="flex items-center gap-2 text-sm font-bold text-paddy-900">
              <Loader2 className="h-4 w-4 animate-spin text-paddy-700" />
              {lang === "hi" ? "AI विश्लेषण चल रहा है..." : "Running AI screening workflow..."}
            </div>
            <div className="space-y-1.5">
              {AGENT_STEPS.slice(0, pipelineMode === "agent" ? 5 : 2).map((st, idx) => (
                <div
                  key={st.en}
                  className={`flex items-center gap-2 text-xs ${
                    idx <= activeStep ? "font-semibold text-paddy-900" : "text-earth-600/60"
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      idx < activeStep
                        ? "bg-emerald-600"
                        : idx === activeStep
                        ? "bg-harvest-500 animate-pulse"
                        : "bg-earth-300"
                    }`}
                  />
                  {lang === "hi" ? st.hi : st.en}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="inline-flex items-center gap-1.5 text-xs text-earth-600">
            <Lock className="h-3.5 w-3.5 text-paddy-700" />
            {lang === "hi"
              ? "गोपनीयता सुरक्षित: फ़ोटो से GPS/EXIF डेटा स्वतः हटाया जाता है।"
              : "Privacy protected: GPS/EXIF metadata is stripped automatically."}
          </p>
          <button
            type="button"
            disabled={submitting || (!selectedFile && !selectedSampleId)}
            onClick={handleAnalyze}
            className="btn-primary min-w-[220px] py-3.5 text-base"
          >
            {submitting ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                {lang === "hi" ? "जाँच हो रही है..." : "Analyzing..."}
              </>
            ) : (
              <>
                <Sparkles className="h-5 w-5" />
                {pipelineMode === "agent"
                  ? lang === "hi"
                    ? "5-एजेंट जाँच शुरू करें"
                    : "Run 5-Agent Analysis"
                  : lang === "hi"
                  ? "रोग जाँच करें"
                  : "Analyze Leaf Photo"}
              </>
            )}
          </button>
        </div>
      </div>

      {/* 1-Click Sample Crop Images */}
      {samples.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-base font-bold text-paddy-900">
            {lang === "hi"
              ? "या परीक्षण के लिए नमूना पत्ती फ़ोटो चुनें (1-क्लिक):"
              : "Or try a curated Bihar sample leaf photo (1-click):"}
          </h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {samples.map((s) => {
              const chosen = selectedSampleId === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => handleSampleSelect(s)}
                  className={`overflow-hidden rounded-2xl border text-left transition ${
                    chosen
                      ? "border-paddy-700 ring-2 ring-paddy-700/30 bg-sage-50"
                      : "border-earth-200 bg-white hover:border-paddy-600/50"
                  }`}
                >
                  <div className="aspect-[4/3] w-full overflow-hidden bg-earth-100">
                    <img
                      src={s.image_url}
                      alt={s.label_en}
                      className="h-full w-full object-cover"
                    />
                  </div>
                  <div className="p-2.5">
                    <div className="text-[11px] font-bold text-paddy-700">
                      {lang === "hi" ? s.crop_hi : s.crop}
                    </div>
                    <div className="mt-0.5 text-xs font-semibold text-paddy-900 line-clamp-2">
                      {lang === "hi" ? s.label_hi : s.label_en}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export default function UploadPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[40vh] items-center justify-center text-sm text-earth-600">
          Loading...
        </div>
      }
    >
      <UploadPageInner />
    </Suspense>
  );
}
