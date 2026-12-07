import type { Language } from "./types";

export const BIHAR_DISTRICT_LIST = [
  { code: "Patna", en: "Patna", hi: "पटना" },
  { code: "Nalanda", en: "Nalanda", hi: "नालंदा" },
  { code: "Muzaffarpur", en: "Muzaffarpur", hi: "मुजफ्फरपुर" },
  { code: "Samastipur", en: "Samastipur", hi: "समस्तीपुर" },
  { code: "Bhagalpur", en: "Bhagalpur", hi: "भागलपुर" },
  { code: "Gaya", en: "Gaya", hi: "गया" },
  { code: "Purnia", en: "Purnia", hi: "पूर्णिया" },
  { code: "Darbhanga", en: "Darbhanga", hi: "दरभंगा" },
  { code: "Vaishali", en: "Vaishali", hi: "वैशाली" },
  { code: "Rohtas", en: "Rohtas", hi: "रोहतास" },
] as const;

export const CROP_LIST = [
  { code: "auto", en: "Auto-Detect Crop", hi: "फसल स्वतः पहचानें" },
  { code: "Potato", en: "Potato", hi: "आलू" },
  { code: "Tomato", en: "Tomato", hi: "टमाटर" },
  { code: "Rice", en: "Rice (Paddy)", hi: "धान" },
  { code: "Wheat", en: "Wheat", hi: "गेहूँ" },
  { code: "Maize", en: "Maize (Corn)", hi: "मक्का" },
  { code: "Litchi", en: "Litchi", hi: "लीची" },
] as const;

export function getDistrictLabel(code: string, lang: Language): string {
  const found = BIHAR_DISTRICT_LIST.find((d) => d.code.toLowerCase() === code.toLowerCase());
  if (!found) return code;
  return lang === "hi" ? found.hi : found.en;
}

export function getCropLabel(code: string, lang: Language): string {
  const low = code.toLowerCase();
  const found = CROP_LIST.find(
    (c) => c.code.toLowerCase() === low || c.en.toLowerCase() === low
  );
  if (!found) return code;
  return lang === "hi" ? found.hi : found.en;
}

export function getSeverityMeta(severity: string, lang: Language): {
  label: string;
  classes: string;
  barColor: string;
} {
  switch (severity) {
    case "healthy":
      return {
        label: lang === "hi" ? "स्वस्थ" : "Healthy",
        classes: "bg-emerald-50 text-emerald-800 border-emerald-200",
        barColor: "bg-emerald-600",
      };
    case "low":
      return {
        label: lang === "hi" ? "कम जोखिम" : "Low Risk",
        classes: "bg-lime-50 text-lime-800 border-lime-200",
        barColor: "bg-lime-600",
      };
    case "moderate":
      return {
        label: lang === "hi" ? "मध्यम" : "Moderate",
        classes: "bg-amber-50 text-amber-800 border-amber-200",
        barColor: "bg-amber-500",
      };
    case "high":
      return {
        label: lang === "hi" ? "उच्च जोखिम" : "High Risk",
        classes: "bg-orange-50 text-orange-800 border-orange-200",
        barColor: "bg-orange-600",
      };
    case "critical":
      return {
        label: lang === "hi" ? "गंभीर" : "Critical",
        classes: "bg-red-50 text-red-800 border-red-200",
        barColor: "bg-red-600",
      };
    default:
      return {
        label: lang === "hi" ? "अस्पष्ट / पुनः जाँच" : "Uncertain",
        classes: "bg-slate-100 text-slate-700 border-slate-300",
        barColor: "bg-slate-500",
      };
  }
}

export function getVerificationMeta(status: string, lang: Language): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "verified":
      return {
        label: lang === "hi" ? "KVK सत्यापित" : "Verified",
        classes: "bg-emerald-50 text-emerald-800 border-emerald-200",
      };
    case "pending":
      return {
        label: lang === "hi" ? "विशेषज्ञ समीक्षा लंबित" : "Pending Review",
        classes: "bg-amber-50 text-amber-900 border-amber-300",
      };
    case "flagged":
      return {
        label: lang === "hi" ? "चिन्हित (Flagged)" : "Flagged",
        classes: "bg-red-50 text-red-800 border-red-200",
      };
    case "overridden":
      return {
        label: lang === "hi" ? "विशेषज्ञ संशोधित" : "Expert Updated",
        classes: "bg-sky-50 text-sky-800 border-sky-200",
      };
    default:
      return {
        label: lang === "hi" ? "प्रारंभिक AI" : "Auto Screened",
        classes: "bg-stone-100 text-stone-700 border-stone-200",
      };
  }
}

export function formatDateTime(iso: string, lang: Language): string {
  try {
    const dt = new Date(iso);
    return dt.toLocaleString(lang === "hi" ? "hi-IN" : "en-IN", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export const translations = {
  hi: {
    brandName: "एआई फसल डॉक्टर",
    brandSub: "बिहार कृषि सलाह मंच",
    navHome: "होम",
    navDashboard: "डैशबोर्ड",
    navUpload: "फ़ोटो जाँच",
    navResults: "परिणाम",
    navChat: "AI सलाह",
    navHistory: "इतिहास",
    navWeather: "मौसम व अलर्ट",
    navAdmin: "एडमिन",
    signIn: "लॉग इन",
    signOut: "लॉग आउट",
    demoBadge: "डेमो AI मोड",
    trainedBadge: "प्रशिक्षित मॉडल",
    helplineShort: "किसान हेल्पलाइन: 1800-180-1551",
    heroBadge: "बिहार के किसानों के लिए · हिन्दी-प्रथम AI",
    heroTitle: "फ़सल की एक फ़ोटो से संभावित रोग पहचानें और सुरक्षित कृषि सलाह पाएँ",
    heroDesc:
      "धान, गेहूँ, आलू, टमाटर, मक्का और लीची की पत्तियों की त्वरित प्रारंभिक जाँच। ICAR, RPCAU पूसा और BAU सबौर के सत्यापित स्रोतों पर आधारित सरल हिन्दी व अंग्रेजी मार्गदर्शन।",
    ctaScan: "फ़सल की फ़ोटो जाँचें",
    ctaChat: "AI डॉक्टर से पूछें",
    ctaDashboard: "किसान डैशबोर्ड देखें",
    disclaimerBar:
      "महत्वपूर्ण: AI जाँच केवल प्रारंभिक सहायता है, प्रयोगशाला निदान नहीं। रासायनिक छिड़काव से पहले स्थानीय KVK या 1800-180-1551 से पुष्टि करें।",
    footerNote:
      "ICAR, RPCAU पूसा (समस्तीपुर), BAU सबौर (भागलपुर) एवं DPPQS के सुरक्षित IPM सिद्धांतों पर आधारित।",
  },
  en: {
    brandName: "AI Crop Doctor",
    brandSub: "Bihar Agri Advisory",
    navHome: "Home",
    navDashboard: "Dashboard",
    navUpload: "Scan Crop",
    navResults: "Results",
    navChat: "AI Chat",
    navHistory: "History",
    navWeather: "Weather",
    navAdmin: "Admin",
    signIn: "Sign In",
    signOut: "Sign Out",
    demoBadge: "Demo AI Mode",
    trainedBadge: "Trained Model",
    helplineShort: "Kisan Helpline: 1800-180-1551",
    heroBadge: "Built for Bihar Smallholders · Hindi & English",
    heroTitle: "Screen crop diseases from a phone photo with verified ICAR guidance",
    heroDesc:
      "Instant preliminary screening for Rice, Wheat, Potato, Tomato, Maize, and Litchi leaves. Bilingual advisory grounded in ICAR, RPCAU Pusa, and BAU Sabour publications — with a 5-agent weather & alert workflow.",
    ctaScan: "Upload Crop Photo",
    ctaChat: "Ask AI Advisor",
    ctaDashboard: "Open Dashboard",
    disclaimerBar:
      "Important: Preliminary AI screening is NOT a confirmed laboratory diagnosis. Confirm with your district KVK or Kisan Call Centre (1800-180-1551) before chemical spraying.",
    footerNote:
      "Grounded in safe IPM principles from ICAR, RPCAU Pusa (Samastipur), BAU Sabour (Bhagalpur), and DPPQS.",
  },
} as const;

export type TranslationKey = keyof typeof translations.hi;
