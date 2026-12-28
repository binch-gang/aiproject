// ── 아티팩트의 Claude 호출: 도구는 모델이 부르면 여기서 실행된다. ──
let SAMPLE = null, modelUsed = '';
async function runAgent(env, system, content, tools, execute) {
  const res = await SAMPLE(`${system}\n\n${content}`, {
    model: MODEL, modelTier: 'quick', cache: false,
    tools: tools.map(t => ({ name: t.name, description: t.description, inputSchema: t.input_schema, execute: async input => execute(t.name, input) })),
  });
  modelUsed = res.modelApplied || modelUsed;
  return res.text.trim();
}

// ── 질문 가이드: 묻는 방법 다섯 가지와 눌러 쓰는 예시 ──
const GUIDE = [
  ['알리바이', '시각을 콕 집어 물으세요. "그날 뭐 했어요?"보다 시각이 들어간 질문에 구체적인 답이 나옵니다.', {
    han: ['22시에는 어디서 뭘 하고 있었어요?', '저녁을 먹고 나서 누구를 만났어요?'],
    oh: ['22시 30분 정전 때 어디 계셨어요?', '발전기는 언제, 어떻게 고치셨어요?'],
    yoon: ['22시 이후에는 어디서 뭘 했어요?', '정전이 됐을 때 어디 있었어요?'] }],
  ['목격', '본 것과 들은 것을 따로, 한 번에 하나씩 물으세요. 누구를 언제 어디서 봤는지가 단서가 됩니다.', {
    han: ['22시 40분쯤 창밖이나 복도에서 뭔가 봤어요?', '그날 밤 관장님을 찾아온 사람이 있었어요?'],
    oh: ['밤늦게 복도에서 누구를 보셨어요?', '그 사람 신발이나 옷차림은 어땠어요?'],
    yoon: ['그날 밤 돔 쪽에서 본 사람이 있어요?', '이상한 소리를 들은 적 있어요?'] }],
  ['관계와 동기', '피해자와의 사이, 오래된 일을 물으세요. 동기는 대개 과거에 있습니다.', {
    han: ['관장님과는 어떤 사이였어요?', '최근에 관장님과 다툰 적이 있어요?'],
    oh: ['이 천문대에서 예전에 무슨 사고가 있었나요?', '관장님에게 원한을 가진 사람이 있었나요?'],
    yoon: ['취재는 왜 이 천문대로 오셨어요?', '지금 가지고 있는 소지품을 말해 주세요.'] }],
  ['증거 내밀기', '수첩에서 증거를 하나 누른 뒤 질문하세요. 말로는 버티던 사람도 증거 앞에서는 말을 바꿉니다.',
    ['이 증거를 보고도 같은 말을 하시겠어요?', '이게 왜 거기 있었는지 설명해 주세요.']],
  ['모순 찌르기', '진술이 서로 어긋나면 그대로 들이대세요. 새 증거를 얻으면 앞서 만난 사람에게 다시 가 보세요.',
    ['아까 한 말과 다릅니다. 다시 설명해 주세요.', '다른 분의 말과 어긋납니다. 어느 쪽이 맞습니까?']],
];

// ── 화면 ──
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => Object.assign(document.createElement(tag), { textContent: text ?? '', className: cls || '' });
const fresh = () => ({ asked: 0, over: false, evidence: [...START], notes: [], pressure: { han: 20, oh: 20, yoon: 20 }, logs: { han: [], oh: [], yoon: [] } });
const mood = p => p >= 70 ? '흔들림' : p >= 45 ? '긴장' : '차분함';
let state = fresh(), current = 'han', shown = null, found = [], working = false, game = 0, tab = 0;
const save = () => { try { localStorage.setItem('mystery-artifact', JSON.stringify(state)); } catch {} };
function busy(on, text) { working = on; for (const id of ['send', 'judge', 'restart', 'accuseOpen']) $(id).disabled = on; $('msg').textContent = text || ''; }
function fail(e) {
  const why = e.code === 'not_granted' ? 'Claude 사용을 허용해야 용의자가 대답합니다.' : e.code === 'rate_limited' ? '요청이 많습니다. 잠시 뒤 다시 시도하세요.' : `대답을 받지 못했습니다 (${e.code || e.message}). 다시 시도하세요.`;
  busy(false, why);
}
function render() {
  $('intro').hidden = true; $('game').hidden = false; $('hero').classList.add('small'); $('game').className = current;
  const left = MAX_QUESTIONS - state.asked, s = SUSPECTS[current], p = state.pressure[current];
  $('left').textContent = left;
  $('pips').replaceChildren(...Array.from({ length: MAX_QUESTIONS }, (_, i) => el('i', '', i < left ? '' : 'u')));
  $('people').replaceChildren(...Object.entries(SUSPECTS).map(([id, who]) => {
    const b = el('button', '', id + (id === current ? ' on' : '')); b.type = 'button'; b.setAttribute('aria-pressed', id === current);
    b.innerHTML = bust(id, state.pressure[id], true);
    const t = el('div'); t.append(el('b', who.name), el('span', `${who.role} · ${mood(state.pressure[id])}`)); b.append(t);
    b.onclick = () => { current = id; render(); }; return b;
  }));
  $('stage').className = 'stage ' + current; $('pic').innerHTML = card(current, p);
  $('who2').textContent = s.name; $('role').textContent = s.role; $('bio').textContent = LOOK[current].bio;
  $('tags').replaceChildren(...LOOK[current].tags.map(t => el('span', t)));
  $('mood').textContent = `${mood(p)} · ${p}`; $('meter').style.width = p + '%';
  $('log').replaceChildren(...(state.logs[current].length ? state.logs[current].flatMap(([q, a]) => {
    const ask = el('div', '', 'q'), m = /^\[(.+?)\] ([\s\S]*)$/.exec(q), ans = el('div', '', 'a');
    if (m) ask.append(el('b', `증거 제시: ${m[1]}`), m[2]); else ask.textContent = q;
    ans.append(el('b', s.name), a); return [ask, ans];
  }) : [el('p', `${s.name}에게 무엇이든 물어보세요. 아래 질문 가이드의 예시를 눌러도 됩니다.`, 'empty')]));
  $('log').scrollTop = $('log').scrollHeight;
  $('tabs').replaceChildren(...GUIDE.map(([name], i) => {
    const b = el('button', name, i === tab ? 'on' : ''); b.type = 'button'; b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', i === tab);
    b.onclick = () => { tab = i; render(); }; return b;
  }));
  $('tip').textContent = GUIDE[tab][1];
  $('chips').replaceChildren(...(GUIDE[tab][2][current] || GUIDE[tab][2]).map(t => { const b = el('button', t); b.type = 'button'; b.onclick = () => { $('q').value = t; $('q').focus(); }; return b; }));
  $('evidence').replaceChildren(...state.evidence.map(id => {
    const src = id.split('_')[0], b = el('button', '', `ev ${src}` + (shown === id ? ' on' : '')), h = el('b');
    b.type = 'button'; b.setAttribute('aria-pressed', shown === id);
    h.append(el('i'), EVIDENCE[id][0], el('small', src === 'e' ? '현장' : `${SUSPECTS[src].name}의 진술`));
    if (shown === id) h.append(el('em', '내미는 중')); else if (found.includes(id)) h.append(el('em', '새 단서'));
    b.append(h, el('p', EVIDENCE[id][1])); b.onclick = () => { shown = shown === id ? null : id; render(); }; return b;
  }));
  const total = Object.keys(EVIDENCE).length, rest = total - state.evidence.length;
  $('count').textContent = `${state.evidence.length}/${total}`;
  $('rest').textContent = rest ? `아직 못 찾은 단서 ${rest}개` : '단서를 모두 찾았습니다.';
  $('notes').replaceChildren(...(state.notes.length ? state.notes.map(n => el('p', n)) : [el('p', '진술이 어긋나면 여기에 적힙니다.')]));
  $('showing').hidden = !shown; $('showName').textContent = shown ? `내밀 증거: ${EVIDENCE[shown][0]}` : '';
  $('ask').hidden = $('guide').hidden = state.over || left < 1; $('accuseOpen').hidden = state.over;
  $('model').textContent = modelUsed ? `사용 모델: ${modelUsed}` : '';
}
$('unshow').onclick = () => { shown = null; render(); };
$('ask').onsubmit = async e => {
  e.preventDefault(); const message = $('q').value.trim(); if (!message || working) return;
  if (!SAMPLE) return void ($('msg').textContent = '이 화면에서는 Claude를 쓸 수 없습니다. claude.ai에 로그인해 아티팩트를 열어 주세요.');
  const id = current, show = shown, mine = game, next = structuredClone(state); // 실패하면 진행 상태를 바꾸지 않는다
  busy(true, `${SUSPECTS[id].name}이(가) 생각하는 중…`);
  try {
    const answer = await interrogate({}, next, id, message, show);
    $('msg').textContent = '심판이 진술을 대조하는 중…';
    const note = await judgeAnswer({}, next, id, message, answer.reply).catch(() => null);
    if (mine !== game) return;
    if (note && !next.notes.includes(note)) next.notes = [...next.notes, note].slice(-10);
    next.logs[id].push([show ? `[${EVIDENCE[show][0]}] ${message}` : message, answer.reply]); next.asked++;
    state = next; found = answer.found; shown = null; $('q').value = ''; save(); render();
    busy(false, found.length ? `새 증거: ${found.map(k => EVIDENCE[k][0]).join(', ')}` : (state.asked >= MAX_QUESTIONS ? '질문을 모두 썼습니다. 범인을 지목하세요.' : ''));
  } catch (err) { if (mine === game) fail(err); }
};
$('accuseOpen').onclick = () => {
  const input = (type, name, value) => Object.assign(document.createElement('input'), { type, name, value });
  $('who').replaceChildren(...Object.entries(SUSPECTS).map(([id, p]) => { const l = el('label', '', id); l.innerHTML = bust(id, state.pressure[id], true); l.append(input('radio', 'who', id), p.name); return l; }));
  $('picks').replaceChildren(...state.evidence.map(id => { const l = el('label'); l.append(input('checkbox', 'pick', id), EVIDENCE[id][0]); return l; }));
  $('accuse').hidden = false; $('accuse').scrollIntoView({ behavior: 'smooth' });
};
$('accuse').onsubmit = async e => {
  e.preventDefault(); if (working) return;
  const who = document.querySelector('[name=who]:checked'), picks = [...document.querySelectorAll('[name=pick]:checked')].map(i => i.value);
  if (!who) return void ($('msg').textContent = '범인을 고르세요.');
  if (picks.length > 3) return void ($('msg').textContent = '증거는 3개까지입니다.');
  if (!SAMPLE) return void ($('msg').textContent = '이 화면에서는 Claude를 쓸 수 없습니다.');
  const mine = game; busy(true, '심판이 판결하는 중…');
  try {
    const r = await judgeFinal({}, state, who.value, picks, $('reason').value);
    if (mine !== game) return;
    state.over = true; save(); $('accuse').hidden = true; render();
    const bar = (name, v, max) => { const d = el('div'), track = el('span'), fill = el('i'); fill.style.width = v / max * 100 + '%'; track.append(fill); d.append(el('b', name), track, el('b', `${v}/${max}`)); return d; };
    const head = el('div', '', 'verdict'), parts = el('div', '', 'parts');
    parts.append(bar('범인', r.parts.culprit, 50), bar('증거', r.parts.evidence, 30), bar('추리', r.parts.reasoning, 20));
    head.append(el('div', `${r.score}점`, 'n'), parts);
    $('result').replaceChildren(el('h2', r.correct ? '범인을 맞혔습니다' : '범인이 아닙니다'), head, el('p', r.feedback), el('p', '사건의 전말: ' + r.solution));
    $('result').hidden = false; $('result').scrollIntoView({ behavior: 'smooth' }); busy(false);
  } catch (err) { if (mine === game) fail(err); }
};
function start() { game++; state = fresh(); shown = null; found = []; current = 'han'; tab = 0; save(); $('accuse').hidden = $('result').hidden = true; $('q').value = ''; busy(false); render(); }
$('begin').onclick = start; $('restart').onclick = start;
$('hero').insertAdjacentHTML('afterbegin', scene()); snow($('hero'));
$('introCase').textContent = CASE;
$('files').replaceChildren(...Object.entries(SUSPECTS).map(([id, s]) => {
  const f = el('div', '', 'file ' + id), pic = el('div', '', 'pic'), t = el('div', '', 'txt');
  pic.innerHTML = card(id, 20); t.append(el('h3', s.name), el('b', s.role), el('p', LOOK[id].bio)); f.append(pic, t); return f;
}));
try { const s = JSON.parse(localStorage.getItem('mystery-artifact')); if (s && s.logs && s.asked > 0 && !s.over) { state = s; render(); } } catch {}
if (window.claude?.use) claude.use('sample').then(f => { SAMPLE = f; });
