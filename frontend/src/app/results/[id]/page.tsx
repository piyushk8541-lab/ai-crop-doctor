"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import type { DetectionRecord } from "@/lib/types";
import { DiseaseResultView } from "@/components/DiseaseResultView";

export default function DetectionDetailPage() {
  const params = useParams<{ id: string }>();
  const { lang } = useApp();
  const [record, setRecord] = useState<DetectionRecord | null>(null);
  const [advisoryText, setAdvisoryText] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const id = params?.id;
    if (!id) return;
    setLoading(true);
    api
      .getDetectionById(id)
      .then((rec) => {
        setRecord(rec);
        if (typeof window !== "undefined") {
          const cached = window.sessionStorage.getItem(`advisory_${rec.id}`);
          if (cached) setAdvisoryText(cached);
        }
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Record not found."))
      .finally(() => setLoading(false));
  }, [params?.id]);

  if (loading) {
    return (
      <div className="flex min-h-[45vh] items-center justify-center gap-2 text-earth-600">
        <Loader2 className="h-5 w-5 animate-spin text-paddy-700" />
        {lang === "hi" ? "रिपोर्ट लोड हो रही है..." : "Loading report..."}
      </div>
    );
  }

  if (error || !record) {
    return (
      <div className="agri-card mx-auto max-w-lg p-8 text-center">
        <p className="font-bold text-red-700">{error || "Not found"}</p>
        <Link href="/history" className="btn-secondary mt-4">
          <ArrowLeft className="h-4 w-4" />
          {lang === "hi" ? "इतिहास पर लौटें" : "Back to History"}
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="no-print flex items-center justify-between">
        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-paddy-800 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          {lang === "hi" ? "जाँच इतिहास" : "Detection History"}
        </Link>
        <span className="text-xs font-medium text-earth-600">
          {lang === "hi" ? `रिपोर्ट #${record.id}` : `Report #${record.id}`}
        </span>
      </div>
      <DiseaseResultView record={record} advisoryText={advisoryText} />
    </div>
  );
}
