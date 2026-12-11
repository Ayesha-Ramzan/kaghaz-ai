import { describe, expect, it } from "vitest";
import {
  DEFAULT_LOCALE,
  fieldLabel,
  isLocale,
  isRtl,
  LOCALES,
  MESSAGES,
  sectionLabel,
  t,
  typeAs,
  typeLabel,
} from "./i18n";

describe("UI languages", () => {
  it("offers English, Urdu and Roman Urdu", () => {
    expect(Object.keys(LOCALES)).toEqual(["en", "ur", "ur-Latn"]);
    expect(DEFAULT_LOCALE).toBe("en");
    expect(isLocale("ur")).toBe(true);
    expect(isLocale("fr")).toBe(false);
    expect(isLocale(undefined)).toBe(false);
  });

  it("uses right-to-left only for Urdu script", () => {
    expect(isRtl("ur")).toBe(true);
    expect(isRtl("ur-Latn")).toBe(false);
    expect(isRtl("en")).toBe(false);
  });

  it("has every key in every language, and no empty labels", () => {
    const english = Object.keys(MESSAGES.en).sort();
    for (const locale of Object.keys(MESSAGES) as (keyof typeof MESSAGES)[]) {
      expect(Object.keys(MESSAGES[locale]).sort(), locale).toEqual(english);
      for (const [key, value] of Object.entries(MESSAGES[locale])) {
        expect(value.trim(), `${locale} ${key}`).not.toBe("");
      }
    }
  });

  it("interpolates values and leaves unknown placeholders alone", () => {
    expect(t("en", "document.heading", { id: 42 })).toBe("Document 42");
    expect(t("ur", "history.countMany", { count: "5+" })).toBe("5+ دستاویزات");
    expect(t("ur-Latn", "value.notRead", { reason: "not printed" })).toBe(
      "Nahi parha ja saka: not printed",
    );
    expect(t("en", "document.heading")).toBe("Document {id}");
  });

  it("translates document types, sections and fields", () => {
    expect(typeLabel("ur", "gas_bill")).toBe("گیس کا بل");
    expect(sectionLabel("ur-Latn", "rent_agreement")).toBe("Kiraya ke muahide");
    expect(typeAs("en", "bank_statement")).toBe("a PKR bank statement");
    expect(fieldLabel("ur", "due_date")).toBe("آخری تاریخ");
    // A field added by a newer API is shown raw instead of disappearing.
    expect(fieldLabel("en", "brand_new_field")).toBe("brand_new_field");
  });
});
