import { describe, expect, it } from "vitest";
import { API_BASE } from "../lib/api";
import {
  BIHAR_DISTRICT_LIST,
  CROP_LIST,
  getCropLabel,
  getDistrictLabel,
  getSeverityMeta,
  getVerificationMeta,
  translations,
} from "../lib/i18n";

describe("AI Crop Doctor frontend core checks", () => {
  it("uses relative API URL so browser never targets localhost", () => {
    expect(API_BASE).toBe("/api/v1");
    expect(API_BASE.includes("localhost")).toBe(false);
    expect(API_BASE.includes("127.0.0.1")).toBe(false);
  });

  it("maintains identical translation keys across Hindi and English", () => {
    const hiKeys = Object.keys(translations.hi).sort();
    const enKeys = Object.keys(translations.en).sort();
    expect(hiKeys).toEqual(enKeys);
    for (const k of hiKeys) {
      expect(translations.hi[k as keyof typeof translations.hi].length).toBeGreaterThan(0);
      expect(translations.en[k as keyof typeof translations.en].length).toBeGreaterThan(0);
    }
  });

  it("covers major Bihar districts and priority crops bilingually", () => {
    expect(BIHAR_DISTRICT_LIST.length).toBeGreaterThanOrEqual(10);
    expect(getDistrictLabel("Patna", "hi")).toBe("पटना");
    expect(getDistrictLabel("Nalanda", "en")).toBe("Nalanda");
    expect(CROP_LIST.length).toBeGreaterThanOrEqual(7);
    expect(getCropLabel("Potato", "hi")).toBe("आलू");
    expect(getCropLabel("Wheat", "hi")).toBe("गेहूँ");
  });

  it("maps severity and verification pills cleanly", () => {
    expect(getSeverityMeta("healthy", "hi").label).toBe("स्वस्थ");
    expect(getSeverityMeta("high", "en").label).toBe("High Risk");
    expect(getSeverityMeta("unknown", "en").label).toBe("Uncertain");
    expect(getVerificationMeta("pending", "hi").label).toContain("लंबित");
    expect(getVerificationMeta("verified", "en").label).toBe("Verified");
  });
});
