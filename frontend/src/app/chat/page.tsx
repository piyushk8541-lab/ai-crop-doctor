"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  BookOpen,
  ExternalLink,
  Loader2,
  MessageCircle,
  Mic,
  Send,
  ShieldCheck,
  Sprout,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { BIHAR_DISTRICT_LIST, CROP_LIST, formatDateTime } from "@/lib/i18n";
import type { AdvisoryRecord } from "@/lib/types";
import { SafeFormattedText } from "@/components/StatusPill";

const QUICK_PROMPTS = {
  hi: [
    "आलू में पछेती झुलसा के लक्षण और रोकथाम क्या हैं?",
    "धान में झोंका (ब्लास्ट) रोग से कैसे बचें?",
    "गेहूँ में पीला रतुआ और सामान्य पीलेपन में क्या अंतर है?",
    "टमाटर के मरोड़िया (लीफ कर्ल) वायरस का प्रबंधन बताएं",
    "मुजफ्फरपुर में लीची माइट की देखभाल कैसे करें?",
    "बिहार के कृषि विज्ञान केंद्र (KVK) व हेल्पलाइन नंबर",
  ],
  en: [
    "Symptoms and prevention of potato late blight in Bihar?",
    "How to manage rice leaf blast safely?",
    "How to differentiate wheat yellow rust from yellowing?",
    "Can tomato leaf curl virus be cured with fungicide?",
    "Safe pesticide and spray guidelines (DPPQS)",
    "Bihar KVK centers and farmer helpline contacts",
  ],
};

function ChatPageInner() {
  const searchParams = useSearchParams();
  const { lang, district, setDistrict, token } = useApp();

  const [messages, setMessages] = useState<AdvisoryRecord[]>([]);
  const [cropHint, setCropHint] = useState<string>("auto");
  const [chatLang, setChatLang] = useState<"hi" | "en">(lang);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const detectionIdParam = searchParams.get("detection_id");

  useEffect(() => {
    setChatLang(lang);
  }, [lang]);

  useEffect(() => {
    const qParam = searchParams.get("q");
    const cParam = searchParams.get("crop");
    const dParam = searchParams.get("district");
    if (qParam) setInput(qParam);
    if (cParam) setCropHint(cParam);
    if (dParam) setDistrict(dParam);
  }, [searchParams, setDistrict]);

  useEffect(() => {
    api
      .getAdvisoryHistory(15)
      .then((res) => setMessages(res.items))
      .catch(() => {})
      .finally(() => setLoadingHistory(false));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, sending]);

  const sendQuestion = async (questionText: string) => {
    const trimmed = questionText.trim();
    if (!trimmed || sending) return;
    setError(null);
    setSending(true);
    setInput("");
    try {
      const res = await api.askAdvisory(
        {
          question: trimmed,
          language: chatLang,
          crop_hint: cropHint === "auto" ? undefined : cropHint,
          district,
          detection_id: detectionIdParam ? Number(detectionIdParam) : undefined,
        },
        token
      );
      setMessages((prev) => [...prev, res]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not get advisory response.");
      setInput(trimmed);
    } finally {
      setSending(false);
    }
  };

  const handleVoiceInput = () => {
    if (typeof window === "undefined") return;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setError(
        lang === "hi"
          ? "आपका ब्राउज़र वॉइस इनपुट सपोर्ट नहीं करता। कृपया टाइप करें।"
          : "Voice input is not supported in this browser. Please type your question."
      );
      return;
    }
    const recognition = new SpeechRec();
    recognition.lang = chatLang === "hi" ? "hi-IN" : "en-IN";
    recognition.interimResults = false;
    setListening(true);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    recognition.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) setInput(transcript);
      setListening(false);
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);
    recognition.start();
  };

  const suggestions = QUICK_PROMPTS[chatLang];

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-paddy-700">
            {lang === "hi" ? "RAG कृषि सहायक (ICAR सत्यापित)" : "Bilingual RAG Agricultural Assistant"}
          </span>
          <h1 className="mt-0.5 text-2xl font-extrabold text-paddy-900 sm:text-3xl">
            {lang === "hi" ? "AI फसल डॉक्टर चैट" : "AI Crop Doctor Chat"}
          </h1>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          <ShieldCheck className="h-3.5 w-3.5" />
          {lang === "hi" ? "कोई काल्पनिक दवा मात्रा नहीं" : "Zero Hallucinated Dosages"}
        </div>
      </div>

      {/* Context bar */}
      <div className="agri-card grid grid-cols-1 gap-2.5 p-3 sm:grid-cols-3">
        <select
          value={cropHint}
          onChange={(e) => setCropHint(e.target.value)}
          aria-label="Crop context"
          className="agri-input py-2 text-xs sm:text-sm"
        >
          {CROP_LIST.map((c) => (
            <option key={c.code} value={c.code}>
              {lang === "hi" ? `फसल: ${c.hi}` : `Crop: ${c.en}`}
            </option>
          ))}
        </select>

        <select
          value={district}
          onChange={(e) => setDistrict(e.target.value)}
          aria-label="District context"
          className="agri-input py-2 text-xs sm:text-sm"
        >
          {BIHAR_DISTRICT_LIST.map((d) => (
            <option key={d.code} value={d.code}>
              {lang === "hi" ? `जिला: ${d.hi}` : `District: ${d.en}`}
            </option>
          ))}
        </select>

        <div className="grid grid-cols-2 rounded-xl border border-earth-300 bg-earth-100 p-0.5 text-xs font-bold">
          <button
            type="button"
            onClick={() => setChatLang("hi")}
            className={`rounded-lg py-2 transition ${
              chatLang === "hi" ? "bg-paddy-700 text-white" : "text-earth-700"
            }`}
          >
            हिन्दी उत्तर
          </button>
          <button
            type="button"
            onClick={() => setChatLang("en")}
            className={`rounded-lg py-2 transition ${
              chatLang === "en" ? "bg-paddy-700 text-white" : "text-earth-700"
            }`}
          >
            English Reply
          </button>
        </div>
      </div>

      {/* Quick question chips */}
      <div className="flex flex-wrap gap-2">
        {suggestions.map((q) => (
          <button
            key={q}
            type="button"
            disabled={sending}
            onClick={() => sendQuestion(q)}
            className="rounded-full border border-sage-200 bg-sage-50 px-3 py-1.5 text-xs font-semibold text-paddy-900 transition hover:border-paddy-700 hover:bg-sage-100"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat message feed */}
      <div className="agri-card flex min-h-[380px] max-h-[58vh] flex-col overflow-y-auto p-4 sm:p-5 space-y-5 bg-[#FCFBF8]">
        {loadingHistory ? (
          <div className="flex flex-1 items-center justify-center gap-2 text-sm text-earth-600">
            <Loader2 className="h-4 w-4 animate-spin text-paddy-700" />
            {lang === "hi" ? "पिछली बातचीत लोड हो रही है..." : "Loading conversation..."}
          </div>
        ) : messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-sage-100 text-paddy-700">
              <MessageCircle className="h-7 w-7" />
            </div>
            <p className="mt-3 text-base font-bold text-paddy-900">
              {lang === "hi"
                ? "अपनी फसल से जुड़ा कोई भी सवाल पूछें"
                : "Ask any question about Bihar crop health"}
            </p>
            <p className="mt-1 max-w-md text-xs text-earth-600">
              {lang === "hi"
                ? "हिन्दी या अंग्रेजी में लिखें — उत्तर ICAR, RPCAU पूसा, BAU सबौर के सत्यापित दस्तावेज़ों से मिलेंगे।"
                : "Type in Hindi or English — answers are retrieved from verified ICAR, RPCAU Pusa & BAU Sabour sources."}
            </p>
          </div>
        ) : (
          messages.map((msg, idx) => (
            <div key={`${msg.id || idx}-${msg.created_at}`} className="space-y-2.5">
              {/* User bubble */}
              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-paddy-700 px-4 py-2.5 text-sm text-white shadow-sm">
                  <p>{msg.question}</p>
                  <div className="mt-1 text-right text-[10px] text-emerald-100/80">
                    {formatDateTime(msg.created_at, lang)}
                  </div>
                </div>
              </div>

              {/* Assistant bubble */}
              <div className="flex items-start gap-2.5">
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-sage-100 text-paddy-800 border border-sage-200">
                  <Sprout className="h-4 w-4" />
                </div>
                <div className="max-w-[90%] flex-1 rounded-2xl rounded-tl-sm border border-earth-200 bg-white p-4 shadow-sm space-y-3">
                  {msg.dosage_safety_triggered && (
                    <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-harvest-50 px-2.5 py-0.5 text-[11px] font-bold text-harvest-700">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      {lang === "hi" ? "सुरक्षा चेतावनी: लेबल/KVK पुष्टि अनिवार्य" : "Safety Guardrail Active"}
                    </div>
                  )}

                  <SafeFormattedText text={msg.answer} className="text-sm text-earth-800" />

                  {/* Citations */}
                  {msg.sources && msg.sources.length > 0 && (
                    <div className="border-t border-earth-200 pt-2.5">
                      <div className="mb-1.5 flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider text-earth-600">
                        <BookOpen className="h-3 w-3 text-paddy-700" />
                        {lang === "hi" ? "सत्यापित स्रोत" : "Verified Sources"}
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {msg.sources.map((src, si) => (
                          <span
                            key={`${src.doc_id}-${si}`}
                            className="inline-flex items-center gap-1 rounded-lg border border-earth-200 bg-canvas px-2.5 py-1 text-[11px] text-earth-800"
                          >
                            <span className="font-semibold">{src.source}</span>
                            {src.source_url && (
                              <a
                                href={src.source_url}
                                target="_blank"
                                rel="noreferrer"
                                aria-label={src.title}
                                className="text-paddy-700 hover:underline"
                              >
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Follow-up suggestions */}
                  {msg.follow_up_questions && msg.follow_up_questions.length > 0 && idx === messages.length - 1 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {msg.follow_up_questions.map((fq) => (
                        <button
                          key={fq}
                          type="button"
                          onClick={() => sendQuestion(fq)}
                          className="rounded-full border border-earth-300 bg-earth-100/70 px-2.5 py-1 text-[11px] font-medium text-paddy-900 hover:bg-sage-100"
                        >
                          + {fq}
                        </button>
                      ))}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-earth-600">
                    <span>
                      {msg.llm_mode === "verified_local_rag"
                        ? lang === "hi"
                          ? "FAISS सत्यापित स्थानीय RAG"
                          : "FAISS Verified Local RAG"
                        : msg.llm_mode}
                    </span>
                    <span>
                      {lang === "hi" ? "मिलान विश्वास" : "Match"}: {Math.round(msg.confidence * 100)}%
                    </span>
                  </div>
                </div>
              </div>
            </div>
          ))
        )}

        {sending && (
          <div className="flex items-center gap-2 text-xs font-semibold text-paddy-800">
            <Loader2 className="h-4 w-4 animate-spin" />
            {lang === "hi"
              ? "ICAR ज्ञानकोष से सत्यापित उत्तर खोजा जा रहा है..."
              : "Searching verified ICAR knowledge base..."}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-800">
          {error}
        </div>
      )}

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(input);
        }}
        className="agri-card flex items-center gap-2 p-2.5"
      >
        <button
          type="button"
          onClick={handleVoiceInput}
          title={lang === "hi" ? "बोलकर पूछें" : "Voice input"}
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition ${
            listening
              ? "border-red-400 bg-red-50 text-red-600 animate-pulse"
              : "border-earth-200 bg-canvas text-earth-700 hover:bg-earth-100"
          }`}
        >
          <Mic className="h-5 w-5" />
        </button>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            chatLang === "hi"
              ? "अपना सवाल लिखें (जैसे: आलू में पछेती झुलसा का बचाव)..."
              : "Ask in English or Hindi (e.g., Potato late blight prevention)..."
          }
          className="flex-1 bg-transparent px-2 py-2 text-sm sm:text-base text-earth-800 placeholder:text-earth-600/60 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="btn-primary h-11 px-4 py-2 text-sm"
        >
          <Send className="h-4 w-4" />
          <span className="hidden sm:inline">{lang === "hi" ? "भेजें" : "Send"}</span>
        </button>
      </form>
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-[40vh] items-center justify-center text-sm text-earth-600">
          Loading...
        </div>
      }
    >
      <ChatPageInner />
    </Suspense>
  );
}
