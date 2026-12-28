// 게임 원본은 고치지 않고 window.game.state를 읽어 신고 창을 붙인다.
(() => {
  const css = `#rp-open{position:fixed;right:8px;top:8px;z-index:50;font:14px system-ui,sans-serif;background:#0d1016;color:#f2c45c;border:2px solid #f2c45c;padding:6px 12px;cursor:pointer}
#rp{position:fixed;inset:0;z-index:60;background:rgba(0,0,0,.75);display:flex;align-items:center;justify-content:center;padding:16px;font:14px/1.6 system-ui,sans-serif}
#rp[hidden]{display:none}#rp form{background:#0d1016;color:#efe6ca;border:2px solid #efe6ca;padding:16px;width:min(420px,100%);user-select:text}
#rp textarea{width:100%;box-sizing:border-box;height:110px;font:inherit;background:#1c222c;color:inherit;border:1px solid #53626e;padding:8px;user-select:text}
#rp button{font:inherit;background:none;color:inherit;border:1px solid #efe6ca;padding:4px 14px;cursor:pointer;margin:8px 8px 0 0}#rp small{display:block;color:#91876a}`;
  document.head.append(Object.assign(document.createElement("style"), { textContent: css }));
  const open = Object.assign(document.createElement("button"), { id: "rp-open", type: "button", textContent: "신고" });
  const box = Object.assign(document.createElement("div"), { id: "rp", hidden: true });
  box.innerHTML = `<form><strong>버그·불편 신고</strong><small id="rp-meta"></small>
<textarea id="rp-text" maxlength="1000" placeholder="어디에서 무엇을 하다가 어떤 일이 생겼는지 적어 주세요" aria-label="신고 내용"></textarea>
<small>게임 ID와 현재 직업·레벨·체력·이성·위치가 함께 전송됩니다.</small>
<button type="submit">보내기</button><button type="button" id="rp-close">닫기</button><small id="rp-msg" role="status"></small></form>`;
  document.body.append(open, box);
  const $ = id => document.getElementById(id);
  let id;
  try { id = localStorage.getItem("gsg-game-id"); } catch (e) {}
  if (!/^GS-\d{4}$/.test(id || "")) {
    id = "GS-" + (2000 + crypto.getRandomValues(new Uint16Array(1))[0] % 8000);
    try { localStorage.setItem("gsg-game-id", id); } catch (e) {}
  }
  function snapshot() {
    const s = window.game && window.game.state;
    if (!s || !s.p) return null;
    const names = { scholar: "조교", janitor: "수위", sleuth: "탐정" };
    return { class: names[s.cls] || s.cls, level: s.p.lv, hp: s.p.hp, san: s.p.san, room: s.room, weapon: s.p.weapon };
  }
  // 신고 창에서 누른 키가 게임 조작으로 가지 않게 막는다.
  for (const type of ["keydown", "keyup", "pointerdown", "click"]) box.addEventListener(type, e => e.stopPropagation());
  open.addEventListener("keydown", e => e.stopPropagation());
  open.onclick = () => {
    const s = snapshot();
    $("rp-meta").textContent = `게임 ID ${id}` + (s ? ` · ${s.class} Lv ${s.level} · ${s.room}` : "");
    $("rp-msg").textContent = ""; box.hidden = false; $("rp-text").focus();
  };
  $("rp-close").onclick = () => { box.hidden = true; open.blur(); };
  box.querySelector("form").onsubmit = async e => {
    e.preventDefault();
    const text = $("rp-text").value.trim();
    if (text.length < 2) return void ($("rp-msg").textContent = "내용을 적어 주세요.");
    $("rp-msg").textContent = "보내는 중…";
    try {
      const res = await fetch("/api/reports", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text, game_id: id, snapshot: snapshot() }) });
      if (!res.ok) throw new Error(res.status);
      $("rp-text").value = ""; $("rp-msg").textContent = "접수했습니다. 고맙습니다.";
    } catch (err) { $("rp-msg").textContent = `보내지 못했습니다 (${err.message}). 잠시 뒤 다시 시도하세요.`; }
  };
})();
