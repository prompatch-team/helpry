// 서버와 만나는 곳은 이 파일 하나예요. 화면(app.js)은 Api.extract, Api.check, Api.judge, Api.photos, Api.feedback, Api.draft, Api.reader, Api.event, Api.health만 불러요.
//
// - 서버에서 열었을 때(http, https): 우리 서버의 /api/ 주소만 불러요. 다른 곳으로는 아무것도 보내지 않아요.
//   가이드와 원고는 점검하려고 우리 서버로 보내고, 서버는 저장하지 않아요.
// - 파일로 열었을 때(index.html 더블클릭): 예시 모드예요. mock-data.js(엔진이 미리 계산한 예시)에서 골라 돌려주고,
//   아무 요청도 보내지 않아요.
'use strict';

const Api = (() => {
  const squash = s => s.replace(/\r\n?/g, '\n').replace(/[ \t]+$/gm, '').trim();
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const copy = v => JSON.parse(JSON.stringify(v));
  const live = location.protocol !== 'file:';
  // 크롬 확장(extension/)에서는 화면이 서버 밖에 있어서, 만들 때 정한 서버 주소를 앞에 붙여요. 웹에서는 빈 글자예요
  const SERVER = typeof PROMPATCH_SERVER === 'string' ? PROMPATCH_SERVER : '';
  // 독자 엔진 스위치 (#155): 서버가 켜 두었으면 가이드 읽기 답에 표시가 와요. 따로 묻는 요청은 없어요. 예시 모드에서는 늘 꺼져 있어요
  // readerSeen: 가이드 읽기나 점검 답을 한 번이라도 받았는지. 받았는데 표시가 없으면 서버가 꺼 둔 거예요 (모르는 것과 달라요)
  let readerOn = false, readerSeen = false;
  let extension = '';          // 서버가 내려주는 확장의 판 (2027-01-01). 확장 패널만 봐요
  let readerNames = null;      // PromReader 이름표 (2026-12-06): 서버가 health 답에 같이 줘요. 저장된 추천에 지금 이름을 다시 붙일 때 써요 (results.js의 renamed)
  // 우리 서버의 /api/ 아래로만 보내요. 주소는 여기 한 곳에서만 만들어요.
  // wait: 기다리는 시간(밀리초). 넘으면 멈추고 사람이 알아들을 말로 알려요. payload가 null이면 아무것도 싣지 않은 GET이에요 (health만)
  async function post(path, payload, wait = 90000) {
    let res;
    try {
      res = await fetch(SERVER + '/api/' + path, {
        ...(payload === null ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
        credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', signal: AbortSignal.timeout(wait),
      });
    } catch (why) {
      if (why && why.name === 'TimeoutError') throw new Error('시간이 너무 오래 걸려서 멈췄어요. 다시 시도해 주세요.');
      throw new Error('서버에 닿지 못했어요. 인터넷 연결을 확인하고 다시 해 주세요.');
    }
    const data = await res.json().catch(() => ({}));
    // 서버가 생성형 AI 금지로 봤으면 그 까닭(ai_ban)도 같이 와요. 화면이 조건 목록에 받아 적어요
    // status: 화면이 "너무 자주"(429)를 알아보려고 실어요 (세부 항목 점검을 끌 때. 2026-12-04)
    if (!res.ok) throw Object.assign(new Error(data.error || (path === 'draft' ? '문제가 생겼어요. "다시 만들기"를 눌러 주세요.' : '문제가 생겼어요. 잠시 뒤에 다시 해 주세요.')), { status: res.status }, data.ai_ban ? { ai_ban: data.ai_ban } : {});
    return data;
  }
  // 초안과 글 설계는 요청마다 임의의 번호(ticket)를 붙여요. 기다리다 끊겨서 같은 것을 다시 보내면 서버가 만들던 것을 돌려줘요 (2027-01-01).
  // 번호는 이 화면의 메모리에만 있고, 답을 받으면 버려서 다시 만들기는 늘 새로 만들어요
  const tickets = {};
  async function made(path, payload, wait) {
    const text = JSON.stringify(payload);
    if (!tickets[path] || tickets[path].text !== text) tickets[path] = { text, ticket: crypto.randomUUID ? crypto.randomUUID() : undefined };
    const mine = tickets[path], data = await post(path, { ...payload, ticket: mine.ticket }, wait);
    if (tickets[path] === mine) delete tickets[path];
    return data;
  }

  return {
    mock: !live,
    scenarios: MOCK.scenarios.map(s => ({ id: s.id, name: s.name, guide: s.guide, request: copy(s.request) })),

    // 가이드 원문 → { doc: 조건 목록, dropped: 버린 목록, form: 가이드 형식 코드(모르면 null) }. 예시 모드에서는 예시 가이드만 알아봐요(모르면 null).
    // ai: false면 AI 없이 코드가 고정 칸에서 읽은 조건만 바로 받아요 (나눠 보여 주기 1단계). form: "바꾸기"로 고른 형식
    async extract(guide, { ai = true, form = null } = {}) {
      if (live) {
        const got = await post('extract', { guide, ai, ...(form ? { form } : {}) }, ai ? 90000 : 20000);
        readerSeen = true;
        if (got.reader === true) readerOn = true;
        return { doc: got.conditions, dropped: got.dropped, form: got.form || null, scenario: null };
      }
      const hit = MOCK.scenarios.find(s => squash(s.guide) === squash(guide));
      if (!hit) return null;
      if (ai) await new Promise(r => setTimeout(r, 60));      // AI가 읽는 데 걸리는 시간을 흉내 내요 (나눠 보여 주기를 볼 수 있게)
      const part = ai ? hit : hit.rules;
      return { doc: copy(part.doc), dropped: copy(part.dropped), form: form || hit.form || null, scenario: hit.id };
    },

    // 기기에 저장해 둔 옛 조건 목록(0.4) → 최소·최대를 가이드 문장으로 바로잡은 목록 (2026-12-29). AI를 부르지 않아요. 예시 모드에서는 null이에요
    async conditions(doc) {
      return live ? (await post('conditions', { conditions: doc }, 15000)).conditions : null;
    },

    // 조건 목록 + 점검 요청 → { result, request, doc, exact }.
    // request와 doc은 이 결과를 계산한 것이에요. exact가 false면 "미리 계산한 예시 결과"라서
    // 고친 조건·숫자·붙여 넣은 원고가 반영되지 않은 거예요 (예시 모드에서만).
    async check(doc, request, scenarioId) {
      if (live) {
        const result = await post('check', { conditions: doc, request });
        // 보관함에서 다시 연 캠페인은 가이드를 다시 읽지 않아서, 점검 답에도 스위치 표시가 와요 (#162). 결과에는 남기지 않아요
        readerSeen = true;
        if (result.reader === true) { readerOn = true; delete result.reader; }
        return { result, request: copy(request), doc: copy(doc), exact: true };
      }
      const hit = MOCK.scenarios.find(s => s.id === scenarioId) || MOCK.scenarios[0];
      const part = same(doc, hit.rules.doc) ? hit.rules : hit;        // 1단계(코드가 읽은 조건만)인지 다 읽은 뒤인지
      return {
        result: copy(part.result),
        request: copy(hit.request),
        doc: copy(part.doc),
        exact: same(doc, part.doc) && same(request, hit.request),
      };
    },

    // 정성 조건(셀 수 없는 조건)만 AI로 판단한 점검 결과. 블로거가 켰을 때만 불러요 (원고 글이 AI 서비스로 가요).
    // 실패하면 Error("정성 판단은 잠시 뒤 다시 시도해 주세요." 등). 예시 모드에서는 AI가 없어서 null이에요.
    async judge(doc, request) {
      if (!live) return null;
      return post('judge', { conditions: doc, request });
    },

    // 사진 확인 (크롬 확장에서만, 블로거가 "AI로 확인하기"를 켰을 때만 불러요): 화면에서 찍어 자른 사진 → 점검 결과에 덧붙일 조각.
    // payload는 contracts/photo-request 모양이에요. 사진 주소는 넣지 않아요. 실패하면 Error. 예시 모드에서는 null이에요.
    // AI 말투 초안: 가이드 항목 + 초안 요청(말투 카드와 질문 창에 적은 답. 0.9) → 초안 결과. 블로거가 "초안 만들기"를 고르고 확인 창을 지났을 때만 불러요.
    // 가이드 항목과 말투 카드(적었으면 메모도)가 AI 서비스로 가요. 내 글과 본인 글 원문은 보내지 않아요. 예시 모드에는 AI가 없어요
    async draft(doc, request) {
      if (!live) throw new Error('체험용 예시에서는 초안을 만들 수 없어요.');
      return made('draft', { conditions: doc, request }, 90000);
    },

    // 제목 다시 점검 (2026-12-06 밤): 추천 제목의 둘째·셋째를 고르거나 제목을 직접 고쳤을 때, 그 제목 하나를 코드로만 다시 봐요.
    // AI로 가지 않고 서버에 남지 않아요. 예시 모드에서는 보지 않아요 (null)
    async titleCheck(doc, request) {
      if (!live) return null;
      return post('title-check', { conditions: doc, request }, 20000);
    },

    // 글 설계 (독자 엔진 첫 판, #155): 서버의 스위치가 켜졌을 때만 카드가 생기고, 블로거가 누를 때만 불러요.
    // 가이드 글과 확인한 제품 이름, 적은 키워드가 AI 서비스로 가요. 저장하지 않아요. 예시 모드에는 AI가 없어요
    readerOn: () => readerOn,
    readerNames: () => readerNames,
    extension: () => extension,
    readerOff: () => readerSeen && !readerOn,      // 서버 답이 꺼져 있다고 알려 줬을 때만 참 (아직 답이 없으면 거짓)
    // 화면을 처음 열 때 한 번, 독자 엔진 스위치만 물어요 (2026-12-05 카티 결정). 다시 연 캠페인은 가이드를 다시 읽지 않아서 표시가 오지 않거든요.
    // 글을 보내지 않고 AI도 부르지 않아요. 못 닿으면 모르는 채로 두고 알리지 않아요. 예시 모드에서는 묻지 않아요
    async health() {
      if (!live) return;
      try {
        const got = await post('health', null, 15000);
        readerSeen = true;
        if (got.reader === true) readerOn = true;
        if (typeof got.extension === 'string') extension = got.extension;
        if (got.promreader && typeof got.promreader === 'object') readerNames = got.promreader;
      } catch { /* 모르는 채로 둬요 (전과 같아요) */ }
    },
    async reader(doc, request) {
      if (!live) throw new Error('체험용 예시에서는 글 설계를 받을 수 없어요.');
      return made('reader', { conditions: doc, request }, 60000);
    },

    // 화면에서 일어난 일을 이름 하나로 보내요 (서버는 개수만 세요). 실패해도 화면에는 알리지 않아요
    async event(name) {
      if (!live) return;
      try { await post('event', { name }, 5000); } catch { /* 개수 기록이라 실패해도 그대로 둬요 */ }
    },

    async photos(payload) {
      if (!live) return null;
      return post('photos', payload, 60000);
    },

    // 걸린 시간(숫자만): 첫 결과까지, 전체 결과까지. 서버 기록에 숫자로만 남아요. 실패해도 화면에는 알리지 않아요
    async timing({ first_ms, full_ms, ai }) {
      if (!live) return;
      try { await post('timing', { first_ms, full_ms, ai }, 5000); } catch { /* 숫자 기록이라 실패해도 그대로 둬요 */ }
    },

    // "결과가 이상해요": 동의한 경우에만 부르고, 고른 항목의 이름과 판정, 이유만 보내요. 원고 글과 note는 보내지 않아요.
    async feedback({ reason, items }) {
      const payload = { consent: true, reason, items };
      if (live) return post('feedback', payload);
      console.log('[결과가 이상해요]', payload);     // 예시 모드에서는 저장하지 않고 콘솔에만
      return { saved: false };
    },
  };
})();
