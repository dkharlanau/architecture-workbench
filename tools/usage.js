;(() => {
  const report = data.usage;
  const options = [['v1','Version 1'],['v2','Version 2'],['none','No matching card']];
  let index = 0;
  function chooseCall(i) {
    index = i;
    const call = report.calls[i];
    for(const button of el('usageCalls').children)
      button.setAttribute('aria-pressed',String(Number(button.value)===i));
    put('usageQuestion',call.model+' · '+call.date+' · '+call.input+' input tokens, '+
      (call.cached===null?'unknown':call.cached)+' cached and '+call.output+' output tokens.');
    put('usageFeedback','');
    el('usageResult').hidden=true;
    el('usageResult').replaceChildren();
    for(const button of el('usageQuiz').children) button.setAttribute('aria-pressed','false');
  }
  function reveal(choice,button) {
    const call = report.calls[index], expected = call.price_version || 'none';
    for(const item of el('usageQuiz').children) item.setAttribute('aria-pressed',String(item===button));
    put('usageFeedback',choice===expected?'Correct.':'Check the effective dates and model.');
    const box=el('usageResult');
    box.hidden=false;
    box.replaceChildren(node('h2',expected==='none'?'No matching card':'Applied '+call.price_version),
      node('p',call.estimated_cost===null?'Estimated call cost is unknown.':
        'Estimated call cost · $'+call.estimated_cost+' USD.'));
    if(call.estimated_cost===null) box.append(node('p','The report keeps this call in the count and leaves the complete total unknown.'));
  }
  function setup() {
    const buttons=el('usageCalls');
    buttons.replaceChildren();
    report.calls.forEach((call,i)=>{
      const button=node('button','Call '+(i+1));
      button.value=i;
      button.onclick=()=>chooseCall(i);
      buttons.append(button);
    });
    const quiz=el('usageQuiz');
    quiz.replaceChildren();
    for(const [key,label] of options){
      const button=node('button',label);
      button.value=key;
      button.onclick=()=>reveal(key,button);
      quiz.append(button);
    }
    fillTable('usageRates', [['Model','Version','From','Until','Input','Cached','Output'],
      ...report.price_cards.map(c=>[c.model,c.version,c.from,c.until || 'Open',c.rates.input,c.rates.cached_input,c.rates.output])]);
    const total=report.overall;
    put('usageTotal','Known subtotal · $'+total.known_subtotal+' USD across '+total.known_calls+
      ' priced calls. Total · '+(total.estimated_total===null?'unknown':'$'+total.estimated_total)+
      '. Unpriced calls · '+total.unknown_calls+'.');
    chooseCall(0);
  }
  el('usageReset').onclick=()=>{chooseCall(0);el('usageCalls').firstChild.focus();};
  el('usageCredits').onclick=()=>{el('creditsTab').click();window.scrollTo(0,0);};
  el('usageTab').onclick=()=>{
    mode(false);el('show').hidden=true;el('present').setAttribute('aria-pressed','false');
    caseButtons.forEach(b=>b.setAttribute('aria-pressed','false'));
    el('usage').hidden=false;el('usageTab').setAttribute('aria-pressed','true');
    put('scope','Synthetic fixture · Fictional rates · No model calls or provider billing · Each row is one call.');
    setup();
  };
  if(document.body.dataset.start==='usage') el('usageTab').click();
})();
