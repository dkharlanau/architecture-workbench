;(() => {
  const labels = data.retries[0].labels;
  const rules = {
    once: "Send each order once. Hand any unfinished work to the operator.",
    immediate: "Try every second until the deadline, with no extra wait.",
    budget: "Try each valid order at seconds 0, 1 and 3 if time allows.",
    breaker: "After two temporary failures, pause for three seconds. Test one order. Resume on success or pause again.",
    none: "I expect every policy to miss at least one target."
  };
  const cases = ["Packing outage", "Rush order", "Long outage", "Healthy service"];
  let index, report;
  const seconds = value => value === null ? "—" : value + " s";

  function inspect(key) {
    const run = report.runs[key];
    for (const row of el("retryTable").rows) row.classList.toggle("selected", row.dataset.policy === key);
    put("retryTraceTitle", labels[key] + " · calls per second");
    const clock = el("retryClock");
    clock.replaceChildren();
    clock.style.gridTemplateColumns = "repeat(" + (report.deadline_s + 1) + ",1fr)";
    for (let t = 0; t <= report.deadline_s; t++) {
      const calls = run.events.filter(e => e.second === t);
      const tick = node("div", "");
      const count = node("b", calls.length);
      const ready = t >= report.outage_s;
      if (calls.length) count.className = ready ? "up" : "down";
      tick.append(count, seconds(t));
      tick.setAttribute("aria-label", seconds(t) + ", " + calls.length + " calls, service " + (ready ? "ready" : "down"));
      clock.append(tick);
    }
    const probes = run.events.filter(e => e.probe).map(e => seconds(e.second));
    const probeNote = probes.length ? " The worker tested the service at " + probes.join(" and ") + "." : "";
    const pending = {
      once: "The operator received the unfinished work after the first attempt.",
      immediate: "The service stayed down through the deadline.",
      budget: "Check the last attempt against the time packing became available.",
      breaker: "The next probe would come after the deadline."
    };
    const result = run.all_saved_s === null ? pending[key] :
      "All three tasks were saved " + (run.all_saved_s - report.outage_s) + " s after service recovery.";
    put("retryExplanation", rules[key] + probeNote + " " + result);
    fillTable("retryLog", [["Time", "Order", "Call", "Reply"], ...run.events.map(e =>
      [seconds(e.second), e.order, e.probe ? "Probe" : "Request", e.result])]);
    put("retryOwner", "Return " + run.rejected.join(", ") + " to the order owner for correction. " +
        (run.pending.length ? "Give " + run.pending.join(", ") + " to the service operator for follow-up." :
          "The operator has no valid orders left to recover. Physical packing is still unverified."));
  }

  function reveal(choice) {
    const winners = report.qualifying;
    const match = choice === "none" ? !winners.length : winners.includes(choice);
    const names = winners.map(k => labels[k]).join(" and ") || "None";
    put("retryVerdict", match ? "Your prediction holds" : "Your prediction missed a constraint");
    const run = report.runs[choice];
    const detail = run ? labels[choice] + " sent " + run.requests + " calls and saved " +
      run.completed.length + " of 3 tasks by the deadline. " : "";
    put("retryReason", detail + (winners.length ? names + (winners.length === 1 ? " meets" : " meet") +
      " both targets." : "No policy meets both targets."));
    const table = el("retryTable");
    fillTable("retryTable", [["Policy", "Calls", "First save", "All saved", "Tasks"],
      ...Object.values(report.runs).map(r => ["", r.requests, seconds(r.first_save_s), seconds(r.all_saved_s), r.completed.length + "/3"])]);
    Object.keys(labels).forEach((key, i) => {
      const row = table.rows[i+1], button = node("button", labels[key]);
      row.dataset.policy = key;
      button.onclick = () => inspect(key);
      row.cells[0].append(button);
    });
    inspect(run ? choice : winners[0] || "breaker");
    el("retryResult").hidden = false;
    el("retryVerdict").scrollIntoView({block:"nearest"});
  }

  function select(i) {
    index = i;
    report = data.retries[i];
    [...el("retryCases").children].forEach((b,j) => b.setAttribute("aria-pressed", String(i === j)));
    el("retryResult").hidden = true;
    el("retryResult").querySelectorAll("details").forEach(d => d.open = false);
    put("retryTarget", "Packing is available from " + seconds(report.outage_s) +
        ". Which policy saves all three tasks by " + seconds(report.deadline_s) +
        " in at most " + report.request_target + " calls?");
    const group = el("retryChoices");
    group.replaceChildren();
    for (const [key, label] of Object.entries({...labels, none:"None of these"})) {
      const b = node("button", label);
      b.append(node("small", rules[key]));
      b.onclick = () => {
        for (const other of group.children) other.setAttribute("aria-pressed", String(b === other));
        reveal(key);
      };
      group.append(b);
    }
  }
  cases.forEach((name,i) => {
    const button = node("button",name);
    button.onclick = () => select(i);
    el("retryCases").append(button);
  });
  el("retriesTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el("retries").hidden = false;
    el("retriesTab").setAttribute("aria-pressed","true");
    put("scope","Virtual seconds · No network calls · Run python3 tools/workbench.py demo retries --json for the default trace.");
    select(0);
  };
  for (const id of ["retryNext", "retryReset"]) {
    el(id).onclick = () => {
      select(id === "retryNext" ? (index+1) % cases.length : index);
      el("retryCases").querySelector('[aria-pressed=true]').focus();
    };
  }
  el("retrySkill").onclick = () => {
    el("skillsTab").click();
    el("lessonList").querySelector('[data-choice="retry-review"]').click();
    el("skillsTab").focus();
  };
  if (document.body.dataset.start === "retries") el("retriesTab").click();
})();
