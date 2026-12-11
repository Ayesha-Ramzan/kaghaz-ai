// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SiteHeader } from "./SiteHeader";

const path = vi.hoisted(() => ({ value: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => path.value }));

afterEach(cleanup);

it.each([
  ["/", "/", "Upload"],
  ["/history", "/history", "History"],
  ["/documents/3", "/history", "History"],
])("highlights the active link at %s", (route, href, label) => {
  path.value = route;
  render(<SiteHeader />);
  expect(screen.getByText("کاغذ")).toBeTruthy();
  const nav = screen.getByRole("navigation", { name: "Main navigation" });
  const current = within(nav).getByRole("link", { name: label, current: "page" });
  expect(current.getAttribute("href")).toBe(href);
  expect(within(nav).getAllByRole("link")).toHaveLength(2);
  expect(within(nav).getAllByRole("link", { current: "page" })).toHaveLength(1);
});
