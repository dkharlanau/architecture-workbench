// Run one phase, then close workerd. The next process must reopen the same local D1 state.
const {readFileSync} = require("node:fs");
const path = require("node:path");
const {Miniflare,convertV4MiniflareOptions} = require("../../.workbench/session-kit/node_modules/miniflare");
const contract = readFileSync(path.join(__dirname,"contract.json"),"utf8");
const script = readFileSync(path.join(__dirname,"worker.mjs"),"utf8");
async function phase() {
  const mf = new Miniflare(convertV4MiniflareOptions({
    host:"127.0.0.1", cf:false, logRequests:false, telemetry:{enabled:false},
    modules:true, script, compatibilityDate:"2025-05-05", bindings:{contract},
    d1Databases:{DB:"workshop"}, resourcePersistencePath:process.argv[2]
  }));
  try {
    const {DB} = await mf.getBindings();
    await DB.prepare(JSON.parse(contract).schema).run();
    const results = [];
    for(const command of JSON.parse(readFileSync(0,"utf8"))) {
      const response = await mf.dispatchFetch("http://localhost/session", {
        method:"POST", body:JSON.stringify(command), headers:{"content-type":"application/json"}
      });
      if(!response.ok) throw new Error("Worker returned "+response.status);
      results.push(await response.json());
    }
    process.stdout.write(JSON.stringify(results));
  } finally { await mf.dispose(); }
}
phase().catch(error=>{console.error(error);process.exitCode=1});
