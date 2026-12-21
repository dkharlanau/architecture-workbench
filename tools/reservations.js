;(() => {
  const report = data.reservations;
  const prompts = [
    ["How many units should be free after cancellation?",
      "Seven units are free now. R-17 holds two. Choose the balance you expect after the release.",
      ["10 units", "9 units", "7 units"], 1,
      "Release only the two units held by R-17. Restoring the opening balance would make the unit held by R-18 available twice."],
    ["The stock is back. Can we close?",
      "The warehouse has confirmed the release. The payment service saved the original charge independently.",
      ["Close the case", "Check the refund"], 1,
      "The release changes stock. Payments still needs to reverse the charge before the case can close."],
    ["Who owns the open case?",
      "Payments rejected the refund before writing it. The warehouse receives another copy of the release request.",
      ["Payments team", "Warehouse team"], 0,
      "Payments owns the unpaid refund. The warehouse can recognise the repeated release by order ID."],
    ["What should happen when payments returns?",
      "A late release found the existing record. The first refund attempt was explicitly rejected before the write.",
      ["Repeat the whole order", "Resume the pending refund"], 1,
      "Resume the refund for the original charge. There is no reason to collect payment or reserve stock again."],
    ["The refund reply is missing. What do you know?",
      "The caller received no answer. Predict the result before checking the payment ledger.",
      ["The refund failed", "The outcome is unknown", "The refund succeeded"], 1,
      "A missing reply is ambiguous. The ledger now shows one refund. The caller still needs confirmation. Reusing the same reversal key is safe under this lab’s receiver contract."]
  ];
  let route;
  function balances(row, hidden) {
    const first = row.held[report.order], other = row.held[report.other];
    put("reserveStock", row.available + " of " + report.opening + " units free");
    put("reserveHeld", report.order + " holds " + first + " · " + report.other + " holds " + other);
    const strip = el("stockStrip");
    strip.replaceChildren();
    for (let i=0; i<report.opening; i++) {
      const unit = node("span", i<row.available ? "✓" : i<row.available+first ? "17" : "18");
      if (i >= row.available) unit.className = i<row.available+first ? "firstHold" : "otherHold";
      strip.append(unit);
    }
    put("reserveOwed", hidden ? "Unknown" : "€" + (row.outstanding_cents/100).toFixed(2));
    put("reserveRefunds", hidden ? "Unknown" : row.refunds);
    put("reserveReleases", row.releases);
    put("reserveOwner", row.owner || "Case closed");
  }

  function show(index, focus=true) {
    const rows = report.runs[route], row = rows[index], manual = route === "manual";
    const options = el("reserveOptions"), next = el("reserveNext");
    options.replaceChildren();
    next.hidden = true;
    put("reserveFeedback", "");
    el("reserveManual").setAttribute("aria-pressed", String(manual));
    el("reserveSaga").setAttribute("aria-pressed", String(!manual));
    put("reserveMethod", manual ? "A person selects each action from the saved case." :
      "A saga coordinates separate writes. It selects the saved next step and stops on a rejection or missing reply.");
    put("reserveStage", "Step " + (index+1) + " of " + rows.length + " · " + row.result);
    balances(row, row.result === "reply lost");
    fillTable("reserveLog", [["Actor", "Action", "Reply"], ...rows.slice(0,index+1).map(r=>[r.actor,r.action,r.result])]);
    el("reserveComparison").hidden = row.step !== "closed";
    if (row.step === "closed") {
      fillTable("reserveCompare", [["Method", "Free", "Owed", "Owner"],
        ...Object.entries(report.before_intervention).map(([name, state]) =>
          [name === "saga" ? "Saga" : "Manual", state.available, "€" + state.outstanding_cents/100, state.owner])]);
      put("reserveQuestion", "One release. One refund.");
      put("reserveStory", "The payment service found the earlier refund and confirmed it. R-18 still holds its unit. Both methods need the same proof to close.");
      put("reserveFeedback", manual ?
        "A checklist can work when a person can review every case in time. Try the saga and watch who sends the requests." :
        "The coordinator remembers where to resume. Someone still has to investigate a persistent rejection. What deadline would justify maintaining this automation?");
      next.textContent = manual ? "Compare the saga" : "Compare manual recovery";
      next.hidden = false;
      next.onclick = () => start(manual ? "saga" : "manual");
    } else {
      const [title, story, answers, right, reason] = prompts[index];
      put("reserveQuestion", title);
      put("reserveStory", story);
      answers.forEach((answer, i) => {
        const button = node("button", answer);
        button.onclick = () => {
          for (const b of options.children) b.setAttribute("aria-pressed", String(b === button));
          put("reserveFeedback", (i === right ? "Correct. " : "Check the evidence. ") + reason);
          balances(row, false);
          next.hidden = false;
          next.textContent = [manual ? "Release R-17" : "Watch the release", manual ? "Request refund" :
            "Watch the refund", "Replay the release", "Resume recovery", "Confirm with the same key"][index];
          next.onclick = () => show(index+1);
        };
        options.append(button);
      });
    }
    if (focus) el("reserveQuestion").focus();
  }
  function start(name, focus=true) {
    route = name;
    show(0, focus);
  }
  el("reserveManual").onclick = () => start("manual");
  el("reserveSaga").onclick = () => start("saga");
  el("reserveReset").onclick = () => show(0);
  el("reserveSkill").onclick = () => {
    el("skillsTab").click();
    const button = el("lessonList").querySelector('[data-choice="distributed-process-review"]');
    button.click();
    button.focus();
  };
  el("reservationsTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el("reservations").hidden = false;
    el("reservationsTab").setAttribute("aria-pressed","true");
    put("scope","SQLite replay · Choices reveal evidence from a fixed run. No real refunds or shipments. Run python3 tools/workbench.py demo reservations for a fresh trace.");
    start("manual", false);
  };
  if (document.body.dataset.start === "reservations") el("reservationsTab").click();
})();
