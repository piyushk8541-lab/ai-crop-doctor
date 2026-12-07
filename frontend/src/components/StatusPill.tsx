"use client";

import React from "react";
import { getSeverityMeta, getVerificationMeta } from "@/lib/i18n";
import type { Language } from "@/lib/types";

export function SeverityPill({ severity, lang }: { severity: string; lang: Language }) {
  const meta = getSeverityMeta(severity, lang);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${meta.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${meta.barColor}`} />
      {meta.label}
    </span>
  );
}

export function VerificationPill({ status, lang }: { status: string; lang: Language }) {
  const meta = getVerificationMeta(status, lang);
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.classes}`}
    >
      {meta.label}
    </span>
  );
}

export function ModelModeBadge({ modelMode, lang }: { modelMode: string; lang: Language }) {
  const isDemo = modelMode === "demo";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
        isDemo
          ? "bg-harvest-50 text-harvest-700 border-amber-300"
          : "bg-paddy-50 text-paddy-800 border-emerald-300"
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${isDemo ? "bg-harvest-500" : "bg-paddy-600"}`} />
      {isDemo
        ? lang === "hi"
          ? "डेमो मॉडल"
          : "Demo Mode"
        : lang === "hi"
        ? `प्रशिक्षित (${modelMode.replace("trained_", "")})`
        : `Trained (${modelMode.replace("trained_", "")})`}
    </span>
  );
}

/**
 * Safely renders simple `**bold**` and `_italic_` formatting from RAG text as React nodes.
 * Avoids `dangerouslySetInnerHTML` completely to eliminate XSS risk.
 */
export function SafeFormattedText({ text, className = "" }: { text: string; className?: string }) {
  const lines = text.split("\n");
  return (
    <div className={`space-y-1.5 advisory-text ${className}`}>
      {lines.map((line, lineIdx) => {
        if (!line.trim()) return <div key={lineIdx} className="h-1" />;
        const tokens = line.split(/(\*\*[^*]+\*\*|_[^_]+_)/g);
        return (
          <p key={lineIdx} className="leading-relaxed">
            {tokens.map((tok, i) => {
              if (tok.startsWith("**") && tok.endsWith("**") && tok.length > 4) {
                return (
                  <strong key={i} className="font-semibold text-paddy-900">
                    {tok.slice(2, -2)}
                  </strong>
                );
              }
              if (tok.startsWith("_") && tok.endsWith("_") && tok.length > 2) {
                return (
                  <em key={i} className="text-earth-600 italic text-[0.94em]">
                    {tok.slice(1, -1)}
                  </em>
                );
              }
              return <React.Fragment key={i}>{tok}</React.Fragment>;
            })}
          </p>
        );
      })}
    </div>
  );
}
