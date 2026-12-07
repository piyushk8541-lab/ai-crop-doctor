"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Camera, ExternalLink, Loader2, Search, Trash2 } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { CROP_LIST, formatDateTime, getCropLabel, getDistrictLabel } from "@/lib/i18n";
import type { DetectionRecord } from "@/lib/types";
import { ModelModeBadge, SeverityPill, VerificationPill } from "@/components/StatusPill";

export default function HistoryPage() {
  const { lang, token } = useApp();
  const [records, setRecords] = useState<DetectionRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [crop, setCrop] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [verification, setVerification] = useState("all");
  const [loading, setLoading] = useState(true);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDetectionHistory({
        crop,
        severity,
        verification_status: verification,
        search: search.trim() || undefined,
        limit: 50,
      });
      setRecords(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load history.");
    } finally {
      setLoading(false);
    }
  }, [crop, severity, verification, search]);

  useEffect(() => {
    const id = window.setTimeout(loadHistory, 180);
    return () => window.clearTimeout(id);
  }, [loadHistory]);

  const handleDelete = async (id: number) => {
    try {
      await api.deleteDetection(id, token);
      setConfirmDeleteId(null);
      await loadHistory();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not delete record.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
            {lang === "hi" ? "पिछले रिकॉर्ड" : "Screening Archive"}
          </span>
          <h1 className="mt-0.5 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
            {lang === "hi" ? "रोग जाँच इतिहास" : "Disease Detection History"}
          </h1>
          <p className="text-xs text-earth-600 mt-0.5">
            {lang === "hi" ? `कुल ${total} रिकॉर्ड उपलब्ध` : `${total} screening record(s) found`}
          </p>
        </div>
        <Link href="/upload" className="btn-primary py-2.5 text-sm">
          <Camera className="h-4 w-4" />
          {lang === "hi" ? "नई जाँच करें" : "New Crop Scan"}
        </Link>
      </div>

      {/* Filters Bar */}
      <div className="agri-card grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-earth-600" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={lang === "hi" ? "रोग, फसल या जिला खोजें..." : "Search disease, crop, district..."}
            className="agri-input pl-9 text-sm"
          />
        </div>

        <select value={crop} onChange={(e) => setCrop(e.target.value)} className="agri-input text-sm">
          <option value="all">{lang === "hi" ? "सभी फसलें" : "All Crops"}</option>
          {CROP_LIST.filter((c) => c.code !== "auto").map((c) => (
            <option key={c.code} value={c.code}>
              {lang === "hi" ? c.hi : c.en}
            </option>
          ))}
        </select>

        <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="agri-input text-sm">
          <option value="all">{lang === "hi" ? "सभी गंभीरता स्तर" : "All Severities"}</option>
          <option value="healthy">{lang === "hi" ? "स्वस्थ" : "Healthy"}</option>
          <option value="low">{lang === "hi" ? "कम" : "Low"}</option>
          <option value="moderate">{lang === "hi" ? "मध्यम" : "Moderate"}</option>
          <option value="high">{lang === "hi" ? "उच्च जोखिम" : "High"}</option>
          <option value="critical">{lang === "hi" ? "गंभीर" : "Critical"}</option>
          <option value="unknown">{lang === "hi" ? "अस्पष्ट" : "Uncertain"}</option>
        </select>

        <select
          value={verification}
          onChange={(e) => setVerification(e.target.value)}
          className="agri-input text-sm"
        >
          <option value="all">{lang === "hi" ? "सभी सत्यापन स्थिति" : "All Verification States"}</option>
          <option value="pending">{lang === "hi" ? "समीक्षा लंबित" : "Pending Review"}</option>
          <option value="verified">{lang === "hi" ? "KVK सत्यापित" : "Verified"}</option>
          <option value="auto">{lang === "hi" ? "प्रारंभिक AI" : "Auto Screened"}</option>
          <option value="flagged">{lang === "hi" ? "चिन्हित" : "Flagged"}</option>
        </select>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>
      )}

      {loading ? (
        <div className="flex min-h-[35vh] items-center justify-center gap-2 text-earth-600">
          <Loader2 className="h-5 w-5 animate-spin text-paddy-700" />
          {lang === "hi" ? "लोड हो रहा है..." : "Loading history..."}
        </div>
      ) : records.length === 0 ? (
        <div className="agri-card p-10 text-center">
          <p className="font-bold text-paddy-900">
            {lang === "hi" ? "कोई मेल खाता रिकॉर्ड नहीं मिला" : "No matching records found"}
          </p>
          <button
            type="button"
            onClick={() => {
              setSearch("");
              setCrop("all");
              setSeverity("all");
              setVerification("all");
            }}
            className="btn-secondary mt-3 text-xs"
          >
            {lang === "hi" ? "फ़िल्टर रीसेट करें" : "Reset Filters"}
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {records.map((rec) => {
            const title =
              lang === "hi" ? rec.disease_name_hi || rec.disease_name : rec.disease_name;
            return (
              <div key={rec.id} className="agri-card flex flex-col overflow-hidden">
                <Link href={`/results/${rec.id}`} className="relative aspect-[16/10] w-full bg-earth-100 block">
                  <img src={rec.image_url} alt={title} className="h-full w-full object-cover" />
                  <div className="absolute left-2.5 top-2.5">
                    <ModelModeBadge modelMode={rec.model_mode} lang={lang} />
                  </div>
                  <div className="absolute bottom-2.5 right-2.5 rounded-lg bg-black/70 px-2 py-0.5 text-xs font-bold text-white">
                    {Math.round(rec.confidence * 100)}%
                  </div>
                </Link>

                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <SeverityPill severity={rec.severity} lang={lang} />
                      <VerificationPill status={rec.verification_status} lang={lang} />
                    </div>
                    <Link
                      href={`/results/${rec.id}`}
                      className="mt-2 block text-base font-bold text-paddy-900 hover:text-paddy-700"
                    >
                      {title}
                    </Link>
                    <p className="mt-1 text-xs text-earth-600">
                      {getCropLabel(rec.crop_name, lang)} · {getDistrictLabel(rec.district, lang)} ·{" "}
                      {formatDateTime(rec.detected_at, lang)}
                    </p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-earth-200 pt-3">
                    <Link
                      href={`/results/${rec.id}`}
                      className="inline-flex items-center gap-1 text-xs font-bold text-paddy-700 hover:underline"
                    >
                      {lang === "hi" ? "पूरी रिपोर्ट देखें" : "View Report"}
                      <ExternalLink className="h-3.5 w-3.5" />
                    </Link>

                    {confirmDeleteId === rec.id ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleDelete(rec.id)}
                          className="rounded-lg bg-red-600 px-2.5 py-1 text-[11px] font-bold text-white"
                        >
                          {lang === "hi" ? "हटाएं" : "Confirm"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-lg border border-earth-300 px-2 py-1 text-[11px] font-medium text-earth-700"
                        >
                          {lang === "hi" ? "रद्द" : "Cancel"}
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(rec.id)}
                        aria-label="Delete record"
                        className="rounded-lg p-1.5 text-earth-600 hover:bg-red-50 hover:text-red-700"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
