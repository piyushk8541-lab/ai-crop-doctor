"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  Camera,
  CloudSun,
  FileCheck2,
  History,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageCircle,
  Phone,
  Shield,
  User,
  X,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { AuthModal } from "./AuthModal";
import { ModelModeBadge } from "./StatusPill";

function BrandMark() {
  return (
    <svg
      width="34"
      height="34"
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect width="36" height="36" rx="10" fill="#1B4D2E" />
      <path
        d="M11 24.5C11 16.8 16.5 11.2 25.5 10.5C24.8 19.2 19.5 25.2 11.8 25.2"
        stroke="#ECFDF3"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M10.5 25.5L19.5 16.5"
        stroke="#FBBF24"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <circle cx="23.5" cy="23.5" r="3" fill="#F59E0B" />
    </svg>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { lang, setLang, t, user, logout, setAuthModalOpen, unreadAlerts, modelMode } = useApp();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const navItems = [
    { href: "/", label: t("navHome"), icon: Home },
    { href: "/dashboard", label: t("navDashboard"), icon: LayoutDashboard },
    { href: "/upload", label: t("navUpload"), icon: Camera },
    { href: "/results", label: t("navResults"), icon: FileCheck2 },
    { href: "/chat", label: t("navChat"), icon: MessageCircle },
    { href: "/history", label: t("navHistory"), icon: History },
    { href: "/weather", label: t("navWeather"), icon: CloudSun, badge: unreadAlerts },
    { href: "/admin", label: t("navAdmin"), icon: Shield },
  ];

  const mobileTabs = [
    { href: "/", label: t("navHome"), icon: Home },
    { href: "/upload", label: t("navUpload"), icon: Camera, primary: true },
    { href: "/chat", label: t("navChat"), icon: MessageCircle },
    { href: "/weather", label: lang === "hi" ? "अलर्ट" : "Alerts", icon: Bell, badge: unreadAlerts },
    { href: "/history", label: t("navHistory"), icon: History },
  ];

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      {/* Subtle top helpline & mode strip (desktop/tablet) */}
      <div className="no-print hidden border-b border-paddy-900/15 bg-paddy-800 text-xs text-emerald-50 sm:block">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-1.5 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <Phone className="h-3.5 w-3.5 text-amber-300" />
              {t("helplineShort")} ({lang === "hi" ? "टोल-फ्री" : "Toll-Free"})
            </span>
            <span className="text-emerald-300/60">|</span>
            <span className="text-emerald-100/90">
              {lang === "hi" ? "लक्षित क्षेत्र: बिहार (ICAR · RPCAU · BAU)" : "Target Region: Bihar (ICAR · RPCAU · BAU)"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-white/10 px-2 py-0.5 text-[11px] font-medium text-amber-200">
              {modelMode === "demo" ? t("demoBadge") : t("trainedBadge")}
            </span>
          </div>
        </div>
      </div>

      {/* Main sticky header */}
      <header className="no-print sticky top-0 z-40 border-b border-earth-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5 shrink-0">
            <BrandMark />
            <div className="leading-tight">
              <div className="text-base font-extrabold tracking-tight text-paddy-900">
                {t("brandName")}
              </div>
              <div className="text-[11px] font-medium text-earth-600">{t("brandSub")}</div>
            </div>
          </Link>

          {/* Desktop nav */}
          <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary navigation">
            {navItems.map((item) => {
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`relative inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold transition ${
                    active
                      ? "bg-sage-100 text-paddy-800"
                      : "text-earth-800 hover:bg-earth-100 hover:text-paddy-900"
                  }`}
                >
                  <item.icon className="h-4 w-4" />
                  <span>{item.label}</span>
                  {item.badge ? (
                    <span className="ml-0.5 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-harvest-600 px-1 text-[10px] font-bold text-white">
                      {item.badge > 9 ? "9+" : item.badge}
                    </span>
                  ) : null}
                </Link>
              );
            })}
          </nav>

          {/* Controls: Hindi/EN Toggle + Auth + Mobile Menu */}
          <div className="flex items-center gap-2">
            <div
              className="inline-flex items-center rounded-full border border-earth-300 bg-earth-100 p-0.5 text-xs font-bold"
              role="group"
              aria-label="Language switch"
            >
              <button
                type="button"
                onClick={() => setLang("hi")}
                className={`rounded-full px-2.5 py-1 transition ${
                  lang === "hi"
                    ? "bg-paddy-700 text-white shadow-sm"
                    : "text-earth-600 hover:text-earth-800"
                }`}
              >
                हिन्दी
              </button>
              <button
                type="button"
                onClick={() => setLang("en")}
                className={`rounded-full px-2.5 py-1 transition ${
                  lang === "en"
                    ? "bg-paddy-700 text-white shadow-sm"
                    : "text-earth-600 hover:text-earth-800"
                }`}
              >
                EN
              </button>
            </div>

            {user ? (
              <div className="hidden items-center gap-2 sm:flex">
                <div className="flex items-center gap-1.5 rounded-xl border border-sage-200 bg-sage-50 px-2.5 py-1.5 text-xs font-semibold text-paddy-900">
                  <User className="h-3.5 w-3.5 text-paddy-700" />
                  <span className="max-w-[110px] truncate">{user.name.split(" ")[0]}</span>
                  {user.role === "admin" && (
                    <span className="rounded bg-paddy-700 px-1 py-0.2 text-[9px] uppercase text-white">
                      KVK
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={logout}
                  title={t("signOut")}
                  className="rounded-xl border border-earth-200 p-2 text-earth-600 hover:bg-earth-100 hover:text-red-700"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="hidden items-center gap-1.5 rounded-xl border border-paddy-700/25 bg-paddy-50 px-3 py-2 text-xs font-bold text-paddy-800 hover:bg-sage-100 sm:inline-flex"
              >
                <User className="h-3.5 w-3.5" />
                {t("signIn")}
              </button>
            )}

            <button
              type="button"
              onClick={() => setDrawerOpen((v) => !v)}
              aria-label="Toggle menu"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-earth-200 text-earth-800 hover:bg-earth-100 lg:hidden"
            >
              {drawerOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Tablet/mobile slide drawer for secondary pages */}
        {drawerOpen && (
          <div className="border-t border-earth-200 bg-white px-4 py-3 shadow-lg lg:hidden">
            <div className="mb-2 flex items-center justify-between">
              <ModelModeBadge modelMode={modelMode} lang={lang} />
              <span className="text-[11px] font-medium text-earth-600">1800-180-1551</span>
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {navItems.map((item) => {
                const active = isActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setDrawerOpen(false)}
                    className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold ${
                      active ? "bg-sage-100 text-paddy-800" : "text-earth-800 hover:bg-earth-100"
                    }`}
                  >
                    <item.icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </Link>
                );
              })}
            </div>
            <div className="mt-3 border-t border-earth-200 pt-3">
              {user ? (
                <div className="flex items-center justify-between text-sm">
                  <div>
                    <div className="font-semibold text-paddy-900">{user.name}</div>
                    <div className="text-xs text-earth-600">
                      {user.district}, Bihar · {user.role}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setDrawerOpen(false);
                    }}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    {t("signOut")}
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setDrawerOpen(false);
                    setAuthModalOpen(true);
                  }}
                  className="btn-primary w-full py-2.5 text-sm"
                >
                  {t("signIn")}
                </button>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Main page body */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 pb-24 pt-5 sm:px-6 lg:pb-12 lg:pt-7">
        {children}
      </main>

      {/* Clean grounded footer */}
      <footer className="no-print mb-16 border-t border-earth-200 bg-white lg:mb-0">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-xs font-semibold text-paddy-900">
                {t("brandName")} · {lang === "hi" ? "बिहार AgriTech MVP" : "Bihar AgriTech MVP"}
              </p>
              <p className="mt-0.5 text-xs text-earth-600">{t("footerNote")}</p>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-earth-600">
              <a
                href="/api/docs"
                target="_blank"
                rel="noreferrer"
                className="underline decoration-earth-300 underline-offset-2 hover:text-paddy-700"
              >
                {lang === "hi" ? "API दस्तावेज़ (OpenAPI)" : "API Docs (Swagger)"}
              </a>
              <span>·</span>
              <Link href="/admin" className="hover:text-paddy-700">
                {t("navAdmin")}
              </Link>
              <span>·</span>
              <span className="font-semibold text-paddy-800">KCC: 1800-180-1551</span>
            </div>
          </div>
          <p className="mt-3 rounded-xl bg-earth-100 px-3 py-2 text-[11px] text-earth-600">
            {t("disclaimerBar")}
          </p>
        </div>
      </footer>

      {/* Fixed Mobile Bottom Navigation Bar (rural smartphone ergonomics) */}
      <nav
        className="no-print fixed bottom-0 left-0 right-0 z-40 border-t border-earth-200 bg-white/95 backdrop-blur lg:hidden"
        aria-label="Mobile quick navigation"
      >
        <div className="mx-auto grid max-w-lg grid-cols-5 items-center px-1 py-1.5">
          {mobileTabs.map((tab) => {
            const active = isActive(tab.href);
            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={`relative flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-[11px] font-semibold transition ${
                  tab.primary
                    ? "bg-paddy-700 text-white shadow-sm"
                    : active
                    ? "text-paddy-700"
                    : "text-earth-600"
                }`}
              >
                <tab.icon className="h-5 w-5" />
                <span className="truncate max-w-full">{tab.label}</span>
                {tab.badge ? (
                  <span className="absolute right-2 top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-harvest-600 px-1 text-[9px] font-bold text-white">
                    {tab.badge > 9 ? "9+" : tab.badge}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </div>
      </nav>

      <AuthModal />
    </div>
  );
}
