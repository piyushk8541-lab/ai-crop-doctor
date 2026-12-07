"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CloudSun,
  ExternalLink,
  Info,
  MessageCircle,
  Printer,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { formatDateTime, getCropLabel, getDistrictLabel, getSeverityMeta } from "@/lib/i18n";
import type { DetectionRecord } from "@/lib/types";
import { ModelModeBadge, SafeFormattedText, SeverityPill, VerificationPill } from "./StatusPill";

export function DiseaseResultView({
  record,
  advisoryText,
}: {
  record: DetectionRecord;
  advisoryText?: string | null;
}) {
  const { lang } = useApp();
  const [traceOpen, setTraceOpen] = useState(record.agent_trace.length > 0);
  const confPct = Math.round(record.confidence * 100);
  const sevMeta = getSeverityMeta(record.severity, lang);
  const title = lang === "hi" ? record.disease_name_hi || record.disease_name : record.disease_name;
  const symptoms = lang === "hi" ? record.symptoms_hi || record.symptoms_en : record.symptoms_en;
  const treatment = lang === "hi" ? record.treatment_hi || record.treatment_en : record.treatment_en;
  const prevention = lang === "hi" ? record.prevention_hi || record.prevention_en : record.prevention_en;
  const vm = record.visual_metrics || {};

  const askHref = `/chat?detection_id=${record.id}&crop=${encodeURIComponent(record.crop_name)}&district=${encodeURIComponent(record.district)}&q=${encodeURIComponent(
    lang === "hi"
      ? `${title} के सुरक्षित प्रबंधन और बचाव के बारे में विस्तार से बताएं`
      : `Explain safe organic management and prevention for ${record.disease_name}`
  )}`;

  return (
    <div className="space-y-5">
      {/* Mandatory preliminary disclaimer */}
      <div className="flex items-start gap-3 rounded-2xl border border-amber-300 bg-harvest-50 p-4 text-sm text-harvest-700">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-harvest-600" />
        <div className="space-y-1">
          <p className="font-semibold text-earth-800">
            {lang === "hi" ? record.disclaimer_hi : record.disclaimer_en}
          </p>
          {record.is_demo_mode && (
            <p className="text-xs text-harvest-700/90">
              {lang === "hi" ? record.demo_notice_hi : record.demo_notice_en}
            </p>
          )}
        </div>
      </div>

      {/* Main split diagnostic header */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left: Uploaded crop photo + segmented leaf visual metrics */}
        <div className="agri-card overflow-hidden lg:col-span-5">
          <div className="relative aspect-[4/3] w-full bg-earth-100">
            <img
              src={record.image_url}
              alt={title}
              className="h-full w-full object-cover"
            />
            <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
              <ModelModeBadge modelMode={record.model_mode} lang={lang} />
            </div>
            <div className="absolute bottom-3 right-3 rounded-lg bg-black/65 px-2.5 py-1 text-[11px] font-medium text-white backdrop-blur-sm">
              #{record.id} · {formatDateTime(record.detected_at, lang)}
            </div>
          </div>

          <div className="space-y-3 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-earth-600">
                {lang === "hi" ? "पत्ती छवि विश्लेषण (OpenCV)" : "Visual Leaf Metrics (OpenCV)"}
              </h3>
              {vm.sharpness_score !== undefined && (
                <span className="text-xs font-medium text-earth-600">
                  {lang === "hi" ? "स्पष्टता" : "Sharpness"}: {vm.sharpness_score}/100
                </span>
              )}
            </div>

            <MetricBar
              label={lang === "hi" ? "स्वस्थ हरा भाग" : "Healthy Green Area"}
              value={vm.healthy_green_pct ?? 0}
              color="bg-emerald-600"
            />
            <MetricBar
              label={lang === "hi" ? "पीलापन (Chlorosis)" : "Yellowing (Chlorosis)"}
              value={vm.chlorosis_yellow_pct ?? 0}
              color="bg-amber-500"
            />
            <MetricBar
              label={lang === "hi" ? "भूरे/काले धब्बे (Necrosis)" : "Brown/Dark Lesions"}
              value={vm.necrosis_lesion_pct ?? 0}
              color="bg-orange-700"
            />
            <MetricBar
              label={lang === "hi" ? "सलेटी/सफेद धब्बे" : "Gray-White Patches"}
              value={vm.gray_white_patch_pct ?? 0}
              color="bg-slate-500"
            />
            <p className="pt-1 text-[11px] text-earth-600">
              {lang === "hi"
                ? "गोपनीयता: अपलोड से पहले सभी EXIF / GPS लोकेशन टैग हटा दिए गए हैं।"
                : "Privacy: All EXIF / GPS location metadata stripped on upload."}
            </p>
          </div>
        </div>

        {/* Right: Diagnosis card */}
        <div className="agri-card flex flex-col justify-between p-5 sm:p-6 lg:col-span-7">
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <SeverityPill severity={record.severity} lang={lang} />
              <VerificationPill status={record.verification_status} lang={lang} />
              <span className="rounded-full bg-earth-100 px-2.5 py-0.5 text-xs font-medium text-earth-800">
                {getCropLabel(record.crop_name, lang)} · {getDistrictLabel(record.district, lang)}
              </span>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-paddy-700">
                {record.is_uncertain
                  ? lang === "hi"
                    ? "अस्पष्ट जाँच — अस्वीकृत"
                    : "Uncertain Screening — Rejected"
                  : lang === "hi"
                  ? "संभावित रोग पहचान (प्रारंभिक)"
                  : "Possible Condition (Preliminary)"}
              </p>
              <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-paddy-900 sm:text-3xl">
                {title}
              </h1>
              {lang === "hi" && record.disease_name !== title && (
                <p className="mt-0.5 text-sm font-medium text-earth-600">{record.disease_name}</p>
              )}
            </div>

            {/* Confidence bar */}
            <div className="rounded-xl border border-earth-200 bg-canvas p-4">
              <div className="mb-1.5 flex items-baseline justify-between">
                <span className="text-sm font-semibold text-earth-800">
                  {lang === "hi" ? "अनुमानित विश्वास स्तर" : "Screening Confidence"}
                </span>
                <span className="text-2xl font-extrabold text-paddy-900">{confPct}%</span>
              </div>
              <div className="h-3 w-full overflow-hidden rounded-full bg-earth-200">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${sevMeta.barColor}`}
                  style={{ width: `${Math.max(4, Math.min(100, confPct))}%` }}
                />
              </div>
              <p className="mt-1.5 text-xs text-earth-600">
                {record.is_uncertain
                  ? lang === "hi"
                    ? "विश्वास सीमा (55%) से कम या गैर-पत्ती फ़ोटो — सुरक्षित रूप से रोका गया।"
                    : "Below 55% threshold or non-leaf image — safely rejected to prevent false treatment."
                  : record.is_demo_mode
                  ? lang === "hi"
                    ? "डेमो मोड में विश्वास अधिकतम 86% तक सीमित है।"
                    : "Confidence is intentionally capped in Demo Mode until a trained CNN checkpoint is loaded."
                  : `${record.model_version}`}
              </p>
            </div>

            {/* Human verification banner */}
            {record.requires_human_verification && record.verification_status !== "verified" && (
              <div className="flex items-start gap-2.5 rounded-xl border border-orange-300 bg-orange-50 p-3.5 text-xs sm:text-sm text-orange-950">
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-orange-700" />
                <div>
                  <div className="font-bold">
                    {lang === "hi"
                      ? "मानव कृषि विशेषज्ञ (KVK) पुष्टि आवश्यक"
                      : "Human Agronomist (KVK) Verification Required"}
                  </div>
                  <p className="mt-0.5 text-orange-900/90">
                    {lang === "hi"
                      ? "उच्च जोखिम या अस्पष्ट परिणाम के कारण यह रिकॉर्ड एडमिन/KVK समीक्षा कतार में जोड़ा गया है। कृपया छिड़काव से पहले पुष्टि की प्रतीक्षा करें।"
                      : "Due to high potential crop impact or uncertainty, this case is queued for KVK/agronomist verification before high-impact action."}
                  </p>
                </div>
              </div>
            )}

            {record.verification_status === "verified" && (
              <div className="flex items-start gap-2.5 rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs sm:text-sm text-emerald-950">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
                <div>
                  <div className="font-bold">
                    {lang === "hi" ? "कृषि विशेषज्ञ द्वारा सत्यापित" : "Verified by Agronomist / KVK"}
                  </div>
                  {record.verification_notes && (
                    <p className="mt-0.5 text-emerald-900">{record.verification_notes}</p>
                  )}
                </div>
              </div>
            )}

            {/* Top-3 candidate predictions */}
            {record.top_predictions.length > 0 && (
              <div>
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-earth-600">
                  {lang === "hi" ? "शीर्ष संभावित विकल्प" : "Top Candidate Matches"}
                </h3>
                <div className="space-y-2">
                  {record.top_predictions.map((tp, idx) => (
                    <div
                      key={`${tp.disease_key}-${idx}`}
                      className="flex items-center justify-between gap-3 rounded-xl border border-earth-200 bg-white px-3 py-2 text-xs sm:text-sm"
                    >
                      <span className="font-medium text-earth-800 truncate">
                        {idx + 1}. {lang === "hi" ? tp.disease_name_hi || tp.disease_name : tp.disease_name}
                      </span>
                      <span className="shrink-0 font-bold text-paddy-800">
                        {Math.round(tp.confidence * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Action buttons */}
          <div className="no-print mt-5 flex flex-wrap gap-2.5 border-t border-earth-200 pt-4">
            <Link href={askHref} className="btn-primary flex-1 min-w-[180px]">
              <MessageCircle className="h-4 w-4" />
              {lang === "hi" ? "इस रोग पर AI सलाह लें" : "Ask AI Doctor"}
            </Link>
            <Link href="/upload" className="btn-secondary">
              <Camera className="h-4 w-4" />
              {lang === "hi" ? "नई फ़ोटो" : "New Scan"}
            </Link>
            <button type="button" onClick={() => window.print()} className="btn-secondary px-3.5">
              <Printer className="h-4 w-4" />
              <span className="hidden sm:inline">{lang === "hi" ? "प्रिंट" : "Print"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Weather context mini-banner */}
      {record.weather_context && (
        <div className="agri-card flex flex-col justify-between gap-3 bg-sage-50/80 p-4 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-paddy-700 text-white">
              <CloudSun className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-paddy-900">
                {getDistrictLabel(record.weather_context.district, lang)}, {lang === "hi" ? "बिहार मौसम संदर्भ" : "Bihar Weather Context"}
              </div>
              <div className="text-xs text-earth-600">
                {record.weather_context.kvk_center} ·{" "}
                {record.weather_context.is_live
                  ? lang === "hi"
                    ? "लाइव मौसम"
                    : "Live API"
                  : lang === "hi"
                  ? "क्षेत्रीय आधार डेटा"
                  : "Regional Baseline"}
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-sm font-semibold text-paddy-900">
            <span className="rounded-lg bg-white px-3 py-1 border border-earth-200">
              {record.weather_context.temperature_c}°C
            </span>
            <span className="rounded-lg bg-white px-3 py-1 border border-earth-200">
              {lang === "hi" ? "नमी" : "RH"}: {record.weather_context.humidity_pct}%
            </span>
            {record.weather_context.overall_risk && (
              <SeverityPill severity={record.weather_context.overall_risk} lang={lang} />
            )}
          </div>
        </div>
      )}

      {/* Structured Symptoms / Treatment / Prevention Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="agri-card p-5">
          <h2 className="mb-2 flex items-center gap-2 text-base font-bold text-paddy-900">
            <Info className="h-5 w-5 text-paddy-700" />
            {lang === "hi" ? "प्रमुख लक्षण" : "Key Symptoms"}
          </h2>
          <p className="text-sm leading-relaxed text-earth-800">{symptoms}</p>
        </div>
        <div className="agri-card p-5">
          <h2 className="mb-2 flex items-center gap-2 text-base font-bold text-paddy-900">
            <Sparkles className="h-5 w-5 text-harvest-600" />
            {lang === "hi" ? "सुरक्षित उपचार व प्रबंधन" : "Safe Management"}
          </h2>
          <p className="text-sm leading-relaxed text-earth-800">{treatment}</p>
        </div>
        <div className="agri-card p-5">
          <h2 className="mb-2 flex items-center gap-2 text-base font-bold text-paddy-900">
            <CheckCircle2 className="h-5 w-5 text-emerald-700" />
            {lang === "hi" ? "रोकथाम व बचाव" : "Prevention Steps"}
          </h2>
          <p className="text-sm leading-relaxed text-earth-800">{prevention}</p>
        </div>
      </div>

      {/* Optional Full RAG Advisory synthesis from 5-Agent pipeline */}
      {advisoryText && (
        <div className="agri-card p-5 sm:p-6">
          <h2 className="mb-3 flex items-center gap-2 text-base font-bold text-paddy-900">
            <MessageCircle className="h-5 w-5 text-paddy-700" />
            {lang === "hi" ? "विस्तृत RAG कृषि सलाह" : "Detailed Grounded RAG Advisory"}
          </h2>
          <SafeFormattedText text={advisoryText} className="text-sm text-earth-800" />
        </div>
      )}

      {/* Verified Source Citations */}
      {record.citations.length > 0 && (
        <div className="agri-card p-5">
          <h2 className="mb-3 flex items-center gap-2 text-base font-bold text-paddy-900">
            <BookOpen className="h-5 w-5 text-paddy-700" />
            {lang === "hi" ? "सत्यापित स्रोत व संदर्भ (ICAR / कृषि वि.वि.)" : "Verified Source Citations"}
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {record.citations.map((cit, i) => (
              <div
                key={`${cit.doc_id}-${i}`}
                className="flex flex-col justify-between rounded-xl border border-earth-200 bg-canvas p-3.5"
              >
                <div>
                  <div className="text-sm font-bold text-paddy-900">{cit.title}</div>
                  <div className="mt-1 text-xs text-earth-600">{cit.source}</div>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-[11px]">
                  <span className="rounded bg-sage-100 px-2 py-0.5 font-semibold text-paddy-800">
                    {lang === "hi" ? "मिलान" : "Match"}: {Math.round(cit.relevance * 100)}%
                  </span>
                  {cit.source_url && (
                    <a
                      href={cit.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-paddy-700 hover:underline"
                    >
                      {lang === "hi" ? "वेबसाइट" : "Source"}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 5-Agent LangGraph Execution Trace */}
      {record.agent_trace.length > 0 && (
        <div className="agri-card overflow-hidden">
          <button
            type="button"
            onClick={() => setTraceOpen((v) => !v)}
            className="flex w-full items-center justify-between px-5 py-4 text-left hover:bg-earth-100/60"
          >
            <div className="flex items-center gap-2.5">
              <Bot className="h-5 w-5 text-paddy-700" />
              <div>
                <div className="text-base font-bold text-paddy-900">
                  {lang === "hi"
                    ? "5-एजेंट LangGraph कार्यप्रवाह विवरण"
                    : "5-Agent LangGraph Execution Trace"}
                </div>
                <div className="text-xs text-earth-600">
                  {record.agent_trace.length}{" "}
                  {lang === "hi" ? "एजेंट चरण पूर्ण हुए" : "agent stages executed"}
                </div>
              </div>
            </div>
            {traceOpen ? (
              <ChevronUp className="h-5 w-5 text-earth-600" />
            ) : (
              <ChevronDown className="h-5 w-5 text-earth-600" />
            )}
          </button>

          {traceOpen && (
            <div className="border-t border-earth-200 bg-canvas/70 p-4 sm:p-5">
              <ol className="space-y-3">
                {record.agent_trace.map((step, i) => (
                  <li
                    key={`${step.agent_id}-${i}`}
                    className="flex items-start gap-3 rounded-xl border border-earth-200 bg-white p-3.5"
                  >
                    <div
                      className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white ${
                        step.status === "completed"
                          ? "bg-paddy-700"
                          : step.status === "failed"
                          ? "bg-red-600"
                          : "bg-harvest-600"
                      }`}
                    >
                      {i + 1}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-bold text-paddy-900">
                          {lang === "hi" ? step.agent_name_hi : step.agent_name_en}
                        </span>
                        <span className="rounded bg-earth-100 px-2 py-0.5 text-[11px] font-medium text-earth-600">
                          {step.duration_ms} ms · → {step.route_taken || "END"}
                        </span>
                      </div>
                      <p className="mt-1 text-xs sm:text-sm text-earth-700">
                        {lang === "hi" ? step.summary_hi : step.summary_en}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function MetricBar({ label, value, color }: { label: string; value: number; color: string }) {
  const clamped = Math.max(0, Math.min(100, Number(value || 0)));
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs font-medium text-earth-800">
        <span>{label}</span>
        <span className="font-bold">{clamped.toFixed(1)}%</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-earth-100">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${clamped}%` }} />
      </div>
    </div>
  );
}
