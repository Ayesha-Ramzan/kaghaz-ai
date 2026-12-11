// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { LOCALE_COOKIE } from "@/lib/i18n";
import { LanguageMenu } from "./LanguageMenu";
import { LanguageProvider, useLocale } from "./LanguageProvider";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

function Probe() {
  const locale = useLocale();
  return <output data-testid="locale">{locale}</output>;
}

beforeEach(() => {
  refresh.mockClear();
  document.documentElement.lang = "en";
  document.documentElement.dir = "ltr";
  // jsdom does not implement the dialog methods; opening must also mark the
  // dialog open, otherwise its content stays hidden from accessible queries.
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = vi.fn();
});

afterEach(cleanup);

it("lists the three languages and marks the current one", () => {
  render(
    <LanguageProvider initialLocale="en">
      <LanguageMenu />
    </LanguageProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Change language" }));
  expect(screen.getByRole("heading", { name: "Choose your language" })).toBeTruthy();
  expect(screen.getByRole("button", { name: /^English/ }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByRole("button", { name: /^اردو/ }).getAttribute("aria-pressed")).toBe("false");
  expect(screen.getByRole("button", { name: /^Roman Urdu/ }).getAttribute("aria-pressed")).toBe("false");
});

it("switches language, saves it in a cookie and refreshes the server tree", () => {
  render(
    <LanguageProvider initialLocale="en">
      <LanguageMenu />
      <Probe />
    </LanguageProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Change language" }));
  fireEvent.click(screen.getByRole("button", { name: /^اردو/ }));

  expect(screen.getByTestId("locale").textContent).toBe("ur");
  expect(document.cookie).toContain(`${LOCALE_COOKIE}=ur`);
  expect(document.documentElement.lang).toBe("ur");
  expect(document.documentElement.dir).toBe("rtl");
  expect(refresh).toHaveBeenCalledTimes(1);

  fireEvent.click(screen.getByRole("button", { name: /^Roman Urdu/ }));
  expect(screen.getByTestId("locale").textContent).toBe("ur-Latn");
  expect(document.documentElement.dir).toBe("ltr");
  expect(document.cookie).toContain(`${LOCALE_COOKIE}=ur-Latn`);
});
