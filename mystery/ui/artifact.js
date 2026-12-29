// ── 아티팩트: 게임 규칙을 브라우저에서 돌리고, 모델은 아티팩트의 Claude 호출로 부른다. ──
let SAMPLE = null, modelUsed = '';
if (window.claude?.use) claude.use('sample').then(f => { SAMPLE = f; });
// 도구는 모델이 부르면 여기서 실행된다.
async function runAgent(env, system, content, tools, execute) {
  const res = await SAMPLE(`${system}\n\n${content}`, {
    model: MODEL, modelTier: 'quick', cache: false,
    tools: tools.map(t => ({ name: t.name, description: t.description, inputSchema: t.input_schema, execute: async input => execute(t.name, input) })),
  });
  modelUsed = res.modelApplied || modelUsed;
  return res.text.trim();
}
const TOTAL = Object.keys(EVIDENCE).length, KEEP = 'mystery-artifact';
const needClaude = () => { if (!SAMPLE) throw Object.assign(new Error('no_claude'), { code: 'no_claude' }); };
const backend = {
  async start() { return { asked: 0, over: false, evidence: [...START], notes: [], pressure: { han: 20, oh: 20, yoon: 20 }, logs: { han: [], oh: [], yoon: [] } }; },
  async ask(state, id, message, show, step) {
    needClaude();
    const next = structuredClone(state); // 실패하면 진행 상태를 바꾸지 않는다
    const answer = await interrogate({}, next, id, message, show);
    step('심판이 진술을 대조하는 중…');
    const note = await judgeAnswer({}, next, id, message, answer.reply).catch(() => null);
    if (note && !next.notes.includes(note)) next.notes = [...next.notes, note].slice(-10);
    next.logs[id].push([show ? `[${EVIDENCE[show][0]}] ${message}` : message, answer.reply]); next.asked++;
    return { state: next, found: answer.found };
  },
  async accuse(state, who, picks, reason) { needClaude(); return judgeFinal({}, state, who, picks, reason); },
  save(state) { try { localStorage.setItem(KEEP, JSON.stringify(state)); } catch {} },
  load() { try { const s = JSON.parse(localStorage.getItem(KEEP)); return s && s.logs && s.asked > 0 && !s.over ? s : null; } catch { return null; } },
  why: e => e.code === 'no_claude' ? '이 화면에서는 Claude를 쓸 수 없습니다. claude.ai에 로그인해 아티팩트를 열어 주세요.'
    : e.code === 'not_granted' ? 'Claude 사용을 허용해야 용의자가 대답합니다.'
    : e.code === 'rate_limited' ? '요청이 많습니다. 잠시 뒤 다시 시도하세요.' : `대답을 받지 못했습니다 (${e.code || e.message}). 다시 시도하세요.`,
  footer: () => modelUsed ? `사용 모델: ${modelUsed}` : '',
};
