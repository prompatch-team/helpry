// 캠페인 보관함 (웹과 크롬 확장 같이 써요). 블로거가 넣은 가이드를 캠페인별로 이 기기 안(store.js: 확장 저장소, 웹은 이 브라우저)에 둬요.
//
// 지키는 선 (PRIVACY.md의 "기기에 저장하는 것"과 "데이터 저장 규칙"):
// - 저장하는 것: 캠페인 이름, 가이드 글, 가이드에서 읽은 항목, 마감일, 지난 결과의 항목별 상태(잘 지킴·고칠 것·직접 볼 것), 확인한 제품 이름(#142),
//   받은 글 설계(#162. 독자 엔진을 켰을 때만. 캠페인과 같이 지워지고 내보내져요),
//   우리가 만든 초안의 지문(2026-12-05. Style.sketch의 숫자 모음뿐이고 글로 되돌릴 수 없어요. 그 글로 말투 카드를 쌓지 않으려고요),
//   마지막으로 만든 초안 하나와 질문 창에 적은 답(memo. 2026-12-06 카티 결정. 다른 화면에 갔다 와도, 캠페인을 다시 열어도 보이게요. 캠페인과 같이 지워지고 내보내져요),
//   마지막 점검 결과(check. 2026-12-18 카티 결정: 새로 고침해도 남게요. 캠페인과 같이 지워지고 내보내져요. 내 글 원문은 빼고, 우리 초안에서 온 글만 같이 둬요. 모양은 app.js의 checkKept가 봐요).
// - 저장하지 않는 것: 내 글(제목·본문). "이 초안으로 점검"으로 온 글만 예외예요 (made의 edited, check의 mine).
// - 우리 서버에는 저장하지 않아요. 서버는 지금처럼 요청 때만 받아요.
// - 마감일이 지나고 KEEP_AFTER_DEADLINE일 뒤에 스스로 지워요. 캠페인마다 지우기 버튼이 있어요.
// - 내보내기·가져오기: 보관함을 파일 하나로 옮겨요 (컴퓨터를 바꿀 때, 웹↔확장). 파일은 블로거 기기에만 생기고 서버로 가지 않아요.
// - 웹은 공용 컴퓨터일 수 있어서 "이 브라우저에서 모두 지우기"가 있어요.
// 화면의 상태는 fe/app.js가 맡아요. 여기서는 app.js의 currentGuide, openSaved, forgetSaved, render만 불러요.
'use strict';

const PromPatchVault = (() => {
  const KEY = 'pp.campaigns';
  const KEEP_AFTER_DEADLINE = 14;     // 일. 수정 요청은 낸 뒤에 와서, 마감 뒤에도 잠깐 둬요 (우리 기준)
  const KEEP_WITHOUT_DEADLINE = 60;   // 일. 마감일을 모르는 캠페인은 넣은 날부터 (우리 기준)
  const MAIN = ['keyword_count', 'title_keyword', 'length', 'photo_count', 'video_count', 'hashtag', 'link', 'map'];   // 목록에 먼저 보여 줄 항목
  let items = {};                     // id → 캠페인
  let name = '', day = null, note = '', fileNote = '', busy = null, failed = null;      // day: 아직 넣지 않은 캠페인의 마감 칸에서 직접 고른 날 (null이면 가이드에서 읽은 날). failed: 웹에서 분석하지 못한 가이드와 까닭
  const BACKUP = 'prompatch-backup', STYLE_KEY = 'pp.style', VOICES_KEY = 'pp.voices';     // 내보낸 파일의 표시, 합친 말투 카드와 쌓인 카드 자리 (voice.js의 KEY·LIST와 같아요)
  const MAX_FILE = 5 * 1024 * 1024;
  const DAY = /^\d{4}-\d{2}-\d{2}$/;

  const save = () => Store.set({ [KEY]: items });
  // 이 캠페인이 지워지는 날
  const dropDay = c => (c.deadline ? Calendar.addDays(c.deadline, KEEP_AFTER_DEADLINE) : Calendar.addDays(c.savedAt, KEEP_WITHOUT_DEADLINE));
  const list = () => Object.values(items).sort((a, b) => (a.deadline || '9999') < (b.deadline || '9999') ? -1 : 1);
  // "주요 항목 3~4개": 셀 수 있는 항목의 이름을 정해진 차례로
  const mainLabels = doc => doc.conditions.filter(c => c.countable && MAIN.includes(c.type))
    .sort((a, b) => MAIN.indexOf(a.type) - MAIN.indexOf(b.type)).slice(0, 4).map(c => c.label);

  // 저장소에서 읽고, 지울 날이 지난 캠페인을 지워요
  async function load(today = Calendar.today()) {
    items = (await Store.get(KEY))[KEY] || {};
    const old = Object.values(items).filter(c => dropDay(c) < today);
    for (const c of old) delete items[c.id];
    if (old.length) await save();
  }

  // 읽은 가이드를 넣거나(새 캠페인), 같은 가이드가 있으면 그 캠페인을 고쳐요. now: app.js가 준 것 { guide, doc, form, full, edits, gone, last }
  async function keep(id, now) {
    const old = items[id] || Object.values(items).find(c => c.guide === now.guide);
    // 읽은 마감일이 이미 지울 날을 넘겼으면(옛 가이드, 잘못 읽은 날짜) 모르는 것으로 둬요. 넣자마자 지워지지 않게요
    const due = Calendar.deadline(now.guide);
    const c = old || { id: 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), savedAt: Calendar.today(),
      name: name.trim() || (now.doc && now.doc.product_name) || Calendar.nameOf(now.guide), deadlineFrom: 'guide',
      deadline: due && Calendar.addDays(due, KEEP_AFTER_DEADLINE) >= Calendar.today() ? due : null };
    // 이름 칸에 적은 이름이 있으면, 같은 가이드로 이미 넣어 둔 캠페인(점검 중에 저절로 넣은 것)도 그 이름으로 바꿔요 (2026-12-11 카티 결정:
    // 가이드 첫 줄 이름이 남아서 보관함·대시보드에 적은 이름이 안 보였어요). 적은 이름은 한 번 쓰고 비워요.
    // 보관함에서 연 캠페인(id로 찾은 것)은 이름 칸이 없는 화면이라 바꾸지 않아요 (적어 두고 다른 캠페인을 열어 점검해도 그 이름이 그대로예요)
    const opened = !!(id && items[id]);
    const named = name.trim() && !opened ? { name: Array.from(name.trim()).slice(0, 30).join('') } : {};
    const dated = day !== null && !opened ? { deadline: day || null, deadlineFrom: 'manual' } : {};      // 마감 칸에서 직접 고른 날 (2026-12-16)
    if (!opened) { name = ''; day = null; }
    items[c.id] = { ...c, ...now, ...named, ...dated };
    await save();
    return c.id;
  }

  // "보관함에 넣기": 글 없이 가이드만 읽어서 넣어요. done: 넣고 그 캠페인을 연 뒤에 할 일 ("초안 만들기"를 고르면 확인 창으로 이어요)
  // 웹의 "가이드 분석" (2026-12-16): AI가 끝까지 못 읽으면 넣지 않고 멈춰서 까닭을 보여 줘요 (web.js의 condCard). 확장은 전처럼 코드가 읽은 것만이라도 넣어요
  async function put(done) {
    const guide = currentGuide();
    if (busy === guide) return;
    if (!guide.trim()) { note = '가이드를 붙여 넣어 주세요.'; return render(); }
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
    const known = Object.values(items).some(c => c.guide === guide);      // 다시 분석: 지난 상태와 고른 키워드는 그대로 둬요. 점검 결과(check)는 조건 번호가 바뀌어서 비워요
    const id = await keep(null, { guide, doc: got.doc, form: got.form, full, check: null, ...(known ? {} : { edits: {}, gone: [], last: null }) });
    if (currentGuide() !== guide) return render();       // 그새 다른 캠페인으로 갔으면 넣어 두기만 해요
    openSaved(items[id]);
    if (typeof done === 'function') done();
  }

  // 내보내기: 보관함과 말투 카드를 JSON 파일 하나로 내려받아요
  async function exportAll() {
    const got = await Store.get([KEY, STYLE_KEY]);
    const file = { kind: BACKUP, version: 1, made: Calendar.today(), campaigns: got[KEY] || {}, style: got[STYLE_KEY] || null };
    const url = URL.createObjectURL(new Blob([JSON.stringify(file)], { type: 'application/json' }));
    const a = h('a', { href: url, download: `prompatch-${Calendar.today()}.json` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    fileNote = '파일로 내보냈어요. 가이드와 만든 초안, 적은 답, 점검 결과가 들어 있어요. 다른 사람에게 보내지 마세요.';
    render();
  }
  // 글 설계(#162)은 화면이 그릴 수 있는 모양일 때만 가져와요
  // 옛 추천(0.1)도 받아요: PromReader 줄과 미리보기 첫 두 줄 없이 그려요 (2026-12-05). 지금 서버가 내는 0.3도 받아요 (2026-12-10)
  const readerOk = r => !!r && ['0.1', '0.2', '0.6'].includes(r.version) && Array.isArray(r.readers) && Array.isArray(r.reasons) && !!r.search && Array.isArray(r.search.words)
    && !!r.click && !!r.read_to_end && Array.isArray(r.read_to_end.order) && Array.isArray(r.to_check) && !!r.hypothesis;
  // 가져온 캠페인은 아는 칸만 남겨요 (모양이 다르면 버려요)
  function fromFile(c) {
    if (!c || typeof c.id !== 'string' || !/^c[a-z0-9]{4,20}$/.test(c.id) || typeof c.name !== 'string' || typeof c.guide !== 'string'
      || !c.doc || !Array.isArray(c.doc.conditions) || !DAY.test(c.savedAt || '') || (c.deadline != null && !DAY.test(c.deadline))) return null;
    return { id: c.id, savedAt: c.savedAt, name: c.name.slice(0, 30), deadline: c.deadline || null, deadlineFrom: c.deadlineFrom === 'manual' ? 'manual' : 'guide',
      guide: c.guide, doc: c.doc, form: typeof c.form === 'string' ? c.form : null, full: !!c.full,
      edits: c.edits && typeof c.edits === 'object' ? c.edits : {}, gone: Array.isArray(c.gone) ? c.gone.filter(g => typeof g === 'string') : [],
      last: c.last && typeof c.last === 'object' ? c.last : null, ...(typeof c.product === 'string' ? { product: c.product.slice(0, 60) } : {}), ...(typeof c.words === 'string' ? { words: c.words.slice(0, 200) } : {}),
      ...(readerOk(c.reader) ? { reader: c.reader } : {}), ...(madeOf(c) ? { made: madeOf(c) } : {}), ...(c.check && typeof c.check === 'object' ? { check: c.check } : {}),
      // 초안 지문도 같이 가져와요 (가져온 초안을 거의 그대로 올린 글로 말투 카드를 쌓지 않게요). 숫자 모음만 받아요
      ...(Array.isArray(c.aiPrints) ? { aiPrints: c.aiPrints.filter(p => Array.isArray(p) && p.length > 0 && p.length <= 64 && p.every(Number.isInteger)).slice(0, PRINTS) } : {}) };
  }
  // 가져오기: 같은 캠페인은 파일의 것으로 바꾸고, 지울 날이 지난 것은 바로 지워요
  async function importFile(file) {
    let data;
    try {
      if (!file || file.size > MAX_FILE) throw new Error('size');
      data = JSON.parse(await file.text());
      if (!data || data.kind !== BACKUP || data.version !== 1) throw new Error('kind');
    } catch {
      fileNote = '내보내기로 만든 파일이 아니에요. 다시 골라 주세요.';
      return render();
    }
    const got = Object.values(data.campaigns && typeof data.campaigns === 'object' ? data.campaigns : {}).map(fromFile).filter(Boolean);
    for (const c of got) items[c.id] = c;
    await save();
    await load();
    let style = false;
    if (data.style && typeof data.style === 'object' && typeof Style === 'object') {
      await Store.set({ [STYLE_KEY]: Style.clean(data.style), [VOICES_KEY]: null });      // 쌓인 카드 대신 가져온 카드 한 장으로 시작해요
      style = true;
      if (typeof PromPatchVoice === 'object') await PromPatchVoice.load();
    }
    fileNote = `캠페인 ${got.length}개${style ? '와 말투 카드' : ''}를 가져왔어요.`;
    render();
  }
  // 웹에서만: 이 브라우저에 둔 보관함과 말투 카드를 모두 지워요 (공용 컴퓨터)
  async function clearAll() {
    if (!window.confirm('이 브라우저의 보관함과 말투 카드를 모두 지울까요? 되돌릴 수 없어요.')) return;
    await wipe();
  }
  // 묻지 않고 지워요
  async function wipe() {
    const ids = Object.keys(items);
    items = {};
    await Store.set({ [KEY]: null, [STYLE_KEY]: null, [VOICES_KEY]: null });     // 빈 목록도 남기지 않고 지워요 (쌓인 말투 카드도)
    if (typeof PromPatchVoice === 'object') await PromPatchVoice.load();
    fileNote = '모두 지웠어요.';
    for (const id of ids) forgetSaved(id);
    render();
  }
  function fileTools() {
    const pick = h('input', { type: 'file', accept: '.json,application/json', id: 'vault-file', hidden: true, 'aria-hidden': 'true', tabindex: '-1' });
    pick.addEventListener('change', () => { importFile(pick.files[0]); pick.value = ''; });
    return h('div', { class: 'vault-files' },
      button('파일로 내보내기', 'link', exportAll, { id: 'vault-export' }),
      button('파일에서 가져오기', 'link', () => pick.click(), { id: 'vault-import' }), pick,
      Store.web ? button('이 브라우저에서 모두 지우기', 'link', clearAll, { id: 'vault-clear' }) : null,
      h('p', { class: 'hint', id: 'vault-file-note', role: 'status', text: fileNote }));
  }

  // 우리가 만든 초안의 지문을 그 캠페인에 둬요. 숫자 모음만 받고 글은 받지 않아요. 캠페인과 같이 지워져요
  const PRINTS = 5;                   // 캠페인마다 최근 5개 (우리 기준)
  async function addPrint(id, print) {
    const c = items[id];
    if (!c || !Array.isArray(print) || !print.length) return;
    items[id] = { ...c, aiPrints: [print, ...(c.aiPrints || [])].slice(0, PRINTS) };
    await save();
  }

  // 마지막으로 만든 초안과 적은 답을 그 캠페인에 둬요 (2026-12-06 카티 결정). 기기 안에만 있고 캠페인과 같이 지워져요 (지우기, 마감 뒤 자동 삭제, 모두 지우기)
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
  // 초안 옆에 두고 초안과 같이 지우고 내보내요. 새 초안이 오면(문단이 달라지면) 버려요. 제목만 고른 것은 같은 초안이라 그대로 둬요
  const EDITED_MAX = 60000;            // 내 글 칸의 한도 (app.js의 MAX_DRAFT)
  const madeOf = c => (c && c.made && madeOk(c.made.result)
    ? { result: c.made.result, memo: typeof c.made.memo === 'string' ? Array.from(c.made.memo).slice(0, MEMO_MAX).join('') : '',
      ...(typeof c.made.edited === 'string' && c.made.edited.trim() ? { edited: Array.from(c.made.edited).slice(0, EDITED_MAX).join('') } : {}) } : null);
  async function keepMade(id, result, memo) {
    const c = items[id];
    if (!c || !madeOk(result)) return;
    const same = !!c.made && JSON.stringify(c.made.result.blocks) === JSON.stringify(result.blocks);
    items[id] = { ...c, made: madeOf({ made: { result, memo, ...(same && c.made.edited ? { edited: c.made.edited } : {}) } }),
      ...(c.check && !same ? { check: { ...c.check, old: true } } : {}) };      // old: 이 초안을 만들기 전에 점검한 결과예요 (app.js의 openSaved)
    await save();
  }
  async function keepEdited(id, text) {
    const c = items[id];
    if (!c || !c.made || typeof text !== 'string') return;
    items[id] = { ...c, made: madeOf({ made: { ...c.made, edited: text } }) };
    await save();
  }

  async function remove(id) {
    delete items[id];
    await save();
    forgetSaved(id);
  }

  // 이름이나 마감일만 고쳐요 (화면은 부른 쪽이 다시 그려요)
  async function edit(id, patch) {
    if (!items[id]) return;
    items[id] = { ...items[id], ...patch };
    await save();
  }

  // 웹의 가이드 넣기 화면 (2026-12-16 시안): 이름 칸과 마감 칸. 넣어 둔 캠페인이면 바로 고치고, 아직이면 적어 뒀다가 넣을 때 써요
  const fieldsId = () => document.getElementById('guide-day');
  const guessed = () => Calendar.deadline(currentGuide()) || '';
  function fields(pickedId) {
    const c = pickedId && items[pickedId];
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
    return h('div', { class: 'd-fields', id: 'guide-fields' }, h('label', { class: 'd-field' }, '캠페인 이름', input), h('label', { class: 'd-field' }, '리뷰 마감', date));
  }
  // 가이드를 고치면 마감 칸도 그 가이드에서 읽은 날로 (직접 고른 날이 있으면 그대로)
  function guessDay() {
    if (fieldsId() && day === null) fieldsId().value = guessed();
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
  // 캠페인의 주요 항목: 마감일과 조건. 한 줄에 하나씩 보여요
  const facts = c => h('ul', { class: 'camp-facts' }, [c.deadline ? `${Calendar.say(c.deadline)} 마감` : '마감일 모름', ...mainLabels(c.doc)].map(text => h('li', { text })));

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
    load, keep, fields, guessDay, READ_STEPS, tools, toolButtons, facts, keepNote, addPrint, keepMade, keepEdited, remove,
    typed: () => name.trim(),       // 아직 넣지 않은 캠페인의 이름 칸에 적은 이름 (없으면 ''). 편집 머리·결과 머리·캘린더가 가이드 첫 줄보다 먼저 써요
    made: id => madeOf(items[id]),      // 그 캠페인에 둔 마지막 초안과 적은 답 { result, memo, edited? } (없거나 모양이 다르면 null)
    prints: () => Object.values(items).flatMap(c => c.aiPrints || []),      // 모든 캠페인의 초안 지문 (voice.js가 비교해요)
    reading: () => busy !== null && busy === currentGuide(),      // 분석하는 동안 다른 캠페인을 열면 그 화면은 막지 않아요
    failure: () => (failed && failed.guide === currentGuide() ? failed.text : ''),      // 지금 가이드를 분석하지 못한 까닭 (고치면 사라져요)
    save: put,                // 가이드를 읽어 넣고 그 캠페인을 열어요 (넣은 뒤 할 일을 줄 수 있어요)
    all: list,                // 넣어 둔 캠페인 (마감 빠른 차례). 웹의 새 화면(web.js)이 목록을 그릴 때 써요
    files: fileTools,         // 파일로 내보내기·가져오기·모두 지우기 단추
    get: id => items[id] || null,

    // 처음 화면 맨 위: 넣어 둔 캠페인 목록
    view(pickedId) {
      const all = list();
      return h('section', { class: 'sheet input-sheet vault', id: 'vault', 'aria-labelledby': 'vault-label' },
        h('p', { class: 'sheet-label', id: 'vault-label', text: '내 캠페인' }),
        all.length ? h('ul', { class: 'rows', id: 'vault-list' }, all.map((c, i) => row(c, c.id === pickedId, i)))
          : h('p', { class: 'hint', id: 'vault-empty', text: '아직 넣은 캠페인이 없어요. 아래에 가이드를 붙여 넣어 주세요.' }),
        fileTools(),
        h('p', { class: 'sheet-help', text: keepNote() }));
    },

    // 확장 패널의 가이드 칸 아래: 이름 칸과 "보관함에 넣기" (웹은 위의 fields와 web.js의 "가이드 분석")
    saveRow(pickedId) {
      if (pickedId) return h('p', { class: 'hint', id: 'vault-picked', text: '내 캠페인에서 고른 것이에요. 가이드를 고치면 새 캠페인으로 넣어요.' });
      const input = h('input', { type: 'text', id: 'vault-name', class: 'title-input', autocomplete: 'off', maxlength: '30',
        placeholder: '캠페인 이름 (비우면 가이드 첫 줄)', 'aria-label': '캠페인 이름' });
      input.value = name;
      input.addEventListener('input', () => { name = input.value; });
      return h('div', { class: 'vault-save' }, input,
        button('내 캠페인에 넣기', 'quiet', put, { id: 'vault-put', disabled: busy !== null }),
        busy ? loadNode('vault', { id: 'vault-note', title: '가이드를 분석하고 있어요', small: true, tag: 'p', steps: READ_STEPS })
          : h('p', { class: 'hint', id: 'vault-note', role: 'status', text: note }));
    },
  };
})();
