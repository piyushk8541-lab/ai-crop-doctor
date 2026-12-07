"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Bell,
  Check,
  CloudRain,
  CloudSun,
  Droplets,
  Loader2,
  MapPin,
  Phone,
  ShieldAlert,
  Thermometer,
  Wind,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import { BIHAR_DISTRICT_LIST, formatDateTime, getDistrictLabel, getSeverityMeta } from "@/lib/i18n";
import type { AlertItem, DistrictWeather } from "@/lib/types";
import { SeverityPill } from "@/components/StatusPill";

export default function WeatherAlertsPage() {
  const { lang, district, setDistrict, refreshUnreadAlerts } = useApp();
  const [weather, setWeather] = useState<DistrictWeather | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [severityFilter, setSeverityFilter] = useState("all");
  const [districtFilter, setDistrictFilter] = useState("all");
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [w, a] = await Promise.all([
        api.getWeather(district),
        api.getAlerts({
          district: districtFilter === "all" ? undefined : districtFilter,
          severity: severityFilter === "all" ? undefined : severityFilter,
        }),
      ]);
      setWeather(w);
      setAlerts(a.items);
    } finally {
      setLoading(false);
    }
  }, [district, districtFilter, severityFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleMarkRead = async (id: number) => {
    await api.markAlertRead(id);
    setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, is_read: true } : a)));
    await refreshUnreadAlerts();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
            {lang === "hi" ? "बिहार कृषि मौसम निगरानी" : "Bihar Agro-Weather Monitoring"}
          </span>
          <h1 className="mt-0.5 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
            {lang === "hi" ? "मौसम जोखिम व फसल अलर्ट" : "Weather & Crop Alerts"}
          </h1>
        </div>

        <label className="inline-flex items-center gap-2 rounded-xl border border-earth-300 bg-white px-3.5 py-2.5 text-sm font-semibold text-earth-800">
          <MapPin className="h-4 w-4 text-paddy-700" />
          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="bg-transparent focus:outline-none"
          >
            {BIHAR_DISTRICT_LIST.map((d) => (
              <option key={d.code} value={d.code}>
                {lang === "hi" ? `${d.hi} (${d.en})` : d.en}
              </option>
            ))}
          </select>
        </label>
      </div>

      {loading && !weather ? (
        <div className="flex min-h-[35vh] items-center justify-center gap-2 text-earth-600">
          <Loader2 className="h-5 w-5 animate-spin text-paddy-700" />
          {lang === "hi" ? "मौसम डेटा लोड हो रहा है..." : "Loading weather data..."}
        </div>
      ) : (
        weather && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Weather Hero Card */}
            <div className="agri-card overflow-hidden lg:col-span-7">
              <div className="bg-gradient-to-br from-paddy-900 via-paddy-800 to-paddy-700 p-6 text-white">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-200">
                      <CloudSun className="h-3.5 w-3.5" />
                      {weather.is_live
                        ? lang === "hi"
                          ? "लाइव API डेटा"
                          : "Live Weather API"
                        : lang === "hi"
                        ? "क्षेत्रीय आधार डेटा (ऑफ़लाइन सुरक्षित)"
                        : "Regional Baseline (Offline Safe)"}
                    </div>
                    <h2 className="mt-2 text-2xl font-extrabold sm:text-3xl">
                      {lang === "hi" ? weather.district_hi : weather.district},{" "}
                      {lang === "hi" ? "बिहार" : "Bihar"}
                    </h2>
                    <p className="text-xs text-emerald-100/85">{weather.agro_climatic_zone}</p>
                  </div>
                  <div className="text-right">
                    <div className="text-4xl font-black">{weather.temperature_c}°C</div>
                    <div className="text-xs text-emerald-100">
                      {lang === "hi" ? weather.condition_hi : weather.condition_en}
                    </div>
                  </div>
                </div>

                <div className="mt-5 grid grid-cols-3 gap-2.5">
                  <div className="rounded-xl bg-white/10 p-3 backdrop-blur">
                    <div className="flex items-center gap-1 text-xs text-emerald-100">
                      <Droplets className="h-3.5 w-3.5 text-sky-200" />
                      {lang === "hi" ? "नमी (RH)" : "Humidity"}
                    </div>
                    <div className="mt-1 text-lg font-extrabold">{weather.humidity_pct}%</div>
                  </div>
                  <div className="rounded-xl bg-white/10 p-3 backdrop-blur">
                    <div className="flex items-center gap-1 text-xs text-emerald-100">
                      <CloudRain className="h-3.5 w-3.5 text-sky-200" />
                      {lang === "hi" ? "वर्षा" : "Rainfall"}
                    </div>
                    <div className="mt-1 text-lg font-extrabold">{weather.rainfall_mm} mm</div>
                  </div>
                  <div className="rounded-xl bg-white/10 p-3 backdrop-blur">
                    <div className="flex items-center gap-1 text-xs text-emerald-100">
                      <Wind className="h-3.5 w-3.5 text-emerald-200" />
                      {lang === "hi" ? "हवा" : "Wind"}
                    </div>
                    <div className="mt-1 text-lg font-extrabold">{weather.wind_kmh} km/h</div>
                  </div>
                </div>
              </div>

              <div className="p-5 space-y-4">
                <div className="rounded-xl border border-sage-200 bg-sage-50 p-3.5 text-sm text-paddy-900">
                  <span className="font-bold">
                    {lang === "hi" ? "आज की मौसम सलाह: " : "Field Advisory: "}
                  </span>
                  {lang === "hi" ? weather.advisory_hi : weather.advisory_en}
                </div>

                {/* 5-day trajectory */}
                <div>
                  <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-earth-600">
                    {lang === "hi" ? "5-दिवसीय अनुमान" : "5-Day Trajectory"}
                  </h3>
                  <div className="grid grid-cols-5 gap-2">
                    {weather.forecast.map((d) => (
                      <div
                        key={d.day_offset}
                        className="rounded-xl border border-earth-200 bg-canvas p-2.5 text-center"
                      >
                        <div className="text-[11px] font-bold text-earth-700">
                          {lang === "hi" ? d.label_hi : d.label_en}
                        </div>
                        <div className="mt-1 text-sm font-extrabold text-paddy-900">
                          {d.temp_c}°
                        </div>
                        <div className="text-[10px] text-earth-600">RH {d.humidity_pct}%</div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-earth-200 pt-3 text-xs text-earth-600">
                  <span>
                    <strong className="text-paddy-900">KVK:</strong> {weather.kvk_center}
                  </span>
                  <span className="inline-flex items-center gap-1 font-semibold text-paddy-800">
                    <Phone className="h-3.5 w-3.5" /> 1800-180-1551
                  </span>
                </div>
              </div>
            </div>

            {/* Disease Risk Matrix */}
            <div className="agri-card p-5 lg:col-span-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-bold text-paddy-900">
                  <Thermometer className="h-5 w-5 text-harvest-600" />
                  {lang === "hi" ? "फसल रोग जोखिम सूचकांक" : "Crop Disease Risk Matrix"}
                </h2>
                <SeverityPill severity={weather.overall_risk} lang={lang} />
              </div>

              <div className="space-y-4">
                {weather.disease_risks.map((risk) => {
                  const meta = getSeverityMeta(risk.risk_level, lang);
                  return (
                    <div key={risk.disease_key} className="rounded-xl border border-earth-200 bg-canvas p-3.5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-bold text-paddy-900">
                            {lang === "hi" ? risk.disease_hi : risk.disease_en}
                          </div>
                          <div className="text-xs text-paddy-700 font-medium">
                            {lang === "hi" ? risk.crop_hi : risk.crop_en}
                          </div>
                        </div>
                        <span className="text-base font-extrabold text-paddy-900">
                          {risk.risk_score}%
                        </span>
                      </div>
                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-earth-200">
                        <div
                          className={`h-full rounded-full ${meta.barColor}`}
                          style={{ width: `${risk.risk_score}%` }}
                        />
                      </div>
                      <p className="mt-1.5 text-[11px] text-earth-600">
                        {lang === "hi" ? risk.trigger_hi : risk.trigger_en}
                      </p>
                    </div>
                  );
                })}
              </div>
              <p className="text-[11px] text-earth-600">
                {lang === "hi" ? "डेटा स्रोत:" : "Source:"} {weather.data_source}
              </p>
            </div>
          </div>
        )
      )}

      {/* Alerts Feed */}
      <div className="space-y-3">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <h2 className="flex items-center gap-2 text-lg font-extrabold text-paddy-900">
            <Bell className="h-5 w-5 text-harvest-600" />
            {lang === "hi" ? "सक्रिय फसल व मौसम अलर्ट" : "Active Crop & Weather Alerts"}
          </h2>
          <div className="flex flex-wrap gap-2">
            <select
              value={districtFilter}
              onChange={(e) => setDistrictFilter(e.target.value)}
              className="rounded-xl border border-earth-300 bg-white px-3 py-1.5 text-xs font-semibold text-earth-800"
            >
              <option value="all">{lang === "hi" ? "सभी बिहार जिले" : "All Bihar Districts"}</option>
              {BIHAR_DISTRICT_LIST.map((d) => (
                <option key={d.code} value={d.code}>
                  {lang === "hi" ? d.hi : d.en}
                </option>
              ))}
            </select>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="rounded-xl border border-earth-300 bg-white px-3 py-1.5 text-xs font-semibold text-earth-800"
            >
              <option value="all">{lang === "hi" ? "सभी स्तर" : "All Levels"}</option>
              <option value="critical">{lang === "hi" ? "गंभीर" : "Critical"}</option>
              <option value="high">{lang === "hi" ? "उच्च" : "High"}</option>
              <option value="moderate">{lang === "hi" ? "मध्यम" : "Moderate"}</option>
              <option value="low">{lang === "hi" ? "कम" : "Low"}</option>
            </select>
          </div>
        </div>

        <div className="space-y-3">
          {alerts.length === 0 ? (
            <div className="agri-card p-8 text-center text-sm text-earth-600">
              {lang === "hi" ? "चुने गए फ़िल्टर के लिए कोई अलर्ट नहीं।" : "No alerts match the selected filter."}
            </div>
          ) : (
            alerts.map((al) => (
              <div
                key={al.id}
                className={`agri-card p-4 sm:p-5 transition ${
                  al.is_read ? "opacity-75" : "border-l-4 border-l-harvest-600"
                }`}
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityPill severity={al.severity} lang={lang} />
                      <span className="text-xs font-semibold text-earth-600">
                        {getDistrictLabel(al.district, lang)}
                        {al.crop_name ? ` · ${al.crop_name}` : ""}
                      </span>
                      {al.requires_human_verification && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 border border-orange-200 px-2 py-0.5 text-[10px] font-bold text-orange-800">
                          <ShieldAlert className="h-3 w-3" />
                          {lang === "hi" ? "KVK समीक्षा" : "KVK Review"}
                        </span>
                      )}
                      <span className="text-[11px] text-earth-600">
                        {formatDateTime(al.sent_at, lang)}
                      </span>
                    </div>
                    <h3 className="text-base font-bold text-paddy-900">
                      {lang === "hi" ? al.title_hi || al.title_en : al.title_en}
                    </h3>
                    <p className="text-sm text-earth-700 leading-relaxed">
                      {lang === "hi" ? al.message_hi || al.message_en : al.message_en}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    {al.detection_id && (
                      <Link
                        href={`/results/${al.detection_id}`}
                        className="rounded-xl border border-earth-300 bg-white px-3 py-1.5 text-xs font-bold text-paddy-800 hover:bg-earth-100"
                      >
                        {lang === "hi" ? "रिपोर्ट" : "Report"}
                      </Link>
                    )}
                    {!al.is_read && (
                      <button
                        type="button"
                        onClick={() => handleMarkRead(al.id)}
                        className="inline-flex items-center gap-1 rounded-xl bg-sage-100 px-3 py-1.5 text-xs font-bold text-paddy-900 hover:bg-sage-200"
                      >
                        <Check className="h-3.5 w-3.5" />
                        {lang === "hi" ? "पढ़ा गया" : "Mark Read"}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
