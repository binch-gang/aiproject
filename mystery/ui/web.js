// ── 웹: 게임 규칙과 모델 호출은 서버(_worker.js)가 맡는다. 진행 상태는 서버가 서명한 토큰으로 오간다. ──
const EVIDENCE = {}, KEEP = 'mystery';
let token = '', code = '';
async function call(path, body) {
  let r;
  try { r = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json', 'x-access-code': encodeURIComponent(code) }, body: JSON.stringify(body) }); }
  catch { throw new Error('서버에 연결하지 못했습니다. 잠시 뒤 다시 시도하세요.'); }
  const data = await r.json().catch(() => ({ error: `서버 오류 (${r.status})` }));
  if (!r.ok) throw new Error(data.error || `서버 오류 (${r.status})`);
  token = data.token;
  return data;
}
// 서버가 보여 주는 것만 화면 상태로 옮긴다. 아직 못 찾은 증거의 내용은 브라우저에 오지 않는다.
function adopt(view) {
  for (const e of view.evidence) EVIDENCE[e.id] = [e.title, e.text];
  return { asked: MAX_QUESTIONS - view.left, over: view.over, evidence: view.evidence.map(e => e.id), notes: view.notes,
    pressure: Object.fromEntries(view.suspects.map(s => [s.id, s.pressure])), logs: Object.fromEntries(view.suspects.map(s => [s.id, s.log])) };
}
const backend = {
  async start() {
    code = $('code').value.trim() || code;
    if (!code) throw new Error('접속 코드를 입력하세요.');
    return adopt((await call('/api/start', {})).view);
  },
  async ask(state, id, message, show) { const d = await call('/api/ask', { token, suspect: id, message, show }); return { state: adopt(d.view), found: d.found }; },
  async accuse(state, who, picks, reason) { return (await call('/api/accuse', { token, suspect: who, evidence: picks, reason })).result; },
  save(state) { try { sessionStorage.setItem(KEEP, JSON.stringify({ token, code, state, evidence: EVIDENCE })); } catch {} },
  load() {
    try {
      const s = JSON.parse(sessionStorage.getItem(KEEP));
      if (!s || !s.state || s.state.over) return null;
      ({ token, code } = s); Object.assign(EVIDENCE, s.evidence);
      return s.state;
    } catch { return null; }
  },
  why: e => e.message,
  footer: () => '',
};
