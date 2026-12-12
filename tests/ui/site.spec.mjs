// Browser tests for the catalogue page. Expected numbers are worked out from catalogue.json, so
// adding publications doesn't break them.
import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

const CLASSIFIED = new Set(["CONFIDENTIAL", "SECRET", "TOP SECRET", "CLASSIFIED"]);
const all = JSON.parse(readFileSync(new URL("../../catalogue.json", import.meta.url), "utf8"));
const main = all.filter((e) => !CLASSIFIED.has(e.classification));
const classified = all.filter((e) => CLASSIFIED.has(e.classification));
const count = (pred) => main.filter(pred).length;
// What the default "Can open" view shows; the same rule as openable() in js/app.js.
const RESTRICTED = new Set(["B", "C", "D", "E", "F", "restricted"]);
const isHttp = (u) => typeof u === "string" && /^https?:\/\//.test(u);
const hasCopy = (e) => (e.copies ?? []).some((c) => isHttp(c.url));
const canOpen = (e) => hasCopy(e) || !RESTRICTED.has(e.distribution_statement) && (isHttp(e.pdf_url)
  || (["A", "public-release", "public-domain"].includes(e.distribution_statement) && isHttp(e.source_url)
      && !/armypubs\.army\.mil\/ProductMaps\//i.test(e.source_url)));
const openCount = count(canOpen);
const fmt = (n) => n.toLocaleString("en");

// Every test fails on a JavaScript error or a failed request.
test.beforeEach(async ({ page }) => {
  const problems = [];
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("response", (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  test.info().problems = problems;
});
test.afterEach(async () => {
  expect(test.info().problems, "console errors or failed requests").toEqual([]);
});

// Most tests look at everything (?all=1); the "can open" tests use the default view.
async function open(page, query = "", { all = true } = {}) {
  const qs = [all ? "all=1" : "", query].filter(Boolean).join("&");
  await page.goto(qs ? `?${qs}` : "./");
  await expect(page.locator("#status")).not.toHaveText(/Loading/);
}
const status = (page) => page.locator("#status");
const numbers = (page) => page.locator("#results .shelfmark").evaluateAll((els) => els.map((e) => e.childNodes[0].textContent));

test.describe("loading", () => {
  test("shows the holdings and the first page", async ({ page }) => {
    await open(page);
    await expect(page.locator("#holdings")).toContainText(`${fmt(main.length)} publications`);
    await expect(page.locator("#holdings")).toContainText(`${classified.length} classified`);
    await expect(status(page)).toContainText(`${fmt(main.length)} publications`);
    await expect(page.locator("#results > li")).toHaveCount(Math.min(50, main.length));
  });

  test("never links a login-only Army PDF or a classified document", async ({ page }) => {
    await open(page, "sort=number");
    const more = page.locator("#more");
    while (await more.isVisible()) await more.click();
    await expect(page.locator("#results > li")).toHaveCount(main.length);
    const hrefs = await page.locator("a[href]").evaluateAll((as) => as.map((a) => a.href));
    expect(hrefs.filter((h) => /\/DR_pubs\/DR_[b-f]\//i.test(h))).toEqual([]);
    const classifiedLinks = await page.locator("#classified a").evaluateAll((as) => as.map((a) => a.href));
    expect(classifiedLinks.filter((h) => !/armypubs\.army\.mil\/ProductMaps\/PubForm\/Details\.aspx/.test(h))).toEqual([]);
  });
});

test.describe("search", () => {
  test("a full designation finds that publication first", async ({ page }) => {
    await open(page, "q=ATP+3-21.8");
    expect((await numbers(page))[0]).toBe("ATP 3-21.8");
  });

  test("a number alone matches exactly, not a near miss", async ({ page }) => {
    await open(page, "q=3-21.8");
    const found = await numbers(page);
    expect(found).toContain("ATP 3-21.8");
    expect(found).not.toContain("ATP 3-2.18");
  });

  test("punctuation can be left out", async ({ page }) => {
    await open(page, "q=fm30");
    expect((await numbers(page))[0]).toBe("FM 3-0");
  });

  test("another service's number finds the shared manual", async ({ page }) => {
    const shared = main.find((e) => e.also_published_as?.length);
    await open(page, `q=${encodeURIComponent(shared.also_published_as[0])}`);
    expect(await numbers(page)).toContain(shared.designation.replace(/\s+Edition\s+\S+$/, ""));
  });

  for (const series of ["MCDP", "CALL", "NAVMC", "TC"]) {
    test(`"${series.toLowerCase()}" lists the whole ${series} series in number order`, async ({ page }) => {
      const own = count((e) => e.designation.toUpperCase().startsWith(series));
      await open(page, `q=${series.toLowerCase()}`);
      const text = await status(page).textContent();
      expect(Number(text.match(/^[\d,]+/)[0].replace(/,/g, ""))).toBeGreaterThanOrEqual(own);
      const first = (await numbers(page))[0];
      expect(first.toUpperCase().startsWith(series)).toBe(true);
    });
  }

  test("short words match as typed: nato finds NATO publications, not 'nation'", async ({ page }) => {
    const nato = count((e) => e.country === "NATO");
    await open(page, "q=nato");
    const n = Number((await status(page).textContent()).match(/^[\d,]+/)[0].replace(/,/g, ""));
    expect(n).toBeGreaterThanOrEqual(nato);
    expect(n).toBeLessThan(nato + 10);
  });

  test("everyday words map to doctrine wording", async ({ page }) => {
    await open(page, "q=drone");
    await expect(page.locator("#results > li").first()).toBeVisible();
    await open(page, "q=eod");
    await expect(page.locator("#results h3").first()).toContainText(/Explosive Ordnance/i);
  });

  test("no match explains what to try", async ({ page }) => {
    await open(page, "q=xyzzyq");
    await expect(status(page)).toHaveText("No matches");
    await expect(page.locator("#empty")).toContainText("Check the spelling");
  });

  test("a classified-only match says so instead of fuzzy guesses", async ({ page }) => {
    test.skip(!classified.length, "no classified titles in the catalogue");
    const c = classified.find((e) => !main.some((m) => m.designation.startsWith(e.designation)));
    await open(page, `q=${encodeURIComponent(c.designation)}`);
    await expect(page.locator("#classified")).toBeVisible();
    await expect(page.locator("#empty")).toContainText("classified list below");
  });

  test("Enter searches at once and moves to the results; Escape clears", async ({ page }) => {
    await open(page);
    await page.locator("#q").pressSequentially("ranger");
    await page.keyboard.press("Enter");
    // Read at once, without auto-waiting: Enter must not wait for the typing pause.
    expect(await status(page).textContent()).toContain("matching “ranger”");
    await expect(page.locator("#results")).toBeFocused();
    expect(new URL(page.url()).searchParams.get("q")).toBe("ranger");
    await page.locator("#q").focus();
    await page.keyboard.press("Escape");
    await expect(page.locator("#q")).toHaveValue("");
    await expect(status(page)).toContainText(`${fmt(main.length)} publications`);
  });

  test('"/" jumps to the search box', async ({ page }) => {
    await open(page);
    await page.locator("h1").click();
    await page.keyboard.press("/");
    await expect(page.locator("#q")).toBeFocused();
  });
});

test.describe("filters", () => {
  test("a branch filter shows exactly that branch and keeps keyboard focus", async ({ page }) => {
    const n = count((e) => e.branch === "Marine Corps");
    await open(page);
    const box = page.locator('#facets input[data-field="branch"][data-value="Marine Corps"]');
    await box.focus();
    await page.keyboard.press("Space");
    await expect(status(page)).toContainText(`${fmt(n)} publications, 1 filter on`);
    await expect(page.locator('#facets input[data-field="branch"][data-value="Marine Corps"]')).toBeFocused();
    expect(new URL(page.url()).searchParams.get("branch")).toBe("Marine Corps");
  });

  test("filters in the address bar are restored", async ({ page }) => {
    const n = count((e) => e.country === "United Kingdom" && e.topics.includes("operations"));
    await open(page, "country=United+Kingdom&topics=operations");
    await expect(status(page)).toContainText(`${fmt(n)} publication`);
    await expect(page.locator('#facets input[data-value="United Kingdom"]')).toBeChecked();
  });

  test("a topic chip filters by that topic; Clear all resets", async ({ page }) => {
    await open(page, "q=ATP+3-21.8");
    await page.locator("#results .topics button", { hasText: "infantry" }).first().click();
    await expect(page.locator('#facets input[data-field="topics"][data-value="infantry"]')).toBeChecked();
    await page.locator("#clear").click();
    await expect(status(page)).toContainText(`${fmt(main.length)} publications`);
    await expect(page.locator("#q")).toBeFocused();
  });

  test('"Show all" expands a long facet', async ({ page }) => {
    await open(page);
    await page.locator('#facets button[data-field="topics"]').click();
    expect(await page.locator('#facets input[data-field="topics"]').count()).toBeGreaterThan(8);
  });

  test("paging adds 50 more and focuses the first new entry", async ({ page }) => {
    test.skip(main.length <= 50, "only one page");
    await open(page);
    await page.locator("#more").click();
    await expect(page.locator("#results > li")).toHaveCount(Math.min(100, main.length));
    await expect(page.locator("#results > li").nth(50)).toBeFocused();
  });
});

test.describe("entries", () => {
  test("restricted entries show their marking and no publisher PDF", async ({ page }) => {
    const e = main.find((m) => m.distribution_statement === "C" && m.classification === "CUI");
    await open(page, `q=${encodeURIComponent(e.designation)}`);
    const entry = page.locator(`#results li#${e.id}`);
    await expect(entry.locator(".marking")).toHaveText("Distribution C, restricted, CUI");
    await expect(entry.locator("a.pdf")).toHaveCount(0);
  });

  test("open Army entries link the official PDF", async ({ page }) => {
    const e = main.find((m) => m.distribution_statement === "A" && m.pdf_url?.includes("armypubs"));
    await open(page, `q=${encodeURIComponent(e.designation)}`);
    await expect(page.locator(`#results li#${e.id} a.pdf`)).toHaveAttribute("href", e.pdf_url);
  });

  test("superseded entries name their replacement", async ({ page }) => {
    const e = main.find((m) => m.superseded_by);
    test.skip(!e, "no superseded_by in the catalogue");
    await open(page, `q=${encodeURIComponent(e.designation)}`);
    await expect(page.locator(`#results li#${e.id} .replaced`)).toHaveText(`Replaced by ${e.superseded_by}`);
  });

  test("public copies say when they're another edition", async ({ page }) => {
    const e = main.find((m) => m.copies?.some((c) => c.year && c.year !== m.year));
    test.skip(!e, "no older-edition copies in the catalogue");
    await open(page, `q=${encodeURIComponent(e.designation)}`);
    await expect(page.locator(`#results li#${e.id} .copies`)).toContainText("edition");
  });
});

test.describe("reading list, links, years, export", () => {
  test("☆ Save keeps a publication in this browser and the Saved view lists it", async ({ page }) => {
    await open(page, "q=ATP+3-21.8");
    await expect(page.locator("#saved-count")).toHaveText("0");
    const save = page.locator("#results li").first().locator("button.save");
    await save.click();
    await expect(save).toHaveAttribute("aria-pressed", "true");
    await expect(save).toBeFocused();
    await expect(page.locator("#saved-count")).toHaveText("1");
    await page.reload();
    await expect(page.locator("#saved-count")).toHaveText("1");
    await page.locator("#saved-toggle").click();
    await expect(status(page)).toContainText("1 publication");
    expect(await numbers(page)).toEqual(["ATP 3-21.8"]);
    expect(new URL(page.url()).searchParams.get("saved")).toBe("1");
    await expect(page.locator("#classified")).toBeHidden();
  });

  test("an empty Saved view says how to save", async ({ page }) => {
    await open(page, "saved=1");
    await expect(page.locator("#empty")).toContainText("Nothing saved yet");
  });

  test("the number links to that publication alone, and Back returns", async ({ page }) => {
    await open(page, "q=infantry");
    const first = page.locator("#results li").first();
    const id = await first.getAttribute("id");
    await first.locator("a.permalink").click();
    await expect(page.locator("#results > li")).toHaveCount(1);
    await expect(page.locator(`#results li#${id}`)).toBeVisible();
    await expect(status(page)).toContainText("One publication");
    expect(new URL(page.url()).searchParams.get("id")).toBe(id);
    await page.goBack();
    await expect(status(page)).toContainText("matching “infantry”");
    await page.goto(`?all=1&id=${id}`);
    await expect(page.locator("#results > li")).toHaveCount(1);
    await page.getByRole("button", { name: "Show all publications" }).click();
    await expect(status(page)).toContainText(`${fmt(main.length)} publications`);
  });

  test("the year range keeps only publications from those years", async ({ page }) => {
    const n = count((e) => e.year != null && e.year >= 2020 && e.year <= 2022);
    await open(page);
    // Both fields must be usable sizes (a floated legend once squeezed them to nothing).
    for (const f of ["#year-from", "#year-to"]) expect((await page.locator(f).boundingBox()).width).toBeGreaterThan(50);
    await page.locator("#year-from").fill("2020");
    await page.locator("#year-to").fill("2022");
    await page.locator("#year-to").press("Enter");
    await expect(status(page)).toContainText(`${fmt(n)} publication`);
    const url = new URL(page.url());
    expect([url.searchParams.get("from"), url.searchParams.get("to")]).toEqual(["2020", "2022"]);
    await open(page, "from=2022&to=2020"); // reversed in the address bar: still restored
    await expect(page.locator("#year-from")).toHaveValue("2022");
  });

  test("CSV downloads exactly the current results, safe for spreadsheets", async ({ page }) => {
    const n = count((e) => e.branch === "Marine Corps");
    await open(page, "branch=Marine+Corps");
    const [download] = await Promise.all([page.waitForEvent("download"), page.locator("#export").click()]);
    expect(download.suggestedFilename()).toMatch(/^nightstand-\d{4}-\d{2}-\d{2}\.csv$/);
    const text = readFileSync(await download.path(), "utf8").replace(/^\ufeff/, "");
    const lines = text.trim().split("\r\n");
    expect(lines[0]).toMatch(/^Designation,Title,Country,Branch,/);
    expect(lines.length - 1).toBe(n);
    expect(lines.slice(1).every((l) => !/^[=+\-@]/.test(l))).toBe(true);
  });

  test("CSV is unavailable when nothing matches", async ({ page }) => {
    await open(page, "q=xyzzyq");
    await expect(page.locator("#export")).toBeDisabled();
  });
});

test.describe("can open", () => {
  // A restricted publication whose number isn't the start of another's ("ATP 2-01" also finds ATP 2-01.3).
  const restricted = main.find((e) => RESTRICTED.has(e.distribution_statement) && !hasCopy(e)
    && !all.some((o) => o !== e && [o.designation, ...(o.also_published_as ?? [])].some((d) => d.startsWith(e.designation))));

  test("by default shows only what can be opened, and says how many are hidden", async ({ page }) => {
    await open(page, "", { all: false });
    await expect(page.locator("#open-toggle")).toHaveAttribute("aria-pressed", "true");
    await expect(status(page)).toContainText(`${fmt(openCount)} publications`);
    await expect(status(page)).toContainText(`${fmt(main.length - openCount + classified.length)} more you can't open`);
    await expect(page.locator("#classified")).toBeHidden();
    await expect(page.locator("#results [data-mark='restricted']")).toHaveCount(0);
  });

  test("the toggle shows everything and the URL keeps it", async ({ page }) => {
    await open(page, "", { all: false });
    await page.locator("#open-toggle").click();
    await expect(page.locator("#open-toggle")).toHaveAttribute("aria-pressed", "false");
    await expect(status(page)).toContainText(`${fmt(main.length)} publications`);
    expect(new URL(page.url()).searchParams.get("all")).toBe("1");
    await page.reload();
    await expect(page.locator("#open-toggle")).toHaveAttribute("aria-pressed", "false");
    await page.locator("#open-toggle").click();
    await expect(status(page)).toContainText(`${fmt(openCount)} publications`);
    expect(new URL(page.url()).searchParams.get("all")).toBeNull();
  });

  test("a match you can't open is offered, not silently dropped", async ({ page }) => {
    await open(page, `q=${encodeURIComponent(restricted.designation)}`, { all: false });
    await expect(page.locator("#empty")).toContainText("Nothing you can open matches");
    await page.getByRole("button", { name: "Show them anyway" }).click();
    expect((await numbers(page))[0]).toBe(restricted.designation);
  });
});

test("@mobile fits the screen and opens the filters", async ({ page }) => {
  await open(page, "q=mcwp");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.locator("#filters")).toBeHidden();
  await page.locator("#toggle-filters").click();
  await expect(page.locator("#filters")).toBeVisible();
  await expect(page.locator("#toggle-filters")).toHaveAttribute("aria-expanded", "true");
});
