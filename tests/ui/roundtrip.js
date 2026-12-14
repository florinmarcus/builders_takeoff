// The live page as the customer uses it, headless (ADR 0071): node tests/ui/roundtrip.js HOME
// The page gets a stand-in for the desktop app's file access, backed by the real folder HOME ("~/" is HOME), so it
// reads HOME/Take-offs/<job>/trace.jsonl and appends to answers.jsonl exactly as installed. This script plays the
// customer: allows access, answers question 1 with Yes, types an answer to question 2, waits for the take-off.
// Prints one JSON line of what it saw. Run by tests/test_live_page.py (pytest -m ui).
const {chromium} = require("playwright");
const fs = require("fs"), path = require("path");
const HOME = process.argv[2];
const PAGE = "file://" + path.resolve(__dirname, "../../plugin/live-view/index.html");
const real = p => {
  if (!p.startsWith("~/")) throw new Error("EPERM: the page must use ~/ paths: " + p);
  const r = path.resolve(HOME, p.slice(2));
  if (!r.startsWith(path.resolve(HOME) + path.sep)) throw new Error("EPERM: outside home: " + p);
  return r;
};
const OPS = {
  readFile: (p, enc) => fs.readFileSync(real(p)).toString(enc === "base64" ? "base64" : "utf8"),
  appendFile: (p, data) => { fs.appendFileSync(real(p), data, "utf8"); },
  readdir: p => fs.readdirSync(real(p), {withFileTypes: true}).map(d => ({name: d.name, isFile: d.isFile(),
    isDirectory: d.isDirectory(), isSymbolicLink: d.isSymbolicLink()})),
};

(async () => {
  const seen = {asked: [], img: null, rows: 0, errors: []};
  const b = await chromium.launch();
  const page = await b.newPage();
  page.on("pageerror", e => seen.errors.push(e.message));
  await page.exposeFunction("btFs", (op, ...a) => {
    try { return {ok: OPS[op](...a)}; }
    catch (e) { return {err: (e.code ? e.code + ": " : "") + e.message}; }
  });
  await page.addInitScript(() => {
    const call = async (op, ...a) => { const r = await window.btFs(op, ...a); if (r.err) throw new Error(r.err); return r.ok; };
    let access = "prompt";
    const desktop = {
      fs: {readFile: (p, e) => call("readFile", p, e), appendFile: (p, d) => call("appendFile", p, d),
           readdir: p => call("readdir", p)},
      permissions: {state: async () => access, request: async () => { access = "granted"; return {"full-access": access}; },
                    manage: async () => {}},
      app: {dock: {setIcon: async () => {}}},
      install: {state: async () => "installed"},
    };
    window.claude = {use: async name => name === "desktop" ? desktop : null};
  });
  await page.route(/^https?:/, r => r.abort());                  // no network: the fonts fall back
  await page.goto(PAGE);
  await page.click("#act", {timeout: 10000});                     // "Allow access to Take-offs"
  await page.waitForSelector("#yes", {timeout: 20000});
  seen.asked.push(await page.textContent(".ask .k"));
  seen.img = (await page.getAttribute(".piece img", "src") || "").slice(0, 22);
  await page.click("#yes");
  await page.waitForFunction(() => /Question 2/.test(document.querySelector(".ask .k")?.textContent || "") &&
    document.querySelector("#txt"), null, {timeout: 20000});
  seen.asked.push(await page.textContent(".ask .k"));
  await page.fill("#txt", "No, about 230 m2 with the garage");
  await page.click("#send");
  await page.waitForSelector("tbody tr", {timeout: 20000});
  seen.rows = await page.$$eval("tbody tr", r => r.length);
  seen.was = await page.textContent("tr.ch .was").catch(() => null);
  console.log(JSON.stringify(seen));
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
