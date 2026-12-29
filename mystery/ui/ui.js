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

// ── 화면: 아티팩트와 웹이 함께 쓴다. 모델을 부르는 일은 backend가 맡는다. ──
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => Object.assign(document.createElement(tag), { textContent: text ?? '', className: cls || '' });
const mood = p => p >= 70 ? '흔들림' : p >= 45 ? '긴장' : '차분함';
let state = null, current = 'han', shown = null, found = [], working = false, game = 0, tab = 0;
function busy(on, text) { working = on; for (const id of ['begin', 'send', 'judge', 'restart', 'accuseOpen']) $(id).disabled = on; $('msg').textContent = text || ''; }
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
  const rest = TOTAL - state.evidence.length;
  $('count').textContent = `${state.evidence.length}/${TOTAL}`;
  $('rest').textContent = rest ? `아직 못 찾은 단서 ${rest}개` : '단서를 모두 찾았습니다.';
  $('notes').replaceChildren(...(state.notes.length ? state.notes.map(n => el('p', n)) : [el('p', '진술이 어긋나면 여기에 적힙니다.')]));
  $('showing').hidden = !shown; $('showName').textContent = shown ? `내밀 증거: ${EVIDENCE[shown][0]}` : '';
  $('ask').hidden = $('guide').hidden = state.over || left < 1; $('accuseOpen').hidden = state.over;
  $('model').textContent = backend.footer();
}
$('unshow').onclick = () => { shown = null; render(); };
$('ask').onsubmit = async e => {
  e.preventDefault(); const message = $('q').value.trim(); if (!message || working) return;
  const id = current, show = shown, mine = game;
  busy(true, `${SUSPECTS[id].name}이(가) 생각하는 중…`);
  try {
    const out = await backend.ask(state, id, message, show, text => { $('msg').textContent = text; });
    if (mine !== game) return;
    state = out.state; found = out.found; shown = null; $('q').value = ''; backend.save(state); render();
    busy(false, found.length ? `새 증거: ${found.map(k => EVIDENCE[k][0]).join(', ')}` : (state.asked >= MAX_QUESTIONS ? '질문을 모두 썼습니다. 범인을 지목하세요.' : ''));
  } catch (err) { if (mine === game) busy(false, backend.why(err)); }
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
  const mine = game; busy(true, '심판이 판결하는 중…');
  try {
    const r = await backend.accuse(state, who.value, picks, $('reason').value);
    if (mine !== game) return;
    state = { ...state, over: true }; backend.save(state); $('accuse').hidden = true; render();
    const bar = (name, v, max) => { const d = el('div'), track = el('span'), fill = el('i'); fill.style.width = v / max * 100 + '%'; track.append(fill); d.append(el('b', name), track, el('b', `${v}/${max}`)); return d; };
    const head = el('div', '', 'verdict'), parts = el('div', '', 'parts');
    parts.append(bar('범인', r.parts.culprit, 50), bar('증거', r.parts.evidence, 30), bar('추리', r.parts.reasoning, 20));
    head.append(el('div', `${r.score}점`, 'n'), parts);
    $('result').replaceChildren(el('h2', r.correct ? '범인을 맞혔습니다' : '범인이 아닙니다'), head, el('p', r.feedback), el('p', '사건의 전말: ' + r.solution));
    $('result').hidden = false; $('result').scrollIntoView({ behavior: 'smooth' }); busy(false);
  } catch (err) { if (mine === game) busy(false, backend.why(err)); }
};
async function start() {
  if (working) return;
  const mine = ++game; busy(true, '사건 파일을 여는 중…');
  try {
    const opened = await backend.start();
    if (mine !== game) return;
    state = opened; shown = null; found = []; current = 'han'; tab = 0; backend.save(state);
    $('accuse').hidden = $('result').hidden = true; $('q').value = ''; $('reason').value = ''; busy(false); render(); scrollTo(0, 0);
  } catch (err) { if (mine === game) busy(false, backend.why(err)); }
}
$('gate').onsubmit = e => { e.preventDefault(); start(); };
$('restart').onclick = start;
$('hero').insertAdjacentHTML('afterbegin', scene()); snow($('hero'));
$('introCase').textContent = CASE;
$('files').replaceChildren(...Object.entries(SUSPECTS).map(([id, s]) => {
  const f = el('div', '', 'file ' + id), pic = el('div', '', 'pic'), t = el('div', '', 'txt');
  pic.innerHTML = card(id, 20); t.append(el('h3', s.name), el('b', s.role), el('p', LOOK[id].bio)); f.append(pic, t); return f;
}));
state = backend.load(); if (state) render();
