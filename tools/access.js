;(() => {
  const {cases, clients, actions, orders, runs, repeat} = data.access;
  const caller = el("accessCase"), action = el("accessAction"), order = el("accessOrder");
  const guess = el("accessGuess"), result = el("accessResult");
  const choices = {
    allow:"Allow the request", transport:"Client certificate", token:"Access token",
    binding:"Certificate binding", role:"Role", scope:"Scope", site:"Site", state:"Order state"
  };
  const stages = ["TLS", "Token", "Binding", "Policy"];
  const challenges = [
    ["wide","release","R17"], ["dispatch","release","R17"], ["narrow","release","R17"],
    ["mismatch","release","R17"], ["dispatch","release","R18"], ["dispatch","release","R19"],
    ["sales","read","R17"], ["missing","read","R17"], ["audience","release","R17"]
  ];
  const capital = word => word[0].toUpperCase()+word.slice(1);
  for (const [key, row] of Object.entries(cases)) caller.add(new Option(row.label, key));
  for (const [id, row] of Object.entries(orders)) order.add(new Option([id,row.site,row.state].join(" · "), id));
  guess.add(new Option("Choose a decision", ""));
  for (const [key, label] of Object.entries(choices)) guess.add(new Option(label, key));

  function update() {
    result.hidden = true;
    guess.value = "";
    const c = cases[caller.value];
    const [role, site] = clients[c.client];
    put("accessHeading", capital(action.value)+" order "+order.value);
    const facts = el("accessFacts");
    facts.replaceChildren();
    for (const [title, value] of [
      ["TLS client", c.peer ? capital(c.peer)+" · verified" : "No certificate"],
      ["JWT check", capital(c.token)],
      ["Token client", capital(c.client)],
      ["Token bound to", c.token==="missing binding" ? "None" : capital(c.client)+" certificate"],
      ["OAuth scopes", c.scope],
      ["Client directory", capital(c.client)+" · "+role+" · "+site],
      ["Required scope", "orders."+action.value]
    ]) {
      const row = facts.insertRow();
      const th = node("th",title);
      th.scope = "row";
      row.append(th, node("td",value));
    }
  }
  function choose(values) {
    [caller.value,action.value,order.value] = values;
    update();
  }
  for (const control of [caller,action,order]) control.onchange = update;
  guess.onchange = () => {result.hidden = true;};
  el("accessForm").onsubmit = event => {
    event.preventDefault();
    const run = runs.find(r => r.case===caller.value && r.order===order.value && r.action===action.value);
    const c = cases[run.case], [role, home] = clients[c.client];
    const reason = {
      transport:"The server requires a client certificate. Without it the connection stops before the API sees the token.",
      token:"The token check failed ("+c.token+"). Discard its claims even if the requested scope appears in the example.",
      binding:"The token belongs to the "+capital(c.client)+" certificate. This connection presented a different one.",
      role:"The "+role+" role may only "+actions[role]+". A broader token cannot expand that role.",
      scope:"The token lacks orders."+run.action+". A role alone cannot supply the missing scope.",
      site:"The service found this order at "+orders[run.order].site+". The caller is assigned to "+home+".",
      state:"The order is "+orders[run.order].state+". The conditional update requires a ready order.",
      allow:run.action==="read" ? "The reader has the matching scope and site. Reading leaves the order unchanged." :
        "The role, scope and site match. The service found a ready order and saved the release."
    };
    const stop = {transport:0, token:1, binding:2, allow:4}[run.decision] ?? 3;
    el("accessPath").replaceChildren(...stages.map((name,index) => {
      const step = node("span",name+" · "+(index<stop ? "pass" : index===stop ? "stop" : "skip"));
      step.className = index<stop ? "passed" : index===stop ? "stopped" : "";
      return step;
    }));
    put("accessFeedback", (guess.value===run.decision ? "Correct. " : "Check again. ") +
      (run.decision==="allow" ? "Allowed." : "Denied at the "+choices[run.decision].toLowerCase()+" check."));
    put("accessWhy", reason[run.decision]);
    put("accessEffect", "Saved state · "+run.after+" · "+run.writes+" release "+(run.writes===1?"write":"writes")+
      (run.writes ? ". After restart, a repeat made "+repeat.writes+" new writes." : "."));
    result.hidden = false;
    result.scrollIntoView({block:"nearest"});
  };
  function restart() {
    choose(challenges[0]);
    caller.focus();
  }
  el("accessReset").onclick = restart;
  el("accessNext").onclick = () => {
    const index = challenges.findIndex(([c,a,o])=>c===caller.value && a===action.value && o===order.value);
    choose(challenges[(index+1)%challenges.length]);
    caller.focus();
    caller.scrollIntoView({block:"center"});
  };
  el("accessSkill").onclick = () => {
    el("skillsTab").click();
    const skill = el("lessonList").querySelector('[data-choice="access-policy-review"]');
    skill.click();
    skill.focus();
  };
  el("accessTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el("access").hidden = false;
    el("accessTab").setAttribute("aria-pressed","true");
    put("scope","Recorded SQLite outcomes · Credential checks here use fixtures. See labs/order-access/README.md for the separate TLS and JWT experiment.");
    choose(challenges[0]);
  };
  if (document.body.dataset.start==="access") el("accessTab").click();
})();
