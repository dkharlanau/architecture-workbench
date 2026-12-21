// Import locally in Chrome. Only files in the output directory are written.
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");
const [source, output] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch({channel:"chrome"});
  try {
    const page = await browser.newPage({viewport:{width:1940,height:800},offline:true});
    await page.setContent('<style>body{margin:0}#canvas{height:800px}</style><div id="canvas"></div>');
    await page.addScriptTag({path:require.resolve("bpmn-js/dist/bpmn-modeler.production.min.js")});
    const result = await page.evaluate(async xml => {
      const editor = new BpmnJS({container:"#canvas"});
      const first = await editor.importXML(xml);
      const saved = await editor.saveXML({format:true});
      const second = await editor.importXML(saved.xml);
      editor.get("canvas").zoom("fit-viewport", "auto");
      const registry = editor.get("elementRegistry");
      const ids = registry.filter(e=>e.type==="bpmn:SequenceFlow").map(e=>e.id).sort();
      const warnings = [...first.warnings,...second.warnings].map(w=>w.message);
      return {xml:saved.xml, ids, warnings};
    }, fs.readFileSync(source,"utf8"));
    fs.writeFileSync(path.join(output,"export.bpmn"),result.xml);
    await page.screenshot({path:path.join(output,"process.png")});
    console.log(JSON.stringify({version:require("bpmn-js/package.json").version,chrome:browser.version(),
      flows:result.ids,warnings:result.warnings}));
    if(result.warnings.length) process.exitCode=1;
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
