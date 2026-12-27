;(() => {
  const {scenarios, threshold, restart, lost_reply} = data.alerts;
  const labels = {restart:"Quick recovery", long:"Long delay", late:"First scan at 3", offline:"First scan at 6"};
  const clocks = {
    memory:["Memory", "Count from the first scan in the current process."],
    seen:["Saved scan", "Keep the first observation in SQLite across restarts."],
    commit:["Commit", "Count from the time saved with the order."]
  };
  const keys = Object.keys(clocks);
  const buttons = {}, fields = {};
  const range = el("alertRange");
  let scenario, current;

  function hideResult() {
    el("alertResults").hidden = true;
    el("alertIntro").hidden = false;
    put("alertTitle","What did the operator know?");
    put("alertLesson","");
  }

  function show(key) {
    current = key;
    scenario = scenarios[key];
    for (const [name, button] of Object.entries(buttons)) button.setAttribute("aria-pressed",String(key===name));
    put("alertSchedule","First scan at minute "+scenario.first_scan+". The relay records the reply at minute "+
      scenario.recovery+". The watch checks every minute after it starts.");
    for (const select of Object.values(fields)) {
      select.replaceChildren(new Option("Choose…",""), new Option("No alert","none"));
      for (let i=0;i<=scenario.recovery;i++) select.add(new Option("Minute "+i, String(i)));
    }
    hideResult();
    el("alertRepeat").parentElement.open = false;
  }

  for (const [key,title] of Object.entries(labels)) {
    const button = node("button",title);
    button.value = key;
    button.onclick = () => show(key);
    el("alertCases").append(button);
    buttons[key] = button;
  }
  for (const [key,[title, explanation]] of Object.entries(clocks)) {
    const label = node("label",""), text = node("div","");
    text.append(node("strong",title),node("small",explanation));
    const select = node("select","");
    select.setAttribute("aria-label",title+" opening minute");
    select.id = "guess-"+key;
    select.required = true;
    select.onchange = hideResult;
    label.append(text,select);
    el("alertPredictions").append(label);
    fields[key] = select;
  }

  function inspect() {
    const minute = Number(range.value), runs = scenario.runs;
    const row = runs.commit.timeline[minute];
    const active = keys.filter(k => runs[k].timeline[minute].active).map(k=>clocks[k][0]);
    for (const tick of el("alertStrip").querySelectorAll(".tick")) {
      tick.classList.toggle("selected", Number(tick.dataset.minute)===minute);
    }
    const point = minute===restart ? " · New process" : minute===lost_reply ? " · Reply lost" :
      minute===scenario.recovery ? " · Reply recorded" : minute===scenario.first_scan ? " · First scan" : "";
    put("alertMinute","Minute "+minute+point);
    put("alertFacts", row.confirmations+" of 2 confirmations saved. "+row.pending+" pending. "+
      (!row.scanned ? "The monitor has not scanned yet." :
        active.length ? "Open in the "+active.join(", ")+" run"+(active.length>1?"s.":".") : "No open alert.")+
      (minute===lost_reply ? " Check the receiver by order ID before sending anything again." : ""));
  }

  function draw() {
    const strip = el("alertStrip");
    strip.style.setProperty("--minutes",scenario.recovery+1);
    strip.replaceChildren();
    const axis = node("div","");
    axis.append(node("span","Minute"));
    for (let i=0;i<=scenario.recovery;i++) axis.append(node("span",i));
    strip.append(axis);
    const description = [];
    for (const key of keys) {
      const line = node("div",""), run = scenario.runs[key];
      line.append(node("span",clocks[key][0]));
      const active = [];
      for (const row of run.timeline) {
        const wait = row.scanned && row.pending;
        const tick = node("span",row.active?"!":wait?"•":"–");
        tick.dataset.minute = row.minute;
        tick.className = "tick"+(row.active?" firing":wait?" waiting":"");
        line.append(tick);
        if(row.active) active.push(row.minute);
      }
      description.push(clocks[key][0]+(active.length ? " open at minutes "+active.join(", ") : " never opens"));
      strip.append(line);
    }
    strip.setAttribute("aria-label",description.join(". "));
    range.max = scenario.recovery;
    range.value = lost_reply;
    inspect();
  }
  range.oninput = inspect;
  el("alertForm").onsubmit = event => {
    event.preventDefault();
    let correct = 0, repeats = 0;
    const rows = [["Clock","Start","Due","Open","Clear"]];
    for (const key of keys) {
      const run = scenario.runs[key];
      const open = run.changes.find(e=>e.state==="open")?.minute;
      const clear = run.changes.find(e=>e.state==="cleared")?.minute;
      const start = key==="memory" ? run.timeline.find(row=>row.minute>=restart && row.scanned).start : run.history[0].start;
      if (fields[key].value===String(open??"none")) correct++;
      repeats += run.repeat_changes.length;
      rows.push([clocks[key][0], start, run.history?.[0].due ?? start+threshold, open??"None", clear??"—"]);
    }
    put("alertLesson", correct+" of 3 predictions match the run.");
    put("alertTitle","From deadline to alert");
    el("alertIntro").hidden = true;
    el("alertResults").hidden = false;
    fillTable("alertSummary",rows);
    put("alertReason",{
      restart:"The restart resets Memory to minute four. Its deadline is nine, but the reply arrives at seven. Both saved clocks remember minute zero.",
      long:"All clocks see the same delay. Memory loses four minutes at restart. The other two clocks keep the original start.",
      late:"The order was already three minutes old at the first scan. Saving that scan preserves the observation, but misses the earlier wait.",
      offline:"The commit deadline passes at five. No monitor is looking. The first scan opens the alert at six. The other clocks start counting then."
    }[current]);
    put("alertRepeat","Repeated scans produced "+repeats+" extra state changes. Each saved clock has its own database. Opening a row does not prove a person saw a page.");
    draw();
    el("alertResults").scrollIntoView({block:"nearest"});
  };
  el("alertReset").onclick = () => { show(current); fields.memory.focus(); };
  el("alertNext").onclick = () => {
    const names = Object.keys(labels);
    const next = buttons[names[(names.indexOf(current)+1)%names.length]];
    next.click();
    next.focus();
    next.scrollIntoView({block:"center"});
  };
  el("alertSkill").onclick = () => {
    el("skillsTab").click();
    const skill = el("lessonList").querySelector('[data-choice="alert-review"]');
    skill.click();
    skill.focus();
  };
  el("alertsTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b=>b.setAttribute("aria-pressed","false"));
    el("alerts").hidden = false;
    el("alertsTab").setAttribute("aria-pressed","true");
    put("scope","Local SQLite experiments · Two Python processes · Simulated minutes · No message sent to a person.");
    show("restart");
  };
  el("openAlerts").onclick = () => {
    el("alertsTab").click();
    buttons.restart.focus();
  };
  if (document.body.dataset.start==="alerts") el("alertsTab").click();
})();
