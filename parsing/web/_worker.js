// 검색: Vectorize 인덱스가 연결돼 있으면 그것을, 없으면 vectors.json과의 코사인 유사도를 쓴다.
// 답변: 방식별 검색 결과만 근거로 claude-haiku-5-5가 각각 생성한다.
const INDEXES = { fixed: "FIXED", recursive: "RECURSIVE" };
const MODEL = "claude-haiku-5-5";
let cache;

const asset = async (env, origin, path) => (await env.ASSETS.fetch(new URL(path, origin))).json();
const fail = (message, status) => Response.json({ error: message }, { status });

async function search(env, origin, vector) {
  const results = {};
  for (const [kind, binding] of Object.entries(INDEXES)) {
    if (env[binding]) {
      const found = await env[binding].query(vector, { topK: 5, returnMetadata: "all" });
      results[kind] = found.matches.map(m => ({ id: m.id, score: m.score, ...m.metadata }));
    } else {
      cache ??= await asset(env, origin, "/vectors.json");
      results[kind] = cache[kind]
        .map(r => ({ id: r.id, score: r.values.reduce((sum, v, i) => sum + v * vector[i], 0), ...r.metadata }))
        .sort((a, b) => b.score - a.score).slice(0, 5);
    }
  }
  return results;
}

async function answer(env, prompt, question, hits) {
  const context = hits.map(h => `<chunk number="${h.number}">\n${h.text}\n</chunk>`).join("\n");
  const started = Date.now();
  const res = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "content-type": "application/json", "x-api-key": env.MY_ANTHROPHIC_API_KEY, "anthropic-version": "2023-06-01" },
    body: JSON.stringify({
      model: MODEL, max_tokens: 4000, system: prompt.system,
      output_config: { effort: "low", format: { type: "json_schema", schema: prompt.schema } },
      messages: [{ role: "user", content: `<context>\n${context}\n</context>\n\n<question>\n${question}\n</question>` }],
    }),
  });
  if (!res.ok) return { error: `API 호출에 실패했습니다 (${res.status}).` };
  const message = await res.json();
  if (message.stop_reason !== "end_turn") return { error: "답변이 중간에 끝났습니다." };
  const data = JSON.parse(message.content.filter(b => b.type === "text").map(b => b.text).join(""));
  const numbers = new Set(hits.map(h => h.number));
  return {
    answerable: data.answerable, via: "api", seconds: (Date.now() - started) / 1000,
    answer: data.answerable ? data.answer : prompt.refusal,
    sources: data.answerable ? data.sources.filter(n => numbers.has(n)) : [],
  };
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/vectors.json") return new Response("Not found", { status: 404 });
    if (!url.pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    if (request.method !== "POST" || !["/api/search", "/api/ask"].includes(url.pathname)) return fail("없는 요청입니다.", 404);
    let body;
    try { body = await request.json(); } catch { return fail("JSON이 아닙니다.", 400); }
    const { vector, question } = body || {};
    if (!Array.isArray(vector) || vector.length !== 384 || !vector.every(Number.isFinite)) return fail("384차원 벡터가 필요합니다.", 400);
    if (url.pathname === "/api/search") return Response.json(await search(env, url.origin, vector));

    if (!env.ACCESS_CODE || !env.MY_ANTHROPHIC_API_KEY) return fail("답변 생성이 설정되지 않았습니다.", 503);
    let code = "";
    try { code = decodeURIComponent(request.headers.get("x-access-code") || ""); } catch {}
    if (code !== env.ACCESS_CODE) return fail("접속 코드가 틀립니다.", 401);
    if (typeof question !== "string" || !question.trim() || question.length > 200) return fail("질문은 1~200자여야 합니다.", 400);
    const results = await search(env, url.origin, vector);
    const prompt = await asset(env, url.origin, "/prompt.json");
    const answers = {};
    await Promise.all(Object.entries(results).map(async ([kind, hits]) => {
      try { answers[kind] = await answer(env, prompt, question.trim(), hits); }
      catch { answers[kind] = { error: "답변을 생성하지 못했습니다." }; }
    }));
    return Response.json({ results, answers });
  },
};
