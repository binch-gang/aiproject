// ── 그림: 눈 내리는 천문대와 용의자 세 명. 빛은 왼쪽 위(달)에서 온다. ──
function scene() {
  let stars = '', seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 70; i++) stars += `<circle cx="${(rnd() * 1200).toFixed(0)}" cy="${(rnd() * 250).toFixed(0)}" r="${(0.8 + rnd() * 1.6).toFixed(1)}" opacity="${(0.4 + rnd() * 0.6).toFixed(2)}"/>`;
  const pine = (x, y, s, snow) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M0-150l34 52H18l38 54H26l44 60H-70l44-60h-30l38-54h-16z" fill="#0a1f24"/>${snow ? '<path d="M0-150l-34 52h14l10-20zM-18-98l-38 54h20l14-24zM-26-44l-44 60h26l16-28z" fill="#e6efef"/>' : ''}<rect x="-6" y="16" width="12" height="26" fill="#0a1f24"/></g>`;
  return `<svg viewBox="0 0 1200 520" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b2230"/><stop offset="1" stop-color="#2a6470"/></linearGradient>
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffe9a6"/><stop offset="1" stop-color="#ffc56b"/></linearGradient></defs>
<rect width="1200" height="520" fill="url(#sky)"/>
<g fill="#f2f6f5">${stars}</g>
<circle cx="905" cy="96" r="78" fill="#f2f6f5" opacity=".07"/><circle cx="905" cy="96" r="58" fill="#f2f6f5" opacity=".1"/><circle cx="905" cy="96" r="42" fill="#f4f1de"/><circle cx="918" cy="88" r="38" fill="#fdfbee"/>
<path d="M0 330l120-90 90 60 130-110 150 120 110-70 140 90 150-120 160 110 150-80v280H0z" fill="#3f7882"/>
<path d="M210 300l130-110 36 30-60 20-40 50zM700 330l150-120 40 28-70 22-50 60z" fill="#e3eeee" opacity=".55"/>
<path d="M0 380l180-70 160 50 200-90 220 70 190-60 250 80v160H0z" fill="#27565f"/>
<path d="M0 520V400q150-30 300-12 190-120 420-128 250-6 480 150v110z" fill="#e6efef"/>
<path d="M720 260q250-6 480 150v110H820q60-150-100-260z" fill="#c3d6d8"/>
<g>
<rect x="352" y="318" width="190" height="80" fill="#dbe6e6"/><rect x="352" y="318" width="10" height="80" fill="#f7fbfa"/><rect x="470" y="318" width="72" height="80" fill="#b5c9cc"/>
<path d="M340 320l107-44 107 44z" fill="#f7fbfa"/><path d="M447 276l107 44h-60z" fill="#cfdedf"/>
<rect x="378" y="340" width="26" height="30" fill="url(#glass)"/><rect x="424" y="340" width="26" height="30" fill="#17323a"/><rect x="484" y="340" width="26" height="30" fill="#17323a"/>
<rect x="540" y="350" width="70" height="48" fill="#b5c9cc"/><rect x="540" y="344" width="70" height="8" fill="#f7fbfa"/>
<rect x="604" y="268" width="196" height="134" fill="#dbe6e6"/><rect x="604" y="268" width="12" height="134" fill="#f7fbfa"/><rect x="722" y="268" width="78" height="134" fill="#b5c9cc"/>
<rect x="594" y="258" width="216" height="14" rx="3" fill="#f7fbfa"/><rect x="722" y="258" width="88" height="14" fill="#cfdedf"/>
<path d="M610 258a92 92 0 0 1 184 0z" fill="#eef4f4"/><path d="M702 166a92 92 0 0 1 92 92h-58q10-60-34-92z" fill="#bccfd2"/>
<path d="M610 258a92 92 0 0 1 40-76q-22 34-22 76z" fill="#fff"/>
<path d="M690 258q-4-58 22-91l22 6q-18 38-12 85z" fill="#0d262c"/>
<path d="M706 214l66-64 14 13-64 66z" fill="#17323a"/><path d="M766 156l10-10 14 13-10 10z" fill="#4c7a83"/>
<rect x="634" y="304" width="26" height="34" fill="#17323a"/><rect x="682" y="304" width="26" height="34" fill="url(#glass)"/><rect x="744" y="304" width="26" height="34" fill="#17323a"/>
<rect x="688" y="356" width="32" height="46" fill="#17323a"/><circle cx="672" cy="292" r="3.5" fill="#ff5a3c"/>
<path d="M800 402l120 52H660l-56-52z" fill="#a9c2c6" opacity=".7"/>
</g>
${pine(86, 420, 1.15, 1)}${pine(196, 446, .8, 1)}${pine(1010, 424, 1, 1)}${pine(1110, 452, 1.3, 1)}${pine(286, 404, .5, 0)}${pine(930, 396, .5, 0)}
<path d="M0 520v-62q140-34 290-6 160 30 330 4 200-30 380 6 110 22 200-2v60z" fill="#f7fbfa"/>
<path d="M290 452q160 30 330 4-120 44-330-4zM1000 462q110 22 200-2v24q-110 16-200-22z" fill="#cfdedf"/>
</svg>`;
}
function snow(host) {
  let seed = 3; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 34; i++) {
    const f = document.createElement('i'), size = 3 + rnd() * 5;
    f.className = 'flake';
    f.style.cssText = `left:${(rnd() * 100).toFixed(1)}%;width:${size.toFixed(1)}px;height:${size.toFixed(1)}px;opacity:${(0.45 + rnd() * 0.5).toFixed(2)};animation-duration:${(7 + rnd() * 9).toFixed(1)}s;animation-delay:-${(rnd() * 14).toFixed(1)}s;--y:${(rnd() * 90).toFixed(0)}%`;
    host.append(f);
  }
}

// 인물마다 색, 배경 무늬, 생김새, 소품이 다르다.
const LOOK = {
  han: { color: '#a9a4ff', dark: '#8480e6', mark: '별자리', tags: ['예민함', '말이 빠름', '둥근 안경'],
    bio: '혜성을 찾아낸 연구원. 질문이 끝나기도 전에 대답하고, 불안하면 안경을 고쳐 쓴다.' },
  oh: { color: '#f0aa4a', dark: '#d98c2a', mark: '열쇠', tags: ['무뚝뚝함', '사투리', '열쇠 꾸러미'],
    bio: '30년 넘게 천문대를 지킨 관리인. 말수가 적고, 곤란하면 열쇠 꾸러미를 만지작거린다.' },
  yoon: { color: '#5fd0d6', dark: '#3fb3ba', mark: '신문', tags: ['침착함', '되묻기', '취재 수첩'],
    bio: '천문대를 취재하러 온 기자. 예의 바르고 흔들림이 없으며, 질문을 질문으로 받아친다.' },
};
function backdrop(id) {
  const d = LOOK[id].dark;
  if (id === 'han') return `<g fill="none" stroke="${d}" stroke-width="2"><circle cx="150" cy="120" r="60"/><circle cx="150" cy="120" r="105"/><circle cx="150" cy="120" r="150"/><path d="M150-40v330M-20 120h340"/></g><g stroke="#fff" stroke-width="2" fill="#fff"><path d="M36 44l38 22 30-26 44 14" fill="none"/><circle cx="36" cy="44" r="4"/><circle cx="74" cy="66" r="3"/><circle cx="104" cy="40" r="4"/><circle cx="148" cy="54" r="3"/><path d="M214 30l34 30-12 44" fill="none"/><circle cx="214" cy="30" r="3"/><circle cx="248" cy="60" r="4"/><circle cx="236" cy="104" r="3"/><circle cx="270" cy="150" r="2.5"/><circle cx="30" cy="130" r="2.5"/></g>`;
  if (id === 'oh') return `<g stroke="${d}" stroke-width="3"><path d="M0 60h300M0 130h300M0 200h300M70 0v60M190 60v70M110 130v70M240 0v60M40 130v70"/></g><rect y="34" width="300" height="10" fill="${d}"/>${[40, 100, 205, 262].map((x, i) => `<g transform="translate(${x} 44)" fill="none" stroke="#fff5e0" stroke-width="4"><path d="M0 0v${14 + i * 3}"/><circle cy="${24 + i * 3}" r="9"/><path d="M0 ${33 + i * 3}v26m0-8h8m-8-9h6"/></g>`).join('')}`;
  return `<rect x="16" y="18" width="268" height="26" fill="${d}"/><rect x="16" y="52" width="150" height="8" fill="${d}"/>${[0, 1, 2].map(c => Array.from({ length: 11 }, (_, r) => `<rect x="${16 + c * 92}" y="${76 + r * 16}" width="${r % 4 === 3 ? 52 : 80}" height="6" rx="3" fill="${d}"/>`).join('')).join('')}<rect x="200" y="76" width="84" height="54" fill="#eafcfd" opacity=".5"/>`;
}
// p: 압박감. 45 이상이면 굳고, 70 이상이면 흔들린다.
function bust(id, p, crop) {
  const tense = p >= 45, broke = p >= 70, gaze = broke ? 2.5 : tense ? 1.2 : 0;
  const S = { han: ['#f2cdb0', '#dba78a'], oh: ['#dfae86', '#bd8559'], yoon: ['#f7d8c2', '#e2b49b'] }[id];
  const line = '#2a1c18';
  const brow = broke ? 'M70 84l22-7M130 84l-22-7' : tense ? 'M70 78l22 5M130 78l-22 5' : 'M70 80q11-5 22-1M130 80q-11-5-22-1';
  const mouth = broke ? 'M88 133q12-8 24 0' : tense ? 'M89 131h22' : id === 'yoon' ? 'M88 129q12 7 24 0' : 'M89 130q11 5 22 0';
  const eye = x => `<ellipse cx="${x}" cy="98" rx="8" ry="${broke ? 6.5 : 5.5}" fill="#fff"/><circle cx="${x + gaze}" cy="98" r="4" fill="${line}"/><circle cx="${x + gaze - 1.2}" cy="96.6" r="1.2" fill="#fff"/><path d="M${x - 9} ${tense ? 94 : 93}q9-${tense ? 3 : 6} 18 0" stroke="${line}" stroke-width="2.5" fill="none"/>`;
  const sweat = broke ? '<path d="M148 62q9 14 0 19t0-19z" fill="#e8fbff" stroke="#3b8fa3" stroke-width="1.5"/>' : '';
  const face = `<path d="M86 136h28v34H86z" fill="${S[1]}"/><ellipse cx="57" cy="102" rx="7" ry="11" fill="${S[1]}"/><ellipse cx="143" cy="102" rx="7" ry="11" fill="${S[1]}"/>
<path d="M58 94q0-48 42-48t42 48q0 34-18 50-12 10-24 10t-24-10q-18-16-18-50z" fill="${S[0]}"/>
<path d="M100 46q42 0 42 48 0 34-18 50-12 10-24 10 22-18 22-58 0-34-22-50z" fill="${S[1]}" opacity=".55"/>
${eye(81)}${eye(119)}<path d="${brow}" stroke="${line}" stroke-width="4" stroke-linecap="round" fill="none"/>
<path d="M100 102q-5 13-2 17 4 3 8 0" stroke="${S[1]}" stroke-width="3" stroke-linecap="round" fill="none"/>
<path d="${mouth}" stroke="#8a3b30" stroke-width="3.5" stroke-linecap="round" fill="none"/>${sweat}`;
  const body = {
    han: `<path d="M14 240q4-56 50-66l22-8h28l22 8q46 10 50 66z" fill="#f4f6fb"/><path d="M136 174q46 10 50 66h-40z" fill="#cfd4e6"/>
<path d="M78 168l22 30 22-30 6 72H72z" fill="#3b3780"/><path d="M84 160h32v14q-16 12-32 0z" fill="#4a46a0"/>
<path d="M64 174l20-8 10 40-18 34zM136 174l-20-8-10 40 18 34z" fill="#fff"/><path d="M136 174l-20-8-10 40 18 34z" fill="#dfe3f1"/>
<path d="M150 196h22v26h-22z" fill="#fff" stroke="#3b3780" stroke-width="2"/><path d="M154 204h14m-14 7h9" stroke="#3b3780" stroke-width="2"/>`,
    oh: `<path d="M10 240q2-58 52-68l24-8h28l24 8q50 10 52 68z" fill="#5f6b4c"/><path d="M138 172q50 10 52 68h-44z" fill="#48543a"/>
<path d="M80 164l20 26 20-26 10 14-18 28h-24l-18-28z" fill="#e9e2d0"/><path d="M62 172l22-10-6 30-22 6zM138 172l-22-10 6 30 22 6z" fill="#3c4630"/>
<path d="M100 196v44" stroke="#3c4630" stroke-width="3"/><circle cx="108" cy="212" r="3" fill="#d9c58a"/><circle cx="108" cy="230" r="3" fill="#d9c58a"/>
<g fill="none" stroke="#fff5e0" stroke-width="3" stroke-linecap="round"><circle cx="54" cy="204" r="8"/><path d="M50 211l-9 26m3-9l6 2m-3-10l6 2M58 211l7 26m-2-9l-6 1m4-10l-6 1"/></g>`,
    yoon: `<path d="M12 240q4-56 50-66l24-8h28l24 8q46 10 50 66z" fill="#d9c7a3"/><path d="M138 174q46 10 50 66h-42z" fill="#bfab85"/>
<path d="M82 164l18 30 18-30 4 76H78z" fill="#f7fbfa"/><path d="M62 174l22-10 14 42-20 34zM138 174l-22-10-14 42 20 34z" fill="#e6d6b4"/><path d="M138 174l-22-10-14 42 20 34z" fill="#cdb98f"/>
<path d="M84 158q16 12 32 0l6 14q-22 16-44 0z" fill="#ff5a3c"/><path d="M110 170l10 34-12 8-6-36z" fill="#e2452f"/>
<rect x="34" y="196" width="34" height="44" rx="3" fill="#17323a"/><path d="M40 196v-6m8 6v-6m8 6v-6m8 6v-6" stroke="#f7fbfa" stroke-width="2.5"/><path d="M70 188l10 40" stroke="#17323a" stroke-width="4" stroke-linecap="round"/>`,
  }[id];
  const hair = {
    han: `<path d="M52 104q-10-66 46-68 58-2 52 66l-8-2q0-30-14-40-30 8-58-4-10 14-10 46z" fill="#2c2a5c"/><path d="M98 36q58-2 52 66l-8-2q0-30-14-40 2-16-30-24z" fill="#1f1d45"/><path d="M92 40q0-16 16-18-8 8-4 18z" fill="#2c2a5c"/>
<g fill="#ffffff33" stroke="#1f1d45" stroke-width="3.5"><circle cx="81" cy="98" r="15"/><circle cx="119" cy="98" r="15"/></g><path d="M96 97h8M66 96l-9-4M134 96l9-4" stroke="#1f1d45" stroke-width="3.5" fill="none"/>`,
    oh: `<path d="M56 98q-4-14 0-22l88 0q4 8 0 22l-6-12H62z" fill="#c9c4b8"/><path d="M50 74q4-42 50-42t50 42q-50-12-100 0z" fill="#4a5a66"/><path d="M100 32q46 0 50 42-24-6-50-6z" fill="#38464f"/>
<path d="M44 76q56-16 112 0l4 8q-60-14-120 0z" fill="#2c383f"/>
<path d="M72 126q14-12 28-3 14-9 28 3-12 12-28 4-16 8-28-4z" fill="#e4e0d6"/><path d="M100 123q14-9 28 3-12 12-28 4z" fill="#c9c4b8"/>
<path d="M64 112q6 4 12 2M136 112q-6 4-12 2M84 70h32" stroke="${S[1]}" stroke-width="2.5" fill="none" stroke-linecap="round"/>`,
    yoon: `<path d="M48 150q-14-116 52-116t52 116l-16 4q10-58-8-86-34 14-60 0-14 26-6 86z" fill="#1b2430"/><path d="M100 34q66 0 52 116l-16 4q10-58-8-86 4-22-28-34z" fill="#111922"/>
<path d="M62 70q22-26 60-18-30 4-46 26z" fill="#33414f"/>`,
  }[id];
  const view = crop ? '34 26 132 132' : '0 0 200 240';
  return `<svg viewBox="${view}" preserveAspectRatio="xMidYMax ${crop ? 'slice' : 'meet'}" aria-hidden="true">${body}${face}${hair}</svg>`;
}
// 무늬 배경 위에 초상을 얹은 그림.
const card = (id, p) => `<svg viewBox="0 0 300 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${backdrop(id)}</svg>${bust(id, p)}`;
