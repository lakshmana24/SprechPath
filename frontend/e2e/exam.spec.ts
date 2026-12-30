import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

async function expectNoSeriousA11yViolations(page: Page, screenLabel: string) {
  const results = await new AxeBuilder({ page }).analyze();
  const severe = results.violations.filter((v) =>
    ["critical", "serious"].includes(v.impact ?? ""),
  );
  expect(
    severe,
    `Axe serious/critical violations on ${screenLabel}: ${JSON.stringify(severe, null, 2)}`,
  ).toEqual([]);
}

let e2eUserSeq = 0;

async function signInAndAcceptConsent(page: Page, displayName: string) {
  e2eUserSeq += 1;
  const username = `${displayName.toLowerCase().replace(/[^a-z0-9]/g, "")}${e2eUserSeq}_${Date.now().toString(36).slice(-4)}`;
  const password = "rumzhi-e2e-password-123";

  await page.goto("/");
  await expect(page.getByText(/backend OK/i)).toBeVisible();
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Registration code").fill("e2e-reg1");
  await page.getByLabel("Display name").fill(displayName);
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password (10–128 characters)").fill(password);
  await page.getByLabel("Confirm password").fill(password);
  await page.getByLabel(/I am 18 or older and agree to the/i).check();
  await page.getByRole("button", { name: /Create account & start/i }).click();
  await expect(
    page.getByRole("heading", { name: new RegExp(`^Welcome( back)?, ${displayName}$`) }),
  ).toBeVisible();
}

test.describe("Rumzhi Phase 1 + 2 E2E Suite", () => {
  test("register rejects wrong code, onboards with avatar & disabled catalog, and signs in", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: /Rumzhi/i }),
    ).toBeVisible();
    await expect(page.getByText(/backend OK/i)).toBeVisible();
    await expect(page.getByText(/Forgot your password\? Ask the owner to reset it\./i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Login");

    // Wrong password rejected generically
    await page.getByLabel("Username").fill("nobody");
    await page.getByLabel("Password").fill("wrong-password-123");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert")).toContainText(/Invalid username or password/i);

    // Switch to onboarding/registration
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Onboarding");

    // Coming-soon catalog options stay disabled
    await expect(page.getByLabel(/English · IELTS/i)).toBeDisabled();
    await expect(page.getByLabel(/French · DELF/i)).toBeDisabled();

    // Wrong registration code rejected
    const uname = `anna_${Date.now().toString(36)}`;
    await page.getByLabel("Registration code").fill("wrong-code");
    await page.getByLabel("Display name").fill("Anna");
    await page.getByLabel("Username").fill(uname);
    await page.getByLabel("Password (10–128 characters)").fill("correct horse battery");
    await page.getByLabel("Confirm password").fill("correct horse battery");
    await page.getByLabel(/I am 18 or older and agree to the/i).check();
    await page.getByRole("button", { name: /Create account & start/i }).click();
    await expect(page.getByRole("alert")).toContainText(/Registration failed/i);

    // Valid registration succeeds and selects preset avatar
    await page.getByRole("button", { name: "Teal Prism" }).click();
    await page.getByLabel("Registration code").fill("e2e-reg1");
    await page.getByRole("button", { name: /Create account & start/i }).click();

    await expect(
      page.getByRole("heading", { name: /^Welcome( back)?, Anna$/i }),
    ).toBeVisible();
    // Home must not repeat tagline or show pink browser-support notice.
    await expect(page.locator("main")).not.toContainText(/Chrome or Edge gives live speech preview/i);
    await expect(page.getByRole("button", { name: /Past speaking reports/i })).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: /switch exam profile/i }),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Lobby");

    // Verify exam switcher dropdown opens enrolled exams + "Add exam" -> /select-exam
    await page.getByRole("button", { name: /switch exam profile/i }).click();
    await expect(page.getByRole("menuitem", { name: /German/i })).toBeVisible();
    await page.getByRole("menuitem", { name: "Add exam" }).click();
    await expect(
      page.getByRole("heading", { name: /Choose your exam/i }),
    ).toBeVisible();
    const langSelect = page.getByRole("combobox", { name: "Language" });
    await expect(langSelect).toContainText("German");
    // Verify Select chevron sits right-aligned and vertically centred (not wrapped).
    const chevronAligned = await langSelect.evaluate((el) => {
      const trig = el.getBoundingClientRect();
      const svg = el.querySelector("svg");
      if (!svg) return false;
      const icon = svg.getBoundingClientRect();
      const centerYDiff = Math.abs((icon.top + icon.bottom) / 2 - (trig.top + trig.bottom) / 2);
      return centerYDiff < 4 && icon.left > trig.left + trig.width / 2;
    });
    expect(chevronAligned).toBe(true);
    await langSelect.click();
    await expect(
      page.getByRole("option", { name: /English.*Coming soon/i }),
    ).toHaveAttribute("data-disabled", "");
    await expect(
      page.getByRole("option", { name: /French.*Coming soon/i }),
    ).toHaveAttribute("data-disabled", "");
    await page.keyboard.press("Escape");
    await expectNoSeriousA11yViolations(page, "ProfileSelector");
  });

  test("Lesen exam mode supports Teil 4 click + keyboard matching and hides keys", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "LesenUser");

    await page
      .getByRole("navigation", { name: "Primary navigation" })
      .getByRole("link", { name: "Mock Exams" })
      .click();
    await expect(page).toHaveURL(/\/mocks$/);
    await page.getByRole("button", { name: /Start Lesen \(timed\)/i }).click();

    await expect(page.getByText(/Lesen — .*exam mode/i)).toBeVisible();
    await expect(page.getByText(/Left:\s*\d{2}:\d{2}/i)).toBeVisible();

    // Answer first radio question in Teil 1.
    await page.getByRole("radio").first().click();

    // Move to Teil 4 matching.
    await page.getByRole("tab", { name: /Teil 4/i }).click();
    await expect(page.getByText(/Advertisements \(a–f\) & X/i)).toBeVisible();

    // Match person 1 via click-to-select + click-to-place.
    await page.getByRole("button", { name: /Ad a/i }).first().click();
    const personRegions = page.locator("div[role='region']");
    await personRegions.nth(0).click();
    await expect(personRegions.nth(0)).toContainText("Assigned: Ad A");

    // Match person 2 via keyboard shortcut 'b' and person 3 via 'x'.
    await personRegions.nth(1).focus();
    await page.keyboard.press("b");
    await expect(personRegions.nth(1)).toContainText("Assigned: Ad B");

    await personRegions.nth(2).focus();
    await page.keyboard.press("x");
    await expect(personRegions.nth(2)).toContainText("Assigned: X");

    await expectNoSeriousA11yViolations(page, "Lesen Exam");

    await page.getByRole("button", { name: "Submit Lesen" }).click();
    await expect(
      page.getByText(/Exam mode active: item-by-item keys and rationales are hidden/i),
    ).toBeVisible();
  });

  test("Hören exam mode enforces play-count limit on 1-play item", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "HoerenUser");

    await page
      .getByRole("navigation", { name: "Primary navigation" })
      .getByRole("link", { name: "Mock Exams" })
      .click();
    await expect(page).toHaveURL(/\/mocks$/);
    await page.getByRole("button", { name: /Start Hören \(timed\)/i }).click();

    await expect(page.getByText(/Hören · .*Exam Mode/i)).toBeVisible();

    // Switch to Teil 2 (1 play allowed).
    await page.getByRole("tab", { name: /Teil 2/i }).click();
    const playBtn = page.getByRole("button", { name: /^Play /i }).first();
    await expect(playBtn).toBeEnabled();
    await expect(page.getByText(/1 of 1 play\(s\) left/i)).toBeVisible();

    const audioPromise = page.waitForResponse(
      (res) =>
        res.url().includes("/api/attempts/") &&
        res.url().includes("/audio/"),
    );
    await playBtn.click();
    const audioRes = await audioPromise;
    expect(audioRes.status()).toBe(200);

    // Wait for audio count badge to show 0 plays left & disabled play button once clip ends.
    await expect(page.getByText(/0 of 1 play\(s\) left/i)).toBeVisible({
      timeout: 10_000,
    });
    await expect(
      page.getByRole("button", { name: /^Play /i }).first(),
    ).toBeDisabled({ timeout: 25_000 });

    await expectNoSeriousA11yViolations(page, "Hören Exam");
  });

  test("Schreiben shows live word counter and AI practice evaluation", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "SchreibenUser");

    await page.locator("main").getByRole("button", { name: /Schreiben/i }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Start practice" }).click();

    await expect(page.getByText(/Schreiben · .*Practice Mode/i)).toBeVisible();

    const smsText =
      "Hallo Ben, es tut mir leid, aber mein Zug hat heute leider Verspätung. Ich komme erst um neunzehn Uhr ins Café. Bis gleich! Anna";
    const textarea = page.locator("textarea").first();
    await textarea.fill(smsText);

    await expect(page.getByText(/24 \/ 20–30 words/i)).toBeVisible();

    await page
      .getByRole("button", { name: /Check draft \(Practice AI feedback\)/i })
      .click();

    await expect(
      page.getByText(/Aufgabenerfüllung \(Task fulfilment\)/i),
    ).toBeVisible();
    await expect(
      page.getByText(/After a time expression, the verb moves to position 2/i),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Schreiben Practice");
  });

  test("Sprechen text + fake voice exam runs and enforces seat cap of 3", async ({
    page,
    browser,
  }) => {
    test.setTimeout(120_000);
    await signInAndAcceptConsent(page, "Sprechen1");
    await page.locator("main").getByRole("button", { name: /Sprechen/i }).first().click();

    await expect(page.getByText(/Examiner \(Prüfer\/in\)/i)).toBeVisible();
    await expect(page.getByText(/Fake Piper/i).first()).toBeVisible();
    // Standalone Sprechen must NOT render the Full-Mock animated characters stage.
    await expect(page.getByTestId("stage-character-examiner")).toHaveCount(0);

    await page.getByRole("button", { name: /Type instead|Show text input/i }).click();
    await page
      .getByPlaceholder(/Type your answer or question/i)
      .fill("Guten Tag! Ich heiße Anna und komme aus Berlin.");
    await page.getByRole("button", { name: "Send" }).click();

    await expect(
      page.getByText("Guten Tag! Ich heiße Anna und komme aus Berlin."),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Sprechen ExamRoom");

    // Open 2 more seats -> 3 active total, then 4th session should be refused by seat cap.
    const ctx2 = await browser.newContext();
    const ctx3 = await browser.newContext();
    const ctx4 = await browser.newContext();
    try {
      const p2 = await ctx2.newPage();
      const p3 = await ctx3.newPage();
      const p4 = await ctx4.newPage();

      await signInAndAcceptConsent(p2, "Sprechen2");
      await p2.locator("main").getByRole("button", { name: /Sprechen/i }).first().click();
      await expect(p2.getByText(/Live Transcript/i)).toBeVisible();

      await signInAndAcceptConsent(p3, "Sprechen3");
      await p3.locator("main").getByRole("button", { name: /Sprechen/i }).first().click();
      await expect(p3.getByText(/Live Transcript/i)).toBeVisible();

      await signInAndAcceptConsent(p4, "Sprechen4");
      await p4.locator("main").getByRole("button", { name: /Sprechen/i }).first().click();
      await expect(
        p4.getByText(/all exam seats are taken/i),
      ).toBeVisible();
    } finally {
      await Promise.all([ctx2.close(), ctx3.close(), ctx4.close()]);
    }

    await page.getByRole("button", { name: "End exam" }).click();
    await expect(
      page.getByRole("button", { name: /View feedback report/i }),
    ).toBeVisible();
  });

  test("Full Mock supports F5 refresh-and-resume, 100-pt results, and Dashboard mistake retry", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "MockUser");
    await page
      .getByRole("navigation", { name: "Primary navigation" })
      .getByRole("link", { name: "Mock Exams" })
      .click();
    await page.getByRole("button", { name: "Start full mock exam" }).first().click();

    await expect(
      page.getByRole("heading", { name: /4-Module Practice Simulation/i }),
    ).toBeVisible();
    await expect(page).toHaveURL(/\/mock\//);

    // Answer first Lesen question, wait for autosave, then refresh page (F5).
    const firstRadio = page.getByRole("radio").first();
    await firstRadio.click();
    await expect(page.getByText("Saved")).toBeVisible();

    await page.reload();
    await expect(
      page.getByRole("heading", { name: /4-Module Practice Simulation/i }),
    ).toBeVisible();
    await expect(page.getByRole("radio").first()).toHaveAttribute(
      "aria-checked",
      "true",
    );

    // Submit Lesen -> Break before Hören -> advance.
    await page.getByRole("button", { name: "Submit Lesen" }).click();
    await expect(
      page.getByRole("heading", { name: /Break before Module 2: Hören/i }),
    ).toBeVisible();
    await page.reload();
    await expect(
      page.getByRole("heading", { name: /Break before Module 2: Hören/i }),
    ).toBeVisible();

    await page.getByRole("button", { name: "Begin Hören Module" }).click();
    await expect(page.getByRole("button", { name: "Submit Hören" })).toBeVisible();
    await page.getByRole("button", { name: "Submit Hören" }).click();

    // Break before Schreiben -> advance.
    await expect(
      page.getByRole("heading", { name: /Break before Module 3: Schreiben/i }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Begin Schreiben Module" }).click();
    await expect(page.locator("textarea").first()).toBeVisible();
    await page
      .locator("textarea")
      .first()
      .fill(
        "Hallo Ben, es tut mir leid, ich komme später um achtzehn Uhr ins Café. Bis gleich! Anna",
      );
    await page.getByRole("button", { name: "Submit Schreiben" }).click();

    // Break before Sprechen -> begin -> speak/type once -> end -> 100-pt results.
    await expect(
      page.getByRole("heading", { name: /Break before Final Module 4: Sprechen/i }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Begin Sprechen Exam" }).click();

    // Full Mock Sprechen renders the animated gender-matched Examiner & Partner stage.
    await expect(page.getByTestId("stage-character-examiner")).toBeVisible();
    await expect(page.getByTestId("stage-character-partner")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Vorstellung", exact: true })).toBeVisible();
    await page.waitForTimeout(350);
    await expectNoSeriousA11yViolations(page, "Full Mock Sprechen Stage");

    await expect(page.getByRole("button", { name: /Type instead|Show text input/i })).toBeVisible();
    await page.getByRole("button", { name: /Type instead|Show text input/i }).click();
    await page
      .getByPlaceholder(/Type your answer or question/i)
      .fill("Hallo, ich heiße Anna und wohne in München.");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(
      page.getByText("Hallo, ich heiße Anna und wohne in München."),
    ).toBeVisible();

    await page.getByRole("button", { name: "End exam" }).click();

    await expect(
      page.getByText(/Full Mock Practice Estimate/i),
    ).toBeVisible();
    await expect(page.getByText(/Pronunciation: Not assessed/i)).toBeVisible();
    await expect(page.getByText(/Written Combined/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Mock Results");

    // Open Dashboard & verify Mistake Bank + Retry deck.
    await page.getByRole("button", { name: "Open Progress Dashboard" }).click();
    await expect(
      page.getByRole("heading", { name: /Your .*Practice Overview/i }),
    ).toBeVisible();
    await expect(page.getByText(/Total:/i).first()).toBeVisible();
    await expectNoSeriousA11yViolations(page, "Dashboard");

    // Flip a saved mistake flashcard cleanly.
    const flashcard = page.getByRole("button", { name: /Tap to flip/i }).first();
    await expect(flashcard).toBeVisible();
    await flashcard.click();
    await expect(flashcard).toHaveAttribute("aria-pressed", "true");

    const retryBtn = page.getByRole("button", { name: "Retry my mistakes" });
    await expect(retryBtn).toBeEnabled();
    await retryBtn.click();
    await expect(page.getByText(/Retry Practice Set/i)).toBeVisible();
  });

  test("reduced-motion mode and mobile viewport render cleanly with zero horizontal overflow", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await page.emulateMedia({ reducedMotion: "reduce" });

    await signInAndAcceptConsent(page, "MobileUser");

    const overflowLobby = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(overflowLobby).toBe(false);

    const animDuration = await page.evaluate(() => {
      const el = document.querySelector(".rz-enter");
      return el ? getComputedStyle(el).animationDuration : "0s";
    });
    // index.css reduces .rz-enter animation-duration to 0.01ms under prefers-reduced-motion.
    expect(animDuration === "0s" || parseFloat(animDuration) <= 0.02).toBe(true);

    await page.getByRole("button", { name: "More", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Dashboard" }).click();
    await expect(
      page.getByRole("heading", { name: /Your .*Practice Overview/i }),
    ).toBeVisible();
    const overflowDashboard = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(overflowDashboard).toBe(false);
  });

  test("M24 app shell navigates all pages, redirects legacy hashes, and passes Axe", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "NavUser");

    const nav = page.getByRole("navigation", { name: "Primary navigation" });
    await expect(nav).toBeVisible();

    // Top bar must not contain theme toggle (lives in Preferences) or 18+ notice.
    await expect(page.locator("header")).not.toContainText(/18\+/);
    await expect(
      page.locator("header").getByRole("button", { name: /Switch to (dark|light) mode/i }),
    ).toHaveCount(0);

    // Mock Exams page (Option 1 Full mock + Option 2 Single module)
    await nav.getByRole("link", { name: "Mock Exams" }).click();
    await expect(page).toHaveURL(/\/mocks$/);
    await expect(page.getByRole("heading", { name: "Mock Exams", exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Full mock exam" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Single module (exam rules)" })).toBeVisible();
    await expectNoSeriousA11yViolations(page, "MockExamsPage");

    // Simulations page with active-exam context chip & Environment Coming soon card
    await nav.getByRole("link", { name: "Simulations" }).click();
    await expect(page).toHaveURL(/\/simulations$/);
    await expect(
      page.getByRole("heading", { name: "Everyday Speaking Simulations" }),
    ).toBeVisible();
    await expect(page.getByText("Environment", { exact: true })).toBeVisible();
    await expectNoSeriousA11yViolations(page, "SimulationsPage");

    // Unified History page reached via Avatar dropdown menu (with Exam scope filter)
    await page.getByRole("button", { name: /NavUser account menu/i }).click();
    await expect(page.getByRole("menuitem", { name: "Profile" })).toBeVisible();
    await expect(page.getByRole("menuitem", { name: "Dashboard" })).toBeVisible();
    await expect(page.getByRole("menuitem", { name: "Preferences" })).toBeVisible();
    await expect(page.getByRole("menuitem", { name: "Sign out" })).toBeVisible();
    await page.getByRole("menuitem", { name: "History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByRole("heading", { name: "Unified History" })).toBeVisible();
    await expect(page.getByLabel("Exam scope")).toBeVisible();
    await expect(page.getByLabel("Type")).toBeVisible();
    await expect(page.getByLabel("Date range")).toBeVisible();
    await expectNoSeriousA11yViolations(page, "UnifiedHistoryPage");

    // Verify footer links (About, Privacy, Terms, Licences)
    const footerNav = page.getByRole("navigation", { name: "Footer navigation" });
    await expect(footerNav.getByRole("link", { name: "About" })).toBeVisible();
    await expect(footerNav.getByRole("link", { name: "Privacy" })).toBeVisible();
    await expect(footerNav.getByRole("link", { name: "Terms" })).toBeVisible();
    await expect(footerNav.getByRole("link", { name: "Licences" })).toBeVisible();

    // Community placeholder page (Soon badge, neutral wording, no age wording, no form)
    await nav.getByRole("link", { name: /Community/i }).click();
    await expect(page).toHaveURL(/\/community$/);
    await expect(page.getByRole("heading", { name: "Community" })).toBeVisible();
    await expect(page.locator("main")).toContainText(/other users/i);
    await expect(page.locator("main")).not.toContainText(/18\+/);
    await expect(page.locator("input, form")).toHaveCount(0);
    await expectNoSeriousA11yViolations(page, "CommunityPage");

    // About page (tagline, dynamic modules, developer links; NO 18+, NO tech stack list)
    await nav.getByRole("link", { name: "About" }).click();
    await expect(page).toHaveURL(/\/about$/);
    await expect(page.getByText(/For exams and everyday/i).first()).toBeVisible();
    await expect(page.getByText(/Built by Lakshmana Kannan/i)).toBeVisible();
    await expect(page.locator("main")).not.toContainText(/18\+/);
    await expect(page.locator("main")).not.toContainText(/Tailwind CSS/i);
    await expectNoSeriousA11yViolations(page, "AboutPage");

    // Privacy, Terms (18+ lives here), Licences, and Profile pages
    await footerNav.getByRole("link", { name: "Privacy" }).click();
    await expect(page).toHaveURL(/\/privacy$/);
    await expect(page.getByText(/Raw audio recordings/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "PrivacyPage");

    await footerNav.getByRole("link", { name: "Terms" }).click();
    await expect(page).toHaveURL(/\/terms$/);
    await expect(page.getByText(/18 years of age or older/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "TermsPage");

    await footerNav.getByRole("link", { name: "Licences" }).click();
    await expect(page).toHaveURL(/\/licences$/);
    await expect(page.getByText(/argon2-cffi/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "LicencesPage");

    await page.getByRole("button", { name: /NavUser account menu/i }).click();
    await page.getByRole("menuitem", { name: "Profile" }).click();
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.getByLabel("Display name")).toBeVisible();
    await expectNoSeriousA11yViolations(page, "ProfilePage");

    // Legacy hash redirects + Dashboard Active/All toggle
    await page.goto("/#dashboard");
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(
      page.getByRole("heading", { name: /Your .*Practice Overview/i }),
    ).toBeVisible();
    await expect(page.locator("main")).not.toContainText(/Formula:/i);
    await page.getByRole("button", { name: "All exams" }).click();
    await expect(page.getByText(/Scores from different exams are never combined/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "DashboardAllExams");

    await page.goto("/#history");
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByRole("heading", { name: "Unified History" })).toBeVisible();
  });

  test("M23 design system route uses system-font wordmark, zero external requests, and passes Axe in light and dark themes", async ({
    page,
  }) => {
    const externalRequests: string[] = [];
    page.on("request", (req) => {
      const url = req.url();
      if (
        url.startsWith("http") &&
        !url.startsWith("http://127.0.0.1") &&
        !url.startsWith("http://localhost")
      ) {
        externalRequests.push(url);
      }
    });

    await page.goto("/design");
    await expect(
      page.getByRole("heading", { name: /Rumzhi Design System/i }),
    ).toBeVisible();
    await expect(page).toHaveTitle("Rumzhi — For exams and everyday");

    // Verify zero external CDN/font requests.
    expect(externalRequests).toEqual([]);

    // Verify wordmark at 18px uses skewX(-10deg), non-italic styling, and purple Tamil glyph.
    const wordmark = page.getByRole("img", { name: "Rumzhi" }).first();
    await expect(wordmark).toBeVisible();
    const styles = await wordmark.evaluate((el) => {
      const cs = getComputedStyle(el);
      const latin = el.querySelector(".rz-wordmark-latin");
      const tamil = el.querySelector(".rz-wordmark-tamil");
      return {
        fontSize: cs.fontSize,
        fontStyle: cs.fontStyle,
        transform: cs.transform,
        latinColor: latin ? getComputedStyle(latin).color : "",
        tamilColor: tamil ? getComputedStyle(tamil).color : "",
      };
    });
    expect(styles.fontSize).toBe("18px");
    expect(styles.fontStyle).toBe("normal");
    expect(styles.transform).not.toBe("none");
    expect(styles.latinColor).not.toBe(styles.tamilColor);

    // Light theme Axe check.
    await page.evaluate(() => {
      localStorage.setItem("rumzhi_theme", "light");
      document.documentElement.dataset.theme = "light";
    });
    await page.reload();
    await expect(
      page.getByRole("heading", { name: /Rumzhi Design System/i }),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "DesignShowcase (Light)");

    // Dark theme toggle & Axe check.
    await page.getByRole("button", { name: /Switch to dark mode/i }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expectNoSeriousA11yViolations(page, "DesignShowcase (Dark)");

    // Reload preserves dark theme.
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  });

  test("M26 simulations browse, filter, briefing, hint, live turn, ungraded report, and history", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "SimTester");

    // Navigate to Simulations catalog
    const nav = page.getByRole("navigation", { name: "Primary navigation" });
    await nav.getByRole("link", { name: "Simulations" }).click();
    await expect(page).toHaveURL(/\/simulations$/);
    await expect(
      page.getByRole("heading", { name: "Everyday Speaking Simulations" }),
    ).toBeVisible();

    // Filter by category and start the Restaurant scenario
    await expect(page.getByText("Environment", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Daily life" }).click();
    await expect(page.getByText("Environment", { exact: true })).toHaveCount(0);
    await expect(
      page.getByRole("heading", { name: "Ordering in a Restaurant" }),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "SimulationsCatalog");

    await page
      .locator("div.rz-card")
      .filter({ hasText: "Ordering in a Restaurant" })
      .getByRole("button", { name: "Start scenario" })
      .click();
    await expect(page).toHaveURL(/\/simulations\/restaurant_order$/);
    await expect(
      page.getByRole("heading", { name: "Ordering in a Restaurant" }),
    ).toBeVisible();
    await expectNoSeriousA11yViolations(page, "SimulationBriefing");

    // Begin live conversation
    await page.getByRole("button", { name: "Begin conversation" }).click();
    await expect(page.getByText(/Willkommen in unserem Restaurant/i)).toBeVisible();

    // Reveal a local hint phrase via "Help me"
    await page.getByRole("button", { name: "Help me" }).click();
    await expect(page.getByText(/Speisekarte/i).first()).toBeVisible();

    // Send a typed learner turn
    await page
      .getByPlaceholder("Type your reply in the target language...")
      .fill("Guten Tag! Ich möchte bitte eine Suppe.");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByText("Guten Tag! Ich möchte bitte eine Suppe.")).toBeVisible();
    await expect(page.getByText("Done").first()).toBeVisible();
    await expectNoSeriousA11yViolations(page, "SimulationRoomLive");

    // End conversation via confirmation Dialog
    await page.getByRole("button", { name: "End conversation" }).click();
    await expect(
      page.getByRole("heading", { name: "End this conversation?" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "End and see summary" }).click();

    // Verify ungraded report (no score, pronunciation not assessed)
    await expect(page.getByText(/No score · Ungraded practice/i)).toBeVisible();
    await expect(page.getByText(/Not assessed in this version/i).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Useful Phrases for Next Time" })).toBeVisible();
    await expectNoSeriousA11yViolations(page, "SimulationReport");

    // Verify simulation appears in Unified History
    await page.getByRole("button", { name: "View History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expect(page.getByText(/Simulation · restaurant_order/i).first()).toBeVisible();
  });

  test("M27 mobile nav drawer, dark mode shell Axe, hash redirects, and reduced motion", async ({
    page,
  }) => {
    await signInAndAcceptConsent(page, "HygieneUser");

    // Legacy item hash redirects
    await page.goto("/#mock=missing-mock-id");
    await expect(page).toHaveURL(/\/mock\/missing-mock-id$/);
    await page.goto("/#lesen=missing-lesen-id");
    await expect(page).toHaveURL(/\/lesen\/missing-lesen-id$/);
    await page.goto("/");

    // Dark mode toggle via Avatar menu -> Preferences (Light/Dark/System) + Axe checks
    await page.getByRole("button", { name: /HygieneUser account menu/i }).click();
    await page.getByRole("menuitem", { name: "Preferences" }).click();
    await expect(page).toHaveURL(/\/preferences$/);
    await page.getByRole("button", { name: "Dark", exact: true }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expectNoSeriousA11yViolations(page, "Preferences (Dark)");

    const nav = page.getByRole("navigation", { name: "Primary navigation" });
    await nav.getByRole("link", { name: "Home" }).click();
    await expectNoSeriousA11yViolations(page, "Home (Dark)");

    await nav.getByRole("link", { name: "Simulations" }).click();
    await expect(page).toHaveURL(/\/simulations$/);
    await expectNoSeriousA11yViolations(page, "Simulations (Dark)");

    await page.getByRole("button", { name: /HygieneUser account menu/i }).click();
    await page.getByRole("menuitem", { name: "History" }).click();
    await expect(page).toHaveURL(/\/history$/);
    await expectNoSeriousA11yViolations(page, "History (Dark)");

    // Mobile 375px bottom bar + More drawer navigation
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto("/");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(overflow).toBe(false);

    const mobileNav = page.getByRole("navigation", { name: "Mobile navigation" });
    await expect(mobileNav).toBeVisible();
    await mobileNav.getByRole("button", { name: "More" }).click();
    await expect(page.getByRole("heading", { name: "Navigation" })).toBeVisible();
    await page.getByRole("dialog").getByRole("link", { name: /About/i }).click();
    await expect(page).toHaveURL(/\/about$/);
    await expect(page.getByText(/Built by Lakshmana Kannan/i)).toBeVisible();
    await expectNoSeriousA11yViolations(page, "About (Mobile Dark)");

    // Reduced motion disables entrance animations
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/simulations");
    const animName = await page.evaluate(() => {
      const el = document.querySelector(".rz-enter");
      return el ? getComputedStyle(el).animationName : "none";
    });
    expect(animName).toBe("none");
  });
});
