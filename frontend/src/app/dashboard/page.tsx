"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Bell,
  BookOpen,
  Camera,
  CloudSun,
  Droplets,
  MapPin,
  MessageCircle,
  Plus,
  ScanLine,
  ShieldAlert,
  Sprout,
  Thermometer,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import {
  BIHAR_DISTRICT_LIST,
  CROP_LIST,
  formatDateTime,
  getCropLabel,
  getDistrictLabel,
  getSeverityMeta,
} from "@/lib/i18n";
import type { DashboardSummary, FieldPlot } from "@/lib/types";
import { ModelModeBadge, SeverityPill, VerificationPill } from "@/components/StatusPill";

export default function DashboardPage() {
  const { lang, district, setDistrict, user, token, setAuthModalOpen } = useApp();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [fields, setFields] = useState<FieldPlot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add Field quick form
  const [showAddField, setShowAddField] = useState(false);
  const [fieldName, setFieldName] = useState("");
  const [fieldCrop, setFieldCrop] = useState("Potato");
  const [fieldArea, setFieldArea] = useState("1.0");
  const [savingField, setSavingField] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sum, flds] = await Promise.all([
        api.getDashboardSummary(district),
        api.getFields(token),
      ]);
      setSummary(sum);
      setFields(flds);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, [district, token]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddField = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      setAuthModalOpen(true);
      return;
    }
    setSavingField(true);
    try {
      await api.createField(
        {
          name: fieldName,
          crop_type: fieldCrop,
          area_hectares: fieldArea ? Number(fieldArea) : undefined,
          district,
        },
        token
      );
      setFieldName("");
      setShowAddField(false);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save field.");
    } finally {
      setSavingField(false);
    }
  };

  const maxCropCount = Math.max(1, ...(summary?.crop_breakdown.map((c) => c.count) || [1]));
  const totalSeverity = Math.max(
    1,
    Object.values(summary?.severity_breakdown || {}).reduce((a, b) => a + b, 0)
  );

  return (
    <div className="space-y-6">
      {/* Header row with district picker */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
              {lang === "hi" ? "किसान डैशबोर्ड" : "Farmer Dashboard"}
            </span>
            {summary && <ModelModeBadge modelMode={summary.model_mode} lang={lang} />}
          </div>
          <h1 className="mt-1 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
            {user
              ? lang === "hi"
                ? `नमस्ते, ${user.name.split(" ")[0]}`
                : `Welcome back, ${user.name.split(" ")[0]}`
              : lang === "hi"
              ? "बिहार फसल स्वास्थ्य केंद्र"
              : "Bihar Crop Health Hub"}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="inline-flex items-center gap-2 rounded-xl border border-earth-300 bg-white px-3 py-2 text-sm font-semibold text-earth-800">
            <MapPin className="h-4 w-4 text-paddy-700" />
            <select
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              aria-label="Select Bihar district"
              className="bg-transparent focus:outline-none"
            >
              {BIHAR_DISTRICT_LIST.map((d) => (
                <option key={d.code} value={d.code}>
                  {lang === "hi" ? d.hi : d.en}
                </option>
              ))}
            </select>
          </label>
          <Link href="/upload" className="btn-primary py-2.5 text-sm">
            <Camera className="h-4 w-4" />
            {lang === "hi" ? "नई जाँच" : "New Scan"}
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
        <KpiCard
          icon={ScanLine}
          label={lang === "hi" ? "कुल फसल जाँच" : "Total Scans"}
          value={loading ? "—" : String(summary?.kpis.total_scans ?? 0)}
          sub={
            summary
              ? `${summary.kpis.healthy_scans} ${lang === "hi" ? "स्वस्थ" : "healthy"}`
              : ""
          }
          accent="bg-sage-100 text-paddy-800"
        />
        <KpiCard
          icon={ShieldAlert}
          label={lang === "hi" ? "उच्च जोखिम मामले" : "High-Risk Flags"}
          value={loading ? "—" : String(summary?.kpis.high_risk_scans ?? 0)}
          sub={
            summary
              ? `${summary.kpis.pending_reviews} ${lang === "hi" ? "समीक्षा लंबित" : "pending review"}`
              : ""
          }
          accent="bg-orange-100 text-orange-800"
        />
        <KpiCard
          icon={Bell}
          label={lang === "hi" ? "नए अलर्ट" : "Unread Alerts"}
          value={loading ? "—" : String(summary?.kpis.unread_alerts ?? 0)}
          sub={getDistrictLabel(district, lang)}
          accent="bg-amber-100 text-amber-800"
        />
        <KpiCard
          icon={BookOpen}
          label={lang === "hi" ? "AI सलाह व ज्ञानकोष" : "Advisories & KB"}
          value={loading ? "—" : String(summary?.kpis.total_advisories ?? 0)}
          sub={
            summary
              ? `${summary.kpis.knowledge_docs} ${lang === "hi" ? "ICAR दस्तावेज़" : "ICAR docs"}`
              : ""
          }
          accent="bg-emerald-100 text-emerald-800"
        />
      </div>

      {/* Weather Mini-Banner */}
      {summary?.weather && (
        <div className="agri-card overflow-hidden bg-gradient-to-r from-paddy-800 to-paddy-700 p-5 text-white sm:p-6">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2 text-xs text-emerald-100">
                <CloudSun className="h-4 w-4 text-amber-300" />
                <span className="font-bold">
                  {getDistrictLabel(summary.weather.district, lang)}, {lang === "hi" ? "बिहार" : "Bihar"}
                </span>
                <span className="rounded-full bg-white/15 px-2 py-0.5 text-[10px]">
                  {summary.weather.is_live
                    ? lang === "hi"
                      ? "लाइव मौसम"
                      : "Live Weather"
                    : lang === "hi"
                    ? "क्षेत्रीय आधार डेटा"
                    : "Regional Baseline"}
                </span>
              </div>
              <p className="text-sm text-emerald-50 sm:text-base">
                {lang === "hi" ? summary.weather.advisory_hi : summary.weather.advisory_en}
              </p>
              <p className="text-xs text-emerald-200/80">{summary.weather.kvk_center}</p>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <div className="rounded-xl bg-white/15 px-3.5 py-2 text-center backdrop-blur">
                <div className="flex items-center justify-center gap-1 text-lg font-extrabold">
                  <Thermometer className="h-4 w-4 text-amber-300" />
                  {summary.weather.temperature_c}°C
                </div>
                <div className="text-[10px] text-emerald-100">
                  {lang === "hi" ? "तापमान" : "Temp"}
                </div>
              </div>
              <div className="rounded-xl bg-white/15 px-3.5 py-2 text-center backdrop-blur">
                <div className="flex items-center justify-center gap-1 text-lg font-extrabold">
                  <Droplets className="h-4 w-4 text-sky-200" />
                  {summary.weather.humidity_pct}%
                </div>
                <div className="text-[10px] text-emerald-100">
                  {lang === "hi" ? "नमी (RH)" : "Humidity"}
                </div>
              </div>
              <Link
                href="/weather"
                className="rounded-xl bg-amber-400 px-4 py-3 text-xs font-extrabold text-paddy-900 hover:bg-amber-300"
              >
                {lang === "hi" ? "जोखिम मैट्रिक्स →" : "Risk Matrix →"}
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Charts + Quick Actions */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="agri-card p-5 lg:col-span-6">
          <h2 className="text-base font-bold text-paddy-900">
            {lang === "hi" ? "फसल अनुसार जाँच विवरण" : "Scans by Crop"}
          </h2>
          <div className="mt-4 space-y-3">
            {summary?.crop_breakdown.length ? (
              summary.crop_breakdown.map((item) => (
                <div key={item.crop}>
                  <div className="mb-1 flex justify-between text-xs font-semibold text-earth-800">
                    <span>{getCropLabel(item.crop, lang)}</span>
                    <span>{item.count}</span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-earth-100">
                    <div
                      className="h-full rounded-full bg-paddy-700"
                      style={{ width: `${Math.max(8, (item.count / maxCropCount) * 100)}%` }}
                    />
                  </div>
                </div>
              ))
            ) : (
              <p className="text-sm text-earth-600">
                {lang === "hi" ? "अभी कोई डेटा नहीं।" : "No scan records yet."}
              </p>
            )}
          </div>
        </div>

        <div className="agri-card p-5 lg:col-span-6">
          <h2 className="text-base font-bold text-paddy-900">
            {lang === "hi" ? "गंभीरता वितरण" : "Severity Breakdown"}
          </h2>
          <div className="mt-4 space-y-3">
            {["healthy", "low", "moderate", "high", "critical", "unknown"].map((sev) => {
              const count = summary?.severity_breakdown[sev] || 0;
              if (count === 0) return null;
              const meta = getSeverityMeta(sev, lang);
              const pct = Math.round((count / totalSeverity) * 100);
              return (
                <div key={sev}>
                  <div className="mb-1 flex justify-between text-xs font-semibold text-earth-800">
                    <span>{meta.label}</span>
                    <span>
                      {count} ({pct}%)
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-earth-100">
                    <div className={`h-full rounded-full ${meta.barColor}`} style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="mt-5 grid grid-cols-2 gap-2.5 border-t border-earth-200 pt-4">
            <Link href="/upload?mode=agent" className="btn-harvest py-2.5 text-xs sm:text-sm">
              <AlertTriangle className="h-4 w-4" />
              {lang === "hi" ? "5-एजेंट निगरानी" : "5-Agent Monitor"}
            </Link>
            <Link href="/chat" className="btn-secondary py-2.5 text-xs sm:text-sm">
              <MessageCircle className="h-4 w-4" />
              {lang === "hi" ? "AI से पूछें" : "Ask AI Chat"}
            </Link>
          </div>
        </div>
      </div>

      {/* Recent Scans & Farmer Fields */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="agri-card p-5 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-paddy-900">
              {lang === "hi" ? "हाल की फसल जाँच" : "Recent Screenings"}
            </h2>
            <Link href="/history" className="inline-flex items-center gap-1 text-xs font-bold text-paddy-700 hover:underline">
              {lang === "hi" ? "सभी देखें" : "View all"}
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="space-y-3">
            {summary?.recent_detections.map((rec) => (
              <Link
                key={rec.id}
                href={`/results/${rec.id}`}
                className="flex items-center gap-3.5 rounded-xl border border-earth-200 p-2.5 transition hover:border-paddy-600/40 hover:bg-canvas"
              >
                <img
                  src={rec.image_url}
                  alt={rec.disease_name}
                  className="h-14 w-16 shrink-0 rounded-lg object-cover bg-earth-100"
                />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-bold text-paddy-900">
                    {lang === "hi" ? rec.disease_name_hi || rec.disease_name : rec.disease_name}
                  </div>
                  <div className="mt-0.5 text-xs text-earth-600">
                    {getCropLabel(rec.crop_name, lang)} · {getDistrictLabel(rec.district, lang)} ·{" "}
                    {formatDateTime(rec.detected_at, lang)}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <SeverityPill severity={rec.severity} lang={lang} />
                    <VerificationPill status={rec.verification_status} lang={lang} />
                  </div>
                </div>
                <div className="shrink-0 text-right">
                  <div className="text-base font-extrabold text-paddy-800">
                    {Math.round(rec.confidence * 100)}%
                  </div>
                  <div className="text-[10px] text-earth-600">
                    {lang === "hi" ? "विश्वास" : "conf."}
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </div>

        {/* Registered Fields / Plots */}
        <div className="agri-card p-5 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-paddy-900">
              <Sprout className="h-4 w-4 text-paddy-700" />
              {lang === "hi" ? "पंजीकृत खेत (प्लॉट)" : "Monitored Fields"}
            </h2>
            <button
              type="button"
              onClick={() => {
                if (!token) setAuthModalOpen(true);
                else setShowAddField((v) => !v);
              }}
              className="inline-flex items-center gap-1 rounded-lg bg-sage-100 px-2.5 py-1.5 text-xs font-bold text-paddy-800 hover:bg-sage-200"
            >
              <Plus className="h-3.5 w-3.5" />
              {lang === "hi" ? "खेत जोड़ें" : "Add Field"}
            </button>
          </div>

          {showAddField && (
            <form onSubmit={handleAddField} className="mb-4 space-y-2.5 rounded-xl border border-sage-200 bg-sage-50 p-3">
              <input
                type="text"
                required
                value={fieldName}
                onChange={(e) => setFieldName(e.target.value)}
                placeholder={lang === "hi" ? "खेत का नाम (जैसे: पूर्वी खेत)" : "Field name (e.g., East Plot)"}
                className="agri-input py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <select value={fieldCrop} onChange={(e) => setFieldCrop(e.target.value)} className="agri-input py-2 text-sm">
                  {CROP_LIST.filter((c) => c.code !== "auto").map((c) => (
                    <option key={c.code} value={c.code}>
                      {lang === "hi" ? c.hi : c.en}
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  step="0.05"
                  min="0.05"
                  value={fieldArea}
                  onChange={(e) => setFieldArea(e.target.value)}
                  placeholder="Area (ha)"
                  className="agri-input py-2 text-sm"
                />
              </div>
              <button type="submit" disabled={savingField} className="btn-primary w-full py-2 text-xs">
                {savingField ? "..." : lang === "hi" ? "खेत सहेजें" : "Save Field"}
              </button>
            </form>
          )}

          <div className="space-y-2.5">
            {fields.map((f) => (
              <div key={f.id} className="rounded-xl border border-earth-200 bg-canvas p-3.5">
                <div className="font-bold text-sm text-paddy-900">{f.name}</div>
                <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs text-earth-600">
                  <span>
                    {getCropLabel(f.crop_type, lang)} · {getDistrictLabel(f.district, lang)}
                  </span>
                  {f.area_hectares && (
                    <span className="rounded bg-white px-2 py-0.5 font-semibold text-paddy-800 border border-earth-200">
                      {f.area_hectares} {lang === "hi" ? "हेक्टेयर" : "ha"}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function KpiCard({
  icon: Icon,
  label,
  value,
  sub,
  accent,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: string;
  sub: string;
  accent: string;
}) {
  return (
    <div className="agri-card p-4 sm:p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-earth-600">{label}</span>
        <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${accent}`}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className="mt-2.5 text-2xl font-extrabold text-paddy-900 sm:text-3xl">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-earth-600">{sub}</div>}
    </div>
  );
}
