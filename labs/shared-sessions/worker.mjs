// Lab-only handler. No authentication or external bindings. Never expose this as a public route.
export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response(null, {status:405});
    const {DB, contract} = env;
    const {save, history, plans} = JSON.parse(contract);
    const command = await request.json();
    const {room, base, request: id, plan} = command;
    const edit = Object.keys(command).length !== 1;
    if (!["orders", "other"].includes(room) || (edit && (Object.keys(command).length !== 4 ||
        !Number.isInteger(base) || base < 0 || base > 100 || !["a1","b1","b2"].includes(id) ||
        !Object.hasOwn(plans, plan)))) return new Response(null, {status:400});
    const read = DB.prepare(history).bind(room);
    if (!edit) return Response.json({result:"read",history:(await read.all()).results});
    const [write, rows] = await DB.batch([DB.prepare(save).bind(room, base, id, plan), read]);
    const prior = rows.results.find(row=>row.request_id===id);
    const result = write.meta.changes ? "saved" : !prior ? "stale" :
      prior.plan===plan && prior.revision===base+1 ? "repeat" : "conflict";
    return Response.json({result,history:rows.results});
  }
};
