import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import { SiteHeader } from "./SiteHeader";

const path = vi.hoisted(() => ({ value: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => path.value }));

it.each([["/", "Upload", "/history"], ["/history", "History", "/"]])(
  "highlights the active link at %s",
  (href, label, other) => {
    path.value = href;
    const html = renderToStaticMarkup(<SiteHeader />);
    expect(html).toContain('aria-label="Main navigation"');
    expect(html).toContain("کاغذ");
    expect(html).toMatch(new RegExp(`<a aria-current="page"[^>]*href="${href}"[^>]*>.*${label}</a>`));
    expect(html).toContain(`href="${other}"`);
    expect(html.match(/aria-current="page"/g)).toHaveLength(1);
  },
);
