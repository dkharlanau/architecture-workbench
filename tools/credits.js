;(() => {
  const report = data.credits;
  const steps = ["Show server spans", "Reopen the ledgers", "Retry after restart"];
  let stage;
  function observation(title, text) {
    const row = node("div","");
    row.className = "observation";
    row.append(node("strong",title),node("p",text));
    return row;
  }
  function draw() {
    const traces = el("creditTraces");
    traces.replaceChildren();
    for (const [key,name] of [["before","Trace A"],["after","Trace B"]]) {
      const [first,retry] = report.cases[key];
      const card = node("section","");
      card.className = "panel";
      card.append(node("h2",name),observation("Attempt 1 · Client",first.client==="timeout" ?
        "Timeout. The caller received no tool result." : first.client));
      if(stage>=1) card.append(observation("Server span · Attempt 1",
        first.server==="integration" ? "Integration error before the write." : "The tool reported a successful write."));
      if(stage>=2) card.append(observation("Independent ledger read",
        first.credits ? "One credit saved at minute "+first.saved_minute+"." : "No credit saved."));
      if(stage===3) {
        const late = retry.saved_minute > 5;
        card.append(observation("Attempt 2 · Client and server",
          "Caller received a reply. "+(retry.outcome==="repeat" ? "The server recognised a repeat." : "The server saved the credit.")));
        const final = observation("Final ledger · "+(late?"Late":"On time"),
          retry.credits+" credit. First saved at minute "+retry.saved_minute+".");
        final.classList.add(late?"warn":"kicker");
        card.append(final);
      }
      traces.append(card);
    }
    const evidence = el("creditEvidence");
    evidence.replaceChildren();
    if(stage===1) evidence.append(node("p","A span records one operation. Each server span points to the client attempt that started it. What independent record could confirm the server’s account?"));
    if(stage===2) evidence.append(node("p","The server has stopped. Both ledgers were reopened. Predict what a retry at simulated minute six will change when it carries the same return ID and amount."));
    if(stage===3) {
      const {client,server}=report;
      evidence.append(node("h2","Count the attempts once"),
        node("p",client.attempts+" client attempts including "+client.retries+" retries reached the server. The same "+server.requests+" requests produced "+client.timeouts+" client timeouts and "+server.errors+" server error. Adding both views would double the request count."),
        node("p","The returns lead needs to investigate the late credit in A. In B the credit was already on time. Before retrying a real write, check the receiver’s record and how it handles duplicate IDs."));
    }
    el("creditStep").hidden = stage===3 || (stage===0 && !el("creditQuiz").hidden);
    put("creditStep",steps[stage]||"");
    el("creditSkill").hidden = el("creditReturns").hidden = stage!==3;
  }
  function reset() {
    stage=0;
    el("creditQuiz").hidden=false;
    put("creditFeedback","");
    draw();
  }
  for (const choice of el("creditQuiz").querySelectorAll("button")) {
    choice.onclick=()=>{
      put("creditFeedback",(choice.value==="unknown"?"Correct. ":"Check the other side. ")+
        "A timeout tells us when the caller stopped waiting. Either write could have succeeded.");
      el("creditQuiz").hidden=true;
      draw();
      el("creditStep").focus();
    };
  }
  el("creditStep").onclick=()=>{
    stage++;
    put("creditFeedback","");
    draw();
    el("creditTraces").scrollIntoView({block:"start"});
  };
  el("creditReset").onclick=()=>{reset();el("creditQuiz").querySelector("button").focus();};
  el("creditSkill").onclick=()=>{
    el("skillsTab").click();
    const button=el("lessonList").querySelector('[data-choice="retry-review"]');
    button.click();
    button.focus();
  };
  el("creditReturns").onclick=()=>{load("returns");mode(true);window.scrollTo(0,0);};
  el("creditsTab").onclick=()=>{
    mode(false);
    el("show").hidden=true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b=>b.setAttribute("aria-pressed","false"));
    el("credits").hidden=false;
    el("creditsTab").setAttribute("aria-pressed","true");
    put("scope","Recorded local stdio experiment · Each run uses its own ledger. Business minutes are simulated. No bank payment or remote export.");
    reset();
  };
  if(document.body.dataset.start==="credits") el("creditsTab").click();
})();
