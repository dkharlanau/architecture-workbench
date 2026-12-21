// One session in memory. The worked example never fills the learner's answers.
function setupDefence(material) {
  const {criteria, prompts, examples} = material;
  const host = el("defence");
  const body = el("defenceBody");
  const rounds = [];
  let stage = "design";
  let sample = false;
  let reviewType = "practice";

  function button(parent, title, action, primary=false) {
    const b = node("button",title);
    if (primary) b.className="primary";
    b.onclick=action;
    parent.append(b);
    return b;
  }

  function box(parent, title) {
    const panel = node("section","");
    panel.className="panel";
    panel.append(node("h2",title));
    parent.append(panel);
    return panel;
  }

  function question(parent, title) {
    const label = node("label",title);
    const area = node("textarea","");
    area.rows=3;
    area.required=true;
    area.autocomplete="off";
    area.maxLength=3000;
    label.append(area);
    parent.append(label);
    return area;
  }

  function collect(fields) {
    for (const field of fields) {
      field.setCustomValidity(field.value.trim() ? "" : "Add a response before continuing.");
      if (!field.reportValidity()) return false;
    }
    return true;
  }

  function answers(parent, attempt, challenge) {
    attempt.answers.forEach((answer,i)=>{
      parent.append(node("strong",prompts[i] || challenge),node("p",answer));
    });
  }

  function startAttempt(guided) {
    const grid=node("div","");
    grid.className="defenceGrid";
    body.append(grid);
    const left=box(grid,guided?"Use the guide":"Work on your own");
    if (guided) {
      left.append(node("p",material.case.challenge));
      criteria.forEach(c=>left.append(node("strong",c.name),node("p",c.hint)));
      const first=node("details","");
      first.append(node("summary","Review the original answer"));
      answers(first,rounds[0],material.case.challenge);
      left.append(first);
    } else {
      left.append(node("p","Give your own answer before opening any guide. A new constraint appears after you lock your design."),
        node("p","Use synthetic details only. Your answers stay in this tab until you close or reload it. You can download the review at the end."));
    }
    const right=box(grid,guided?"Revise your defence":"Make your decision");
    const fields=prompts.map(q=>question(right,q));
    if(guided) fields.push(question(right,material.case.challenge));
    button(right,guided?"Lock the revision":"Lock design and reveal challenge",()=>{
      if (!collect(fields)) return;
      rounds.push({answers:fields.map(f=>f.value.trim())});
      stage=guided?"score":"challenge";
      render();
    },true);
  }

  function challenge() {
    const grid=node("div","");
    grid.className="defenceGrid";
    body.append(grid);
    answers(box(grid,"Your saved design"),rounds[0],material.case.challenge);
    const panel=box(grid,"One assumption changes");
    const field=question(panel,material.case.challenge);
    button(panel,"Lock defence and review",()=>{
      if (!collect([field])) return;
      rounds[0].answers.push(field.value.trim());
      stage="score";
      render();
    },true);
  }

  function review() {
    const attempt=rounds[rounds.length-1];
    const grid=node("div","");
    grid.className="defenceGrid";
    body.append(grid);
    const left=box(grid,rounds.length===1?"Independent answer":"Guided answer");
    answers(left,attempt,material.case.challenge);
    const right=box(grid,"Reviewer’s scorecard");
    right.append(node("p","Score the written reasoning. Give a short quote or explain the gap for each score. If you review your own answer, treat the result as practice."));
    if(rounds.length===1) {
      const label=node("label","Review conditions");
      const type=node("select","");
      type.append(new Option("Practice or prior help","practice"),
        new Option("Reviewer observed a first attempt without help","observed"));
      if(document.body.dataset.start==="examples") {
        type.disabled=true;
        right.append(node("p","This session opened the examples first. Use it for practice."));
      }
      type.onchange=()=>{reviewType=type.value;};
      label.append(type);
      right.append(label);
    }
    const choices=[], notes=[];
    for(const c of criteria){
      const label=node("label",c.name);
      const select=node("select","");
      select.required=true;
      select.append(new Option("Select a score",""));
      c.levels.forEach((level,i)=>{
        const line=node("p",i+" · "+level);
        line.className="anchor";
        right.append(line);
        select.append(new Option(String(i),String(i)));
      });
      label.append(select);
      right.insertBefore(label,right.children[right.children.length-3]);
      choices.push(select);
      notes.push(question(right,"Evidence or gap · "+c.name));
    }
    button(right,rounds.length===1?"Save scores and unlock guide":"Compare both attempts",()=>{
      if(!collect([...choices,...notes])) return;
      attempt.scores=choices.map(f=>Number(f.value));
      attempt.notes=notes.map(f=>f.value.trim());
      stage=rounds.length===1?"guide":"result";
      render();
    },true);
  }

  function total(a) {return a.scores.reduce((x,y)=>x+y,0);}
  function conclusion(a) {
    const gaps=criteria.filter((c,i)=>a.scores[i]<2).map(c=>c.name.toLowerCase());
    return gaps.length ? "The first answer needs stronger reasoning on "+gaps.join(", ")+"."
      : "The reviewer found all four criteria in the first answer. Try another unfamiliar case before drawing a wider conclusion.";
  }

  function compare() {
    const pair=sample?examples:rounds;
    const observed=!sample && reviewType==="observed";
    const firstLabel=sample || observed ? "Unaided" : "First draft";
    const scenario=sample?material.demo:material.case;
    const grid=node("div","");
    grid.className="defenceGrid";
    body.append(grid);
    const left=box(grid,sample?"Two sample answers":"Your two attempts");
    left.append(node("p",scenario.challenge));
    const table=node("table","");
    const rows=[["Criterion",firstLabel,"Guided"],...criteria.map((c,i)=>[c.name,...pair.map(a=>a.scores[i])]),
      ["Total",...pair.map(a=>total(a)+" / 8")]];
    rows.forEach(row=>{const tr=table.insertRow();row.forEach(v=>tr.append(node(row===rows[0]?"th":"td",v)));});
    left.append(table,node("p",conclusion(pair[0])),node("p",sample ? "These examples show how to score a defence. Only an observed first attempt without help can support an independent judgement." : observed ? "Use only the first answer to judge independent reasoning. The revision includes help." : "Practice only. This comparison cannot establish independent performance."));
    const right=box(grid,"Where does the argument break?");
    const tabs=node("div","");
    tabs.className="switches";
    const text=node("div","");
    right.append(tabs,text);
    function inspect(i) {
      Array.from(tabs.children).forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
      text.replaceChildren(node("strong",firstLabel+" · "+pair[0].scores[i]+" / 2"),node("p",pair[0].notes[i]),
        node("strong","Guide question"),node("p",criteria[i].hint),node("strong","Guided · "+pair[1].scores[i]+" / 2"),node("p",pair[1].notes[i]));
    }
    criteria.forEach((c,i)=>button(tabs,c.name,()=>inspect(i)));
    inspect(pair[0].scores.indexOf(Math.min(...pair[0].scores)));
    for(const [i,a] of pair.entries()){
      const detail=node("details","");
      detail.append(node("summary",i?"Read the guided answer":"Read the first answer"));
      answers(detail,a,scenario.challenge);
      right.append(detail);
    }
    const actions=node("div","");
    actions.className="actions";
    left.append(actions);
    if(sample) button(actions,"Try the learner case",()=>{sample=false;render();},true);
    button(actions,"Download scorecard",()=>{
      const report={source:sample?"Illustrative examples":"Manual assessment",case:scenario,
        conditions:sample?"illustrative":reviewType,prompts,criteria,first:pair[0],guided:pair[1],totals:pair.map(total),firstReview:conclusion(pair[0])};
      const link=node("a","");
      link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
      link.download=sample?"example-scorecard.json":"decision-scorecard.json";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),1000);
    },!sample);
  }

  function render(){
    body.replaceChildren();
    const scenario=sample?material.demo:material.case;
    put("defenceTitle",scenario.title);
    put("defenceBrief",scenario.brief);
    put("defenceStep",sample?"WB-104 · Illustrative examples · No learner data":
      "WB-104 · "+({design:"1 · Independent decision",challenge:"2 · Defend it",score:rounds.length===1?"3 · Score the first answer":"5 · Score the revision",guide:"4 · Guided revision",result:"6 · Compare the answers"})[stage]);
    if(sample || stage==="result") compare();
    else if(stage==="challenge") challenge();
    else if(stage==="score") review();
    else startAttempt(stage==="guide");
    el("defenceTitle").focus({preventScroll:true});
    window.scrollTo(0,0);
  }

  function show(){
    mode(false);
    el("show").hidden=true;
    host.hidden=false;
    el("present").setAttribute("aria-pressed","false");
    el("defenceTab").setAttribute("aria-pressed","true");
    caseButtons.forEach(btn=>btn.setAttribute("aria-pressed","false"));
    put("scope","Offline exercise · Manual scoring · No automated judgement or data submission.");
    if(!body.childElementCount) render();
  }
  el("defenceTab").onclick=show;
  if(["defence","examples"].includes(document.body.dataset.start)){
    sample=document.body.dataset.start==="examples";
    show();
  }
}
setupDefence(data.defence);
