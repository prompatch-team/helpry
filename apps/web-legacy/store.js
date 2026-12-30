// 이 기기 안의 저장소 한 곳. 크롬 확장에서는 확장 저장소(chrome.storage.local), 웹에서는 이 브라우저(localStorage)예요. 모양은 같아요.
//
// - 보관함(vault.js), 말투 카드(voice.js), 첫 사용 안내와 생성형 AI 안내를 봤는지(app.js), 웹의 보관함 칸 열림·닫힘(app.js)은 이 파일로만 저장해요. 다른 파일은 저장소를 직접 만지지 않아요.
// - 서버로 보내는 코드가 없어요. 둘 다 이 기기 밖으로 나가지 않아요.
// - 웹의 저장소와 확장의 저장소는 서로 달라요. 같은 사람이어도 웹과 확장의 보관함이 따로 있어요.
'use strict';

const Store = (() => {
  const self = { web: true, onFail: null };      // onFail: 저장하지 못했을 때 알리는 함수 (app.js가 넣어요). 알릴 말을 주면 그 말로 알려요
  const ext = typeof chrome === 'object' && chrome.storage && chrome.storage.local ? chrome.storage.local : null;
  // keys: 이름 하나 또는 목록 → { 이름: 값 } (없는 이름은 빠져요)
  async function get(keys) {
    if (ext) return ext.get(keys);
    const out = {};
    for (const k of [].concat(keys)) {
      const raw = localStorage.getItem(k);
      if (raw === null) continue;
      try { out[k] = JSON.parse(raw); } catch { /* 깨진 값은 없는 것으로 봐요 */ }
    }
    return out;
  }
  // { 이름: 값 } → 저장. 값이 null이면 지워요
  // 저장하지 못해도 멈추지 않아요 (2026-12-18 카티 결정): 부른 쪽은 그대로 이어 가고, 알리는 일은 onFail이 해요. 저장했으면 true예요
  async function set(values) {
    try { await write(values); return true; } catch { if (self.onFail) self.onFail(); return false; }
  }
  async function write(values) {
    if (ext) {                                  // 확장 저장소에 null을 넣으면 이름이 남아서, 지우는 것은 따로 해요
      await ext.remove(Object.keys(values).filter(k => values[k] === null || values[k] === undefined));
      return ext.set(Object.fromEntries(Object.entries(values).filter(([, v]) => v !== null && v !== undefined)));
    }
    for (const [k, v] of Object.entries(values)) {
      if (v === null || v === undefined) localStorage.removeItem(k);
      else localStorage.setItem(k, JSON.stringify(v));
    }
  }
  // 여러 탭(확장은 창마다의 패널)이 같이 고치는 값 (2026-12-30). 처음 읽어 둔 것으로 전체를 덮어쓰면 다른 탭에서 넣은 것이 사라지고 지운 것이 되살아나요.
  // 그래서 저장할 때마다 저장소를 다시 읽고, 바꾼 것(op: 값 → 새 값)만 거기에 다시 해서 써요. 확장은 읽고 쓰는 동안 다른 패널이 기다려요 (navigator.locks).
  // ponytail: 웹은 localStorage를 한 번에 읽고 써서 잠그지 않아요. 두 탭이 몇 밀리초 안에 같이 저장하면 겹칠 수 있어요
  // read: 저장소에서 읽은 것 → 값, write: 값 → 저장할 것. value는 바로 바뀌어요. 저장하지 못한 op는 남겨 뒀다가 다음 저장 때 같이 해요
  function shared(keys, read, write) {
    const left = [], redo = (v, ops) => ops.reduce((x, op) => op(x), v);
    let turn = Promise.resolve();
    const alone = run => (ext && navigator.locks ? navigator.locks.request(keys[0], run) : (turn = turn.then(run, run)));
    const box = { value: read({}),
      async load() { box.value = redo(read(await get(keys)), left); },
      async change(op) {
        left.push(op);
        box.value = op(box.value);
        await alone(async () => {
          const mine = left.slice();
          if (!mine.length) return;                    // 앞의 저장이 같이 썼어요
          const next = redo(read(await get(keys)), mine), ok = await set(write(next));
          box.value = redo(next, left.slice(mine.length));
          if (ok) left.splice(0, mine.length);
        });
      } };
    return box;
  }
  return Object.assign(self, { get, set, shared, web: !ext });
})();
