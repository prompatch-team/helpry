// 내 말투 카드 (웹과 크롬 확장 같이 써요). 본인 글에서 말투 특징만 코드로 세어 이 기기 안(store.js)에 둬요.
//
// 2026-12-05 카티 결정: 카드는 한 장씩 쌓여요 (stack). 쌓인 카드는 목록으로 보이고 한 장씩 지울 수 있어요. 내 글이 아니면 지우라고 한 줄 붙여요.
// 쌓이는 길은 둘이에요.
// - "점검하기"에서 점검이나 초안 만들기를 고른 그때 내 글이 있으면 그 글로 (확장은 누를 때 읽은 글쓰기 화면의 글).
// - 확장의 "내 말투로 등록": 본인 블로그의 글 화면일 때만, 누를 때만 그 글을 읽어요.
//   남의 글 화면에서는 버튼이 꺼져 있어요. 본인 블로그는 글쓰기 화면을 읽은 탭의 주소에서 기억한 블로그 아이디로 알아봐요 (rememberMe).
// - 우리가 만든 초안을 거의 그대로 쓴 글이면 쌓지 않아요. 보관함에 둔 초안 지문(Style.sketch)과 겹치는 몫이 Style.NEAR 이상이면요.
// - 원문은 저장하지 않아요. 카드를 만들 때만 메모리에 두고 바로 버려요. 같은 글인지 보려고 글의 지문(짧은 해시)만 둬요.
//   같은 글이거나 같은 가이드로 다시 점검하면(고쳐서 다시 점검) 새로 쌓지 않고 그 카드를 바꿔요. 카드 고치기와 다시 만들기는 없어요.
// - 초안은 쌓인 카드를 합친 한 장(Style.merge)을 써요. 합친 카드는 전처럼 pp.style에 둬요 (초안 요청이 이것만 봐요).
// - 이 파일과 fe/style.js에는 서버로 보내는 코드가 없어요. 저장하는 것은 카드 목록, 합친 카드, 내 블로그 아이디뿐이에요.
// - 웹은 다른 페이지를 읽을 수 없어서 "내 말투로 등록"과 탭 확인은 확장(chrome.tabs가 있을 때)에서만 켜져요.
// 이 칸은 스스로 다시 그려요 (fe/app.js의 상태를 만지지 않아요).
'use strict';

// 블로그 화면 안에서 도는 함수예요 (chrome.scripting이 그대로 옮겨 넣어요). 발행된 글(보기 화면)의 본문 서식만 돌려줘요. 읽기만 해요.
// doc은 시험에서만 넘겨요.
function grabPost(doc = document) {
  const body = doc.querySelector('.se-viewer .se-main-container');
  const title = doc.querySelector('.se-viewer .se-title-text');      // 제목 습관을 모으려고 (2026-12-02 저녁). 제목 글자는 카드에 남지 않아요
  return body ? { body: body.outerHTML, title: title ? title.textContent : '' } : null;
}

const PromPatchVoice = (() => {
  const KEY = 'pp.style', LIST = 'pp.voices', ME = 'pp.me';      // 합친 카드, 쌓인 카드 목록 ({ id: 글 지문, guide: 가이드 지문, at: 날, card }), 내 블로그 아이디
  const MAX = 10;                                  // ponytail: 최근 10장만 둬요. 더 쌓이면 오래된 것부터 지워요
  const mix = list => (list.length ? Style.merge(list.map(x => x.card)) : null);
  // 쌓인 카드. 전에 만든 카드(pp.style)만 있으면 그것을 첫 장으로 봐요. 저장할 때마다 저장소를 다시 읽고 바꾼 카드만 합쳐요 (store.js의 shared. 2026-12-30)
  const box = Store.shared([LIST, KEY], got => (Array.isArray(got[LIST]) ? got[LIST].filter(x => x && x.card) : got[KEY] ? [{ id: 'old', guide: '', at: '', card: got[KEY] }] : []),
    list => ({ [LIST]: list.length ? list : null, [KEY]: mix(list) }));
  let merged = null, mine = null, note = '';
  let sel = '';                                    // 보고 있는 카드 (''이면 합친 카드)
  let opened = false;                              // 확장 패널에서 카드 내용을 펴 뒀는지
  let here = { can: false, why: '' };              // 지금 탭에서 "내 말투로 등록"을 쓸 수 있는지
  const TABS = typeof chrome === 'object' && chrome.tabs && chrome.scripting ? chrome.tabs : null;   // 확장에서만 있어요

  // 글의 지문: FNV-1a 32비트. 같은 글인지만 봐요. ponytail: 아주 드물게 다른 글을 같은 글로 볼 수 있어요
  const print = s => {
    let x = 0x811c9dc5;
    for (const ch of String(s || '').replace(/\s+/g, ' ').trim()) { x ^= ch.codePointAt(0); x = Math.imul(x, 0x01000193) >>> 0; }
    return x.toString(16).padStart(8, '0');
  };

  // 블로그 주소 → 블로그 아이디 (못 알아보면 null). 주소만 봐요. 페이지는 읽지 않아요
  // 확인 못 한 것: 글쓰기 화면과 글 화면의 실제 주소 모양
  function blogIdOf(url) {
    let u;
    try { u = new URL(url); } catch { return null; }
    if (u.hostname !== 'blog.naver.com') return null;
    const id = u.searchParams.get('blogId') || (u.pathname.split('/').filter(Boolean)[0] || '');
    return id && !id.includes('.') ? id.toLowerCase() : null;
  }
  const isPost = url => { try { const u = new URL(url); return !!u.searchParams.get('logNo') || /^\/[^/]+\/\d+\/?$/.test(u.pathname); } catch { return false; } };
  // 이 주소의 탭에서 본인 글을 읽어도 되는지 → { can, why }
  function state(url, me) {
    if (!me) return { can: false, why: '글쓰기 화면에서 먼저 한 번 "점검하기"를 눌러 주세요. 그래야 내 블로그를 알아봐요.' };
    const id = blogIdOf(url);
    if (!id || !isPost(url)) return { can: false, why: '내 블로그의 글 하나를 연 탭에서 눌러 주세요.' };
    if (id !== me) return { can: false, why: '다른 사람의 글이에요. 내 블로그 글에서만 등록할 수 있어요.' };
    return { can: true, why: '지금 보는 글은 내 블로그 글이에요.' };
  }
  const currentTab = async () => (await chrome.tabs.query({ active: true, currentWindow: true }))[0] || {};
  async function refresh() {
    if (!TABS) return;
    let url = '';
    try { url = (await currentTab()).url || ''; } catch { /* 주소를 볼 수 없는 탭 */ }
    const next = state(url, mine);
    if (next.can !== here.can || next.why !== here.why) { here = next; redraw(); }
  }

  // 보기 화면에서 복사한 글의 머리(카테고리·제목·프로파일·작성자·"URL 복사" 줄)와 [출처] 꼬리 줄을 빼요 (2026-12-02 저녁:
  // 카테고리 줄이 글마다 같아서 말투 카드의 "인사"로 잡혔어요). 머리는 글 맨 위 12줄 안에서만 찾아요
  const VIEW_LINES = new Set(['프로파일', '프로필', 'URL 복사 이웃추가', '본문 기타 기능', '이웃추가', '이웃추가본문 기타 기능']);
  function bodyOnly(text) {
    const lines = String(text || '').split('\n'), flat = l => l.split(/\s+/).filter(Boolean).join(' ');
    const head = lines.slice(0, 12).reduce((at, l, i) => (VIEW_LINES.has(flat(l)) || Reader.AUTHOR_DATE.test(flat(l)) ? i : at), -1);
    return lines.slice(head + 1).filter(l => !(flat(l).startsWith('[출처]') && l.includes('|작성자'))).join('\n');
  }

  function redraw() {
    const old = typeof document === 'object' && document.getElementById('voice');
    if (old) { const open = old.open; const fresh = view(); fresh.open = open; old.replaceWith(fresh); }
    if (typeof topButtons === 'function') topButtons();          // 머리의 "말투 카드 N장"도 맞춰요 (app.js. 2026-12-07)
  }
  // 저장소에서 읽어요
  async function load() {
    const got = await Store.get([ME]);
    await box.load();
    merged = mix(box.value);      // 전 판에 합쳐 둔 카드에는 지금 안 쓰는 칸이 있어서 다시 합쳐요 (2026-12-30)
    mine = (got[ME] || {}).blogId || null;
    redraw();
    await refresh();
  }
  // 글쓰기 화면을 읽는 데 성공한 탭의 주소에서 내 블로그 아이디를 기억해요 (글쓰기 화면은 주인만 열 수 있어요). 기기 안에만 둬요
  async function rememberMe(url) {
    const id = blogIdOf(url);
    if (!id || id === mine) return;
    mine = id;
    await Store.set({ [ME]: { blogId: id } });
    await refresh();
  }
  async function save(op) {
    await box.change(op);
    merged = mix(box.value);
    redraw();
  }
  // 우리가 만든 초안을 거의 그대로 쓴 글인지 (보관함에 둔 초안 지문과 비교해요. 초안 글은 어디에도 없어요)
  const fromOurDraft = body => typeof PromPatchVault === 'object' && PromPatchVault.prints().some(p => Style.overlap(p, body) >= Style.NEAR);
  // 글 하나로 카드 한 장을 쌓아요. text·title은 여기서만 쓰고 버려요. guide: 같은 가이드면 그 카드를 바꿔요. 쌓았으면 true
  async function stack(text, title = '', guide = '') {
    const body = bodyOnly(text);
    if (fromOurDraft(body)) { note = '저희가 만든 초안과 거의 같아서 말투 카드로 쌓지 않았어요.'; redraw(); return false; }
    const card = Style.card([body], [String(title || '').trim()]);
    if (!card) { note = '글에서 문장을 찾지 못했어요.'; redraw(); return false; }
    const id = print(body), g = guide ? print(guide) : '';
    note = '';
    await save(list => [{ id, guide: g, at: Calendar.today(), card }, ...list.filter(x => x.id !== id && !(g && x.guide === g))].slice(0, MAX));
    return true;
  }
  // "내 말투로 등록": 누른 지금 한 번 더 주소를 확인하고, 본인 글일 때만 읽어요. 읽은 글은 카드만 만들고 버려요
  async function readHere() {
    let tab, frames;
    try {
      tab = await currentTab();
      here = state(tab.url || '', mine);
      if (!here.can) { note = here.why; return redraw(); }
      frames = await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, func: grabPost });
    } catch {
      note = '이 탭의 글은 읽지 못했어요.';
      return redraw();
    }
    const found = frames.map(f => f.result).find(Boolean);
    const got = found ? Reader.fromPaste(found.body, '') : null;
    if (!got || got.error) { note = '이 글은 읽지 못했어요.'; return redraw(); }
    if (await stack(got.request.draft_text, found.title || got.request.title)) { note = '내 말투 카드에 쌓았어요. 읽은 글은 버렸어요.'; redraw(); }
  }
  async function drop(id) {
    await save(list => list.filter(x => x.id !== id));
  }

  // "요로", "음으로": 받침이 있으면(ㄹ 빼고) "으로"
  const ro = word => { const c = word.charCodeAt(word.length - 1) - 0xAC00; return c >= 0 && c < 11172 && c % 28 && c % 28 !== 8 ? '으로' : '로'; };
  const per100 = n => (n ? `100문장에 ${n}번` : '안 씀');
  // 합친 카드를 한눈에: 갈래마다 작은 칩 (2026-12-02 결정).
  // 같은 내용을 두 번 말하는 칩은 빼요 (2026-12-16)
  function groups(card) {
    const m = card.marks || {}, pct = e => `${e.form} ${Math.round(e.share * 100)}%`, shown = card.endings.slice(0, 3);
    // 어미 칩과 같은 몫을 말하는 끝 글자 칩은 빼요 ("니다 29%"와 "끝 글자 다 29%"). 본문 이모지는 전체 이모지와 같으면 한 번만 보여요
    const tails = (card.tails || []).slice(0, 2).filter(t => !shown.some(e => e.form.endsWith(t.form) && Math.round(e.share * 100) === Math.round(t.share * 100)));
    return [
      ['끝맺음', [...shown.map(pct), ...tails.map(e => `${e.form}${ro(e.form)} 끝남 ${Math.round(e.share * 100)}%`),
        m.period_per_100 == null ? '' : `마침표 ${per100(m.period_per_100)}`]],
      ['자주 쓰는 인사', [card.opening ? `인사: ${card.opening}` : '', card.closing ? `마무리: ${card.closing}` : '']],
      ['감정 표현', [`이모지 ${per100(m.emoji_per_100)}`, ...(m.favorite_emoji || []),
        m.emoji_body_per_100 == null || m.emoji_body_per_100 === m.emoji_per_100 ? '' : `본문 이모지 ${per100(m.emoji_body_per_100)}`, `ㅋㅋ·ㅎㅎ ${per100(m.laugh_per_100)}`, `느낌표 ${per100(m.exclaim_per_100)}`, m.tilde_per_100 == null ? '' : `물결표 ${per100(m.tilde_per_100)}`]],
      ['문장 길이', [`한 문장 ${card.sentence_length.median}자쯤`, (card.paragraph || {}).sentences_median ? `한 문단 ${card.paragraph.sentences_median}문장쯤` : '',
        (card.between_photos || {}).chars_median ? `사진 사이 ${card.between_photos.chars_median}자쯤` : '']],
      ['자주 쓰는 표현', card.phrases || []],
      ['제목', titleChips(card)],
    ].map(([name, chips]) => [name, chips.filter(Boolean)]);
  }
  // 제목 습관 칩 (2026-12-02 저녁). 대가를 받지 않았다는 끝맺음(내돈내산 등)은 모아도 협찬 글에는 안 쓴다고 같이 적어요
  function titleChips(card) {
    const t = card.title;
    if (!t) return [];
    const often = v => (v || 0) >= 0.5;
    const got = [t.length ? `길이 ${t.length.min === t.length.max ? '' : `${t.length.min}~`}${t.length.max}자` : '',
      often(t.bracket) ? `대괄호 [ ]로 시작${(t.bracket_kinds || []).length ? ` (${t.bracket_kinds.join('·')})` : ''}` : '',
      (t.order || []).length ? `차례 ${t.order.join(' → ')}` : '',
      t.keywords ? `키워드 ${t.keywords}개 이어 붙임` : '', often(t.keyword_front) ? '키워드를 앞에' : '',
      often(t.paren_end) ? '끝에 괄호' : '', often(t.exclaim) ? '느낌표' : '', often(t.question) ? '물음표' : '',
      ...t.separators.map(s => `구분 기호 ${s}`),
      ...t.tails.map(w => (/내\s*돈\s*내\s*산/.test(w) ? `끝맺음 "${w}" (협찬 글에는 안 써요)` : `끝맺음 "${w}"`)), t.emoji >= 0.5 ? '이모지 씀' : ''].filter(Boolean);
    return got;
  }
  // 고른 카드 한 장 (2026-12-16 시안 07): 갈래마다 한 줄, 못 찾은 갈래는 숨기고 이름만 아래에 적어요
  // 확장 패널은 접힌 채로 시작하고, 목록에서 카드를 고르면 펴져요 (2026-12-16)
  function cardView(card, name, drops, web) {
    const all = groups(Style.clean(card)), none = all.filter(([, chips]) => !chips.length).map(([n]) => n);
    const title = h('h2', { class: 'd-h2 d-voice-name', id: 'voice-card-title', text: name }), box = h(web ? 'section' : 'details', { class: 'd-card voice-card', id: 'voice-card', 'aria-labelledby': 'voice-card-title' },
      web ? h('div', { class: 'd-card-top' }, title, drops) : [h('summary', {}, title), drops],
      h('dl', { class: 'd-traits' }, all.filter(([, chips]) => chips.length).map(([n, chips]) => h('div', { class: 'd-trait' }, h('dt', { text: n }),
        h('dd', {}, chips.map(text => h('span', { class: 'd-chip', text })))))),
      none.length ? h('p', { class: 'd-meta d-none', text: `찾지 못한 습관(${none.join(', ')})은 숨겼어요. 글을 더 넣으면 채워져요.` }) : null);
    if (!web) { box.open = opened; box.addEventListener('toggle', () => { if (box.isConnected) opened = box.open; }); }
    return box;
  }
  // 웹은 말투 카드 쪽 전체(web.js), 확장 패널은 접는 칸이에요
  function view() {
    const web = typeof PromPatchWeb === 'object', now = box.value.find(x => x.id === sel), say = x => (x.at ? `${Calendar.say(x.at)} 카드` : '전에 만든 카드');
    if (!now) sel = '';
    const pick = (id, name, n) => h('button', { type: 'button', class: `d-pick${sel === id ? ' d-on' : ''}`, 'aria-current': sel === id ? 'true' : null, 'data-voice': id || 'all',
      onclick: () => { sel = id; opened = true; redraw(); const b = document.querySelector(`#voice [data-voice="${id || 'all'}"]`); if (b) b.focus({ preventScroll: true }); } }, h('b', { text: name }), h('span', { class: 'd-meta', text: `글 ${n}편에서 읽었어요` }));
    const mineOnly = () => h('p', { class: 'd-meta', id: 'voice-mine', text: '내 글이 아니면 지워 주세요.' });      // 웹은 지우기 단추 아래, 확장 패널은 목록 아래
    const body = [
      box.value.length ? h('div', { class: 'd-cols d-cols-voice' },
        h('nav', { class: 'd-card d-picks', id: 'voice-list', 'aria-label': '카드 목록' },
          pick('', '합친 카드', box.value.length), web ? null : h('p', { class: 'd-meta d-pick-count', text: `내 말투 카드 ${box.value.length}장` }), box.value.map(x => pick(x.id, say(x), 1)), web ? null : mineOnly()),
        now ? cardView(now.card, say(now), h('div', { class: 'd-voice-drop' }, button('카드 지우기', 'd-btn d-sec d-sm', () => drop(now.id), { 'data-voice-drop': now.id, 'aria-label': `${say(now)} 지우기` }), web ? mineOnly() : null), web) : cardView(merged, '합친 카드', null, web))
        : h('p', { class: 'd-card d-lead d-voice-empty', id: 'voice-empty', text: '아직 쌓인 카드가 없어요.' }),
      h('div', { class: 'd-voice-notes' },
        TABS ? button('내 말투로 등록', 'd-btn d-sec d-sm', readHere, { id: 'voice-read', disabled: !here.can }) : null,
        TABS ? h('p', { class: 'd-meta', id: 'voice-here', text: here.why }) : null,
        h('p', { class: 'd-meta', id: 'voice-note', role: 'status', text: note }))];
    return web ? h('div', { class: 'voice', id: 'voice' }, body)
      : h('details', { class: 'fold voice', id: 'voice' }, h('summary', { text: box.value.length ? `내 말투 카드 ${box.value.length}장` : '내 말투 카드' }), body);
  }

  // 다른 탭으로 가거나 주소가 바뀌면 버튼을 다시 켜고 꺼요. 탭의 주소만 봐요 (페이지는 누를 때만 읽어요)
  if (TABS) {
    chrome.tabs.onActivated.addListener(() => { refresh(); });
    chrome.tabs.onUpdated.addListener((id, change) => { if (change.url || change.status === 'complete') refresh(); });
  }

  return { load, stack, drop, rememberMe, view, get: () => merged, list: () => box.value.slice() };
})();
