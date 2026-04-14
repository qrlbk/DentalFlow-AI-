import { describe, it, expect } from "vitest";
import { intlLocaleForAppLocale } from "./intl-locale";

describe("intlLocaleForAppLocale", () => {
  it("maps app locales to BCP 47 tags", () => {
    expect(intlLocaleForAppLocale("kk")).toBe("kk-KZ");
    expect(intlLocaleForAppLocale("en")).toBe("en-US");
    expect(intlLocaleForAppLocale("ru")).toBe("ru-RU");
  });
});
