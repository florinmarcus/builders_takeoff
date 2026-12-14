// Runs tests/ui/live_view.html headless: node tests/ui/suite.js URL (the repo served over http, so the test page
// may look inside its frame). Prints the page's verdict ("PASS n" or "FAIL n") and each failed check.
// Run by tests/test_live_page.py (pytest -m ui); production/README.md rule 2.
const {chromium} = require("playwright");
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.route(/^https:/, r => r.abort());
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => /^(PASS|FAIL)/.test(document.title), null, {timeout: 120000});
  console.log(await p.title());
  console.log((await p.$$eval(".fail", e => e.map(x => x.textContent))).join("\n"));
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
