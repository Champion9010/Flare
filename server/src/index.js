// Flare live traffic: one Durable Object holds everyone's latest position in memory.
//   POST   /v1/position  {key, lat, lon, alt, hdg, gs, callsign, type, dep, arr, sim, on_ground, version}
//          -> {id, pilots: [...]}   (report and get the traffic picture in one request)
//   DELETE /v1/position  {key}      -> go offline straight away
//   GET    /v1/traffic             -> {pilots: [...]}
//   GET    /v1/health
// Nothing is written to disk and IP addresses are only held for a minute, for rate limiting.
import { Board, clean, flareId, publicId } from "./presence.js";

const JSON_HEADERS = { "Content-Type": "application/json", "Cache-Control": "no-store",
  "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, DELETE",
  "Access-Control-Allow-Headers": "Content-Type" };
const json = (obj, status = 200) => new Response(JSON.stringify(obj), { status, headers: JSON_HEADERS });

export class Presence {
  constructor(state, env) {
    this.board = new Board();
  }

  async fetch(request) {
    const url = new URL(request.url);
    const ip = request.headers.get("CF-Connecting-IP") || "local";
    if (url.pathname === "/v1/traffic" && request.method === "GET") {
      return json({ pilots: this.board.snapshot() });
    }
    if (url.pathname === "/v1/position" && (request.method === "POST" || request.method === "DELETE")) {
      if (this.board.rateLimited(ip)) return json({ error: "rate limited" }, 429);
      const text = await request.text();
      if (text.length > 2048) return json({ error: "too large" }, 413);
      let body;
      try { body = JSON.parse(text); } catch { return json({ error: "bad json" }, 400); }
      if (request.method === "DELETE") {
        if (typeof body?.key !== "string" || !/^[0-9a-f]{32,64}$/.test(body.key)) return json({ error: "bad key" }, 400);
        this.board.leave(await publicId(body.key));
        return json({ ok: true });
      }
      const [pilot, err] = clean(body);
      if (err) return json({ error: err }, 400);
      const id = await publicId(body.key);
      const problem = this.board.report(id, { ...pilot, fid: await flareId(body.key) });
      if (problem === "full") return json({ error: "server full" }, 503);
      // "too fast" is not an error for the client: it still gets the picture
      return json({ id, pilots: this.board.snapshot() });
    }
    return json({ error: "not found" }, 404);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { headers: JSON_HEADERS });
    if (url.pathname === "/v1/health") return json({ ok: true, service: "flare-live" });
    if (url.pathname === "/" ) return json({ service: "flare-live", docs: "https://github.com/Champion9010/Flare" });
    if (!url.pathname.startsWith("/v1/")) return json({ error: "not found" }, 404);
    const stub = env.PRESENCE.get(env.PRESENCE.idFromName("global"));
    return stub.fetch(request);
  },
};
