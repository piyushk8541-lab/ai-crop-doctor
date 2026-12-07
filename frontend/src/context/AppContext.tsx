"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { translations, type TranslationKey } from "@/lib/i18n";
import type { Language, UserProfile } from "@/lib/types";

interface AppContextValue {
  lang: Language;
  setLang: (next: Language) => void;
  toggleLang: () => void;
  t: (key: TranslationKey) => string;
  district: string;
  setDistrict: (next: string) => void;
  token: string | null;
  user: UserProfile | null;
  setSession: (token: string, user: UserProfile) => void;
  logout: () => void;
  authModalOpen: boolean;
  setAuthModalOpen: (open: boolean) => void;
  unreadAlerts: number;
  refreshUnreadAlerts: () => Promise<void>;
  modelMode: string;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

const STORAGE_LANG = "cropdoctor_lang";
const STORAGE_TOKEN = "cropdoctor_token";
const STORAGE_DISTRICT = "cropdoctor_district";

export function AppProvider({ children }: { children: React.ReactNode }) {
  // Hindi-first default as required by product specification
  const [lang, setLangState] = useState<Language>("hi");
  const [district, setDistrictState] = useState<string>("Patna");
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState<boolean>(false);
  const [unreadAlerts, setUnreadAlerts] = useState<number>(0);
  const [modelMode, setModelMode] = useState<string>("demo");

  const setLang = useCallback((next: Language) => {
    setLangState(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_LANG, next);
      document.documentElement.lang = next;
    }
  }, []);

  const toggleLang = useCallback(() => {
    setLang(lang === "hi" ? "en" : "hi");
  }, [lang, setLang]);

  const setDistrict = useCallback((next: string) => {
    setDistrictState(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_DISTRICT, next);
    }
  }, []);

  const setSession = useCallback((newToken: string, newUser: UserProfile) => {
    setToken(newToken);
    setUser(newUser);
    if (newUser.district) {
      setDistrictState(newUser.district);
    }
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_TOKEN, newToken);
    }
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(STORAGE_TOKEN);
    }
  }, []);

  const refreshUnreadAlerts = useCallback(async () => {
    try {
      const res = await api.getAlerts({ unread_only: false });
      setUnreadAlerts(res.unread_count);
    } catch {
      // ignore transient network check
    }
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const savedLang = window.localStorage.getItem(STORAGE_LANG);
    if (savedLang === "en" || savedLang === "hi") {
      setLangState(savedLang);
      document.documentElement.lang = savedLang;
    }
    const savedDist = window.localStorage.getItem(STORAGE_DISTRICT);
    if (savedDist) {
      setDistrictState(savedDist);
    }
    const savedToken = window.localStorage.getItem(STORAGE_TOKEN);
    if (savedToken) {
      api
        .getMe(savedToken)
        .then((profile) => {
          setToken(savedToken);
          setUser(profile);
        })
        .catch(() => {
          window.localStorage.removeItem(STORAGE_TOKEN);
        });
    }
    refreshUnreadAlerts();
    api
      .getHealth()
      .then((h) => setModelMode(h.model_mode || "demo"))
      .catch(() => {});
  }, [refreshUnreadAlerts]);

  const t = useCallback(
    (key: TranslationKey) => translations[lang][key] ?? translations.en[key],
    [lang]
  );

  return (
    <AppContext.Provider
      value={{
        lang,
        setLang,
        toggleLang,
        t,
        district,
        setDistrict,
        token,
        user,
        setSession,
        logout,
        authModalOpen,
        setAuthModalOpen,
        unreadAlerts,
        refreshUnreadAlerts,
        modelMode,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
