"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  CheckCircle2,
  Cpu,
  Flag,
  Loader2,
  Lock,
  Plus,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { formatDateTime, getCropLabel, getDistrictLabel } from "@/lib/i18n";
import type { AdminOverview, KnowledgeDocument } from "@/lib/types";
import { ModelModeBadge, SeverityPill, VerificationPill } from "@/components/StatusPill";

export default function AdminDashboardPage() {
  const { lang, user, token, setSession } = useApp();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [docs, setDocs] = useState<KnowledgeDocument[]>([]);
  const [activeTab, setActiveTab] = useState<"queue" | "knowledge" | "system">("queue");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notesById, setNotesById] = useState<Record<number, string>>({});
  const [actionBusy, setActionBusy] = useState<number | null>(null);

  // Admin quick login
  const [email, setEmail] = useState("admin@cropdoctor.in");
  const [password, setPassword] = useState("AdminCrop@2026");

  // New KB doc form
  const [newCrop, setNewCrop] = useState("Lentil");
  const [newCropHi, setNewCropHi] = useState("मसूर");
  const [newTitleEn, setNewTitleEn] = useState("");
  const [newTitleHi, setNewTitleHi] = useState("");
  const [newSource, setNewSource] = useState("ICAR / BAU Sabour, Bhagalpur");
  const [newSourceUrl, setNewSourceUrl] = useState("https://bausabour.ac.in/");
  const [newKeywords, setNewKeywords] = useState("");
  const [newContentEn, setNewContentEn] = useState("");
  const [newContentHi, setNewContentHi] = useState("");
  const [savingDoc, setSavingDoc] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const isAdmin = Boolean(user && (user.role === "admin" || user.role === "agronomist"));

  const loadAdminData = useCallback(async () => {
    if (!token || !isAdmin) return;
    setLoading(true);
    setError(null);
    try {
      const [ov, kb] = await Promise.all([
        api.getAdminOverview(token),
        api.getKnowledgeDocs(token),
      ]);
      setOverview(ov);
      setDocs(kb);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load admin console.");
    } finally {
      setLoading(false);
    }
  }, [token, isAdmin]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  const handleAdminLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setSession(res.access_token, res.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (id: number, status: "verified" | "flagged") => {
    if (!token) return;
    setActionBusy(id);
    setError(null);
    try {
      await api.verifyDetection(
        id,
        {
          verification_status: status,
          verification_notes:
            notesById[id]?.trim() ||
            (status === "verified"
              ? "Verified by KVK agronomist against ICAR field guide."
              : "Flagged for field sample inspection."),
        },
        token
      );
      setSuccessMsg(
        status === "verified"
          ? lang === "hi"
            ? `रिकॉर्ड #${id} सत्यापित किया गया।`
            : `Record #${id} marked as verified.`
          : lang === "hi"
          ? `रिकॉर्ड #${id} चिन्हित (flagged) किया गया।`
          : `Record #${id} flagged.`
      );
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed.");
    } finally {
      setActionBusy(null);
    }
  };

  const handleAddKnowledge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingDoc(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await api.addKnowledgeDoc(
        {
          crop: newCrop,
          crop_hi: newCropHi,
          title_en: newTitleEn,
          title_hi: newTitleHi || newTitleEn,
          source: newSource,
          source_url: newSourceUrl,
          keywords: newKeywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          content_en: newContentEn,
          content_hi: newContentHi,
        },
        token
      );
      setNewTitleEn("");
      setNewTitleHi("");
      setNewKeywords("");
      setNewContentEn("");
      setNewContentHi("");
      setSuccessMsg(
        lang === "hi"
          ? "नया सत्यापित दस्तावेज़ जोड़ा गया और FAISS वेक्टर इंडेक्स पुनः तैयार हुआ!"
          : "Document ingested and FAISS vector index rebuilt!"
      );
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to ingest document.");
    } finally {
      setSavingDoc(false);
    }
  };

  const handleDeleteDoc = async (docId: number) => {
    if (!token) return;
    try {
      await api.deleteKnowledgeDoc(docId, token);
      await loadAdminData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete document.");
    }
  };

  if (!isAdmin) {
    return (
      <div className="mx-auto max-w-md py-6">
        <div className="agri-card p-6 sm:p-8 space-y-5">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-paddy-700 text-white">
              <Lock className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-paddy-900">
                {lang === "hi" ? "KVK / एडमिन डैशबोर्ड" : "KVK / Admin Console"}
              </h1>
              <p className="text-xs text-earth-600">
                {lang === "hi"
                  ? "उच्च-जोखिम रोग सत्यापन व ICAR ज्ञानकोष प्रबंधन हेतु सुरक्षित लॉग इन"
                  : "Role-protected access for human verification & RAG knowledge management"}
              </p>
            </div>
          </div>

          {user && !isAdmin && (
            <div className="rounded-xl border border-amber-300 bg-harvest-50 p-3 text-xs text-harvest-700">
              {lang === "hi"
                ? `आप अभी किसान खाते (${user.email}) से लॉग इन हैं। कृपया एडमिन खाते से लॉग इन करें।`
                : `Currently signed in as farmer (${user.email}). Sign in with an admin/agronomist account.`}
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              {error}
            </div>
          )}

          <form onSubmit={handleAdminLogin} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-earth-800">
                {lang === "hi" ? "एडमिन ईमेल" : "Admin Email"}
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="agri-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-earth-800">
                {lang === "hi" ? "पासवर्ड" : "Password"}
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="agri-input"
              />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {lang === "hi" ? "एडमिन लॉग इन करें" : "Sign In as KVK Admin"}
            </button>
          </form>

          <p className="rounded-xl bg-sage-50 border border-sage-200 p-3 text-[11px] text-earth-700">
            <strong>{lang === "hi" ? "MVP मूल्यांकन नोट:" : "MVP Demo Note:"}</strong>{" "}
            {lang === "hi"
              ? "डेमो एडमिन विवरण पहले से भरे हैं (`.env` से कॉन्फ़िगर किया जाता है)। प्रोडक्शन में `SEED_DEMO_DATA=false` और मजबूत पासवर्ड उपयोग करें।"
              : "Seeded demo admin credentials are prefilled via environment config. Disable `SEED_DEMO_DATA` and rotate passwords before production."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
            {lang === "hi" ? "मानव-सत्यापन व ज्ञानकोष प्रबंधन" : "Human-in-the-Loop & RAG Admin"}
          </span>
          <h1 className="mt-0.5 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
            {lang === "hi" ? "KVK एडमिन डैशबोर्ड" : "Admin & Agronomist Dashboard"}
          </h1>
        </div>
        {overview && <ModelModeBadge modelMode={overview.model_status.model_mode} lang={lang} />}
      </div>

      {/* Stats */}
      {overview && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { labelHi: "समीक्षा लंबित", labelEn: "Pending Review", val: overview.stats.pending_verifications, color: "text-orange-700" },
            { labelHi: "सत्यापित जाँच", labelEn: "Verified Scans", val: overview.stats.verified_scans, color: "text-emerald-700" },
            { labelHi: "ICAR दस्तावेज़", labelEn: "RAG Docs", val: overview.stats.knowledge_documents, color: "text-paddy-800" },
            { labelHi: "पंजीकृत उपयोगकर्ता", labelEn: "Registered Users", val: overview.stats.total_users, color: "text-paddy-900" },
          ].map((s) => (
            <div key={s.labelEn} className="agri-card p-4">
              <div className="text-xs font-semibold text-earth-600">
                {lang === "hi" ? s.labelHi : s.labelEn}
              </div>
              <div className={`mt-1 text-2xl font-extrabold ${s.color}`}>{s.val}</div>
            </div>
          ))}
        </div>
      )}

      {successMsg && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-900">
          {successMsg}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-800">
          {error}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-earth-200 pb-3">
        {[
          { id: "queue", icon: ShieldCheck, hi: `समीक्षा कतार (${overview?.pending_queue.length ?? 0})`, en: `Review Queue (${overview?.pending_queue.length ?? 0})` },
          { id: "knowledge", icon: BookOpen, hi: `ज्ञानकोष (${docs.length})`, en: `Knowledge Base (${docs.length})` },
          { id: "system", icon: Cpu, hi: "मॉडल व सिस्टम स्थिति", en: "Model & System" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id as "queue" | "knowledge" | "system")}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-bold transition ${
              activeTab === tab.id
                ? "bg-paddy-700 text-white"
                : "border border-earth-200 bg-white text-earth-800 hover:bg-earth-100"
            }`}
          >
            <tab.icon className="h-4 w-4" />
            {lang === "hi" ? tab.hi : tab.en}
          </button>
        ))}
      </div>

      {/* Tab 1: Pending Human Verification Queue */}
      {activeTab === "queue" && (
        <div className="space-y-4">
          {overview?.pending_queue.length === 0 ? (
            <div className="agri-card p-10 text-center text-sm text-earth-600">
              {lang === "hi"
                ? "सभी उच्च-जोखिम मामले सत्यापित हो चुके हैं!"
                : "No pending high-impact cases waiting for verification."}
            </div>
          ) : (
            overview?.pending_queue.map((rec) => (
              <div key={rec.id} className="agri-card grid grid-cols-1 gap-4 p-4 sm:grid-cols-12">
                <Link href={`/results/${rec.id}`} className="sm:col-span-3">
                  <img
                    src={rec.image_url}
                    alt={rec.disease_name}
                    className="h-36 w-full rounded-xl object-cover bg-earth-100"
                  />
                </Link>
                <div className="sm:col-span-9 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityPill severity={rec.severity} lang={lang} />
                      <VerificationPill status={rec.verification_status} lang={lang} />
                      <span className="text-xs font-semibold text-earth-600">
                        #{rec.id} · {getCropLabel(rec.crop_name, lang)} · {getDistrictLabel(rec.district, lang)}
                      </span>
                    </div>
                    <span className="text-xs text-earth-600">{formatDateTime(rec.detected_at, lang)}</span>
                  </div>
                  <div>
                    <Link href={`/results/${rec.id}`} className="text-base font-extrabold text-paddy-900 hover:underline">
                      {lang === "hi" ? rec.disease_name_hi || rec.disease_name : rec.disease_name}
                    </Link>
                    <span className="ml-2 text-xs font-bold text-paddy-700">
                      ({Math.round(rec.confidence * 100)}% {lang === "hi" ? "विश्वास" : "conf."})
                    </span>
                  </div>
                  <input
                    type="text"
                    value={notesById[rec.id] || ""}
                    onChange={(e) => setNotesById((p) => ({ ...p, [rec.id]: e.target.value }))}
                    placeholder={
                      lang === "hi"
                        ? "विशेषज्ञ टिप्पणी लिखें (वैकल्पिक)..."
                        : "Add agronomist verification notes (optional)..."
                    }
                    className="agri-input py-2 text-sm"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={actionBusy === rec.id}
                      onClick={() => handleVerify(rec.id, "verified")}
                      className="btn-primary py-2 text-xs"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      {lang === "hi" ? "सत्यापित करें (Approve)" : "Approve & Verify"}
                    </button>
                    <button
                      type="button"
                      disabled={actionBusy === rec.id}
                      onClick={() => handleVerify(rec.id, "flagged")}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-red-50 px-3.5 py-2 text-xs font-bold text-red-800 hover:bg-red-100"
                    >
                      <Flag className="h-3.5 w-3.5" />
                      {lang === "hi" ? "खेत जाँच हेतु चिन्हित करें" : "Flag for Field Check"}
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Tab 2: Knowledge Base Manager */}
      {activeTab === "knowledge" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <form onSubmit={handleAddKnowledge} className="agri-card p-5 space-y-3 lg:col-span-5 h-fit">
            <h2 className="flex items-center gap-2 text-base font-bold text-paddy-900">
              <Plus className="h-4 w-4 text-paddy-700" />
              {lang === "hi" ? "नया सत्यापित दस्तावेज़ जोड़ें (FAISS)" : "Ingest Verified Publication"}
            </h2>
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                value={newCrop}
                onChange={(e) => setNewCrop(e.target.value)}
                placeholder="Crop (English)"
                className="agri-input py-2 text-sm"
              />
              <input
                value={newCropHi}
                onChange={(e) => setNewCropHi(e.target.value)}
                placeholder="फसल (हिन्दी)"
                className="agri-input py-2 text-sm"
              />
            </div>
            <input
              required
              minLength={4}
              value={newTitleEn}
              onChange={(e) => setNewTitleEn(e.target.value)}
              placeholder="Title (English)"
              className="agri-input py-2 text-sm"
            />
            <input
              value={newTitleHi}
              onChange={(e) => setNewTitleHi(e.target.value)}
              placeholder="शीर्षक (हिन्दी)"
              className="agri-input py-2 text-sm"
            />
            <input
              required
              value={newSource}
              onChange={(e) => setNewSource(e.target.value)}
              placeholder="Verified Source (e.g. ICAR / RPCAU Pusa)"
              className="agri-input py-2 text-sm"
            />
            <input
              value={newSourceUrl}
              onChange={(e) => setNewSourceUrl(e.target.value)}
              placeholder="Source URL (optional)"
              className="agri-input py-2 text-sm"
            />
            <input
              value={newKeywords}
              onChange={(e) => setNewKeywords(e.target.value)}
              placeholder="Keywords (comma separated: masoor, मसूर, wilt)"
              className="agri-input py-2 text-sm"
            />
            <textarea
              required
              minLength={20}
              rows={3}
              value={newContentEn}
              onChange={(e) => setNewContentEn(e.target.value)}
              placeholder="Verified content in English (symptoms, cultural management, prevention)..."
              className="agri-input text-sm"
            />
            <textarea
              required
              minLength={10}
              rows={3}
              value={newContentHi}
              onChange={(e) => setNewContentHi(e.target.value)}
              placeholder="हिन्दी में सत्यापित जानकारी..."
              className="agri-input text-sm"
            />
            <button type="submit" disabled={savingDoc} className="btn-primary w-full py-2.5 text-sm">
              {savingDoc ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              {lang === "hi" ? "जोड़ें व RAG री-इंडेक्स करें" : "Ingest & Rebuild FAISS"}
            </button>
          </form>

          <div className="space-y-3 lg:col-span-7">
            {docs.map((doc) => (
              <div key={doc.id} className="agri-card p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="inline-block rounded-full bg-sage-100 px-2 py-0.5 text-[10px] font-bold text-paddy-800">
                      {lang === "hi" ? doc.crop_hi || doc.crop : doc.crop} · {doc.source_type}
                    </span>
                    <h3 className="mt-1 text-sm font-bold text-paddy-900">
                      {lang === "hi" ? doc.title_hi || doc.title_en : doc.title_en}
                    </h3>
                    <p className="text-xs text-earth-600">{doc.source}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteDoc(doc.id)}
                    aria-label="Delete document"
                    className="rounded-lg p-1.5 text-earth-600 hover:bg-red-50 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <p className="mt-2 text-xs text-earth-700 line-clamp-2">
                  {lang === "hi" ? doc.content_hi : doc.content_en}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab 3: System & ML Diagnostics */}
      {activeTab === "system" && overview && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="agri-card p-5 space-y-2.5 text-sm">
            <h2 className="text-base font-bold text-paddy-900">
              {lang === "hi" ? "कंप्यूटर विज़न मॉडल स्थिति" : "Computer Vision Model Status"}
            </h2>
            <InfoRow k="Model Mode" v={overview.model_status.model_mode} />
            <InfoRow k="Version" v={overview.model_status.model_version} />
            <InfoRow k="Configured Backbone" v={overview.model_status.backbone} />
            <InfoRow k="Trained Checkpoint Loaded" v={overview.model_status.trained_checkpoint_loaded ? "Yes" : "No (Demo Mode)"} />
            <InfoRow k="PyTorch Available" v={overview.model_status.torch_available ? "Yes" : "No (OpenCV/sklearn active)"} />
            <InfoRow k="Catalog Classes" v={String(overview.model_status.num_catalog_classes)} />
            <InfoRow k="Unknown Rejection Threshold" v={`${Math.round(overview.model_status.confidence_threshold * 100)}%`} />
          </div>

          <div className="agri-card p-5 space-y-2.5 text-sm">
            <h2 className="text-base font-bold text-paddy-900">
              {lang === "hi" ? "RAG व LangGraph स्थिति" : "RAG & Vector Engine Status"}
            </h2>
            <InfoRow k="Indexed Documents" v={String(overview.rag_status.documents_indexed)} />
            <InfoRow k="Indexed Chunks" v={String(overview.rag_status.chunks_indexed)} />
            <InfoRow k="Vector Search Engine" v={overview.rag_status.vector_backend} />
            <InfoRow k="Embedding Backend" v={overview.rag_status.embedding_backend} />
            <InfoRow k="LLM Mode" v={overview.rag_status.llm_mode} />
            <div className="mt-3 rounded-xl bg-earth-100 p-3 font-mono text-[11px] text-earth-800">
              python training/train.py --data-dir data/raw/plantvillage --backbone resnet50 --epochs 30
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function InfoRow({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between border-b border-earth-100 py-1.5 text-xs sm:text-sm">
      <span className="text-earth-600">{k}</span>
      <span className="font-bold text-paddy-900">{v}</span>
    </div>
  );
}
