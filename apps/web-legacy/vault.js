// 캠페인 보관함 (웹과 크롬 확장 같이 써요). 블로거가 넣은 가이드를 캠페인별로 이 기기 안(store.js: 확장 저장소, 웹은 이 브라우저)에 둬요.
//
// 지키는 선 (PRIVACY.md의 "기기에 저장하는 것"과 "데이터 저장 규칙"):
// - 저장하는 것: 캠페인 이름, 가이드 글, 가이드에서 읽은 항목, 마감일, 지난 결과의 항목별 상태(잘 지킴·고칠 것·직접 볼 것), 확인한 제품 이름(#142),
//   받은 글 설계(#162. 독자 엔진을 켰을 때만. 캠페인과 같이 지워져요),
//   우리가 만든 초안의 지문(2026-12-05. Style.sketch의 숫자 모음뿐이고 글로 되돌릴 수 없어요. 그 글로 말투 카드를 쌓지 않으려고요),
//   마지막으로 만든 초안 하나와 질문 창에 적은 답(memo. 아직 초안을 만들지 않은 답은 asked. 2026-12-06 카티 결정. 다른 화면에 갔다 와도, 캠페인을 다시 열어도 보이게요. 캠페인과 같이 지워져요),
//   마지막 점검 결과(check. 2026-12-18 카티 결정: 새로 고침해도 남게요. 캠페인과 같이 지워져요. 내 글 원문은 빼고, 우리 초안에서 온 글만 같이 둬요. 모양은 app.js의 checkKept가 봐요).
//   분석이 끝나기 전의 가이드와 이름, 마감(pp.pending. 캠페인이 되면 지우고, 끝내지 못하면 하루 뒤에 지워요. 2026-12-30).
// - 저장하지 않는 것: 내 글(제목·본문). "이 초안으로 점검"으로 온 글만 예외예요 (made의 edited, check의 mine).
// - 우리 서버에는 저장하지 않아요. 서버는 지금처럼 요청 때만 받아요.
// - 마감일이 지나고 KEEP_AFTER_DEADLINE일 뒤에 스스로 지워요. 캠페인마다 지우기 버튼이 있어요.
// 화면의 상태는 fe/app.js가 맡아요. 여기서는 app.js의 currentGuide, openSaved, forgetSaved, render만 불러요.
'use strict';

const PromPatchVault = (() => {
  const KEY = 'pp.campaigns';
  const KEEP_AFTER_DEADLINE = 14;     // 일. 수정 요청은 낸 뒤에 와서, 마감 뒤에도 잠깐 둬요 (우리 기준)
  const KEEP_WITHOUT_DEADLINE = 60;   // 일. 마감일을 모르는 캠페인은 넣은 날부터 (우리 기준)
  const MAIN = ['keyword_count', 'title_keyword', 'length', 'photo_count', 'video_count', 'hashtag', 'link', 'map'];   // 목록에 먼저 보여 줄 항목
  // id → 캠페인. 저장할 때마다 저장소를 다시 읽고 바꾼 캠페인만 합쳐요 (store.js의 shared. 2026-12-30)
  const box = Store.shared([KEY], got => got[KEY] || {}, all => ({ [KEY]: all }));
  const gone = new Set();             // 여기서 보던 것인데 저장소에 없는 캠페인. 다른 탭(창)에서 지운 것이라 되살리지 않고 한 번만 알려요
  const lost = id => { if (!gone.has(id)) { gone.add(id); if (Store.onFail) Store.onFail('다른 창에서 지운 캠페인이라 저장하지 않아요'); } };
  const sameGuide = (all, guide) => Object.values(all).find(c => c.guide === guide);
  // 캠페인 하나를 고쳐요. fn은 저장소에서 다시 읽은 캠페인을 받아요 (다른 탭이 고친 다른 칸은 그대로예요)
  const change = (id, fn) => box.change(all => { if (all[id]) return { ...all, [id]: fn(all[id]) }; lost(id); return all; });
  let name = '', day = null, note = '', busy = null, failed = null;      // day: 아직 넣지 않은 캠페인의 마감 칸에서 직접 고른 날 (null이면 가이드에서 읽은 날). failed: 웹에서 분석하지 못한 가이드와 까닭

  // 분석이 끝나기 전의 가이드, 이름, 마감 (2026-12-30): 새로 고쳐도 다시 보이게 잠깐 두고, 캠페인이 되면 지워요. 끝내지 못한 것은 하루 뒤에 지워요 (우리 기준).
  // 번호(held)는 이 탭의 방문 기록에 있어서(app.js의 mark) 탭마다 자기 것만 다시 보여 줘요
  const PENDING = 'pp.pending', PENDING_DAYS = 1;
  const wait = Store.shared([PENDING], got => got[PENDING] || {}, all => ({ [PENDING]: Object.keys(all).length ? all : null }));
  let held = '';
  const newId = kind => kind + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const without = (all, out) => Object.fromEntries(Object.entries(all).filter(([id, x]) => !out(x, id)));
  function hold() {
    if (!held || (busy !== null && busy !== currentGuide())) held = newId('g');      // 앞의 가이드를 아직 분석하는 중이면 따로 둬요
    const id = held, x = { guide: currentGuide(), name, day, at: Calendar.today() };
    return wait.change(all => ({ ...all, [id]: x }));
  }
  function letGo(guide = null) {      // guide: 캠페인이 된 가이드. 안 주면 이 탭이 둔 것 (칸 비우기, 새 캠페인)
    const id = held, out = (x, key) => (guide === null ? key === id : x.guide === guide);
    if (Object.entries(wait.value).some(([key, x]) => out(x, key))) wait.change(all => without(all, out));
    if (guide === null || !wait.value[held]) held = '';
  }
  // 다시 연 화면의 칸에 채울 가이드. 이름과 마감 칸도 채워요. 확장 패널은 닫았다 열면 번호를 몰라서 마지막 것을 써요. 다시 보내지는 않아요
  function refill(id) {
    const key = wait.value[id] ? id : Store.web ? '' : Object.keys(wait.value).pop() || '', x = wait.value[key];
    if (!x || typeof x.guide !== 'string') return '';
    held = key;
    name = typeof x.name === 'string' ? x.name : '';
    day = typeof x.day === 'string' ? x.day : null;
    return x.guide;
  }
  // 이 캠페인이 지워지는 날
  const dropDay = c => (c.deadline ? Calendar.addDays(c.deadline, KEEP_AFTER_DEADLINE) : Calendar.addDays(c.savedAt, KEEP_WITHOUT_DEADLINE));
  const list = () => Object.values(box.value).sort((a, b) => (a.deadline || '9999') < (b.deadline || '9999') ? -1 : 1);
  // "주요 항목 3~4개": 셀 수 있는 항목의 이름을 정해진 차례로
  const mainLabels = doc => doc.conditions.filter(c => c.countable && MAIN.includes(c.type))
    .sort((a, b) => MAIN.indexOf(a.type) - MAIN.indexOf(b.type)).slice(0, 4).map(c => c.label);

  // 저장소에서 읽고, 지울 날이 지난 캠페인을 지워요
  async function load(today = Calendar.today()) {
    await Promise.all([box.load(), wait.load()]);
    const old = c => dropDay(c) < today, stale = x => Calendar.addDays(x.at, PENDING_DAYS) < today;
    if (Object.values(box.value).some(old)) await box.change(all => without(all, old));
    if (Object.values(wait.value).some(stale)) await wait.change(all => without(all, stale));
  }

  // 읽은 가이드를 넣거나(새 캠페인), 같은 가이드가 있으면 그 캠페인을 고쳐요. now: app.js가 준 것 { guide, doc, form, full, edits, gone, last }
  async function keep(id, now) {
    if (gone.has(id) && !sameGuide(box.value, now.guide)) return id;
    // 읽은 마감일이 이미 지울 날을 넘겼으면(옛 가이드, 잘못 읽은 날짜) 모르는 것으로 둬요. 넣자마자 지워지지 않게요
    const due = Calendar.deadline(now.guide);
    const fresh = { id: newId('c'), savedAt: Calendar.today(), edits: {}, last: null,
      name: name.trim() || (now.doc && now.doc.product_name) || Calendar.nameOf(now.guide), deadlineFrom: 'guide',
      deadline: due && Calendar.addDays(due, KEEP_AFTER_DEADLINE) >= Calendar.today() ? due : null };
    // 이름 칸에 적은 이름이 있으면, 같은 가이드로 이미 넣어 둔 캠페인(점검 중에 저절로 넣은 것)도 그 이름으로 바꿔요 (2026-12-11 카티 결정:
    // 가이드 첫 줄 이름이 남아서 보관함·대시보드에 적은 이름이 안 보였어요). 적은 이름은 한 번 쓰고 비워요.
    // 보관함에서 연 캠페인(id로 찾은 것)은 이름 칸이 없는 화면이라 바꾸지 않아요 (적어 두고 다른 캠페인을 열어 점검해도 그 이름이 그대로예요)
    const opened = !!(id && box.value[id]);
    const named = name.trim() && !opened ? { name: Array.from(name.trim()).slice(0, 30).join('') } : {};
    const dated = day !== null && !opened ? { deadline: day || null, deadlineFrom: 'manual' } : {};      // 마감 칸에서 직접 고른 날 (2026-12-16)
    if (!opened) { name = ''; day = null; }
    let at = id;
    await box.change(all => {
      const old = all[id] || sameGuide(all, now.guide);      // 다른 탭에서 같은 가이드를 넣었으면 그 캠페인이에요
      if (id && !old) { lost(id); return all; }
      const c = old || fresh;
      at = c.id;
      return { ...all, [at]: { ...c, ...now, ...named, ...dated } };
    });
    if (now.guide) letGo(now.guide);
    return at;
  }

  // "보관함에 넣기": 글 없이 가이드만 읽어서 넣어요. done: 넣고 그 캠페인을 연 뒤에 할 일 ("초안 만들기"를 고르면 확인 창으로 이어요)
  // 웹의 "가이드 분석" (2026-12-16): AI가 끝까지 못 읽으면 넣지 않고 멈춰서 까닭을 보여 줘요 (web.js의 condCard). 확장은 전처럼 코드가 읽은 것만이라도 넣어요
  async function put(done) {
    const guide = currentGuide();
    if (busy === guide) return;
    if (!guide.trim()) { note = '가이드를 붙여 넣어 주세요.'; return render(); }
    hold();
    busy = guide;
    failed = null;
    note = '';
    render();
    let got, full = true;
    try {
      try { got = await Api.extract(guide); }
      catch (why) { if (Store.web) throw why; got = await Api.extract(guide, { ai: false }); full = false; }      // 나머지를 못 읽었으면 점검할 때 다시 읽어요
      if (!got) throw new Error('체험용 예시에서는 예시 가이드만 분석할 수 있어요.');
    } catch (why) {
      if (busy === guide) busy = null;
      if (Store.web) failed = { guide, text: why.message }; else note = why.message;
      return render();
    }
    if (busy === guide) busy = null;
    // 다시 분석: 지난 상태와 고른 키워드는 그대로 둬요. 점검 결과(check)는 조건 번호가 바뀌어서 비워요
    const id = await keep(null, { guide, doc: got.doc, form: got.form, full, check: null });
    if (currentGuide() !== guide) return render();       // 그새 다른 캠페인으로 갔으면 넣어 두기만 해요
    openSaved(box.value[id]);
    if (typeof done === 'function') done();
  }

  // 우리가 만든 초안의 지문을 그 캠페인에 둬요. 숫자 모음만 받고 글은 받지 않아요. 캠페인과 같이 지워져요
  const PRINTS = 5;                   // 캠페인마다 최근 5개 (우리 기준)
  async function addPrint(id, print) {
    if (!box.value[id] || !Array.isArray(print) || !print.length) return;
    await change(id, c => ({ ...c, aiPrints: [print, ...(c.aiPrints || [])].slice(0, PRINTS) }));
  }

  // 마지막으로 만든 초안과 적은 답을 그 캠페인에 둬요 (2026-12-06 카티 결정). 기기 안에만 있고 캠페인과 같이 지워져요 (지우기, 마감 뒤 자동 삭제)
  // 화면이 그릴 수 있는 모양일 때만 두고 돌려줘요. 모양이 다르면(옛 판, 손댄 파일) 말없이 버려요
  const MEMO_MAX = 3000;              // 초안 요청의 memo 한도와 같아요
  const said = list => list == null || (Array.isArray(list) && list.every(x => x && typeof x.label === 'string' && typeof x.note === 'string'));
  const madeOk = d => !!d && typeof d.title === 'string' && Number.isInteger(d.examples) && !!d.progress && typeof d.progress === 'object'
    && Array.isArray(d.blocks) && d.blocks.length > 0 && d.blocks.every(b => b && typeof b.kind === 'string' && typeof b.text === 'string'
      && Array.isArray(b.parts) && b.parts.every(p => p && typeof p.text === 'string' && (p.from == null || Array.isArray(p.from))))
    && said(d.left) && said(d.advice)
    && (d.title_picks == null || (Array.isArray(d.title_picks) && d.title_picks.every(t => t && typeof t.text === 'string' && Array.isArray(t.marks))))
    && (d.advice || []).every(a => a.suggest == null || (typeof a.suggest.text === 'string' && typeof a.suggest.field === 'string'));
  // edited (2026-12-11 카티 결정): "이 초안으로 점검"으로 가져가 내 글 칸에서 고친 글이에요. 그 길로 들어온 글만 두고, 직접 붙여 넣은 글은 두지 않아요.
  // 초안 옆에 두고 초안과 같이 지워요. 새 초안이 오면(문단이 달라지면) 버려요. 제목만 고른 것은 같은 초안이라 그대로 둬요
  const EDITED_MAX = 60000;            // 내 글 칸의 한도 (app.js의 MAX_DRAFT)
  const madeOf = c => (c && c.made && madeOk(c.made.result)
    ? { result: c.made.result, memo: typeof c.made.memo === 'string' ? Array.from(c.made.memo).slice(0, MEMO_MAX).join('') : '',
      ...(typeof c.made.edited === 'string' && c.made.edited.trim() ? { edited: Array.from(c.made.edited).slice(0, EDITED_MAX).join('') } : {}) } : null);
  async function keepMade(id, result, memo) {
    if (!box.value[id] || !madeOk(result)) return;
    await change(id, ({ asked, ...c }) => {
      const same = !!c.made && JSON.stringify(c.made.result.blocks) === JSON.stringify(result.blocks);
      return { ...c, made: madeOf({ made: { result, memo, ...(same && c.made.edited ? { edited: c.made.edited } : {}) } }),
        ...(asked && asked.memo !== memo ? { asked } : {}),      // asked: 질문 창에 적던 답 (app.js의 keepAsked). 이 초안을 만든 답이면 memo와 같아서 걷어요
        ...(c.check && !same ? { check: { ...c.check, old: true } } : {}) };      // old: 이 초안을 만들기 전에 점검한 결과예요 (app.js의 openSaved)
    });
  }
  async function keepEdited(id, text) {
    if (!box.value[id] || !box.value[id].made || typeof text !== 'string') return;
    await change(id, c => (c.made ? { ...c, made: madeOf({ made: { ...c.made, edited: text } }) } : c));
  }

  async function remove(id) {
    gone.add(id);                       // 받던 글 설계 같은 늦은 저장이 와도 되살리지 않고, 여기서 지운 것이라 알리지도 않아요
    await box.change(all => without(all, c => c.id === id));
    forgetSaved(id);
  }

  // 이름이나 마감일만 고쳐요 (화면은 부른 쪽이 다시 그려요)
  async function edit(id, patch) {
    if (id) await change(id, c => ({ ...c, ...patch }));
  }

  // 웹의 가이드 넣기 화면 (2026-12-16 시안): 이름 칸과 마감 칸. 넣어 둔 캠페인이면 바로 고치고, 아직이면 적어 뒀다가 넣을 때 써요
  const fieldsId = () => document.getElementById('guide-day');
  const guessed = () => Calendar.deadline(currentGuide()) || '';
  // 마감 칸과, 가이드에서 마감일을 못 찾았을 때의 한 줄 (2027-01-01 카티 결정: 헷갈리면 비워 두고 골라 달라고 해요)
  function dayField(date) {
    const ask = h('span', { class: 'hint', id: 'guide-day-ask', text: '마감일을 골라 주세요' }), tell = () => { ask.hidden = !!date.value || !currentGuide().trim(); };
    date.addEventListener('change', tell);
    tell();
    return h('label', { class: 'd-field' }, '리뷰 마감', date, ask);
  }
  function fields(pickedId) {
    const c = pickedId && box.value[pickedId];
    const input = h('input', { type: 'text', id: 'vault-name', class: 'd-inp', autocomplete: 'off', maxlength: '30', placeholder: '비우면 가이드 첫 줄' });
    const date = h('input', { type: 'date', id: 'guide-day', class: 'd-inp' });
    input.value = c ? c.name : name;
    date.value = c ? c.deadline || '' : day !== null ? day : guessed();
    input.addEventListener('input', () => { if (!c) { name = input.value; retitle(); } });
    input.addEventListener('change', async () => { if (c && input.value.trim()) { await edit(c.id, { name: input.value.trim() }); render(); } });
    date.addEventListener('change', async () => {
      if (!c) { day = date.value; return; }
      await edit(c.id, { deadline: date.value || null, deadlineFrom: 'manual' });
      render();
    });
    return h('div', { class: 'd-fields', id: 'guide-fields' }, h('label', { class: 'd-field' }, '캠페인 이름', input), dayField(date));
  }
  // 가이드를 고치면 마감 칸도 그 가이드에서 읽은 날로 (직접 고른 날이 있으면 그대로)
  function guessDay() {
    if (!fieldsId()) return;
    if (day === null) fieldsId().value = guessed();
    const ask = document.getElementById('guide-day-ask');
    if (ask) ask.hidden = !!fieldsId().value || !currentGuide().trim();
  }
  // 가이드를 읽는 동안의 로딩 (확장의 "내 캠페인에 넣기" 아래와 점검 결과 위. 웹의 "가이드 분석"은 web.js)
  const READ_STEPS = ['가이드 읽기', '지킬 항목 찾기', '항목 정리하기'];

  // 고른 캠페인의 도구: 마감일 고치기, 캘린더, 지우는 날, 지우기 (캠페인 머리에 붙어요. app.js의 campHead)
  function toolParts(c) {
    const date = h('input', { type: 'date', id: `due-${c.id}`, value: c.deadline || '', 'aria-label': `${c.name} 마감일` });
    date.addEventListener('change', async () => {
      await edit(c.id, { deadline: date.value || null, deadlineFrom: 'manual' });
      render();
    });
    return { due: [h('label', { class: 'hint', for: `due-${c.id}`, text: c.deadline ? '마감일' : '마감일을 골라 주세요' }), date],
      gone: h('span', { class: 'hint', text: `${Calendar.say(dropDay(c))}에 지워져요` }),
      drop: (label, cls) => button(label, cls, () => remove(c.id), { 'data-drop': c.id }) };
  }
  function tools(c) {
    const p = toolParts(c);
    return h('div', { class: 'vault-tools' }, p.due, c.deadline ? Calendar.buttons(c.name, c.deadline) : null, p.gone, p.drop('지우기', 'link'));
  }
  // 확장 패널: 작은 단추 셋. 누르면 그 아래에 한 칸씩 펴져요. 지우기는 한 번 더 눌러야 지워져요 (2026-12-16)
  function toolButtons(c) {
    const p = toolParts(c), small = 'd-btn d-sec d-sm';
    const all = [['마감일 고치기', p.due], c.deadline ? ['캘린더', [Calendar.buttons(c.name, c.deadline, small, null)]] : null, ['지우기', [p.gone, p.drop('이 캠페인 지우기', small)]]].filter(Boolean)
      .map(([name, kids], i) => ({ name, box: h('div', { class: 'vault-tools', id: `camp-tool-${i}`, hidden: true }, kids) }));
    const acts = all.map(({ name, box }) => button(name, small, () => {
      const open = box.hidden;
      all.forEach((x, i) => { x.box.hidden = x.box !== box || !open; acts[i].setAttribute('aria-expanded', String(!x.box.hidden)); });
    }, { 'aria-expanded': 'false', 'aria-controls': box.id }));
    return h('div', { class: 'camp-tools', id: 'camp-edit' }, h('div', { class: 'camp-acts' }, acts), all.map(x => x.box));
  }
  // 마감일이 없는 캠페인의 "마감일을 넣어 주세요" (2026-12-23): 그 캠페인을 열고 "마감일 고치기"의 날짜 칸을 바로 펴요
  function askDue(c) {
    openSaved(c);
    document.querySelector('#camp-edit .camp-acts button').click();
    const date = document.getElementById(`due-${c.id}`);
    date.focus();
    try { date.showPicker(); } catch { /* 달력을 못 띄우는 브라우저에서는 칸만 펴져요 */ }
  }
  // 캠페인의 주요 항목: 마감일과 조건. 한 줄에 하나씩 보여요 (확장 패널)
  const facts = c => h('ul', { class: 'camp-facts' }, h('li', {}, c.deadline ? `${Calendar.say(c.deadline)} 마감` : button('마감일을 넣어 주세요', 'link', () => askDue(c), { 'data-ask-due': c.id })),
    mainLabels(c.doc).map(text => h('li', { text })));

  // 인덱스 탭: 마감 차례로 색 넷을 돌려 써요 (t0~t3). 누르면 그 캠페인을 열어요
  function row(c, picked, i) {
    return h('li', { class: `row vault-row t${i % 4}${picked ? ' on' : ''}`, 'data-campaign': c.id },
      button(c.name, 'link vault-name', () => openSaved(c, true), { 'aria-pressed': String(picked) }),
      c.deadline ? h('span', { class: 'tab-dday' }, Calendar.left(c.deadline).kids) : null, facts(c));
  }

  // 가이드를 어디에 얼마나 두는지 한 줄 (보관함 아래에 늘 보여 줘요)
  const keepNote = () => (Store.web
    ? `가이드와 만든 초안, 점검 결과는 이 브라우저 안에만 둬요. 마감 ${KEEP_AFTER_DEADLINE}일 뒤에 지워져요. 공용 컴퓨터라면 다 쓰고 지워 주세요.`
    : `가이드와 만든 초안, 점검 결과는 이 컴퓨터의 확장 안에만 둬요. 마감 ${KEEP_AFTER_DEADLINE}일 뒤에 지워져요.`);

  return {
    load, keep, hold, letGo, refill, held: () => held, fields, guessDay, READ_STEPS, tools, toolButtons, facts, keepNote, addPrint, keepMade, keepEdited, remove, edit,
    typed: () => name.trim(),       // 아직 넣지 않은 캠페인의 이름 칸에 적은 이름 (없으면 ''). 편집 머리·결과 머리·캘린더가 가이드 첫 줄보다 먼저 써요
    made: id => madeOf(box.value[id]),      // 그 캠페인에 둔 마지막 초안과 적은 답 { result, memo, edited? } (없거나 모양이 다르면 null)
    prints: () => Object.values(box.value).flatMap(c => c.aiPrints || []),      // 모든 캠페인의 초안 지문 (voice.js가 비교해요)
    reading: () => busy !== null && busy === currentGuide(),      // 분석하는 동안 다른 캠페인을 열면 그 화면은 막지 않아요
    failure: () => (failed && failed.guide === currentGuide() ? failed.text : ''),      // 지금 가이드를 분석하지 못한 까닭 (고치면 사라져요)
    save: put,                // 가이드를 읽어 넣고 그 캠페인을 열어요 (넣은 뒤 할 일을 줄 수 있어요)
    all: list,                // 넣어 둔 캠페인 (마감 빠른 차례). 웹의 새 화면(web.js)이 목록을 그릴 때 써요
    get: id => box.value[id] || null,

    // 처음 화면 맨 위: 넣어 둔 캠페인 목록
    view(pickedId) {
      const all = list();
      return h('section', { class: 'sheet input-sheet vault', id: 'vault', 'aria-labelledby': 'vault-label' },
        h('p', { class: 'sheet-label', id: 'vault-label', text: '내 캠페인' }),
        all.length ? h('ul', { class: 'rows', id: 'vault-list' }, all.map((c, i) => row(c, c.id === pickedId, i)))
          : h('p', { class: 'hint', id: 'vault-empty', text: '아직 넣은 캠페인이 없어요. 아래에 가이드를 붙여 넣어 주세요.' }),
        h('p', { class: 'sheet-help', text: keepNote() }));
    },

    // 확장 패널의 가이드 칸 아래: 이름 칸, 마감 칸(2026-12-23), "보관함에 넣기" (웹은 위의 fields와 web.js의 "가이드 분석")
    saveRow(pickedId) {
      if (pickedId) return h('p', { class: 'hint', id: 'vault-picked', text: '내 캠페인에서 고른 것이에요. 가이드를 고치면 새 캠페인으로 넣어요.' });
      const input = h('input', { type: 'text', id: 'vault-name', class: 'title-input', autocomplete: 'off', maxlength: '30',
        placeholder: '캠페인 이름 (비우면 가이드 첫 줄)', 'aria-label': '캠페인 이름' });
      input.value = name;
      input.addEventListener('input', () => { name = input.value; });
      const date = h('input', { type: 'date', id: 'guide-day', class: 'title-input' });
      date.value = day !== null ? day : guessed();
      date.addEventListener('change', () => { day = date.value; });
      return h('div', { class: 'vault-save' }, input, dayField(date),
        button('내 캠페인에 넣기', 'quiet', put, { id: 'vault-put', disabled: busy !== null }),
        busy ? loadNode('vault', { id: 'vault-note', title: '가이드를 분석하고 있어요', small: true, tag: 'p', steps: READ_STEPS })
          : h('p', { class: 'hint', id: 'vault-note', role: 'status', text: note }));
    },
  };
})();
