"use client";

import React, { useState } from "react";
import { ShieldCheck, Sprout, X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { BIHAR_DISTRICT_LIST } from "@/lib/i18n";

export function AuthModal() {
  const { authModalOpen, setAuthModalOpen, lang, setSession } = useApp();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [district, setDistrict] = useState("Patna");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!authModalOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await api.login(email, password)
          : await api.register({
              name,
              email,
              password,
              phone: phone || undefined,
              district,
              language: lang,
            });
      setSession(res.access_token, res.user);
      setAuthModalOpen(false);
      setPassword("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPassword: string) => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(demoEmail, demoPassword);
      setSession(res.access_token, res.user);
      setAuthModalOpen(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Demo login unavailable.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
    >
      <div className="relative w-full max-w-md rounded-2xl border border-earth-200 bg-white p-6 shadow-2xl">
        <button
          onClick={() => setAuthModalOpen(false)}
          aria-label="Close"
          className="absolute right-4 top-4 rounded-lg p-1.5 text-earth-600 hover:bg-earth-100"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5 flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-paddy-700 text-white">
            <Sprout className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-paddy-900">
              {mode === "login"
                ? lang === "hi"
                  ? "खाते में लॉग इन करें"
                  : "Sign in to AI Crop Doctor"
                : lang === "hi"
                ? "नया किसान खाता बनाएँ"
                : "Create Farmer Account"}
            </h2>
            <p className="text-xs text-earth-600">
              {lang === "hi"
                ? "आपका फ़ोन नंबर व सटीक लोकेशन सुरक्षित/गोपनीय रहती है"
                : "Phone & exact GPS coordinates are protected for privacy"}
            </p>
          </div>
        </div>

        <div className="mb-4 grid grid-cols-2 rounded-xl bg-earth-100 p-1 text-sm font-semibold">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
            className={`rounded-lg py-2 transition ${
              mode === "login" ? "bg-white text-paddy-800 shadow-sm" : "text-earth-600"
            }`}
          >
            {lang === "hi" ? "लॉग इन" : "Sign In"}
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError(null);
            }}
            className={`rounded-lg py-2 transition ${
              mode === "register" ? "bg-white text-paddy-800 shadow-sm" : "text-earth-600"
            }`}
          >
            {lang === "hi" ? "पंजीकरण" : "Register"}
          </button>
        </div>

        {error && (
          <div className="mb-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-800">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === "register" && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-earth-800">
                {lang === "hi" ? "पूरा नाम" : "Full Name"}
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={lang === "hi" ? "जैसे: सीता देवी" : "e.g., Sita Devi"}
                className="agri-input"
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-earth-800">
              {lang === "hi" ? "ईमेल" : "Email"}
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="farmer@example.in"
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
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="agri-input"
            />
          </div>

          {mode === "register" && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-earth-800">
                  {lang === "hi" ? "बिहार जिला" : "Bihar District"}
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
              <div>
                <label className="mb-1 block text-xs font-semibold text-earth-800">
                  {lang === "hi" ? "फ़ोन (वैकल्पिक)" : "Phone (Optional)"}
                </label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91-98XXXXXXXX"
                  className="agri-input"
                />
              </div>
            </div>
          )}

          <button type="submit" disabled={loading} className="btn-primary w-full mt-2">
            {loading
              ? lang === "hi"
                ? "कृपया प्रतीक्षा करें..."
                : "Please wait..."
              : mode === "login"
              ? lang === "hi"
                ? "लॉग इन करें"
                : "Sign In"
              : lang === "hi"
              ? "खाता बनाएँ"
              : "Create Account"}
          </button>
        </form>

        {mode === "login" && (
          <div className="mt-4 rounded-xl border border-sage-200 bg-sage-50 p-3">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-paddy-800">
              <ShieldCheck className="h-4 w-4" />
              {lang === "hi" ? "त्वरित MVP डेमो लॉग इन" : "Quick MVP Demo Accounts"}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={loading}
                onClick={() => quickLogin("ramesh.bihar@cropdoctor.in", "Kisan@2026")}
                className="rounded-lg border border-earth-300 bg-white px-2.5 py-2 text-xs font-semibold text-paddy-900 hover:bg-earth-100"
              >
                {lang === "hi" ? "किसान (नालंदा)" : "Farmer (Nalanda)"}
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => quickLogin("admin@cropdoctor.in", "AdminCrop@2026")}
                className="rounded-lg border border-paddy-700/30 bg-paddy-700/10 px-2.5 py-2 text-xs font-semibold text-paddy-900 hover:bg-paddy-700/20"
              >
                {lang === "hi" ? "KVK एडमिन" : "KVK Admin"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
