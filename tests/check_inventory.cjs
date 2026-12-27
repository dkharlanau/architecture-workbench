// Optional offline browser check. See factory/README.md for the Playwright setup.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium, firefox, webkit} = require("playwright");
const root = path.resolve(process.argv[2] || ".workbench");
const url = name => pathToFileURL(path.join(root, name + ".html")).href;
const cards = JSON.parse(fs.readFileSync("factory/inventory.json", "utf8"));
const cases = JSON.parse(fs.readFileSync("factory/cases.json", "utf8"));
const catalog = JSON.parse(fs.readFileSync("catalog.json", "utf8")).artifacts;

async function exercise(browser, width) {
  const page = await browser.newPage({viewport: {width, height: 900}, offline: true});
  // Exercise both copy paths without touching the operator's clipboard.
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {value: {
      async writeText(text) {
        if (window.denyCopy) throw new Error("Clipboard unavailable");
        window.copiedPrompt = text;
      }
    }});
  });
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (/^https?:/.test(request.url())) errors.push("External request " + request.url());
  });
  const visible = async id => assert(await page.isVisible("#" + id), id + " should be visible");
  const fits = async key => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    key + " overflows at " + width);
  const select = async id => {
    if (width <= 760) await page.selectOption("#invMobile", id);
    else await page.click('#invList button[value="' + id + '"]');
  };
  const expectCard = async id => {
    assert.equal(await page.inputValue("#invMobile"), id);
    assert.equal(await page.innerText("#invTitle"), cards.find(c => c.id === id).title);
  };
  const download = async () => {
    const [file] = await Promise.all([page.waitForEvent("download"), page.click("#invSave")]);
    const content = fs.readFileSync(await file.path(), "utf8");
    await file.delete();
    return content;
  };
  await page.goto(url("index") + "#credits");
  await visible("inventory");
  await expectCard("credits");
  await page.waitForFunction(() => document.fonts.status === "loaded");
  const tab = process.platform === "darwin" && browser.browserType() === webkit ? "Alt+Tab" : "Tab";
  await page.focus("#skillsTab");
  await page.keyboard.press(tab);
  await page.locator("#invQuery:focus").waitFor();
  if (width > 760) {
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowUp");
    await expectCard("returns");
    await page.keyboard.press("Home");
    await expectCard("orders");
    await page.keyboard.press(tab);
    await page.locator("#invDemo:focus").waitFor();
  }
  for (const [query, id] of [["no receipt", "orders"], ["missing pickup", "pickups"],
    ["no refund", "returns"], ["late alert", "alerts"], ["LAB-004", "sensors"],
    ["SKILL-004", "orders"], ["old till upgrade", "contracts"], ["API upgrade", "contracts"],
    ["sensor replay","sensors"], ["who can release an order","access"], ["EMS", "ems"]]) {
    await page.fill("#invQuery", query);
    await expectCard(id);
  }
  for (const [query, id] of [["Whose five minutes are we counting?", "alerts"],
    ["one row is absent from the pickup manifest", "pickups"],
    ["four calls and only three prices", "usage"], ["carrier refused and refund reply lost", "reservations"],
    ["first scan after the order commits", "alerts"], ["chart blank sensor receipt", "sensors"]]) {
    await page.fill("#invQuery", query);
    await expectCard(id);
    assert((await page.textContent("#invCount")).includes(cards.find(c => c.id === id).label));
  }
  for (const card of cards) {
    for (const text of [card.title, card.label, card.predict || cases[card.id].question, card.challenge]) {
      await page.fill("#invQuery", text);
      assert.equal(await page.inputValue("#invQuery"), text);
      await expectCard(card.id);
      assert.equal(await page.locator("#invMobile option").count(), 1);
    }
  }
  if (width > 760) {
    await page.fill("#invQuery", "late alert");
    await page.locator("#invReason").focus();
    await page.evaluate(() => window.scrollTo(0, document.querySelector("#invReason").offsetTop - 200));
    assert((await page.locator("#invTitle").boundingBox()).y < 0);
    await page.fill("#invQuery", "no receipt");
    await expectCard("orders");
    await page.locator("#invQuery:focus").waitFor();
    for (const id of ["invQuery", "invOwner", "invTitle"]) {
      const box = await page.locator("#" + id).boundingBox();
      assert(box.y >= 0 && box.y + box.height <= 900, id + " must stay visible after the search changes");
    }
  }
  await page.fill("#invQuery", "zqxj");
  await visible("invEmpty");
  assert(!await page.isVisible("#invWiden"));
  assert(!await page.isVisible("#invCard"));
  assert(!page.url().includes("zqxj"));
  await page.click("#invReset");
  const question = "Whose five minutes are we counting?";
  await page.selectOption("#invTopic", {label:"Orders"});
  await page.fill("#invQuery", question);
  await visible("invEmpty");
  assert.equal(await page.innerText("#invEmptyHint"), "One match outside Orders.");
  assert(!await page.isVisible("#invCard"));
  await fits("outside area");
  await page.click("#invWiden");
  await page.locator("#invQuery:focus").waitFor();
  assert.equal(await page.inputValue("#invQuery"), question);
  await expectCard("alerts");
  await page.click("#invClear");
  await page.selectOption("#invTopic", {label:"Warehouse"});
  assert.equal(await page.locator("#invMobile option").count(), cards.filter(c => c.topic === "Warehouse").length);
  // A full question outside the chosen area must not fall through to an unrelated partial match.
  await page.fill("#invQuery", "The order is here. Where’s the receipt?");
  await visible("invEmpty");
  await page.fill("#invQuery", "bruno");
  await visible("invEmpty");
  await page.click("#invReset");
  assert.equal(await page.locator("#invMobile option").count(), cards.length);
  for (const item of cards) {
    await select(item.id);
    await expectCard(item.id);
    assert(!await page.isVisible("#invResult"));
    assert((await page.innerText("#invLimit")).includes(item.limit));
    if (item.id === "ems") {
      assert(!await page.isVisible("#invReveal"));
      assert.match(await page.innerText("#invOrigin"), /Plan only/);
    } else {
      const toggle = item.id === "api" ? "#invDemo" : "#invReveal";
      await page.click(toggle);
      await visible("invResult");
      assert.doesNotMatch(await page.innerText("#invResult"), /undefined|NaN|None/);
      await page.click(toggle);
    }
    await page.click("#invTools summary");
    const skill = (await page.innerText("#invSkill")).split("$")[1];
    assert((await page.innerText("#invPrompt")).includes("$" + skill));
    if (item.id === "orders") {
      await page.click("#invCopy");
      const prompt = await page.innerText("#invPrompt");
      assert.equal(await page.evaluate(() => window.copiedPrompt), prompt);
      await page.evaluate(() => { window.denyCopy = true; });
      await page.click("#invCopy");
      assert.equal(await page.evaluate(() => window.getSelection().toString()), prompt);
    }
    await fits(item.id);
    for (const i of [0,1]) {
      await page.locator("#invOptions input").nth(i).check();
      assert.equal(await page.innerText("#invCheck p"), item.options[i].check);
      const blocks = item.options[i].blocks;
      assert.equal(await page.isVisible("#invBuilder"), !!blocks);
      if (blocks) {
        await page.click("#invBuilder");
        await visible("design");
        assert.equal(await page.innerText("#rule"), await page.textContent("#invRule"));
        assert.deepEqual(await page.locator("#chain li").allTextContents(),
          blocks.map(id => catalog.find(row => row.id === id).block.name));
        if (item.id === "returns" && i === 1) {
          assert.match(await page.innerText("#gaps"), /5 minutes late/);
          await page.click('#dueOptions [value="10"]');
          assert.equal(await page.innerText("#gaps"), "");
        }
        await page.click("#inventoryTab");
        if (item.id === "returns" && i === 1) {
          assert.equal(await page.inputValue("#invMinutes"), "10");
          const revised = await download();
          assert.match(revised, /compose returns PAT-003 PAT-002 --due 10/);
          assert.doesNotMatch(revised, /5 minutes late/);
          await page.selectOption("#invMinutes", "5");
          assert.match(await page.innerText("#invFit"), /5 minutes late/);
        }
      }
    }
    await page.fill("#invReason", "Synthetic choice for " + item.id + ".");
    assert(!page.url().includes("Synthetic"));
    const draft = await download();
    for (const text of [item.lab, item.options[1].title, item.options[1].check, item.challenge, item.limit, "$" + skill, "Synthetic choice for " + item.id + "."]) {
      assert(draft.includes(text), item.id + " missing " + text);
    }
    assert(!draft.includes(item.options[0].check));
    if (item.id === "returns") assert.match(draft, /Credit is 5 minutes late/);
    if (item.id === "orders") assert.match(draft, /no matching lab run/);
    assert.equal(draft.match(/Synthetic choice for /g).length, 1);
    if (item.id === "ems") assert.doesNotMatch(draft, /demo sensors|Recorded bridge run/);
    if (item.id !== "api") {
      await page.click("#invDemo");
      const target = {orders:"show", pickups:"show", returns:"show", replay:"eventReplay", ems:"sensors"}[item.id] || item.id;
      await visible(target);
      if (target === "show") assert((await page.innerText("#lab")).includes(item.lab));
      if (item.id === "ems") assert.match(await page.innerText("#runSource"), /No EMS run/);
      if (item.id === "sensors") assert.match(await page.innerText("#trace"), /never entered/);
      if (item.id === "alerts") assert.match(await page.innerText("#alertSchedule"), /First scan at minute 3/);
      if (item.id === "contracts") assert.match(await page.innerText("#contractFields"), /channel · required/);
      await fits("demo " + item.id);
      await page.click("#inventoryTab");
    }
    await page.click("#invSkill");
    await visible("skills");
    assert.equal(await page.getAttribute('#lessonList [aria-pressed="true"]', "data-choice"), skill);
    await page.click("#inventoryTab");
    await expectCard(item.id);
    assert.equal(await page.inputValue("#invReason"), "Synthetic choice for " + item.id + ".");
    assert(await page.locator("#invOptions input").nth(1).isChecked());
    console.log(width, item.id, "ok");
  }
  await select("orders");
  assert.equal(await page.inputValue("#invReason"), "Synthetic choice for orders.");
  await page.click("#invUndo");
  assert.match(await download(), /Open for review/);
  await page.reload();
  assert.equal(await page.inputValue("#invReason"), "");
  await expectCard("orders");
  await page.click("#invDemo");
  for (let i = 0; i < 5; i++) await page.click("#advance");
  await page.click("#watch summary");
  await page.click("#openAlerts");
  await visible("alerts");
  await page.goto(url("workbench-embed"));
  await visible("show");
  await page.click("#inventoryTab");
  await visible("inventory");
  await fits("embed");
  await page.click("#defenceTab");
  await visible("defence");
  assert.deepEqual(errors, []);
  await page.close();
}

(async () => {
  const engine = process.argv[3] || "chrome";
  const browser = engine === "chrome" ? await chromium.launch({channel: "chrome"}) :
    await ({firefox, webkit})[engine].launch();
  try {
    const widths = [1280, 375, 320];
    if (engine === "firefox") {
      for (const width of widths) await exercise(browser, width);
    } else await Promise.all(widths.map(width => exercise(browser, width)));
    console.log("Offline routes, drafts and skills passed at all three widths.");
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
