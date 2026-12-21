;(() => {
  const report = data.observability;
  function quality(name) {
    for (const button of el('obsWorkflows').children)
      button.setAttribute('aria-pressed', String(button.value === name));
    const row = report.quality.workflows[name];
    put('obsQualitySummary', 'Fixture workflow ' + name + ' · ' + row.execution.completed +
      ' completed, ' + row.execution.error + ' execution ' + (row.execution.error === 1 ? 'error' : 'errors') + ', ' + row.execution.unknown +
      ' unknown. Check score · ' + (row.score === null ? 'unknown' : row.score) + '.');
    fillTable('obsQualityCases', [['Case', 'Execution', 'Diagnosis checks'],
      ...row.cases.map(item => [item.case, item.execution, item.verdict])]);
  }
  function setup() {
    const local = report.local;
    el('obsLocal').hidden = !local;
    put('obsOrigin', local ? 'LAB-006 · Local snapshot and separate synthetic examples' :
      'LAB-006 · Synthetic evidence · Offline overview');
    put('obsProductionNotice', local ?
      'Unknown. The local snapshot covers only recorded events and did not query a backend.' :
      'Unknown. This page does not read the local event store or query a backend.');
    if (local) {
      put('obsLocalMeta', 'Generated ' + local.generated_at + ' · ' + local.events +
        ' unexpired events · ' + local.retention_days + '-day retention window.');
      const sources = Object.entries(local.sources).map(([name, count]) => name + ': ' + count);
      put('obsLocalSources', sources.length ? 'Sources · ' + sources.join(' · ') : 'No local events in this snapshot.');
      const calls = local.hook_calls;
      put('obsLocalHooks', 'Observed source-scoped session keys · ' + local.observed_session_keys +
        ' · Hook events without a session ID · ' + local.missing_hook_session_ids + ' · Paired calls · ' + calls.paired +
        ' · Incomplete · ' + calls.incomplete + ' · Ambiguous · ' + calls.ambiguous +
        ' · Unlinked tool events · ' + calls.unlinked_events + '.');
      const coverage = local.coverage;
      const fraction = item => item.denominator === 0 ? 'unknown (no observed events)' :
        item.numerator + '/' + item.denominator + ' (' + Math.round(item.fraction * 1000) / 10 + '%)';
      put('obsLocalCoverage', 'Hook tool events with a session and call ID · ' + fraction(coverage.hooks.call_identity) +
        ' · Synthetic server spans with a resolved client parent · ' + fraction(coverage.mcp.resolved_server_parents) + '.');
      const parents = coverage.mcp.server_parent_states;
      put('obsLocalParents', 'Server parent observations · missing ID: ' + parents.missing_parent +
        ' · parent not observed: ' + parents.unobserved_parent + ' · conflicting: ' + parents.conflict +
        ' · ambiguous: ' + parents.ambiguous + '. Client attempts without a resolved server: ' +
        coverage.mcp.clients_without_resolved_server + '.');
      const server = Object.entries(local.mcp_server), clients = Object.entries(local.mcp_clients);
      put('obsLocalServerEmpty', server.length ? 'Nearest-rank handler durations; synthetic sample server only.' :
        'No synthetic MCP server spans observed.');
      fillTable('obsLocalServer', server.length ? [['Tool', 'Requests', 'Errors', 'Categories', 'p50 ms', 'p95 ms'],
        ...server.map(([name, row]) => [name, row.requests, row.errors,
          Object.entries(row.failure_categories).map(([category, count]) => category + ': ' + count).join(', ') || 'none',
          row.p50_ms, row.p95_ms])] : []);
      put('obsLocalClientEmpty', clients.length ? 'Synthetic client attempts only.' : 'No synthetic MCP client spans observed.');
      fillTable('obsLocalClients', clients.length ? [['Tool', 'Attempts', 'Timeouts', 'Tool errors', 'Retries'],
        ...clients.map(([name, row]) => [name, row.attempts, row.timeouts, row.tool_errors, row.retries])] : []);
      put('obsLocalSkillsEmpty', local.skills ? 'Only directly instrumented synthetic skill-demo events.' :
        'No synthetic skill events observed. Real skill execution remains unknown.');
      fillTable('obsLocalSkills', local.skills ? [['Version', 'Discovered', 'Invoked', 'Completed', 'Failed', 'Incomplete', 'Ambiguous'],
        ...Object.entries(local.skills).map(([version, row]) => [version, row.discovered, row.invoked,
          row.completed, row.failed, row.incomplete, row.ambiguous])] : []);
    }
    const client = report.mcp.client, server = report.mcp.server;
    put('obsMcpSummary', client.attempts + ' observed client attempts · ' + client.timeouts +
      ' timeouts · ' + server.requests + ' server requests · ' + server.errors +
      ' server ' + (server.errors === 1 ? 'error.' : 'errors.'));
    const total = report.usage.overall;
    put('obsCostSummary', 'Known subtotal · $' + total.known_subtotal + ' USD across ' + total.known_calls +
      ' priced calls. Complete total · ' + (total.estimated_total === null ? 'unknown' : '$' + total.estimated_total) +
      '. Unpriced calls · ' + total.unknown_calls + '.');
    const choices = el('obsWorkflows');
    choices.replaceChildren();
    for (const name of Object.keys(report.quality.workflows)) {
      const button = node('button', 'Workflow ' + name);
      button.value = name;
      button.onclick = () => quality(name);
      choices.append(button);
    }
    const first = Object.keys(report.quality.workflows)[0];
    if (first) quality(first);
    else put('obsQualitySummary', 'No synthetic evaluation results available.');
  }
  el('obsOpenCredits').onclick = () => { el('creditsTab').click(); window.scrollTo(0, 0); };
  el('obsOpenCosts').onclick = () => { el('usageTab').click(); window.scrollTo(0, 0); };
  el('obsOpenSkill').onclick = () => {
    el('skillsTab').click();
    const button = el('lessonList').querySelector('[data-choice="observability-review"]');
    button.click();
    button.focus();
  };
  el('observabilityTab').onclick = () => {
    mode(false);
    el('show').hidden = true;
    el('present').setAttribute('aria-pressed', 'false');
    caseButtons.forEach(button => button.setAttribute('aria-pressed', 'false'));
    el('observability').hidden = false;
    el('observabilityTab').setAttribute('aria-pressed', 'true');
    put('scope', report.local ? 'Private local snapshot · Synthetic fixtures are separate · Backend not verified.' :
      'Synthetic examples from separate sources · Production telemetry not inspected.');
    setup();
  };
  if (document.body.dataset.start === 'observability') el('observabilityTab').click();
})();
