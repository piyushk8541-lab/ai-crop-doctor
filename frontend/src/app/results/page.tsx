"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Camera, History, Loader2 } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import type { DetectionRecord } from "@/lib/types";
import { DiseaseResultView } from "@/components/DiseaseResultView";

export default function LatestResultsPage() {
  const { lang } = useApp();
  const [record, setRecord] = useState<DetectionRecord | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getDetectionHistory({ limit: 1 })
      .then((res) => setRecord(res.items[0] || null))
      .catch(() => setRecord(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center gap-2 text-earth-600">
        <Loader2 className="h-5 w-5 animate-spin text-paddy-700" />
        {lang === "hi" ? "नवीनतम परिणाम लोड हो रहा है..." : "Loading latest result..."}
      </div>
    );
  }

  if (!record) {
    return (
      <div className="agri-card mx-auto max-w-xl p-10 text-center">
        <h1 className="text-xl font-bold text-paddy-900">
          {lang === "hi" ? "अभी कोई फसल जाँच परिणाम नहीं है" : "No screening results yet"}
        </h1>
        <p className="mt-2 text-sm text-earth-600">
          {lang === "hi"
            ? "पहली प्रारंभिक रोग जाँच देखने के लिए फसल की पत्ती की फ़ोटो अपलोड करें।"
            : "Upload a crop leaf photo to see preliminary screening results and ICAR guidance."}
        </p>
        <Link href="/upload" className="btn-primary mt-5">
          <Camera className="h-4 w-4" />
          {lang === "hi" ? "फ़ोटो अपलोड करें" : "Upload Photo"}
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
          {lang === "hi" ? "नवीनतम रोग जाँच रिपोर्ट" : "Latest Screening Report"}
        </span>
        <Link href="/history" className="inline-flex items-center gap-1.5 text-xs font-bold text-paddy-700 hover:underline">
          <History className="h-3.5 w-3.5" />
          {lang === "hi" ? "पिछले सभी रिकॉर्ड देखें" : "Browse all past records"}
        </Link>
      </div>
      <DiseaseResultView record={record} />
    </div>
  );
}
