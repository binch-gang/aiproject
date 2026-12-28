// 검색어 벡터를 받아 청킹 방식별 Vectorize 인덱스를 각각 검색한다.
const INDEXES = { fixed: "FIXED", recursive: "RECURSIVE" };

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/api/search") return env.ASSETS.fetch(request);
    if (request.method !== "POST") return Response.json({ error: "POST만 지원합니다." }, { status: 405 });
    let vector;
    try { ({ vector } = await request.json()); } catch { vector = null; }
    if (!Array.isArray(vector) || vector.length !== 384 || !vector.every(Number.isFinite))
      return Response.json({ error: "384차원 벡터가 필요합니다." }, { status: 400 });
    const results = {};
    await Promise.all(Object.entries(INDEXES).map(async ([kind, binding]) => {
      const found = await env[binding].query(vector, { topK: 5, returnMetadata: "all" });
      results[kind] = found.matches.map(m => ({ id: m.id, score: m.score, ...m.metadata }));
    }));
    return Response.json(results);
  },
};
