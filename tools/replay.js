;(() => {
  const {approved, feeds} = data.replay;
  const labels = {restore:"Restore from list", decode:"Upgrade reader", defer:"Next batch"};
  const reasons = {
    restore:"No approval arrived. Use the four boxes on the closed list.",
    decode:"The data arrived. Decode version 2 and check the quantity before writing.",
    defer:"The position is past the cutoff. Leave this pickup for tomorrow."
  };
  const ids = ["P2","P3","P4"];
  const list = keys => keys.join(", ") || "None";
  let current;
  function clearPlan() {
    el("replayChoices").reset();
    el("replayOutcomes").hidden = true;
    put("replayFeedback", "");
    for (const id of ids) el("explain"+id).hidden = true;
  }
  function show(name) {
    current = name;
    const feed = feeds[name], events = name === "events";
    el("replayEvents").setAttribute("aria-pressed", String(events));
    el("replayCdc").setAttribute("aria-pressed", String(!events));
    put("replaySource", events ?
      "The producer sends one event per approval. Version 1 uses boxes. Version 2 carries a value and a unit. The old reader understands only version 1." :
      "Change data capture (CDC) records row writes. This feed includes draft inserts and approval updates. The quantity column changed from qty to box_count.");
    put("replayCut", "Include positions 1–" + feed.through + " · Old reader");
    const records = new Map(feed.records.map(r => [r.pos,r]));
    fillTable("replayTrace", [["Position","ID","Input","Reader"], ...feed.old.trace.map(step => {
      const row = records.get(step.pos);
      return [row.pos, row.id, events ? "Approval v" + row.version : row.after.state + " v" + row.layout, step.result];
    })]);
    put("replayRaw", JSON.stringify({delivered:feed.delivered, source:feed.records}, null, 2));
    put("replayManifest", "Approved boxes · " + Object.entries(approved).map(([key,n]) => key+" × "+n).join(" · "));
    put("replaySwitch", events ? "Compare row changes" : "Compare business events");
    for (const d of el("eventReplay").querySelectorAll("details")) d.open = false;
    clearPlan();
  }
  for (const id of ids) {
    const label = node("label", id);
    const select = node("select", "");
    select.id = "plan"+id;
    select.required = true;
    select.setAttribute("aria-label", id+" recovery");
    select.add(new Option("Choose an action", ""));
    for (const [key, name] of Object.entries(labels)) select.add(new Option(name, key));
    const note = node("small", "");
    note.id = "explain"+id;
    label.append(select, note);
    el("replayPrompts").append(label);
  }
  el("replayChoices").onchange = () => {
    put("replayFeedback", "");
    el("replayOutcomes").hidden = true;
    for (const id of ids) el("explain"+id).hidden = true;
  };
  el("replayChoices").onsubmit = event => {
    event.preventDefault();
    const {old,mixed,restart} = feeds[current];
    let correct = 0;
    for (const id of ids) {
      const expected = old.missing.includes(id) ? "restore" : old.held.includes(id) ? "decode" : "defer";
      const match = el("plan"+id).value === expected;
      if (match) correct++;
      const note = el("explain"+id);
      note.hidden = false;
      note.textContent = (match ? "Correct. " : labels[expected]+". ") + reasons[expected];
    }
    put("replayFeedback", correct+" of "+ids.length+" decisions match this run.");
    fillTable("replayRuns", [["Pass","Saved IDs","Held","Backfill"],
      ...[["Old reader",old],["Both versions",mixed],["Reopened",restart]].map(([title,row]) =>
        [title, list(Object.keys(row.after.saved)), list(row.held), list(Object.keys(row.backfill))])]);
    put("replayReason", (current === "cdc" ?
      "P2’s draft survived, but its approval update was missing. " :
      "The approval event for P2 never reached the reader. ") +
      "The closed list authorised the repair. Reading both versions restored P3 directly. Reopening the register and repeating the run added no tasks.");
    el("replayOutcomes").hidden = false;
    el("replayFeedback").scrollIntoView({block:"nearest"});
  };
  el("replayReset").onclick = () => {clearPlan(); el("planP2").focus();};
  el("replayEvents").onclick = () => show("events");
  el("replayCdc").onclick = () => show("cdc");
  el("replaySwitch").onclick = () => {
    const next = el(current === "events" ? "replayCdc" : "replayEvents");
    next.click();
    next.focus();
  };
  el("replaySkill").onclick = () => {
    el("skillsTab").click();
    const skill = el("lessonList").querySelector('[data-choice="event-replay-review"]');
    skill.click();
    skill.focus();
  };
  el("eventReplayTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el("eventReplay").hidden = false;
    el("eventReplayTab").setAttribute("aria-pressed","true");
    put("scope","Recorded SQLite writes · Replay uses a frozen list and immutable approvals. No broker or external warehouse is connected.");
    show("events");
  };
  if (document.body.dataset.start === "replay") el("eventReplayTab").click();
})();
