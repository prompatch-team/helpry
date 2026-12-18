// 이 기기 안의 저장소 한 곳. 크롬 확장에서는 확장 저장소(chrome.storage.local), 웹에서는 이 브라우저(localStorage)예요. 모양은 같아요.
//
// - 보관함(vault.js), 말투 카드(voice.js), 첫 사용 안내와 생성형 AI 안내를 봤는지(app.js), 웹의 보관함 칸 열림·닫힘(app.js)은 이 파일로만 저장해요. 다른 파일은 저장소를 직접 만지지 않아요.
// - 서버로 보내는 코드가 없어요. 둘 다 이 기기 밖으로 나가지 않아요.
// - 웹의 저장소와 확장의 저장소는 서로 달라요. 같은 사람이어도 웹과 확장의 보관함이 따로 있어요 (옮기려면 내보내기·가져오기).
'use strict';

const Store = (() => {
  const self = { web: true, onFail: null };      // onFail: 저장하지 못했을 때 알리는 함수 (app.js가 넣어요)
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
  // 저장하지 못해도 멈추지 않아요 (2026-12-18 카티 결정): 부른 쪽은 그대로 이어 가고, 알리는 일은 onFail이 해요
  async function set(values) {
    try { await write(values); } catch { if (self.onFail) self.onFail(); }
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
  return Object.assign(self, { get, set, web: !ext });
})();
