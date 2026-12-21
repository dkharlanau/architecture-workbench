;(() => {
  const report=data.models, body=el("modelBody");
  const names={bpmn:"BPMN · bpmn-js",archi:"ArchiMate · Archi",c4:"C4 · Structurizr"};
  const files={bpmn:["order-to-cash.bpmn","export.bpmn"],archi:["order-to-cash.archimate.xml","export.xml"],c4:["workspace.dsl","workspace.json"]};
  function button(text,action){
    const b=node("button",text);
    b.onclick=action;
    return b;
  }
  function table(rows){
    const t=node("table","");
    t.id="modelTable";
    body.append(t);
    fillTable(t.id,rows);
  }
  function image(key,alt){
    const figure=node("figure","");
    const img=node("img","");
    img.src=report.images[key];
    img.alt=alt;
    const zoom=button("Zoom diagram",()=>{
      zoom.textContent=img.classList.toggle("zoom")?"Fit diagram":"Zoom diagram";
      figure.scrollLeft=key==="process"?figure.scrollWidth:0;
    });
    img.onclick=()=>zoom.click();
    figure.append(img);
    figure.tabIndex=0;
    body.append(figure,zoom);
    return img;
  }
  function compare(swap){
    const parse=name=>new DOMParser().parseFromString(report.files[name],"application/xml");
    const flows=doc=>Array.from(doc.getElementsByTagNameNS("http://www.omg.org/spec/BPMN/20100524/MODEL","sequenceFlow"));
    const [source,copy]=files.bpmn.map(name=>flows(parse(name)));
    const branch=copy.filter(f=>f.getAttribute("sourceRef")==="b-cleared");
    if(swap) for(const f of branch) f.setAttribute("name",f.getAttribute("name")==="No"?"Yes":"No");
    const diff=source.filter(f=>{
      const match=copy.find(g=>g.id===f.id);
      return !match || ["sourceRef","targetRef","name"].some(key=>match.getAttribute(key)!==f.getAttribute(key));
    });
    const no=branch.find(f=>f.getAttribute("name")==="No");
    const end=no.getAttribute("targetRef");
    const box=el("modelResult");
    box.className=diff.length?"warn":"";
    box.replaceChildren(node("strong",swap?"Practice copy · "+diff.map(f=>f.id).join(" and ")+" changed":"Real export · All "+copy.length+" flows match"),
      node("p","Cleared? → No → "+(end==="b-cash"?"Cash cleared":"Investigate payment → Exception handed over")),
      node("span",swap?"Both copies still have 15 arrows. The labels reversed the decision. Reject this copy and restore the original routes.":"Finance owns the investigation. Only the Yes branch reaches cash clearance."));
  }
  function userFile(){
    const input=node("input","");
    input.type="file";
    input.accept=".bpmn,.xml";
    input.style.cssText="width:100%;height:auto;margin:8px 0";
    input.setAttribute("aria-label","Compare a BPMN export");
    const result=node("p","Choose a saved copy. This check compares flow IDs, directions and labels on your device. Use the full launcher for owner and layout checks.");
    result.setAttribute("role","status");
    function routes(xml){
      const doc=new DOMParser().parseFromString(xml,"application/xml");
      const rows=doc.getElementsByTagNameNS("http://www.omg.org/spec/BPMN/20100524/MODEL","sequenceFlow");
      if(doc.querySelector("parsererror") || !rows.length) throw Error("Choose a valid BPMN process with sequence flows.");
      const map=new Map();
      for(const row of rows){
        if(!row.id || map.has(row.id)) throw Error("Missing or repeated flow ID.");
        map.set(row.id,["sourceRef","targetRef","name"].map(key=>row.getAttribute(key)));
      }
      return map;
    }
    input.onchange=async()=>{
      const file=input.files[0];
      if(!file) return;
      try{
        if(file.size>2000000) throw Error("Choose a BPMN file smaller than 2 MB.");
        const original=routes(report.files[files.bpmn[0]]);
        const other=routes(await file.text());
        const changes=[];
        for(const id of new Set([...original.keys(),...other.keys()])){
          if(JSON.stringify(original.get(id))!==JSON.stringify(other.get(id))){
            changes.push(id+" · "+(original.get(id)?.join(" / ")||"absent")+" → "+(other.get(id)?.join(" / ")||"absent"));
          }
        }
        result.textContent=changes.length?changes.length+" differences. "+changes.slice(0,10).join(" | "):"All 15 routes match. Check the lane owners next.";
      }catch(error){result.textContent=error.message;}
    };
    body.append(node("h3","Check your own BPMN export"),input,result);
  }
  function paint(key){
    for(const b of el("modelTools").children) b.setAttribute("aria-pressed",String(b.dataset.key===key));
    body.replaceChildren();
    if(key==="bpmn"){
      const box=node("div","");
      box.id="modelResult";
      box.setAttribute("role","status");
      body.append(node("h2","Two words can change the decision"),
        node("p","Open order-to-cash.bpmn in a BPMN modeler. Save a copy as export.bpmn and reopen it. We did this in Chrome with bpmn-js "+report.bpmn.version+". What if the two exit labels traded places?"),
        button("Swap Yes and No",()=>compare(true)),button("Check real export",()=>compare(false)),box);
      compare(false);
      table([["End event","Owner","Business result"],...report.bpmn.outcomes.map(([id,title,lane,status])=>[title+" · "+id,lane==="lane-sales"?"Sales":"Finance",status==="cash-cleared"?"Paid":"Work remains"])]);
      body.append(node("h3","Original export reopened in bpmn-js"),node("p","The practice switch above changes an in-memory copy only. Zoom in to inspect the lower right branch. The editor reordered diagram entries and wrote 165 instead of 165.0. The positions still match."));
      image("process","Sales hold, warehouse shipment and the two payment paths in Finance");
    }else if(key==="archi"){
      const a=report.archi;
      body.append(node("h2","Who owns the investigation?"),
        node("p","In Archi, choose File → Import → Open Exchange XML and select order-to-cash.archimate.xml. Open Finance Operations support. Follow Investigate payment back to Finance processing and ERP. Export another Open Exchange XML file for comparison."),
        node("strong","Archi 5.12.1 · "+a.elements+" elements · "+a.relationships+" relationships · "+Object.keys(a.views).length+" views"),
        node("p","Archi made "+a.styles+" styles explicit. The checked IDs, directions, view membership and coordinates survived. Look closely where the two service lines cross."));
      const select=node("select","");
      select.setAttribute("aria-label","Archi view");
      for(const [id,label] of Object.entries(a.views)) select.add(new Option(label,id));
      select.value="view-lane-finance";
      body.append(select);
      const img=image(select.value,a.views[select.value]);
      select.onchange=()=>{img.src=report.images[select.value];img.alt=a.views[select.value];};
    }else{
      const c=report.c4;
      body.append(node("h2","Where did three extra links come from?"),
        node("p","Open workspace.dsl in Structurizr or run the Mac launcher. Inspect the Landscape, PortalContext and PortalContainers views in workspace.json. The CLI parsed the model. The table below shows its data, without a graphical C4 layout."),
        node("strong","Structurizr CLI 2025.11.09 · DSL 5.0.2 · "+c.elements+" elements · "+c.explicit+" explicit links · "+c.implied+" implied links"),
        node("p","The integration worker belongs to the portal. Its link to ERP also appears as a portal-to-ERP link at system level. Look for linkedRelationshipId in JSON. The other two links connect the customer and Sales to the portal."));
      table([["From","To","Explicit relationship"],...c.links.map(r=>r.slice(0,3))]);
    }
    if(key==="bpmn") userFile();
    body.append(node("h3","Compare the files"));
    for(const name of files[key]){
      const link=node("a","Download "+name);
      link.download=name;
      link.href="data:application/octet-stream;charset=utf-8,"+encodeURIComponent(report.files[name]);
      body.append(link);
    }
  }
  for(const [key,title] of Object.entries(names)){
    const b=button(title,()=>paint(key));
    b.dataset.key=key;
    el("modelTools").append(b);
  }
  el("modelsTab").onclick=()=>{
    mode(false);
    el("show").hidden=true;
    el("present").setAttribute("aria-pressed","false");
    el("models").hidden=false;
    el("modelsTab").setAttribute("aria-pressed","true");
    caseButtons.forEach(b=>b.setAttribute("aria-pressed","false"));
    put("modelOrigin","WB-106 · "+report.origin+" · Order to cash");
    put("scope","This report covers the supplied models and tested versions. It cannot establish runtime behaviour or compatibility with every editor.");
    const params=new URLSearchParams(location.search);
    paint(Object.hasOwn(names,params.get("tool"))?params.get("tool"):"bpmn");
    if(params.get("swap")==="1" && el("modelResult")) compare(true);
  };
  if(document.body.dataset.start==="models") el("modelsTab").click();
})();
