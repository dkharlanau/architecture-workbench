;(() => {
  function open(id, scope) {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el(id).hidden = false;
    el(id+"Tab").setAttribute("aria-pressed","true");
    put("scope",scope);
  }
  function choices(id, labels, active, change) {
    const group = el(id);
    group.replaceChildren();
    for(const [key,label] of Object.entries(labels)){
      const b = node("button",label);
      b.dataset.choice=key;
      b.setAttribute("aria-pressed",String(active===key));
      b.onclick = () => {
        for(const other of group.children) other.setAttribute("aria-pressed",String(other===b));
        change(key);
      };
      group.append(b);
    }
  }
  function route(steps) {
    const line = node("div","");
    line.className = "route";
    for(const [title,detail,missing] of steps){
      const box = node("div",title);
      if(detail) box.append(node("small",detail));
      if(missing) box.className="missing";
      line.append(box);
    }
    return line;
  }
  const platforms = {bridge:"HiveMQ → Kafka",kafka:"Kafka",rabbitmq:"RabbitMQ",hivemq:"HiveMQ",ems:"TIBCO EMS · Plan only"};
  const setup = {
    bridge:"The Python bridge reads MQTT messages at quality of service 1 (QoS 1). It normally waits for Kafka to confirm the write before it replies to HiveMQ. A separate consumer saves one row per event ID.",
    kafka:"Use one partition and the same consumer group. Disable automatic offset storage and commits. Commit after saving. The offset is the record’s position in this partition.",
    rabbitmq:"Declare a durable classic queue. Send persistent messages with routing checks and publisher confirms. Use manual consumer replies. Close and reopen the receiving channel to test recovery.",
    hivemq:"Subscribe first with MQTT 5 and QoS 1. Keep the same client ID, a 60-second session and manual replies (PUBACK). Reconnect with clean start off and check that the session resumed.",
    ems:"On a licensed test server create a fresh queue per case. Send persistent messages. Use a separate non-transacted CLIENT_ACKNOWLEDGE session with one outstanding delivery. Record server and client versions, queue policy, event ID, JMSRedelivered and saved rows."
  };
  const labels = {offline:"Offline consumer",early:"Early acknowledgement",lost:"Retry",unsent:"Never sent",expiry:"Expired"};
  const descriptions = {
    normal:"The bridge waited for Kafka before replying to HiveMQ. One reading reached the database.",
    unsent:"The test sender held back evt-42. Only control-43 arrived. Check the device’s local record and send log before looking for a broker fault.",
    offline:"The consumer was away when the reading arrived. It returned in time, saved the reading and confirmed progress. Try a longer outage with Expired.",
    early:"The consumer reported success and skipped the save. On reconnect it received control-43 next. The database has a gap.",
    lost:"The consumer saved the reading and disconnected without confirming progress. It received the same ID again. A unique key kept one row.",
    expiry:"The consumer returned too late. Only control-43 arrived. Compare the device sequence with saved IDs and request a backfill from another copy."
  };
  const expiry = {
    kafka:"Use retention.ms 2000 and segment.ms 500. The new probe waits until the earliest available offset moves to 1 before sending the marker. Offset 0 is now outside the available history.",
    rabbitmq:"Give the reading a lifetime of 1,000 ms. Wait two seconds before sending the marker with no expiry.",
    hivemq:"Set message expiry to one second. Wait two seconds. The session resumed, but the reading had expired."
  };
  const plans = {
    offline:"Send evt-42 while the receiver is closed. Reconnect before expiry. Can you save and acknowledge it once?",
    early:"Acknowledge evt-42, skip the save and reconnect. Send control-43. Is the marker next while the reading is absent from storage?",
    lost:"Save the reading, then close the session without acknowledging. Reconnect and check for redelivery. Does a second save leave one row?",
    unsent:"Send only control-43. Check the producer log and the receiver. Can you distinguish a missing send from expiry?",
    expiry:"Set the reading lifetime to 1,000 ms, wait two seconds, then send a marker without expiry. Inspect the expiry policy and the next delivery."
  };
  function showTrace(name, test){
    const target = el("trace");
    const report = data.sensors[name];
    target.replaceChildren();
    if(name==="ems"){
      put("runSource","WB-115 · Test plan only · No EMS run");
      target.append(route([["JMS sender"],["EMS queue"],["Test consumer"],["Check rows"]]),
        node("h2","What to test"),node("p",plans[test]),node("h3","Prepare the queue"),node("p",setup.ems));
      return;
    }
    const row = report.cases[test];
    const bridge = name==="bridge";
    const count = list => list.filter(id=>id===report.reading.id).length;
    const saved = bridge ? row.rows.length : row.saved;
    const origin = bridge ? "HiveMQ CE "+data.sensors.hivemq.server+" → Kafka "+data.sensors.kafka.server :
        platforms[name]+" "+report.server+" · "+report.client;
    put("runSource","LAB-004 · "+(data.runId ? "Your run "+data.runId : "Reference run")+" · "+origin);
    const steps = bridge ? [["Sensor 17","evt-42"],["Bridge","Received × "+count(row.mqtt)],
        ["Kafka","Recorded × "+count(row.kafka),!count(row.kafka)]] :
        [["Sender",test==="unsent"?"Reading withheld":"Sent evt-42",test==="unsent"],
        [platforms[name],test==="expiry"?"History expired":test==="unsent"?"Marker only":"Accepted"],
        ["Consumer","Received × "+count(row.received),!count(row.received)]];
    steps.push(["SQLite",saved?"1 row · 21.5 °C":"0 rows",!saved]);
    const detail = bridge && test==="early" ? "The bridge replied to HiveMQ and stopped before sending to Kafka. The next message crossed both systems. Replaying Kafka cannot restore a record that never entered it." :
      bridge && test==="lost" ? "Kafka confirmed the first write. The bridge withheld its reply to HiveMQ and reconnected. The retry wrote the same ID at offsets 0 and 1. SQLite kept one row." :
      descriptions[test];
    target.append(route(steps),node("h2",saved ? "One reading saved" : "The reading is missing"), node("p",detail));
    if(name==="kafka" && test==="early") target.append(node("p","This group moved past offset 0. A deliberate replay is possible while Kafka still holds the record."));
    const details = node("details","");
    details.append(node("summary","Inspect the recorded messages"),node("pre",JSON.stringify(row,null,2)));
    target.append(node("p",bridge ? "Counts exclude control-43, the next message sent to check the route." :
      "Received counts include only evt-42. The marker control-43 checks whether the route still works."),details,
      node("h3","How to repeat the test"),node("p",setup[name]),node("p",expiry[name] && test==="expiry" ? expiry[name] :
      bridge ? "Start both local brokers and run bridge.py. Compare normal, early and lost in the output." :
      "Run probe.py with this broker and its server version. Find “"+test+"” and compare received IDs with saved rows."));
    target.append(node("pre","python3 labs/sensor-handoff/"+(bridge?"bridge.py":"probe.py "+name+" --server-version "+report.server)));
  }
  function choosePlatform(name){
    const bridge = name==="bridge";
    const first = bridge?"normal":"offline";
    choices("scenarioList",bridge?{normal:"Normal",early:labels.early,lost:labels.lost}:labels,first,test=>showTrace(name,test));
    showTrace(name,first);
  }
  function challenge(){
    const box=el("challenge");
    const start=node("button","Take the incident challenge");
    box.replaceChildren(start);
    start.onclick=()=>{
      el("trace").hidden=true;
      el("platform").hidden=true;
      el("scenarioList").hidden=true;
      put("runSource","Your turn · Synthetic greenhouse incident");
      const question=node("p","The bridge replied to HiveMQ. It stopped just before sending to Kafka. The next minute arrived normally. What would you try first?");
      box.replaceChildren(question);
      const feedback=node("p","");
      feedback.setAttribute("role","status");
      for(const [action,reason] of [
        ["Replay Kafka","A replay can only read what reached Kafka. Look for evt-42 in the Kafka list below."],
        ["Check the device buffer","Good first step. The bridge stopped before forwarding. Ask whether the sensor kept a local copy of evt-42."],
        ["Use the next temperature","The next reading tells you the route recovered. Substituting it would hide a real gap."]
      ]){
        const choice=node("button",action);
        choice.onclick=()=>{
          box.replaceChildren(feedback);
          feedback.textContent=reason;
          for(const id of ["platform","scenarioList","trace"]) el(id).hidden=false;
          choices("platform",platforms,"bridge",choosePlatform);
          choosePlatform("bridge");
          el("scenarioList").querySelector('[data-choice="early"]').click();
          const again=node("button","Try again");
          again.onclick=()=>start.click();
          box.append(again);
        };
        box.append(choice);
      }
      box.append(feedback);
    };
  }
  el("sensorsTab").onclick=()=>{
    for(const id of ["platform","scenarioList","trace"]) el(id).hidden=false;
    challenge();
    open("sensors","Offline replay · Live setup and limits in labs/sensor-handoff/README.md · Synthetic data · No broker restart or physical sensor test.");
    choices("platform",platforms,"bridge",choosePlatform);
    choosePlatform("bridge");
  };
  for (const section of data.map) {
    const [heading,...lines] = section.trim().split("\n");
    const details = node("details","");
    details.append(node("summary",heading));
    for(const line of lines.filter(Boolean)){
      const [,title,body] = line.match(/^- \*\*(.+?)\*\*(.*)/) || [];
      const p = node("p",title?"":line);
      if(title) p.append(node("strong",title),body);
      details.append(p);
    }
    el("sectionMap").append(details);
  }
  const names = {"observability-review":"Review observability","hosting-review":"Review hosting","alert-review":"Review alerts","access-policy-review":"Review access","event-replay-review":"Review a replay","api-contract-review":"Review an API","retry-review":"Review retries","workbench-guide":"Teach","sensor-lab":"Investigate","workbench-compose":"Design","distributed-process-review":"Review a process",
    "architecture-model-review":"Review models","workbench-demo":"Present","workbench-grow":"Improve"};
  function lesson(key){
    const item=data.bytes[key], box=el("lesson");
    box.replaceChildren(node("h2",item.Title),node("p",item.Purpose),route(item.Diagram.split(" → ").map(label=>[label])));
    for(const [field,title] of Object.entries({Principle:"How it works",Configure:"Set it up",Prompt:"Ask the assistant",Try:"Try it from the project folder",Check:"Check your result",Explain:"Explain it to a colleague"})){
      box.append(node("h3",title),node(["Try","Prompt"].includes(field)?"pre":"p",item[field]));
      if(field==="Prompt") box.append(node("p","Open the repository in Codex. If the shortcut is missing, ask it to read skills/"+key+"/SKILL.md. Replace the example with synthetic project data."));
    }
    const links = {"observability-review":["MCP timeout"],"hosting-review":["Hosting"],"alert-review":["Alerts"],"access-policy-review":["Order access"],"event-replay-review":["Replay"],"api-contract-review":["API contracts"],"retry-review":["Retry lab","MCP timeout"],"architecture-model-review":["Model lab"],"sensor-lab":["Sensor lab"],"workbench-guide":["Pickups","Release P3"],"workbench-compose":["Build a solution","Returns"],"distributed-process-review":["Two workers","Reservations"],"workbench-demo":["Sensor lab","Defend a decision"]};
    for(const label of links[key]||[]){
      const b=node("button","Open "+label);
      b.onclick=()=>{
        if(label==="Pickups") load("pickups");
        else if(label==="Returns"){load("returns");mode(true);}
        else if(label==="Build a solution"){load("orders");mode(true);}
        else el({"Hosting":"hostingTab","Alerts":"alertsTab","Order access":"accessTab","Replay":"eventReplayTab","API contracts":"contractsTab","Reservations":"reservationsTab","Retry lab":"retriesTab","MCP timeout":"creditsTab","Model lab":"modelsTab","Release P3":"releaseTab","Two workers":"raceTab","Sensor lab":"sensorsTab","Defend a decision":"defenceTab"}[label]).click();
        window.scrollTo(0,0);
      };
      box.append(b);
    }
  }
  el("skillsTab").onclick=()=>{
    open("skills","The project skills are proposed workflows. Use the checks to judge each result.");
    choices("lessonList",names,"workbench-guide",lesson);
    lesson("workbench-guide");
    if(new URLSearchParams(location.search).get("byte")==="models") el("lessonList").querySelector('[data-choice="architecture-model-review"]').click();
  };
  const start=document.body.dataset.start;
  if(["skills","sensors"].includes(start)) el(start+"Tab").click();
  if(start==="sensors"){
    const scenario = new URLSearchParams(location.search).get("case");
    for(const button of el("scenarioList").children){
      if(button.dataset.choice===scenario) button.click();
    }
  }
})();
