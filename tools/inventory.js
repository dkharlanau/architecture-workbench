;(() => {
  const cards = data.inventory;
  const landing = document.body.dataset.start === "inventory";
  const drafts = new Map(cards.map(item => [item.id, {
    choice: null, reason: "", minute: data.cases[item.id]?.clock?.due
  }]));
  const query = el("invQuery"), topic = el("invTopic"), list = el("invList"), mobile = el("invMobile");
  let currentCard;

  const ignore = new Set(data.inventoryIgnore);
  const token = new RegExp(data.inventoryToken, "g");

  // Keep the ranking in step with tools/inventory.py.
  function weight(item, word) {
    if (item.terms.includes(word)) return 4;
    if (item.mentions.includes(word)) return 3;
    if (word.length < 3) return 0;
    if (item.terms.some(t => t.startsWith(word))) return 2;
    return Number(item.mentions.some(t => t.startsWith(word)));
  }

  function matches() {
    const text = query.value.trim().toLowerCase();
    if (!text) return cards;
    const tokens = text.match(token) || [];
    const phrase = tokens.join(" ");
    const exact = cards.filter(item => phrase && item.phrases.includes(phrase));
    if (exact.length) return exact;
    const terms = [...new Set(tokens.filter(word => !ignore.has(word)))];
    return cards.map(item => {
      const score = terms.reduce((sum, word) => sum + weight(item, word), 0);
      return {item, score:score + Number(terms.includes(item.id))};
    }).filter(hit => hit.score).sort((a,b) => b.score - a.score).map(hit => hit.item);
  }

  function showCaseStart() {
    // When the search box sticks, keep the result beside it without moving focus.
    const start = el(currentCard ? "invCard" : "invEmpty");
    if (start.getBoundingClientRect().top < 0 && getComputedStyle(query.closest(".invIndex")).position === "sticky") {
      start.scrollIntoView({block:"start"});
    }
  }

  function renderMatches(preferred) {
    // Search first. A filter must not turn an exact match into a guess.
    const all = matches();
    const hits = all.filter(item => !topic.value || item.topic === topic.value);
    list.replaceChildren();
    mobile.replaceChildren();
    list.scrollTop = 0;
    put("invTotal", hits.length + (hits.length === 1 ? " case" : " cases"));
    el("invClear").hidden = !query.value;
    el("invCard").hidden = mobile.hidden = list.hidden = !hits.length;
    el("invEmpty").hidden = !!hits.length;
    if (!hits.length) {
      currentCard = null;
      const hint = all.length ? (all.length === 1 ? "One match" : all.length + " matches") +
        " outside " + topic.value + "." : "";
      put("invCurrent", hint ? ". " + hint : "");
      put("invEmptyTitle", hint ? "No match in " + topic.value : "No matching case");
      put("invEmptyHint", hint || "Try a shorter symptom like “refund”, “late alert” or “two workers”.");
      el("invWiden").hidden = !hint;
      showCaseStart();
      return;
    }
    for (const item of hits) {
      const b = node("button", item.label);
      b.value = item.id;
      b.append(node("small", item.lab + " · " + item.kind));
      b.onclick = () => {
        choose(item);
        showCaseStart();
      };
      list.append(b);
      const option = node("option", item.label);
      option.value = item.id;
      mobile.append(option);
    }
    choose(hits.find(item => item.id === preferred) || hits[0]);
    showCaseStart();
    if (preferred && list.clientHeight) {
      const selected = list.querySelector('[aria-pressed="true"]');
      list.scrollTop = selected.getBoundingClientRect().top - list.getBoundingClientRect().top - 5;
    }
  }

  function planSummary(item, option) {
    const key = [...option.blocks].sort().join(",");
    const example = data.cases[item.id];
    const plans = example.deadlines?.[drafts.get(item.id).minute] || example.plans;
    const plan = plans[key];
    if (plan.gaps.length) return "Open gap — " + plan.gaps.join(". ") + ". " + (plan.timing || "");
    if (!plan.recorded && !plan.reference) return "The inputs fit. This combination has no matching lab run.";
    return "This combination appears in " + item.lab + ". " + (plan.timing || "");
  }

  function showChecks() {
    const {choice} = drafts.get(currentCard.id);
    const option = currentCard.options[choice];
    const hasBuilder = Object.hasOwn(data.cases, currentCard.id);
    el("invPlan").hidden = !hasBuilder;
    el("invBuilder").hidden = choice !== null && !option.blocks;
    put("invBuilder", choice === null ? "Open lab design" : "Test in builder");
    if (hasBuilder) {
      const summary = choice === null ? "" : option.blocks ? planSummary(currentCard, option) :
        "This manual option needs a walkthrough. The builder covers the automated repair.";
      el("invFit").classList.toggle("warn", summary.startsWith("Open gap"));
      put("invFit", summary);
    }
    const checks = el("invCheck");
    checks.replaceChildren(node("h3", choice === null ? "Acceptance checks" : "Acceptance check"));
    if (choice === null) {
      const alternatives = node("ol", "");
      for (const option of currentCard.options) alternatives.append(node("li", option.check));
      checks.append(alternatives);
    } else checks.append(node("p", currentCard.options[choice].check));
    el("invUndo").disabled = choice === null;
  }

  function choose(item) {
    currentCard = item;
    put("invCurrent", ". Showing " + item.label);
    const draft = drafts.get(item.id);
    for (const b of list.children) {
      b.setAttribute("aria-pressed", String(b.value === item.id));
      b.tabIndex = b.value === item.id ? 0 : -1;
    }
    mobile.value = item.id;
    // Only a known case ID belongs in the address. Keep search and notes in this tab.
    if (landing && location.hash !== "#" + item.id) {
      try { history.replaceState(null, "", "#" + item.id); } catch { /* A local file may disallow history edits. */ }
    }
    put("invOrigin", item.lab + " · " + item.kind);
    put("invOwner", "Owner · " + item.owner);
    put("invTitle", item.title);
    put("invRule", item.rule);
    el("invFlow").replaceChildren(...item.flow.map(step => node("li", step)));
    put("invPredict", item.predict);
    put("invDemo", item.id === "ems" ? "Open test plan" : item.id === "api" ? "Check responses" : "Open demo");
    el("invReveal").hidden = !item.result || item.id === "api";
    put("invSkill", "Open $" + item.skillName);
    put("invResult", item.result || "");
    reveal(false);
    put("invLimit", item.limit);
    el("invTools").open = false;
    put("invCopied", "");
    put("invPrompt", "Use $" + item.skillName + " with " + item.lab + " in the Architecture Workbench. " +
      "Use synthetic data. " + item.rule + " Start by asking “" + item.predict + "” Wait for my prediction. " +
      (item.result ? "Show the evidence and its limits. " : "Prepare a brief only for WB-115. Keep it open. Explain what a licensed test would need to measure. ") +
      "Compare “" + item.options[0].title + "” with “" + item.options[1].title + "”. " +
      "Give me a check for each option. " + item.challenge);
    put("invPath", item.source + " · " + item.skillPath);
    put("invCommand", item.command || "");
    el("invCommand").hidden = !item.command;
    el("invDeadline").hidden = draft.minute === undefined;
    el("invMinutes").replaceChildren();
    if (draft.minute !== undefined) {
      for (const minute of Object.keys(data.cases[item.id].deadlines)) {
        const option = node("option", minute + " minutes");
        option.value = minute;
        el("invMinutes").append(option);
      }
      el("invMinutes").value = String(draft.minute);
    }
    const options = el("invOptions");
    options.replaceChildren();
    item.options.forEach(({title, reason}, i) => {
      const label = node("label", ""), input = document.createElement("input");
      input.type = "radio";
      input.name = "proposal";
      input.value = String(i);
      input.checked = draft.choice === i;
      input.onchange = () => { draft.choice = i; showChecks(); };
      const body = node("span", "");
      body.append(node("strong", title), node("small", reason));
      label.append(input, body);
      options.append(label);
    });
    showChecks();
    put("invChallenge", item.challenge);
    el("invReason").value = draft.reason;
  }

  function reveal(open) {
    el("invResult").hidden = !open;
    const b = el(currentCard.id === "api" ? "invDemo" : "invReveal");
    el("invDemo").removeAttribute("aria-expanded");
    b.setAttribute("aria-expanded", String(open));
    b.textContent = open ? "Hide result" : currentCard.id === "api" ? "Check responses" : "Reveal result";
  }

  function showInventory() {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed", "false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed", "false"));
    el("inventory").hidden = false;
    el("invShortcuts").append(el("cases"), el("experiments"));
    el("inventoryTab").setAttribute("aria-pressed", "true");
    document.body.classList.add("browsing");
    put("scope", "Synthetic cases · The examples use the last workshop build. Skills are proposed workflows. " +
      "Check your own assumptions before relying on a decision.");
  }

  function focusHeading() {
    const title = document.querySelector("main > section:not([hidden]) h1");
    if (title) {
      title.tabIndex = -1;
      title.focus({preventScroll:true});
      title.scrollIntoView({block:"nearest"});
    }
  }

  function openDemo() {
    const id = currentCard.id;
    if (id === "api") return reveal(el("invResult").hidden);
    if (Object.hasOwn(data.cases, id)) load(id);
    else {
      const tab = {ems:"sensors", replay:"eventReplay"}[id] || id;
      el(tab + "Tab").click();
      // Start at the incident described on the card. Direct lab links keep their own defaults.
      const scenario = {
        alerts: '#alertCases [value="late"]',
        contracts: '#contractServer [data-key="required"]',
        sensors: '#scenarioList [data-choice="early"]',
        ems: '#platform [data-choice="ems"]'
      }[id];
      if (scenario) document.querySelector(scenario).click();
    }
    focusHeading();
  }

  function decisionText(item) {
    const {choice,reason,minute} = drafts.get(item.id);
    const proposal = choice === null ? "Open for review" : item.options[choice].title;
    const checks = choice === null ? item.options : [item.options[choice]];
    const option = item.options[choice];
    const notes = reason.trim() ? reason.trim().split("\n").map(line => "> " + line).join("\n") :
      "Open — confirm the assumptions with the owner.";
    return [
      "# " + item.title, "", "**Draft · Synthetic example · " + item.lab + "**",
      "", "Owner role — " + item.owner, "", "## Rule and context", "", item.rule,
      "", item.flow.join(" → "), "", "## Options and risks", "",
      ...item.options.map(({title,reason}) => "- **" + title + "** — " + reason),
      "", "## Proposal", "", proposal,
      ...(minute === undefined ? [] : ["", "Draft deadline — " + minute + " minutes after approval, inclusive."]),
      ...(option?.blocks ? ["", planSummary(item, option), "",
        "    python3 tools/workbench.py compose " + item.id + " " + option.blocks.join(" ") +
        (minute === undefined ? "" : " --due " + minute)] : []),
      "", "## Reasoning and assumptions", "", notes,
      "", "## Reference evidence", "", item.kind,
      ...(item.result ? ["", item.result] : []), "", item.limit,
      "", "The example does not validate a changed design or a production system.",
      "", "## Acceptance checks", "", ...checks.map(option => "- **" + option.title + "** — " + option.check),
      "", "## When to reconsider", "", item.challenge,
      "", "## Reproduce and review", "", item.source, ...(item.command ? ["", "    " + item.command] : []),
      "", "Proposed skill — $" + item.skillName + " (" + item.skillPath + ")", ""
    ].join("\n");
  }

  for (const area of new Set(cards.map(item => item.topic))) topic.append(node("option", area));
  list.onkeydown = event => {
    const button = event.target;
    const next = {ArrowUp:button.previousElementSibling, ArrowDown:button.nextElementSibling,
      Home:list.firstElementChild, End:list.lastElementChild}[event.key];
    if (next instanceof HTMLButtonElement) {
      event.preventDefault();
      next.click();
      next.focus();
    }
  };
  query.oninput = topic.onchange = () => renderMatches();
  query.onkeydown = event => {
    if (event.key === "Enter" && currentCard) el("invTitle").focus();
    if (event.key === "ArrowDown" && currentCard) {
      event.preventDefault();
      (mobile.offsetWidth ? mobile : list.querySelector('[aria-pressed="true"]')).focus();
    }
    if (event.key === "Escape") el("invClear").click();
  };
  mobile.onchange = () => choose(cards.find(item => item.id === mobile.value));
  el("invWiden").onclick = () => { topic.value = ""; renderMatches(); query.focus(); };
  el("invReset").onclick = () => { topic.value = ""; el("invClear").click(); };
  el("invClear").onclick = () => { query.value = ""; renderMatches(); query.focus(); };
  el("inventoryTab").onclick = () => {
    if (building && key === currentCard?.id && current.clock) {
      drafts.get(key).minute = due;
      el("invMinutes").value = String(due);
      showChecks();
    }
    showInventory();
    query.focus();
  };
  el("invMinutes").onchange = event => {
    drafts.get(currentCard.id).minute = Number(event.target.value);
    showChecks();
  };
  el("invDemo").onclick = openDemo;
  el("invReveal").onclick = () => reveal(el("invResult").hidden);
  el("invBuilder").onclick = () => {
    const {minute, choice} = drafts.get(currentCard.id);
    const option = currentCard.options[choice];
    load(currentCard.id);
    if (minute !== undefined) setDeadline(minute);
    select(option?.blocks || current.blocks);
    mode(true);
    focusHeading();
  };
  el("invSkill").onclick = () => {
    el("skillsTab").click();
    const b = Array.from(el("lessonList").children).find(b => b.dataset.choice === currentCard.skillName);
    b.click();
    b.focus();
  };
  el("invCopy").onclick = async () => {
    const item = currentCard;
    try {
      await navigator.clipboard.writeText(el("invPrompt").textContent);
      if (currentCard === item) put("invCopied", "Prompt copied.");
    } catch {
      if (currentCard !== item) return;
      const prompt = el("invPrompt");
      prompt.focus();
      window.getSelection().selectAllChildren(prompt);
      put("invCopied", "Prompt selected. Use your browser’s Copy command.");
    }
  };
  el("invUndo").onclick = () => {
    drafts.get(currentCard.id).choice = null;
    for (const radio of el("invOptions").querySelectorAll("input")) radio.checked = false;
    showChecks();
    el("invOptions").querySelector("input").focus();
  };
  el("invReason").oninput = event => { drafts.get(currentCard.id).reason = event.target.value; };
  el("invSave").onclick = () => saveMarkdown(currentCard.id + "-proposal.md", decisionText(currentCard));

  if (landing) {
    showInventory();
    window.addEventListener("hashchange", () => {
      const id = location.hash.slice(1);
      if (!drafts.has(id)) return;
      query.value = topic.value = "";
      showInventory();
      renderMatches(id);
    });
  }
  renderMatches(location.hash.slice(1));
})();
