#!/usr/bin/env python3
"""Carb Tune Journal — Playwright UI tests.
Run: /tmp/pw3/bin/python test_ui.py
Serves the staging dir on 127.0.0.1:8934 and drives the real app in
Chromium. Google Fonts hosts are expected to fail in the VM sandbox
(the app falls back to system fonts); any other failed request or
page error fails the run.

Covers: app load + 1990 Treatment, sample journal, Data tab
export/import round-trip, diagnosis handoff (paste intake +
confirm), all three wizard paths end to end (S&S Super E 10 steps,
Keihin CV40 6 steps, generic 4 steps — current counts after the
weather step was added in batch 1), jetting correction table /
parts-core prices + torque, ZIP elevation lookup, checklists, and
logging a jet change through the form.
"""
import http.server
import json
import os
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

def goto_tab(page, selector):
    """Click a nav tab, opening the More row first if it lives there."""
    el = page.locator(selector).first
    if not el.is_visible():
        page.click("#nav-more")
    el.click()

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8934
BASE = "http://127.0.0.1:%d/index.html" % PORT

FONT_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")

passed = 0
failed = 0
failures = []


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print("  ok:", name)
    else:
        failed += 1
        failures.append(name)
        print("  FAIL:", name)


def serve():
    os.chdir(HERE)
    handler = http.server.SimpleHTTPRequestHandler
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    httpd.serve_forever()


def select_carb(page, select_id, nickname):
    """Pick a carb in a <select> by nickname substring (option labels
    are 'Nickname — Bike name (status)'). Dispatches change."""
    page.evaluate("""([sel, nick]) => {
      const el = document.getElementById(sel);
      const opt = Array.from(el.options).find(o => o.textContent.includes(nick));
      if (!opt) throw new Error('no carb option matching ' + nick + ' in #' + sel);
      el.value = opt.value;
      el.dispatchEvent(new Event('change', { bubbles: true }));
    }""", [select_id, nickname])


def wait_progress(page, text, timeout=5000):
    page.wait_for_function(
        "() => document.getElementById('wizard-progress') && "
        "document.getElementById('wizard-progress').textContent.includes(%s)"
        % json.dumps(text), timeout=timeout)


def wait_toast(page, text, timeout=5000):
    page.wait_for_function(
        "() => document.getElementById('toast') && "
        "document.getElementById('toast').innerText.includes(%s)"
        % json.dumps(text), timeout=timeout)


HANDOFF = {
    "format": "pocket-garage-handoff", "version": 1, "kind": "diagnosis-to-carb",
    "sentAt": "2026-11-24T18:00:00.000Z", "from": "evo-diagnostic",
    "bike": {"rosterKey": "b1", "name": "1995 Harley-Davidson Fat Boy (demo)"},
    "payload": {
        "treeId": "carb-running", "treeTitle": "Running rich / poor idle",
        "topCause": "Pilot jet too large",
        "cause": "Pilot jet too large — idle mixture screw has no effect",
        "test": "Screw the mixture screw all the way in: if the idle does not stumble, the pilot is too big",
        "fix": "Fit one size smaller pilot jet, then re-adjust the mixture screw",
        "urgency": "medium", "safeToRide": "Likely rideable — running rich at idle. Fix soon.",
        "confidencePct": 62, "wizardStepId": "cv-mixture", "wizardOutcome": "rich",
        "carbModelHint": "Keihin CV40",
    },
}


def main():
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    time.sleep(0.5)
    errors = []
    bad_requests = []
    font_failures = []
    resource_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844})  # phone-first
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))

        def on_console(m):
            if m.type != "error":
                return
            if m.text.startswith("Failed to load resource"):
                resource_errors.append(m.text)
            elif not any(h in m.text for h in FONT_HOSTS):
                errors.append(m.text)
        page.on("console", on_console)
        page.on("requestfailed", lambda r: font_failures.append(r.url) if any(h in r.url for h in FONT_HOSTS) else bad_requests.append(r.url))
        page.on("response", lambda r: font_failures.append(r.url) if r.status >= 400 and any(h in r.url for h in FONT_HOSTS) else (bad_requests.append(r.url) if r.status >= 400 else None))

        print("== load + sample data ==")
        page.goto(BASE)
        page.wait_for_selector(".navbtn", timeout=15000)
        check("seven nav tabs, three primary + More", page.locator(".navbtn").count() == 7 and page.locator("#nav-more").count() == 1)
        check("data-theme=1990 on <html>",
              page.evaluate("document.documentElement.getAttribute('data-theme')") == "1990")
        check("journal view active on load",
              page.locator("#view-journal.active").count() == 1)
        check("empty journal teaches the app",
              "Start with your bike" in page.locator("#onboard").inner_text())
        goto_tab(page, '[data-view="data"]')
        page.wait_for_selector("#view-data.active", timeout=5000)
        page.click("#sample-btn")
        page.wait_for_function(
            "() => document.getElementById('journal-current').innerText.includes('Stock CV40')",
            timeout=5000)
        wait_toast(page, "Demo Fat Boy added")
        cur = page.locator("#journal-current").inner_text()
        check("current setup shows the Stock CV40", "Stock CV40" in cur)
        check("current main jet folded to 175", "175" in cur)
        check("pilot still factory 42", "42" in cur and "STOCK" in cur)
        check("main jet flagged off-stock", "≠ stock" in cur)
        check("baseline source is cited",
              "#99482-98" in cur)
        hist = page.locator("#journal-history").inner_text()
        check("history shows entry #2", "#2" in hist)
        check("history delta reads 170 → 175", "170 → 175" in hist)
        check("sample plug reading is eggshell/off-white",
              "eggshell/off-white" in hist)

        print("== data tab: export / import ==")
        goto_tab(page, '[data-view="data"]')
        page.wait_for_selector("#view-data.active", timeout=5000)
        check("data counts read 1 bike, 2 carbs, 2 entries",
              page.locator("#data-counts").inner_text() == "1 bikes · 1 carbs · 2 entries")
        export_path = "/tmp/carb-export-test.json"
        with page.expect_download(timeout=15000) as dl_info:
            page.click("#export-btn")
        dl = dl_info.value
        dl.save_as(export_path)
        with open(export_path) as f:
            data = json.load(f)
        check("export is valid JSON with the sample journal",
              len(data["bikes"]) == 1 and len(data["carbs"]) == 1
              and len(data["entries"]) == 2)
        check("export keeps the sample bike",
              any(b["name"] == "1995 Harley-Davidson Fat Boy (demo)" for b in data["bikes"].values()))
        # Import the same file back via paste (replace path, confirm).
        with open(export_path) as f:
            exported = f.read()
        page.fill("#import-text", exported)
        page.once("dialog", lambda d: d.accept())
        page.click("#import-btn")
        wait_toast(page, "Imported: 1 bikes, 1 carbs, 2 entries.")
        # Garbage import is refused, nothing changes.
        page.fill("#import-text", "this is not json")
        page.click("#import-btn")
        wait_toast(page, "Import failed")
        check("counts unchanged after a refused import",
              page.locator("#data-counts").inner_text() == "1 bikes · 1 carbs · 2 entries")

        print("== handoff: paste + confirm ==")
        page.fill("#handoff-paste-text", json.dumps(HANDOFF))
        page.click("#handoff-paste-btn")
        page.wait_for_selector("#handoff-box .card", timeout=5000)
        box = page.locator("#handoff-box")
        check("confirm card names the diagnosis",
              "Diagnosis arrived" in box.inner_text()
              and "Pilot jet too large" in box.inner_text())
        check("handoff matched the sample bike by name",
              "matched by name" in box.inner_text())
        check("handoff opens the wizard for the Stock CV40",
              "Opens the wizard for: Stock CV40 (Keihin CV40)" in box.inner_text())
        check("handoff suggests the CV40 mixture step",
              "Suggested step:" in box.inner_text()
              and "Pilot / idle circuit first" in box.inner_text())
        check("bad outcome is flagged, not forced",
              "only records done / not done" in box.inner_text())
        page.click("[data-handoff-confirm]")
        page.wait_for_selector("#view-wizard.active", timeout=5000)
        wait_toast(page, "Handoff ready")
        wiz = page.locator("#wizard-steps")
        check("handoff banner sits on the suggested step",
              "From the Evo Diagnostic:" in wiz.inner_text()
              and "Pilot jet too large" in wiz.inner_text())
        check("banner says tap the answer yourself",
              "Tap the answer that matches what the bike did" in wiz.inner_text())

        print("== wizard: CV40 path (6 steps) ==")
        wait_progress(page, "0/6 steps done — Stock CV40 (Keihin CV40)")
        check("CV40 path has 6 steps", page.locator("#wizard-steps .wiz").count() == 6)
        check("CV40 steps are done/not-done only (no outcome buttons)",
              page.locator("[data-wiz-outcome]").count() == 0)
        titles = page.locator("#wizard-steps .wiz h3").all_inner_texts()
        check("CV40 steps run pilot → needle → main",
              titles[1].startswith("2. Pilot") and titles[2].startswith("3. Needle")
              and titles[3].startswith("4. Main jet last"))
        check("CV40 altitude step is second-to-last",
              titles[4].startswith("5. Riding somewhere higher"))
        check("CV40 weather step is last, COMMUNITY, cites ER_166 §74",
              titles[5].startswith("6. Hot, humid, or cold day")
              and "COMMUNITY" in titles[5]
              and "ER_166 §74" in page.locator("#wizard-steps .wiz").nth(5).inner_text()
              and "cool, dry day" in page.locator("#wizard-steps .wiz").nth(5).inner_text())
        check("CV40 home elevation shown from the bike",
              "Home elevation: 1,000 ft" in wiz.inner_text())
        for step, n in [("cv-baseline", 1), ("cv-mixture", 2), ("cv-needle", 3),
                      ("cv-main", 4)]:
            page.click('[data-wiz-done="%s"]' % step)
            wait_progress(page, "%d/6 steps done" % n)
        check("four CV40 done-steps recorded", True)
        page.click('[data-wiz-done="cv-weather"]')
        wait_progress(page, "5/6 steps done")
        page.fill("#wiz-ride-ft", "6903")
        page.click("[data-wiz-alt]")
        page.wait_for_selector("#wiz-alt-advice .wiz-result", timeout=5000)
        advice = page.locator("#wiz-alt-advice").inner_text()
        check("altitude check at 6,903 ft reads richer",
              "runs richer" in advice)
        check("altitude advice says mixture screw first",
              "mixture screw first" in advice)
        # The altitude check deliberately does not re-render (it would
        # wipe the advice box); re-enter the tab to see the count land.
        page.click('[data-view="wizard"]')
        wait_progress(page, "6/6 steps done — Stock CV40 (Keihin CV40)")

        print("== add a bike + S&S Super E carb ==")
        page.click('[data-view="bikes"]')
        page.wait_for_selector("#view-bikes.active", timeout=5000)
        page.fill("#bike-name", "Test Fat Boy")
        page.fill("#bike-year", "1995")
        page.fill("#bike-make", "Harley-Davidson")
        page.fill("#bike-model", "Fat Boy")
        page.fill("#bike-elevation", "1152")
        page.click("#bike-form button[type='submit']")
        wait_toast(page, "Bike added: Test Fat Boy")
        fat_card = page.locator("#bikes-list article", has_text="Test Fat Boy")
        check("new bike card shows its home elevation",
              "1,152 ft" in fat_card.inner_text())
        # The carb form's bike select defaults to the
        # alphabetically-first bike — pick the new one explicitly.
        page.locator("#carb-bike").select_option(label="Test Fat Boy")
        page.fill("#carb-model", "S&S Super E")
        page.fill("#carb-nickname", "Super E")
        page.click("#carb-form button[type='submit']")
        wait_toast(page, "Carb added: Super E")
        check("S&S carb listed on the bike card",
              "Super E — S&S Super E" in fat_card.inner_text())

        print("== wizard: S&S path (10 steps) ==")
        page.click('[data-view="wizard"]')
        select_carb(page, "wizard-carb", "Super E — Test Fat Boy")
        wait_progress(page, "0/10 steps done — Super E (S&S Super E)")
        check("S&S path has 10 steps", page.locator("#wizard-steps .wiz").count() == 10)
        ss_titles = page.locator("#wizard-steps .wiz h3").all_inner_texts()
        check("S&S steps run intermediate before main, pump last",
              ss_titles[4].startswith("5. Intermediate")
              and ss_titles[5].startswith("6. Main jet")
              and ss_titles[7].startswith("8. Accelerator pump"))
        check("S&S roll-off step is UNVERIFIED, NOT in S&S",
              "UNVERIFIED" in ss_titles[6]
              and "NOT in S&S" in page.locator("#wizard-steps .wiz").nth(6).inner_text())
        check("S&S altitude second-to-last, weather last",
              ss_titles[8].startswith("9. Riding somewhere higher")
              and ss_titles[9].startswith("10. Hot, humid, or cold day"))
        for step, n in [("ss-baseline", 1), ("ss-warm", 2), ("ss-idle", 3), ("ss-pump-off", 4)]:
            page.click('[data-wiz-done="%s"]' % step)
            wait_progress(page, "%d/10 steps done" % n)
        page.click('[data-wiz-outcome="ss-intermediate:lean"]')
        wait_progress(page, "5/10 steps done")
        check("intermediate lean answer says one size larger",
              "Go ONE size larger on the intermediate jet" in wiz.inner_text())
        check("lean answer offers the log button",
              page.locator('[data-wiz-log="ss-intermediate"]').count() == 1)
        page.click('[data-wiz-log="ss-intermediate"]')
        page.wait_for_selector("#view-journal.active", timeout=5000)
        wait_toast(page, 'Enter the new jet size in "Slow / pilot jet"')
        check("log jump pre-fills altitude from the bike",
              page.locator("#log-altitude_ft").input_value() == "1152")
        page.click('[data-view="wizard"]')
        wait_progress(page, "5/10 steps done — Super E (S&S Super E)")
        page.click('[data-wiz-outcome="ss-main:lean"]')
        wait_progress(page, "6/10 steps done")
        check("main lean answer says .004 in. larger",
              "Increase the main jet by .004 in." in wiz.inner_text())
        check("main lean answer offers the log button",
              page.locator('[data-wiz-log="ss-main"]').count() == 1)
        page.click('[data-wiz-outcome="ss-rolloff:clean"]')
        wait_progress(page, "7/10 steps done")
        check("roll-off clean answer reads within one size",
              "within one size" in wiz.inner_text())
        page.click('[data-wiz-done="ss-pump"]')
        wait_progress(page, "8/10 steps done")
        page.fill("#wiz-ride-ft", "6903")
        page.click("[data-wiz-alt]")
        page.wait_for_selector("#wiz-alt-advice .wiz-result", timeout=5000)
        check("S&S altitude check reads richer too",
              "runs richer" in page.locator("#wiz-alt-advice").inner_text())
        page.click('[data-wiz-done="ss-weather"]')
        wait_progress(page, "10/10 steps done — Super E (S&S Super E)")

        print("== wizard: generic path (4 steps) ==")
        page.click('[data-view="bikes"]')
        page.locator("#carb-bike").select_option(label="Test Fat Boy")
        page.fill("#carb-model", "Mikuni HSR42")
        page.fill("#carb-nickname", "Mikuni")
        page.click("#carb-form button[type='submit']")
        wait_toast(page, "Carb added: Mikuni")
        page.click('[data-view="wizard"]')
        select_carb(page, "wizard-carb", "Mikuni — Test Fat Boy")
        wait_progress(page, "0/4 steps done — Mikuni (Mikuni HSR42)")
        check("generic path has 4 steps", page.locator("#wizard-steps .wiz").count() == 4)
        gen_titles = page.locator("#wizard-steps .wiz h3").all_inner_texts()
        check("generic path starts from a cited baseline",
              gen_titles[0].startswith("1. Start from a cited baseline"))
        check("generic altitude third, weather last",
              gen_titles[2].startswith("3. Riding somewhere higher")
              and gen_titles[3].startswith("4. Hot, humid, or cold day"))
        page.click('[data-wiz-done="gen-baseline"]')
        wait_progress(page, "1/4 steps done")
        page.click('[data-wiz-done="gen-order"]')
        wait_progress(page, "2/4 steps done")
        page.fill("#wiz-ride-ft", "6903")
        page.click("[data-wiz-alt]")
        page.wait_for_selector("#wiz-alt-advice .wiz-result", timeout=5000)
        check("generic altitude check reads richer",
              "runs richer" in page.locator("#wiz-alt-advice").inner_text())
        page.click('[data-wiz-done="gen-weather"]')
        wait_progress(page, "4/4 steps done — Mikuni (Mikuni HSR42)")

        print("== ZIP elevation lookup ==")
        page.click('[data-view="bikes"]')
        fat_card = page.locator("#bikes-list article", has_text="Test Fat Boy")
        fat_card.locator("input[id^='zip-']").fill("86001")
        fat_card.locator("[data-elev-zip]").click()
        wait_toast(page, "Flagstaff (86001): 6,903 ft")
        check("ZIP lookup saves Flagstaff as home elevation",
              "6,903 ft" in fat_card.inner_text()
              and "zip:86001" in fat_card.inner_text())

        print("== reference: factory table + parts core ==")
        goto_tab(page, '[data-view="reference"]')
        page.wait_for_selector("#view-reference.active", timeout=5000)
        ref = page.locator("#view-reference").inner_text()
        check("factory table lists the 49-state main jet 170",
              "Main jet — 49-state" in ref and "170" in ref)
        check("factory table lists the float spec",
              "0.413–0.453 in." in ref)
        parts = page.locator("#ref-parts").inner_text()
        check("parts core prices the main jet ($6.26, Dennis Kirk)",
              "$6.26" in parts and "Dennis Kirk" in parts)
        check("parts core prices the pilot jet ($4.99, J&P Cycles)",
              "$4.99" in parts and "J&P Cycles" in parts)
        check("parts core gives the manifold torque",
              "15-17 ft-lbs (20-23 Nm)" in parts)
        check("altitude section says no per-foot table",
              "not a per-foot jet-step table" in page.locator("#ref-altitude").inner_text()
              and "7,000" in page.locator("#ref-altitude").inner_text())
        check("weather section carries the cool, dry day rule",
              "cool, dry day" in page.locator("#ref-weather").inner_text())
        check("AZ ZIP table lists Flagstaff and Phoenix",
              "Flagstaff (86001)" in ref and "6,903 ft" in ref
              and "Phoenix (85004)" in ref and "1,086 ft" in ref)

        print("== checklists ==")
        goto_tab(page, '[data-view="checks"]')
        page.wait_for_selector("#view-checks.active", timeout=5000)
        check("leak checklist starts 0/6",
              "(0/6 done)" in page.locator("#checks-leak").inner_text())
        page.locator('[data-check="leak:0"]').check()
        page.wait_for_function(
            "() => document.getElementById('checks-leak').innerText.includes('(1/6 done)')",
            timeout=5000)
        check("ticking leak step 1 reads 1/6 done", True)

        print("== journal: log a jet change ==")
        page.click('[data-view="journal"]')
        select_carb(page, "journal-carb", "Stock CV40 — 1995 Harley-Davidson Fat Boy (demo)")
        page.fill("#log-main_jet", "195")
        page.fill("#log-date", "2026-11-25")
        page.fill("#log-mileage", "61260")
        page.click("#log-form button[type='submit']")
        wait_toast(page, "Logged entry #3")
        hist = page.locator("#journal-history").inner_text()
        check("new entry #3 shows in history", "#3" in hist)
        check("entry #3 delta reads 175 → 195", "175 → 195" in hist)
        check("current setup now reads main 195",
              "195" in page.locator("#journal-current").inner_text())

        print("== service worker ==")
        sw_ok = False
        for _ in range(10):
            sw_ok = page.evaluate(
                "navigator.serviceWorker.getRegistration().then(r => !!r)")
            if sw_ok:
                break
            time.sleep(1)
        check("service worker registered", sw_ok)

        print("== persistence across reload ==")
        page.reload()
        page.wait_for_selector(".navbtn", timeout=15000)
        page.wait_for_function(
            "() => document.getElementById('journal-current').innerText.includes('Stock CV40')",
            timeout=5000)
        check("entry #3 survives a reload",
              "#3" in page.locator("#journal-history").inner_text())
        page.click('[data-view="wizard"]')
        wait_progress(page, "6/6 steps done — Stock CV40 (Keihin CV40)", timeout=10000)
        check("CV40 wizard progress survives a reload",
              "6/6 steps done" in page.locator("#wizard-progress").inner_text())
        select_carb(page, "wizard-carb", "Super E — Test Fat Boy")
        wait_progress(page, "10/10 steps done — Super E (S&S Super E)", timeout=10000)
        check("S&S wizard progress survives a reload",
              "10/10 steps done" in page.locator("#wizard-progress").inner_text())
        select_carb(page, "wizard-carb", "Mikuni — Test Fat Boy")
        wait_progress(page, "4/4 steps done — Mikuni (Mikuni HSR42)", timeout=10000)
        check("generic wizard progress survives a reload",
              "4/4 steps done" in page.locator("#wizard-progress").inner_text())

        browser.close()

    print()
    unexplained = len(resource_errors) - len(font_failures)
    if unexplained > 0:
        errors.append("%d unexplained resource-load errors: %s" % (unexplained, resource_errors[:unexplained]))
    print("page errors:", errors if errors else "none")
    print("bad requests:", bad_requests if bad_requests else "none")
    print("font failures (sandbox, tolerated):", len(font_failures))
    check("zero page errors", not errors)
    check("zero bad requests (fonts excluded)", not bad_requests)
    print()
    print("%d passed, %d failed." % (passed, failed))
    if failed:
        print("Failures:", ", ".join(failures))
        sys.exit(1)


if __name__ == "__main__":
    main()
