;(() => {
  const {options,estimate,local,sqlite,miniflare} = data.hosting;
  const keys = Object.keys(options), input = {}, switches = {};
  const fields = {setup_hours:"Setup hours",monthly_hours:"Hours per month",
    minutes_per_session:"Minutes per session",monthly_fee:"Monthly fee, €"};
  const count = el("hostingCount"), rate = el("hostingRate");
  const shared = el("hostingShared"), external = el("hostingExternal");
  const euro = n => "€"+n.toLocaleString("en-GB");
  const quiz = Array.from(el("hostingQuiz").children);
  let selected, draft;

  function calculate() {
    const bars = el("hostingBars");
    bars.replaceChildren();
    el("hostingSave").disabled = true;
    if (!el("hostingForm").checkValidity()) {
      put("hostingBest","Enter whole numbers within the limits. Sessions can range from 0 to 500, the hourly rate from 0 to 300, and the other estimates from 0 to 10,000.");
      return;
    }
    const costs = keys.map(key=>{
      const v = input[key];
      const minutes = 60*(+v.setup_hours.value+12*v.monthly_hours.value)+12*count.value*v.minutes_per_session.value;
      const total = Math.round(minutes*rate.value/60)+12*v.monthly_fee.value;
      const reason = key==="local" && shared.checked ? "Separate copies" :
        key==="managed" && !external.checked ? "External hosting excluded" : "";
      return {key,minutes,total,reason};
    });
    const max = Math.max(1,...costs.map(r=>r.total));
    const lowest = Math.min(...costs.filter(r=>!r.reason).map(r=>r.total));
    const best = [];
    const lines = ["# Where should the workshop run?", "", "Draft for the platform lead. Synthetic example.",
      "", "## Assumptions", "", count.value+" sessions per month at €"+rate.value+" per hour.",
      shared.checked ? "One shared revision required." : "Manual handoff permitted.",
      external.checked ? "External hosting permitted." : "External hosting excluded.",
      "", "The estimates cover one year. All effort and fees are illustrative.", ""];
    for (const {key,minutes,total,reason} of costs) {
      const line = node("div",""), bar = node("i","");
      const title = options[key].label;
      line.className = "estimate"+(reason?" excluded":"");
      bar.style.width = (100*total/max)+"%";
      line.append(node("strong",title),node("strong",euro(total)),bar,
        node("span",(minutes/60).toFixed(1)+" hours · "+(reason||"Eligible under these assumptions")));
      bars.append(line);
      if (!reason && total===lowest) best.push(title);
      const v = input[key];
      lines.push("## "+title, "", (reason||"Eligible")+" · "+euro(total)+" · "+(minutes/60).toFixed(1)+" hours.",
        "","Setup takes "+v.setup_hours.value+" hours. Allow "+v.monthly_hours.value+" hours and €"+
        v.monthly_fee.value+" per month plus "+v.minutes_per_session.value+" minutes per session.",
        "",options[key].setup,options[key].operations,options[key].recovery,"",options[key].evidence,"");
    }
    put("hostingBest",(best.length>1?"Equal estimates · ":"Lowest eligible estimate · ")+best.join(" and "));
    lines.push("## Review before choosing","",el("hostingBest").textContent+".",
      "Confirm the cost assumptions, access policy and restore owner. Test a lost reply, a stale edit and recovery from a backup.",
      "Revisit when volume, sharing or provider permissions change.", "");
    draft = lines.join("\n");
    el("hostingSave").disabled = false;
  }

  function reset() {
    count.value = estimate.sessions;
    rate.value = estimate.rate;
    shared.checked = estimate.shared;
    external.checked = estimate.external;
    for (const key of keys) for (const field in fields) input[key][field].value = options[key][field];
    calculate();
  }

  function show(key) {
    selected = key;
    for (const item of keys) switches[item].setAttribute("aria-pressed", String(item===key));
    const notes = el("hostingNotes");
    notes.replaceChildren();
    for (const [label,field] of [["Set up","setup"],["Recover","recovery"],["Operate","operations"],["Evidence","evidence"]]) {
      notes.append(node("h3",label),node("p",options[key][field]));
    }
    el("hostingEvidence").hidden = true;
    put("hostingAnswer","");
    quiz.forEach(b=>b.setAttribute("aria-pressed","false"));
  }

  for (const key of keys) {
    const title = options[key].label, grid = node("div","");
    grid.className = "numbers";
    input[key] = {};
    for (const [field,text] of Object.entries(fields)) {
      const label = node("label",text), control = node("input","");
      control.type = "number";
      control.min = 0;
      control.max = 10000;
      control.required = true;
      control.id = key+"-"+field;
      control.setAttribute("aria-label",title+" "+text);
      label.append(control);
      grid.append(label);
      input[key][field] = control;
    }
    el("hostingInputs").append(node("h3",title),grid);
    const button = node("button",title);
    button.onclick = () => show(key);
    switches[key] = button;
    el("hostingOptions").append(button);
  }

  for (const button of quiz) button.onclick = () => {
    quiz.forEach(b=>b.setAttribute("aria-pressed", String(b===button)));
    const files = selected==="local";
    const match = button.dataset.choice===(files?"copies":"stale");
    put("hostingAnswer",(match?"Correct. ":"Check the evidence. ")+(files ?
      "Each facilitator keeps an independent draft." : "B still expects revision zero. The store already has revision one."));
    if (files) {
      fillTable("hostingTrace",[["Recovered file","Pattern IDs"],["A",local.A.join(", ")],["B",local.B.join(", ")]]);
      put("hostingLimit","The lab reopens two exported drafts. A person still has to reconcile them. No central save or conflict check took place.");
    } else {
      const rows = (selected==="managed"?miniflare:sqlite).rows;
      const actions = ["A saves","Restart","A retries","B saves","B refreshes and saves","A retries again","Changed request","Other session","Empty storage"];
      fillTable("hostingTrace",[["Step","Result","Revisions"],...rows.map((row,i)=>[actions[i],row.result,row.history.length])]);
      put("hostingLimit","The second revision needed a fresh request based on revision one. A replacement with empty storage recovered no edits. A restart alone cannot recover a lost database.");
    }
    el("hostingEvidence").hidden = false;
    el("hostingAnswer").scrollIntoView({block:"nearest"});
  };

  el("hostingForm").oninput = calculate;
  el("hostingForm").onsubmit = e => e.preventDefault();
  el("hostingReset").onclick = reset;
  el("hostingSave").onclick = () => saveMarkdown("hosting-comparison.md",draft);
  el("hostingBuilder").onclick = () => {load("orders");mode(true);window.scrollTo(0,0);};
  el("hostingSkill").onclick = () => {
    el("skillsTab").click();
    const skill = el("lessonList").querySelector('[data-choice="hosting-review"]');
    skill.click();
    skill.focus();
  };
  el("hostingTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b=>b.setAttribute("aria-pressed","false"));
    el("hosting").hidden = false;
    el("hostingTab").setAttribute("aria-pressed","true");
    put("scope","Synthetic drafts and local storage checks · Hosting costs are estimates. No external service was deployed.");
    show("container");
  };
  reset();
  if(document.body.dataset.start==="hosting") el("hostingTab").click();
})();
