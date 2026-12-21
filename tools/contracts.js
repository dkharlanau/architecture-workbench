;(() => {
  const {servers, requests, replay} = data.contracts;
  const clients = {legacy:"Old till", updated:"New till", null:"Null", unknown:"Fax", zero:"Zero units"};
  const versions = {original:"Original", optional:"Optional", required:"Required"};
  const predictions = [el("contractAccept"), el("contractReject")];
  const plans = [...el("contractPlan").children];
  let client, server;

  function mark(buttons, active) {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button === active));
  }
  function options(id, labels, change) {
    for (const [key, name] of Object.entries(labels)) {
      const button = node("button", name);
      button.dataset.key = key;
      button.onclick = () => change(key);
      el(id).append(button);
    }
  }
  function pairing(c, s) {
    client = c;
    server = s;
    for (const [id, key] of [["contractClient", c], ["contractServer", s]]) {
      const group = el(id);
      mark(group.children, group.querySelector('[data-key="'+key+'"]'));
    }
    const {schema, version} = servers[s];
    put("contractPayload", JSON.stringify(requests[c], null, 2));
    put("contractVersion", "Order API " + version + " · Body required · Extra fields rejected");
    put("contractSchema", JSON.stringify(schema, null, 2));
    const fields = Object.entries(schema.properties).map(([key, rule]) => {
      const values = rule.enum ? rule.enum.join(" or ") :
        rule.type === "integer" ? "integer " + rule.minimum + "–" + rule.maximum : "non-empty string";
      return key + " · " + (schema.required.includes(key) ? "required" : "optional") + " · " + values;
    });
    put("contractFields", fields.join("\n"));
    mark(predictions, null);
    mark(plans, null);
    put("contractAdvice", "");
    el("contractVerdict").hidden = el("contractReview").hidden = true;
    el("contractHistory").open = false;
  }
  options("contractClient", clients, c => pairing(c, server));
  options("contractServer", versions, s => pairing(client, s));

  function reveal(button) {
    mark(predictions, button);
    const row = servers[server].results[client];
    const correct = (button === predictions[0]) === (row.status === 201);
    put("contractResult", (correct ? "Prediction confirmed" : "Check the schema") + " · " +
      row.status + " · " + row.message);
    const hint = client === "null" && server !== "original" ?
      " Sending null supplies a value outside the allowed list. Omitting a field is a different request." :
      row.status === 201 ? " The order store has queued a confirmation. Delivery is still unverified." :
      " The server checked the body before writing. Repeating this request unchanged will fail again.";
    put("contractEvidence", "Orders saved · " + row.orders + "   /   Pending confirmations · " + row.pending + "." + hint);
    const matrix = el("contractMatrix");
    fillTable("contractMatrix", [["Client", ...Object.values(versions)],
      ...Object.keys(clients).map(c => [clients[c], ...Object.keys(versions).map(s => servers[s].results[c].status)])]);
    Object.keys(clients).forEach((c,i) => Object.keys(versions).forEach((s,j) => {
      const cell = matrix.rows[i+1].cells[j+1];
      cell.className = servers[s].results[c].status === 201 ? "accept" : "reject";
      if (c === client && s === server) cell.classList.add("activeCell");
    }));
    el("contractVerdict").hidden = el("contractReview").hidden = false;
    el("contractVerdict").scrollIntoView({block:"nearest"});
  }
  for (const button of predictions) button.onclick = () => reveal(button);

  const advice = [
    "An original server rejects the new field. Upgrade every server that can receive this request before enabling it on tills.",
    "The optional contract accepts both requests. Verify every server, enable the new field gradually and keep accepting old queued orders. Require it only after old callers and retries are retired.",
    "Old tills would lose the ability to order. Keep channel optional or provide a separate version until they migrate."
  ];
  plans.forEach((button, i) => button.onclick = () => {
    mark(plans, button);
    put("contractAdvice", advice[i]);
  });
  fillTable("contractReplay", [["Server", "Channel", "Units", "Reply", "Orders"],
    ...replay.map(row => [versions[row.server], row.request.channel ?? "Absent",
      row.request.quantity, row.status, row.orders])]);
  el("contractReset").onclick = () => {
    pairing("legacy", "optional");
    el("contractClient").firstElementChild.focus();
  };
  el("contractSkill").onclick = () => {
    el("skillsTab").click();
    const button = el("lessonList").querySelector('[data-choice="api-contract-review"]');
    button.click();
    button.focus();
  };
  el("contractsTab").onclick = () => {
    mode(false);
    el("show").hidden = true;
    el("present").setAttribute("aria-pressed","false");
    caseButtons.forEach(b => b.setAttribute("aria-pressed","false"));
    el("contracts").hidden = false;
    el("contractsTab").setAttribute("aria-pressed","true");
    put("scope","Synthetic SQLite replay · Run python3 tools/workbench.py demo contracts for fresh results. No live endpoint is used by this page.");
    pairing("legacy", "optional");
  };
  if (document.body.dataset.start === "contracts") el("contractsTab").click();
})();
