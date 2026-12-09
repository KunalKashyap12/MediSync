import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { chromium } from "playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENS_DIR = path.resolve(__dirname, "../../docs/screens");
const BASE_URL = process.env.UI_BASE_URL || "http://127.0.0.1:5173";
const DEMO_ACCOUNT_NAMES = {
  "priya.sharma@medisync.demo": "Priya Sharma",
  "rahul.verma@medisync.demo": "Rahul Verma",
  "anita.singh@medisync.demo": "Anita Singh",
};

fs.mkdirSync(SCREENS_DIR, { recursive: true });

async function auditPage(page, label, screenshotName = null) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(450);

  if (screenshotName) {
    await page.screenshot({
      path: path.join(SCREENS_DIR, screenshotName),
      fullPage: true,
    });
  }

  // 1. Axe-core WCAG A/AA checks
  const axeRes = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();

  if (axeRes.violations.length > 0) {
    const details = axeRes.violations
      .map(
        (v) =>
          `${v.id} (${v.impact}): ${v.description} -> ${v.nodes
            .slice(0, 3)
            .map((n) => n.target.join(" "))
            .join(" | ")}`
      )
      .join("\n  ");
    throw new Error(`[${label}] Axe violations:\n  ${details}`);
  }

  // 2. DOM assertions: color != bg, >= 14px font size, no truncation, no horizontal overflow, no duplicate headings
  const domErrors = await page.evaluate(() => {
    const issues = [];

    if (document.documentElement.scrollWidth > window.innerWidth + 1) {
      issues.push(
        `Horizontal overflow: scrollWidth=${document.documentElement.scrollWidth} > innerWidth=${window.innerWidth}`
      );
    }

    // No duplicate visible headings (h1, h2, h3)
    const seenHeadings = new Map();
    for (const h of document.querySelectorAll("h1, h2, h3")) {
      const rect = h.getBoundingClientRect();
      const style = getComputedStyle(h);
      if (rect.width <= 1 || rect.height <= 1 || style.display === "none") continue;
      const txt = (h.innerText || "").trim().toLowerCase();
      if (!txt) continue;
      if (seenHeadings.has(txt)) {
        issues.push(`Duplicate heading found: "${txt}"`);
      }
      seenHeadings.set(txt, true);
    }

    const parseRgba = (str) => {
      const m = str.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/);
      if (!m) return null;
      return {
        r: Number(m[1]),
        g: Number(m[2]),
        b: Number(m[3]),
        a: m[4] === undefined ? 1 : Number(m[4]),
      };
    };

    const effectiveBg = (el) => {
      let cur = el;
      while (cur) {
        const bg = parseRgba(getComputedStyle(cur).backgroundColor);
        if (bg && bg.a > 0.05) return `${bg.r},${bg.g},${bg.b}`;
        cur = cur.parentElement;
      }
      return "255,255,255";
    };

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const el = node.parentElement;
      if (!el) continue;
      const rect = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      if (
        rect.width <= 1 ||
        rect.height <= 1 ||
        style.display === "none" ||
        style.visibility === "hidden" ||
        Number(style.opacity) === 0 ||
        el.classList.contains("sr-only")
      ) {
        continue;
      }

      const fg = parseRgba(style.color);
      if (fg && fg.a >= 0.1) {
        const fgKey = `${fg.r},${fg.g},${fg.b}`;
        const bgKey = effectiveBg(el);
        if (fgKey === bgKey) {
          issues.push(
            `Text color equals background (${fgKey}) on "${node.nodeValue.trim().slice(0, 40)}" (${el.tagName}.${el.className})`
          );
        }
      }

      const isInsideSvg = Boolean(el.closest("svg"));
      const fontPx = parseFloat(style.fontSize);
      if (!isInsideSvg && fontPx < 13.9) {
        issues.push(
          `Text below 14px (${fontPx.toFixed(1)}px): "${node.nodeValue.trim().slice(0, 40)}" (${el.tagName}.${el.className})`
        );
      }

      if (style.textOverflow === "ellipsis" && style.overflowX === "hidden") {
        if (el.scrollWidth > el.clientWidth + 2) {
          issues.push(
            `Truncated text: "${node.nodeValue.trim().slice(0, 40)}" (scroll=${el.scrollWidth} > client=${el.clientWidth})`
          );
        }
      }
    }

    for (const btn of document.querySelectorAll("button")) {
      const rect = btn.getBoundingClientRect();
      const style = getComputedStyle(btn);
      if (rect.width === 0 || rect.height === 0 || style.display === "none") continue;
      const text = (btn.innerText || "").trim();
      const aria = (btn.getAttribute("aria-label") || "").trim();
      if (!text && !aria) {
        issues.push(`Empty button found (${btn.className})`);
      }
    }

    for (const chip of document.querySelectorAll("span.rounded-capsule")) {
      if (chip.getAttribute("aria-hidden") === "true") continue;
      if (chip.className.includes("h-2.5") || chip.className.includes("h-3")) continue;
      const rect = chip.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      if (!(chip.innerText || "").trim()) {
        issues.push(`Empty badge/chip found (${chip.className})`);
      }
    }

    for (const dlg of document.querySelectorAll('[role="dialog"] > div')) {
      const bg = parseRgba(getComputedStyle(dlg).backgroundColor);
      if (!bg || bg.a < 0.95) {
        issues.push(`Dialog/Drawer panel is transparent (${getComputedStyle(dlg).backgroundColor})`);
      }
    }

    for (const img of document.querySelectorAll("img")) {
      const rect = img.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      const hidden = img.getAttribute("aria-hidden") === "true";
      const alt = img.getAttribute("alt");
      const isLeafletTile = Boolean(img.closest(".leaflet-tile-pane"));
      if (!hidden && alt === null) {
        issues.push(`Image missing alt attribute (${img.src})`);
      } else if (!hidden && !isLeafletTile && alt.trim() === "") {
        issues.push(`Non-decorative image has empty alt (${img.src})`);
      }
    }

    for (const svg of document.querySelectorAll("svg")) {
      if (svg.parentElement?.closest("svg")) continue;
      if (svg.closest(".recharts-wrapper") || svg.closest(".leaflet-container")) continue;
      const rect = svg.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      const hidden = svg.getAttribute("aria-hidden") === "true";
      const hasLabel = Boolean(
        svg.getAttribute("aria-label") ||
          svg.getAttribute("aria-labelledby") ||
          svg.querySelector("title")
      );
      if (!hidden && !hasLabel) {
        issues.push(`SVG missing aria-hidden or aria-label (${svg.getAttribute("class") || "svg"})`);
      }
    }

    return issues;
  });

  if (domErrors.length > 0) {
    throw new Error(`[${label}] DOM check failures:\n  ${domErrors.join("\n  ")}`);
  }

  console.log(`PASS: ${label}`);
}

async function signIn(page, email) {
  await page.goto(BASE_URL, { waitUntil: "networkidle" });
  const logoutBtn = page.getByRole("button", { name: "Sign out" });
  if (await logoutBtn.isVisible().catch(() => false)) {
    await logoutBtn.click();
    await page.waitForSelector("#login-email");
  }
  const accountName = DEMO_ACCOUNT_NAMES[email];
  if (!accountName) throw new Error(`Unknown demo account: ${email}`);
  await page.getByRole("button", { name: new RegExp(accountName) }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForSelector('button:has-text("Demo mode")', { timeout: 15000 });
  await page.waitForSelector("text=Needs attention", { timeout: 15000 });
}

async function clickNavTab(page, name) {
  const desktopNav = page.locator("header nav").getByRole("button", { name, exact: true });
  if (await desktopNav.isVisible().catch(() => false)) {
    await desktopNav.click();
    return;
  }
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page
    .locator("div.fixed aside nav")
    .getByRole("button", { name, exact: true })
    .click();
}

async function main() {
  const browser = await chromium.launch({ headless: true });

  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();

    // 1. Login checks (1440px and 390px)
    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.waitForSelector("#login-email");
    await page.getByRole("button", { name: /Anita Singh/ }).click();
    const filledEmail = await page.locator("#login-email").inputValue();
    const filledPassword = await page.locator("#login-password").inputValue();
    if (
      filledEmail !== "anita.singh@medisync.demo" ||
      !filledPassword
    ) {
      throw new Error("Demo account quick-fill did not populate configured credentials.");
    }
    console.log("PASS: Demo credentials quick-fill");
    await auditPage(page, "Login Light (1440px)", "login-desktop.png");

    await page.getByRole("button", { name: "Enter Pharmacist" }).click();
    await page.waitForSelector('button:has-text("Demo mode")', { timeout: 15000 });
    await clickNavTab(page, "Predict");
    await page.waitForSelector("text=Read-only demo");
    if (await page.getByRole("button", { name: "Inject Disruption" }).count()) {
      throw new Error("Public demo unexpectedly exposes simulation controls.");
    }
    console.log("PASS: Public demo enters without credentials and remains read-only");
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.waitForSelector("#login-email");

    for (const [buttonName, roleName] of [
      ["Enter Facility manager", "Facility manager"],
      ["Enter Network admin", "Network admin"],
    ]) {
      await page.getByRole("button", { name: buttonName }).click();
      await page.waitForSelector('button:has-text("Demo mode")', { timeout: 15000 });
      const signOutTitle = await page
        .locator('button[aria-label="Sign out"]')
        .getAttribute("title");
      if (!signOutTitle?.includes(roleName)) {
        throw new Error(`Demo entry did not sign in as ${roleName}.`);
      }
      await page.getByRole("button", { name: "Sign out" }).click();
      await page.waitForSelector("#login-email");
    }
    console.log("PASS: Facility manager and network admin demo entry");

    await page.setViewportSize({ width: 390, height: 844 });
    await auditPage(page, "Login Light (390px)", "login-mobile.png");

    // 2. Light Theme full walk at 1440px
    await page.setViewportSize({ width: 1440, height: 900 });
    await signIn(page, "priya.sharma@medisync.demo");
    await auditPage(page, "Overview Light (1440px)", "overview-desktop.png");

    // Overview See why drawer
    await page.getByRole("button", { name: "See why" }).first().click();
    await page.waitForSelector('[role="dialog"]');
    await auditPage(page, "Overview See Why Drawer (1440px)");
    await page.getByRole("button", { name: "Close panel" }).click();

    // Clicking "See all alerts" navigates to Inventory filtered to CRITICAL
    await page.getByRole("button", { name: "See all alerts" }).click();
    await page.waitForSelector("table");
    if (!page.url().includes("status=CRITICAL")) {
      throw new Error(`Expected Inventory pre-filtered to CRITICAL, got url=${page.url()}`);
    }
    await clickNavTab(page, "Overview");

    // Inventory: Table + Drawer + Matrix
    await clickNavTab(page, "Inventory");
    await page.waitForSelector("table");
    await auditPage(page, "Inventory Table Light (1440px)", "inventory-table-desktop.png");

    await page.locator("tbody tr").first().click();
    await page.waitForSelector('[role="dialog"]');
    await page.waitForSelector("text=Oldest-expiry-first batches");
    await auditPage(page, "Inventory Drawer Light (1440px)", "inventory-drawer-desktop.png");
    await page.getByRole("button", { name: "Close panel" }).click();

    await page.getByRole("radio", { name: "Matrix" }).click();
    await page.waitForSelector("table");
    await auditPage(page, "Inventory Matrix Light (1440px)", "inventory-matrix-desktop.png");

    // Transfers: Map + Offline Fallback + Flow + Drawer
    await clickNavTab(page, "Transfers");
    await page.waitForSelector(".leaflet-container");
    await page.waitForSelector("text=Nearest sources");
    await page.waitForSelector(".leaflet-marker-icon");
    await auditPage(page, "Transfers Map Light (1440px)", "transfers-desktop.png");

    const offlineCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const offlinePage = await offlineCtx.newPage();
    await offlinePage.route("**/tile.openstreetmap.org/**", (route) => route.abort());
    await signIn(offlinePage, "priya.sharma@medisync.demo");
    await clickNavTab(offlinePage, "Transfers");
    await offlinePage.waitForSelector(".leaflet-container.ms-map-offline", { timeout: 10000 });
    await auditPage(offlinePage, "Transfers Map Offline Fallback (1440px)", "transfers-offline-desktop.png");
    await offlineCtx.close();

    await page.getByRole("radio", { name: "Flow" }).click();
    await page.waitForSelector('svg[aria-label="Two-column medicine transfer flow"]');
    await auditPage(page, "Transfers Flow Light (1440px)", "transfers-flow-desktop.png");

    await page.getByRole("button", { name: "See why" }).first().click();
    await page.waitForSelector('[role="dialog"]');
    await auditPage(page, "Transfers Drawer Light (1440px)", "transfers-drawer-desktop.png");
    await page.getByRole("button", { name: "Close panel" }).click();

    await page.getByRole("radio", { name: "Map" }).click();
    await page.waitForSelector(".leaflet-container");

    // Orders
    await clickNavTab(page, "Orders");
    await page.waitForSelector("table");
    await auditPage(page, "Orders Light (1440px)", "orders-desktop.png");

    // Predict + Inject + Reset
    await clickNavTab(page, "Predict");
    await page.getByRole("button", { name: "Inject Disruption" }).click();
    await page.waitForSelector("text=Before vs After Impact Comparison", { timeout: 15000 });
    await auditPage(page, "What-if Impact Light (1440px)", "whatif-desktop.png");
    await page.getByRole("button", { name: "Reset to Baseline" }).click();
    await page.waitForSelector("text=Baseline", { timeout: 15000 });

    // Settings
    await clickNavTab(page, "Settings");
    await auditPage(page, "Settings General Light (1440px)", "settings-desktop.png");
    await page.getByRole("button", { name: "Thresholds" }).click();
    await auditPage(page, "Settings Thresholds Light (1440px)");
    await page.getByRole("button", { name: "Network" }).click();
    await auditPage(page, "Settings Network Light (1440px)");
    await page.getByRole("button", { name: "Data & Audit" }).click();
    await auditPage(page, "Settings Data & Audit Light (1440px)");

    // 3. Light Theme Mobile (390px)
    await page.setViewportSize({ width: 390, height: 844 });
    await clickNavTab(page, "Overview");
    await auditPage(page, "Overview Light (390px)", "overview-mobile.png");
    await clickNavTab(page, "Inventory");
    await auditPage(page, "Inventory Light (390px)");
    await clickNavTab(page, "Transfers");
    await page.waitForSelector(".leaflet-container");
    await auditPage(page, "Transfers Map Light (390px)", "transfers-mobile.png");
    await clickNavTab(page, "Orders");
    await auditPage(page, "Orders Light (390px)");
    await clickNavTab(page, "Predict");
    await auditPage(page, "Predict Light (390px)");
    await clickNavTab(page, "Settings");
    await auditPage(page, "Settings Light (390px)");

    // 4. Large Text Size (18px) at 1440px and 390px
    await page.setViewportSize({ width: 1440, height: 900 });
    await clickNavTab(page, "Settings");
    await page.getByRole("button", { name: "General" }).click();
    await page.getByRole("radio", { name: "Large" }).click();
    const rootFontLarge = await page.evaluate(() => getComputedStyle(document.documentElement).fontSize);
    if (rootFontLarge !== "18px") {
      throw new Error(`Expected root fontSize 18px in Large mode, got ${rootFontLarge}`);
    }
    await clickNavTab(page, "Overview");
    await auditPage(page, "Overview Large (1440px)", "overview-large-desktop.png");
    await clickNavTab(page, "Transfers");
    await page.waitForSelector(".leaflet-container");
    await auditPage(page, "Transfers Large (1440px)", "transfers-large-desktop.png");

    await page.setViewportSize({ width: 390, height: 844 });
    await clickNavTab(page, "Overview");
    await auditPage(page, "Overview Large (390px)");
    await clickNavTab(page, "Transfers");
    await page.waitForSelector(".leaflet-container");
    await auditPage(page, "Transfers Large (390px)");

    // 6. Role checks
    await page.setViewportSize({ width: 1440, height: 900 });
    await signIn(page, "anita.singh@medisync.demo");
    await auditPage(page, "Overview Pharmacist (1440px)");
    await signIn(page, "rahul.verma@medisync.demo");
    await auditPage(page, "Overview Facility Manager (1440px)");

    console.log("ALL UI CHECKS PASSED WITH ZERO VIOLATIONS.");
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
