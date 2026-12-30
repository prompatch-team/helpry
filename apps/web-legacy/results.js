// 결과를 보여 주는 부분. 점검 결과(contracts/check-result 0.5)와 원고를 "교정지"로 그려요.
// 원고 글 위에 빨간 표시를 붙이고, 옆 여백에 짧은 메모를 달아요.
//
// - 상태(S)와 서버(Api)를 몰라요. 받은 결과와 원고만 그려요. 그래서 나중에 크롬 확장의 옆 패널로 옮길 때
//   이 파일을 그대로 쓸 수 있어요.

// 서버가 내는 글 설계의 판 (packages/reader VERSION과 같이 올려요). 기기에 둔 다른 판 추천은 쓰지 않고 다시 받아요 (app.js openSaved. 2026-12-11: 옛 추천의 제목 잠금이 남았어요)
const READER_VERSION = '0.6';
// - 글은 글자(textContent)로만 넣어요. 서식(HTML)으로 넣지 않고, 사진을 불러오지 않아요.
'use strict';

// 화면에 넣을 것만 남겨요: 겹친 목록은 펴고, 없는 값(null, false)은 빼요. 이걸 거치지 않으면 "false"가 글자로 찍혀요.
const tidy = (...items) => items.flat(Infinity).filter(k => k != null && k !== false);
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...tidy(kids));
  return e;
};
const button = (label, cls, onclick, attrs = {}) => h('button', { type: 'button', class: cls, text: label, onclick, ...attrs });

// 기다리는 동안의 로딩 (2026-12-16 시안 2): 도는 표시, 진행 막대, 단계. AI를 부르는 곳이 모두 같이 써요.
// 단계는 시간에 따라 하나씩 나아가고 마지막(또는 to가 정한) 단계에서 기다려요. 끝은 여기서 정하지 않아요: 서버 답이 왔을 때 부른 쪽이 화면을 바꿔요.
// 노드는 한 번 만들고 class와 폭만 바꿔요 (화면을 다시 그려도 이어져요). 움직임 줄이기 설정이면 design.css가 움직임을 꺼요
const LOAD_FILL = { 3: [18, 52, 84], 4: [12, 38, 64, 88] };
const LOAD_WAIT = '창을 닫지 말고 잠시만 기다려 주세요.';
function loading({ id, title, note = LOAD_WAIT, steps, every = 5000, small = false, tag = 'h2' }) {
  const fill = h('i'), rows = steps.map(name => h('li', {}, h('span', { class: 'd-m', 'aria-hidden': 'true' }), name));
  const bar = h('div', { class: 'd-load-bar', role: 'progressbar', 'aria-labelledby': id, 'aria-valuemin': '0', 'aria-valuemax': '100' }, fill);
  const node = h('div', { class: `d-load${small ? ' d-load-s' : ''}` },
    h('div', { class: 'd-load-top' }, h('span', { class: 'd-spin', 'aria-hidden': 'true' }),
      h('div', { role: 'status' }, h(tag, { class: 'd-load-t', id, tabindex: '-1', text: title }), small ? null : h('p', { class: 'd-meta', text: note }))),
    bar, h('ol', { class: 'd-lsteps' }, rows));
  let at = 0, last = steps.length - 1, timer = 0;
  const draw = () => {
    const pct = LOAD_FILL[steps.length][at];
    fill.style.width = `${pct}%`;
    bar.setAttribute('aria-valuenow', String(pct));
    bar.setAttribute('aria-valuetext', steps[at]);
    rows.forEach((li, i) => { li.className = i < at ? 'done' : i === at ? 'now' : ''; if (i === at) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); });
  };
  const tick = () => { clearTimeout(timer); if (at < last) timer = setTimeout(() => { at += 1; draw(); tick(); }, every); };
  draw();
  tick();
  return { node, stop: () => clearTimeout(timer),
    // 여기부터(from) 여기까지(to)만 시간으로 나아가요: 앞의 요청이 끝났을 때 불러요
    to(from, until) { at = Math.max(at, from); last = until; draw(); tick(); } };
}
// 화면을 그릴 때 쓰는 로딩: 같은 이름이면 다시 그려도 쓰던 것을 이어서 써요. 화면에서 빠진 것은 sweepLoads가 멈추고 버려요 (app.js의 render)
const LOADS = {};
const loadNode = (name, make) => (LOADS[name] = LOADS[name] || loading(make)).node;
function sweepLoads() {
  for (const [name, load] of Object.entries(LOADS)) if (!load.node.isConnected) { load.stop(); delete LOADS[name]; }
}

// 가운데 뜨는 확인 창 하나 (2026-12-05). 할 일 고르기, 세부 항목 점검 동의, 제품 이름, AI 금지 경고, 금지 아닌 캠페인 확인이 같이 써요.
// 브라우저의 <dialog>와 showModal()이라 배경이 어두워지고, Tab은 창 안에서만 돌고, Esc는 취소예요. Enter는 확인이에요.
// 화면을 다시 그려도(#main을 바꿔도) 살아 있게 body에 붙여요. 한 번에 하나만 떠요 (over면 앞의 창 위에 떠요. 취소하면 앞의 창으로 돌아가요). 닫히면 연 단추로 초점을 돌려줘요 (id로 다시 찾아요).
// 글은 모두 h()의 text(textContent)로만 넣어요. 가이드 문장도 마찬가지예요.
// ok: { label, id, on() 누를 수 있는지, onOk() false를 돌려주면 창을 그대로 둬요 }, choices: [{ id, label, off, why }],
// cancel: 단추 이름 (null이면 취소 단추도 Esc도 없어요). 돌려주는 값: 확인이면 true, 고른 것이면 그 id, 취소면 false
// foot: false면 아래 단추 줄을 두지 않아요 (body가 제 단추를 가질 때. draft.js의 질문 창). onOpen(닫기)로 닫는 함수를 받아요
function modal({ id, title, lines = [], body = [], ok = null, choices = [], cancel = '취소', cancelId = null, opener = null, foot = true, onOpen = null, over = false }) {
  const open = !over && document.querySelector('dialog.modal');
  if (open) open.dispatchEvent(new Event('close'));         // 앞의 창은 취소로 닫아요
  const back = opener || (document.activeElement && document.activeElement.id) || '';
  return new Promise(resolve => {
    let value = false, ended = false;
    // 닫기: 단추로 닫으면 바로 정리해요 (close 이벤트는 늦게 올 수 있어요). Esc로 닫히면 close 이벤트에서 정리해요
    const end = () => {
      if (ended) return;
      ended = true;
      if (dlg.open) dlg.close();
      dlg.remove();
      const el = back && document.getElementById(back);
      if (el && (over || !document.querySelector('dialog.modal[open]'))) el.focus({ preventScroll: true });
      resolve(value);
    };
    const finish = v => { value = v; end(); };
    const sync = () => { if (okBtn) okBtn.disabled = !!ok.on && !ok.on(); };
    const okBtn = ok ? button(ok.label, 'primary', async () => {
      okBtn.disabled = true;
      const keep = ok.onOk ? await ok.onOk() : true;
      if (keep === false) return sync();
      finish(true);
    }, { id: ok.id }) : null;
    const dlg = h('dialog', { class: 'modal', id, 'aria-labelledby': `${id}-title` },
      h('div', { class: 'd-dlg-top' }, h('div', {}, h('h2', { class: 'd-ttl', id: `${id}-title`, text: title }),
        lines.filter(Boolean).map(text => h('p', { class: 'd-lead', text }))),
      cancel ? button('', 'd-dlg-x', () => finish(false), { 'aria-label': '닫기' }) : null),
      body,
      choices.length ? h('div', { class: 'modal-choices' }, choices.map(c => h('div', { class: 'modal-choice-row' },
        button(c.label, 'quiet modal-choice', () => finish(c.id), { id: c.id, disabled: !!c.off, 'aria-describedby': c.why ? `${c.id}-why` : null }),
        c.why ? h('p', { class: 'hint', id: `${c.id}-why`, text: c.why }) : null))) : null,
      foot && (okBtn || cancel) ? h('div', { class: 'modal-row' },
        cancel ? button(cancel, 'quiet', () => finish(false), { id: cancelId || `${id}-cancel` }) : null, okBtn) : null);
    dlg.addEventListener('input', sync);
    dlg.addEventListener('change', sync);
    dlg.addEventListener('cancel', e => { if (!cancel) e.preventDefault(); });
    dlg.addEventListener('keydown', e => {
      if (e.key !== 'Enter' || e.isComposing || !okBtn || ['TEXTAREA', 'BUTTON', 'A', 'SUMMARY'].includes(e.target.tagName)) return;
      e.preventDefault();
      if (!okBtn.disabled) okBtn.click();
    });
    dlg.addEventListener('close', end);
    document.body.append(dlg);
    sync();
    if (onOpen) onOpen(finish);
    dlg.showModal();
    const first = [dlg.querySelector('input:not([type="checkbox"]):not(:disabled)'), dlg.querySelector('.modal-choice:not(:disabled)'),
      okBtn && !okBtn.disabled ? okBtn : null, dlg.querySelector('input:not(:disabled)'), dlg.querySelector('.modal-row .quiet')].find(Boolean);
    if (first) first.focus();
  });
}

// 화면 글자: 개발 용어(missing, hold) 대신 쉬운 말
const STATUS = { missing: '고칠 것', hold: '직접 확인할 것', kept: '문제없음' };
const MARK_LINES = new Set(Object.values(MARK));
const keyOf = (kind, r) => `${kind}:${kind === 'condition' ? r.condition_id : r.rule_id}`;
// 이름표들은 한 줄에 나란히 (없으면 줄도 없어요)
const tagRow = (...tags) => { const list = tidy(tags); return list.length ? h('span', { class: 'tags' }, list) : null; };
// 묶음 (2026-12-13 카티 결정): 서버가 항목마다 준 값(group)으로만 나눠요. 문장 속 글자로 나누지 않아요.
// fix 고칠 것, photo 사진에서 확인할 것, look 직접 확인할 것, advice 조언, kept 잘 지킨 것. 기기에 남은 옛 결과에는 없어서 상태로 봐요
const groupOf = r => r.group || (r.status === 'missing' ? 'fix' : r.status === 'kept' ? 'kept' : 'look');
// 문제없는 항목의 머리 둘 (2026-12-18 카티 결정: "통과" 탭을 없애고 결과 맨 아래에 접어 둬요).
// 바로 셀 수 있는 조건이 없는 가이드(none)면 가이드 조건 자리에 그 까닭을 한 줄로 알려요
const KEPT_HEADS = [['condition', '가이드 조건'], ['principle', '기본 점검']];
const NO_COUNTED = '이 가이드는 글자 수·키워드처럼 바로 셀 수 있는 조건이 없어요. 가이드 항목은 \'직접 확인할 것\'과 \'사진에서 확인\'에서 확인해 주세요.';
const keptRows = (entries, row, none) => KEPT_HEADS.flatMap(([kind, name]) => {
  const mine = entries.filter(e => e.kind === kind);
  if (!mine.length && kind === 'condition' && none) return [h('li', { class: 'kept-head', 'data-head': kind }, h('h3', { text: name })), h('li', { class: 'row plain', id: 'kept-none' }, h('span', { class: 'line', text: NO_COUNTED }))];
  return mine.length ? [h('li', { class: 'kept-head', 'data-head': kind }, h('h3', { text: name })), ...mine.map(row)] : [];
});

// 같은 말을 하는 항목끼리 묶어요. 차례는 처음 나온 대로. 점검 결과와 초안 결과의 "직접 확인할 것"이 같이 써요. entries: [{ r }]
const noteOf = r => String(r.note || r.label || '');
function sameNote(entries) {
  const lists = new Map();
  for (const e of entries) { const k = noteOf(e.r); if (!lists.has(k)) lists.set(k, []); lists.get(k).push(e); }
  return [...lists.values()];
}

// 번호표 (2026-12-06 카티 결정): 글과 카드 양쪽에 같은 번호를 붙이고, 누르면 서로의 자리로 가서 한 번 반짝여요.
// 이 화면 안의 글에서만 움직여요. 확장에서도 패널 안의 글만이고, 네이버 글쓰기 화면은 움직이지도 고치지도 않아요
const numBadge = n => h('button', { type: 'button', class: 'n', 'data-n': String(n), 'aria-label': `고칠 것 ${n}번 카드 보기`, text: String(n) });
const calmNow = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
// 그 자리로 가서 한 번 반짝이고 초점을 옮겨요 (움직임을 줄인 설정이면 테두리만. style.css의 .flash)
function flashAt(el, focus = el) {
  if (!el) return;
  document.querySelectorAll('.flash').forEach(x => x.classList.remove('flash'));
  el.scrollIntoView({ block: 'center', behavior: calmNow() ? 'auto' : 'smooth' });
  el.classList.add('flash');
  focus.focus({ preventScroll: true });
}
// 묶음 칩 (2026-12-07 카티 결정): 요약 숫자가 칩이고, 칩을 누르면 그 묶음만 보여요. 묶음은 모두 화면에 있고 고르지 않은 것은 hidden이에요.
// GROUP: 화면마다 지금 고른 묶음 (늦게 온 응답으로 다시 그려도 그대로예요). chips: [{ id, label, cls }]. 없는 묶음을 골라 뒀으면 첫 칩으로 돌아가요
const GROUP = { result: 'fix', draft: '' };
const groupNow = (view, chips) => (chips.some(c => c.id === GROUP[view]) ? GROUP[view] : (GROUP[view] = chips[0] ? chips[0].id : ''));
// 탭에서 화살표를 누르면 옆 탭으로 초점이 가요 (고르는 것은 Enter나 Space)
function tabKeys(e) {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key], tabs = [...e.currentTarget.children], at = tabs.indexOf(e.target);
  if (!step || at < 0) return;
  e.preventDefault();
  tabs[(at + step + tabs.length) % tabs.length].focus();
}
function groupChips(view, label, chips) {
  const now = groupNow(view, chips);
  return h('div', { class: 'group-chips', id: `${view}-groups`, role: 'tablist', 'aria-label': label, onkeydown: tabKeys }, chips.map(c =>
    h('button', { type: 'button', role: 'tab', id: `tab-${c.id}`, class: `d-tab group-chip${c.cls ? ` ${c.cls}` : ''}`, 'data-group': c.id, 'aria-selected': String(c.id === now),
      'aria-controls': `group-${c.id}`, onclick: () => showGroup(view, c.id) }, c.label)));
}
const groupPanel = (view, name, ...kids) => h('div', { class: 'group-panel', id: `group-${name}`, role: 'tabpanel', 'aria-labelledby': `tab-${name}`, 'data-panel': name, hidden: GROUP[view] !== name }, kids);
// 화면을 다시 그리지 않고 hidden과 칩의 눌림만 바꿔요 (펼쳐 둔 카드가 그대로 있어요)
function showGroup(view, name) {
  GROUP[view] = name;
  for (const p of document.querySelectorAll('#side [data-panel]')) p.hidden = p.dataset.panel !== name;
  for (const b of document.querySelectorAll(`#${view}-groups .group-chip`)) b.setAttribute('aria-selected', String(b.dataset.group === name));
  // 고른 묶음의 머리가 화면 밖이나 아래 막대 밑이면 보이는 자리로 가요 (이미 보이면 움직이지 않아요)
  // 머리: 묶음의 첫 칸. 첫 칸이 긴 목록(section)이면 그 제목만 봐요 (목록 전체를 맞추면 칩이 화면 밖으로 밀려요)
  const panel = document.querySelector(`#side [data-panel="${name}"]`), first = panel && panel.firstElementChild;
  const title = first && first.matches('section') && first.querySelector('h2, h3');
  const head = title && title.getClientRects().length ? title : first || panel;
  // 멀리 있으면(좁은 초안 화면: 칩은 초안 위, 묶음은 초안 아래) 묶음의 머리를 화면 위쪽에 맞춰요
  const box = head && head.getBoundingClientRect();
  if (head) head.scrollIntoView({ block: box.top > innerHeight || box.bottom < 0 ? 'start' : 'nearest' });
}
// 가려진 묶음 안의 자리로 가기 전에 그 묶음을 먼저 보여 주고, 접힌 칸을 펴요 (글의 번호표, 아래 띠의 "목록", 초안의 번호표가 같이 써요)
function reveal(el) {
  const panel = el.closest('[data-panel]'), chips = panel && panel.hidden && document.querySelector('#main .group-chips');
  if (chips) showGroup(chips.id.replace(/-groups$/, ''), panel.dataset.panel);
  for (let d = el.parentElement.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
}
let stayPut = false;      // 글의 번호표나 아래 띠에서 카드로 갈 때는 글을 다시 움직이지 않아요
// 카드로 가요: 접힌 칸을 펴고 그 카드를 골라요. choose가 false면 고르지 않고 자리만 옮겨요 (아래 띠의 "목록", #345)
function showCard(li, choose = true) {
  if (!li) return;
  reveal(li);
  const pick = li.querySelector('button.pick');
   if (choose && pick && !li.classList.contains('on')) { stayPut = true; pick.click(); }
  li.scrollIntoView({ block: 'nearest', behavior: calmNow() ? 'auto' : 'smooth' });
  const head = li.querySelector('button');
  if (head) head.focus({ preventScroll: true });
}
// 글의 번호표를 눌렀을 때 (proofSheet의 onclick)
function badgeClick(e) {
  const b = e.target.closest('button.n');
  if (b) showCard(document.querySelector(`#side [data-n="${b.dataset.n}"]`));
}

// 글을 코드 포인트로 잘라, 표시(mark)와 메모 번호표와 사진 자리 줄을 글자 노드로 만들어요.
// layers: [{ spans, cls, n }] — n이 있으면 그 표시의 자리마다 번호표를 붙여요 (2026-12-06. 전에는 첫 자리에만 작은 숫자).
function paint(text, field, layers) {
  const chars = Array.from(text);
  const ranges = [];
  if (field === 'body') {
    let pos = 0;
    for (const line of text.split('\n')) {
      const n = Array.from(line).length;
      if (MARK_LINES.has(line.trim())) ranges.push({ start: pos, end: pos + n, cls: 'media' });
      pos += n + 1;
    }
  }
  for (const layer of layers) {
    const mine = layer.spans.filter(s => (s.field || 'body') === field);
    mine.forEach(s => ranges.push({ start: Math.max(0, s.start), end: Math.min(chars.length, s.end), cls: layer.cls,
      n: layer.n }));
  }
  const cuts = [...new Set([0, chars.length, ...ranges.flatMap(r => [r.start, r.end])])].sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < cuts.length - 1; i++) {
    const a = cuts[i], b = cuts[i + 1], piece = chars.slice(a, b).join('');
    for (const r of ranges) {
      if (r.n && r.start === a) out.push(numBadge(r.n));
    }
    const cover = ranges.filter(r => r.start <= a && b <= r.end);
    if (!cover.length) out.push(piece);
    else if (cover.some(r => r.cls === 'media')) out.push(h('span', { class: 'media', text: piece }));
    else out.push(h('mark', { class: [...new Set(cover.map(r => r.cls))].join(' '), text: piece }));
  }
  return out;
}

// 교정지 한 장: 제목 줄과 본문. notes는 고칠 곳 메모(번호와 위치), picked는 고른 항목(그 자리를 더 진하게).
// tips는 펼쳐 둔 "도움이 될 팁"이에요. 번호 없이 차분한 색(m-tip)으로만 표시해요.
const isExamples = r => r.rule_id === 'p9';      // 남은 예시 문장
// 고칠 것은 곳으로 세요: 카드는 한 장이어도 남은 예시 문장은 문장마다 한 곳이에요 (2026-12-19 카티 결정). 제목·탭·목록·내 캠페인이 같이 써요
const fixSpots = list => list.reduce((n, r) => n + (isExamples(r) ? r.draft_spans.length : 1), 0);
// request가 null이면 다시 연 지난 결과예요: 내 글은 저장하지 않아서 글 자리에 안내만 둬요 (2026-12-18)
const POST_GONE = '내 글은 저장하지 않아요. 글을 다시 점검하면 고칠 자리를 여기에 표시해 드려요.';
function proofSheet(request, notes, picked, tips = []) {
  if (!request) return h('article', { class: 'sheet', id: 'manuscript', 'aria-label': '내 글' }, h('p', { class: 'd-meta d-mine', text: '내 글' }), h('p', { class: 'd-lead', id: 'post-gone', text: POST_GONE }));
  const layers = notes.map(({ r, n }) => ({ spans: r.draft_spans, cls: isExamples(r) ? 'm-ex' : 'm-miss', n }));
  tips.forEach((t, i) => layers.push({ spans: t.draft_spans, cls: `m-tip tip-${i}` }));
  if (picked) layers.push({ spans: picked.draft_spans, cls: `on m-${picked.status}` });
  return h('article', { class: 'sheet', id: 'manuscript', 'aria-label': '내 글', onclick: badgeClick },
    h('p', { class: 'd-meta d-mine', text: '내 글' }),
    h('h2', { class: 'ms-title', id: 'ms-title' },
      request.title ? paint(request.title, 'title', layers) : h('span', { class: 'unknown', text: '제목을 몰라요' })),
    h('div', { class: 'manuscript', id: 'ms-body' }, paint(request.draft_text, 'body', layers)));
}

// 카드 한 장: 항목 이름과 한 줄. 누르면 글의 그 자리로 가요 (2026-12-13 카티 결정. 전에는 펼치면 "글에서 보기"·"가이드에서 보기"·"자세히"가 있었어요).
// 글에 자리가 없는 항목은 누를 것이 없어요. n: 고칠 것의 번호 (글에 자리가 있으면 글에도 같은 번호가 있어요), tips: 이 항목에 붙는 팁 목록,
// plain: 같은 말을 묶은 칸 안이라 한 줄을 다시 쓰지 않아요, quote: 코드가 확인하지 못한 항목의 가이드 문장
// 한 줄을 제목·설명·목록으로 나눠요 (2026-12-16): 첫 문장이 제목, "(지금 N · 가이드 M)"과 나머지 문장이 설명, 따옴표나 #으로 나열한 말은 작은 글씨예요.
// 글자는 서버가 준 그대로 자리만 나눠요. 제목 안에 나열한 말이 있으면 개수로 바꾸고 아래에 적어요. → { say, more: [설명], list: [나열] }
const LISTED = /"[^"]*"|#[^\s,]+/g;
function sayParts(note) {
  const more = [], list = [];
  let text = String(note || '').replace(/\s*\((지금 [^()]*|가이드 [^()]*)\)/g, (_, x) => { more.push(x); return ''; });
  const held = [];                                   // 따옴표 안의 마침표에서는 나누지 않아요
  text = text.replace(/"[^"]*"/g, q => `\u0001${held.push(q) - 1}\u0002`);
  const back = s => s.replace(/\u0001(\d+)\u0002/g, (_, i) => held[i]);
  const [first, ...rest] = text.split(/\.\s+(?=\S)/).map(back);
  for (const s of rest) (/["#]/.test(s) && !s.replace(/"[^"]*"/g, '').includes('주세요') ? list : more).push(s);      // 할 일은 작은 글씨로 내리지 않아요
  let say = first;
  // 묶은 미션을 AI가 본 결과는 몇 개가 남았는지까지 굵은 줄이에요 (2026-12-18): "빠진 것 같아요 · 미션 4개 중 2개를 못 찾았어요"
  if (/ 것 같아요$/.test(first) && /^(미션 \d+개|내 글에서 못 찾았어요)/.test(more[0] || '')) {
    const [count, ...left] = more.shift().split(': ');
    say = `${first} · ${count}`;
    if (left.length) list.push(left.join(': '));
  }
  const tail = /^([^"#]*요): (.+)$/.exec(say);      // "쓰면 안 되는 말을 빼 주세요: "가" 2곳, "나" 1곳"
  if (tail) { say = tail[1]; list.unshift(tail[2]); }
  say = say.replace(/("[^"]*"(?:, "[^"]*")+)([이가을를]?)/, (_, all, josa) => { list.unshift(all); return `키워드 ${all.match(LISTED).length}개${josa && ('이가'.includes(josa) ? '가' : '를')}`; })
    .replace(/(#[^\s,]+(?:, #[^\s,]+)+) 태그/, (_, all) => { list.unshift(all); return `태그 ${all.match(LISTED).length}개`; })
    .replace(/^("[^"]{13,}") 문구를/, (_, q) => { list.unshift(q); return '정해진 문구를'; });
  return { say, more, list };
}
// 항목의 글 칸. 고칠 것은 설명이 있으면 항목 이름을 되풀이하지 않아요. 나머지 묶음은 이름이 있어야 무엇인지 알 수 있어서 늘 보여요
function sayNodes(note, label, named) {
  const { say, more, list } = sayParts(note), about = [named || !more.length ? label : '', ...more].filter(Boolean);
  const told = s => about.includes(label) && (s.match(LISTED) || [s]).every(x => label.includes(x));      // 항목 이름에 이미 있는 말은 되풀이하지 않아요
  return [h('strong', { class: 'say', text: say }), about.map(text => h('span', { class: 'label', text })), list.filter(s => !told(s)).map(text => h('span', { class: 'say-list', text }))];
}
function noteCard(kind, r, { n = null, onPick = null, changed = false, cls = 'note-card', hint = null, tips = null, plain = false, quote = '' } = {}) {
  const jump = onPick && r.draft_spans.length ? onPick : null;
  const toText = () => {
    const stay = stayPut;                                // showCard가 대신 누른 것이면 초점은 카드에 둬요
    jump();
    const b = !stay && n && document.querySelector(`#manuscript button.n[data-n="${n}"]`);
    if (b) b.focus({ preventScroll: true });
  };
  const inner = [n ? h('span', { class: 'num', text: String(n), title: `고칠 것 ${n}번` }) : isExamples(r) ? h('span', { class: 'num', 'aria-hidden': 'true', text: '·' }) : null,
  h('span', { class: 'card-text' },
    plain ? h('span', { class: 'label', text: r.label }) : sayNodes(noteOf(r), r.label, r.status !== 'missing'),
    quote ? h('q', { class: 'guide-quote', text: quote }) : null,
    hint ? h('span', { class: 'count-note ai-hint', text: hint }) : null,
    tagRow(changed && h('span', { class: 'tag changed', text: '지난번과 달라졌어요' })))];
  return h('li', { class: `${cls} ${r.status}`, 'data-key': keyOf(kind, r), 'data-n': n ? String(n) : null },
    jump ? h('button', { type: 'button', class: 'card-main pick', 'aria-pressed': 'false', onclick: toText }, inner) : h('div', { class: 'card-main' }, inner),
    tips);
}

// 팁 한 줄 (점검 결과의 tips). 판정이 아니라서 고칠 것 개수에 넣지 않아요. 관련 항목 카드 바로 밑에 작게 붙여요.
// 틀은 글자로만 보여 주고 복사 단추를 두지 않아요. 문장은 블로거가 직접 써요. onShow(i): 내 글에 자리를 연한 색으로 표시
function tipItem(t, i, onShow) {
  return h('li', { class: 'tip', 'data-tip': t.tip_id },
    t.draft_spans.length ? button(t.note, 'tip-say pick-tip', () => onShow(i), { 'data-tip-show': t.tip_id }) : h('span', { class: 'tip-say', text: t.note }),
    (t.templates || []).length ? h('ul', { class: 'tip-frames', 'aria-label': '짧은 틀' }, t.templates.map(f => h('li', { text: f }))) : null);
}
// 조언 목록의 팁 한 장 (2026-12-15 카티 결정): 우리 숫자로 본 조언과 같은 카드 모양이에요. 전에는 다른 목록에 글자만 있어서 "긴 문단" 같은 줄이 따로 나온 것처럼 보였어요
function adviceItem(t, i, onShow, onApply) {
  const inner = h('span', { class: 'card-text' }, sayNodes(t.note, t.label, true));
  return h('li', { class: 'note-card look hold', 'data-tip': t.tip_id },
    t.draft_spans.length ? h('button', { type: 'button', class: 'card-main pick-tip', 'data-tip-show': t.tip_id, onclick: () => onShow(i) }, inner) : h('div', { class: 'card-main' }, inner),
    (t.templates || []).length ? h('ul', { class: 'tip-frames', 'aria-label': '짧은 틀' }, t.templates.map(f => h('li', { text: f }))) : null,
    suggestBox(t, onApply));
}

// 팁의 자리로 움직여요 (자리 표시를 켠 뒤)
function showTip(i) {
  const first = document.querySelector(`#manuscript mark.tip-${i}`);
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (first) first.scrollIntoView({ block: 'center', behavior: calm ? 'auto' : 'smooth' });
}

// 고른 항목을 표시하고 내 글에서 그 자리로 움직여요.
function markPicked(key) {
  for (const li of document.querySelectorAll('[data-key]')) {
    const on = li.dataset.key === key;
    li.classList.toggle('on', on);
    const pick = li.querySelector('button.pick');
    if (pick) pick.setAttribute('aria-pressed', String(on));
  }
  const stay = stayPut;
  stayPut = false;
  const first = document.querySelector('#manuscript mark.on');
  if (!first || stay) return;
  const calm = calmNow();
  const box = first.getBoundingClientRect();
  if (box.top < 80 || box.bottom > window.innerHeight - 40) first.scrollIntoView({ block: 'center', behavior: calm ? 'auto' : 'smooth' });
}

// 조언의 검색·클릭 카드 (tips의 group). 카드는 내 글에서 짚을 곳이 있을 때만 서버가 줘요. 판정이 아니라서 고칠 것 개수에 넣지 않아요
const isAdvice = t => t.group === 'search' || t.group === 'click';

// "이렇게 바꿔 볼 수도 있어요" (조언의 suggest). 자동으로 바꾸지 않고, 누를 때만 onApply(팁, 단추)
function suggestBox(t, onApply) {
  const s = t.suggest;
  if (!s || !s.text) return null;
  return h('div', { class: 'suggest', 'data-suggest': s.field },
    h('p', { class: 'hint', text: '이렇게 바꿔 볼 수도 있어요' }),
    h('p', { class: 'suggest-text', text: s.text }),
    onApply ? button('이 줄 넣기', 'quiet', e => onApply(t, e.currentTarget), { 'data-apply': t.tip_id || t.kind }) : null);
}

// 글 설계 카드 (독자 엔진, #155. 2026-12-13에 이름을 "글 설계" 하나로 맞췄어요): 결과의 "글 설계" 칸이에요. 서버의 스위치가 켜졌을 때만 생겨요.
// 판정이 아니라서 고칠 것에 넣지 않아요. 가이드가 정한 자리는 추천하지 않고 가이드대로 쓰라고만 해요. 모두 복사만 해요
// onReader: 누르면 추천을 받는 함수 (+ confirm 확인 창, got, copy). app.js의 aiReader가 만들어요
// 안에서 쓰는 이름(가설·성립·임시·못 세움·추정)은 화면에 쓰지 않아요 (#162, docs/plain-words.md)
// 출처 꼬리표(가이드·내 메모·짐작 등)와 가설 앞의 맞음 꼬리표는 어느 화면에서도 쓰지 않아요 (2026-12-10)
const LOCKED_SAY = { title: '가이드가 정한 제목이에요.', first_lines: '가이드가 정한 첫 문단이에요.', cover_photo: '가이드가 정한 사진이에요.' };
const READER_SLOTS = [['title', '제목'], ['first_lines', '미리보기 첫 두 줄'], ['cover_photo', '대표 사진']];
// 읽을 사람 한 줄 (2026-12-10): 상황(situation)은 사람 앞에 붙는 꾸밈말이에요 (packages/reader의 지시문과 가설 문장이 이렇게 이어요).
// 사람과 같은 낱말을 되풀이하면 꾸밈말을 빼요 (packages/reader와 같아요). 꾸밈말 꼴이 아니면(문장 끝꼴 등) "사람 (상황)"으로 둬요
// ponytail: 꾸밈말인지는 끝 글자 받침(ㄴ·ㄹ)만 봐요. "연말"처럼 ㄴ·ㄹ로 끝나는 이름씨도 앞에 붙어요
const whoWords = s => (String(s).match(/[가-힣A-Za-z0-9]{2,}/g) || []).map(w => (w.length > 2 ? w.replace(/(으로|에서|이랑|에게|까지|부터|은|는|이|가|을|를|의|에|도|와|과|로|랑)$/, '') : w));
function readerWho(x) {
  const who = String(x.who || '').trim(), sit = String(x.situation || '').trim().replace(/[.!?。]+$/, '');
  if (!sit || whoWords(sit).some(w => whoWords(who).includes(w))) return who;
  const c = sit.charCodeAt(sit.length - 1) - 0xAC00;
  return c >= 0 && c < 11172 && [4, 8].includes(c % 28) ? `${sit} ${who}` : `${who} (${sit})`;
}
// 미리보기를 복사할 때는 [예시] 표시를 빼요 (2026-12-10). 화면에서는 노란색 그대로예요
const previewCopy = lines => lines.map(x => x.text.replace(/\[예시\]\s*/g, '').trim()).join('\n');
// 추천 제목 셋 (2026-12-06 밤 카티 결정): 하나를 고르고 제목 칸에서 바로 고쳐요. 고르지 않으면 첫째예요.
// 고칠 자리(가이드에 없는 기간·횟수·숫자, 지어낸 느낌 말)는 예시 문장과 같은 노랑으로 표시하고 "실제와 다르면 고쳐 주세요"를 붙여요.
// 고칠 자리는 글귀로 들고 다녀요: 제목을 고쳐서 그 글귀가 없어지면 표시도 없어져요
const TITLE_FIX = '실제와 다르면 고쳐 주세요.';
const titleMarks = (text, marks) => [...new Set(marks || [])].filter(p => p && text.includes(p));
// 독자 엔진 결과의 추천 제목 → [{ text, marks: [글귀] }]. 가이드가 제목을 정했거나 옛 추천(0.2)이면 비어 있어요
const titlesOf = r => { const c = r && r.click; return c && c.title && !c.title.locked && Array.isArray(c.titles)
  ? c.titles.map(t => ({ text: t.text, marks: (t.marks || []).map(m => t.text.slice(m.start, m.end)) })) : []; };
// 질문형만 남아 추천 제목을 비웠을 때의 안내 (2026-12-17 카티 결정: 블로거가 직접 써요). 초안의 제목 칸에서만 보여 줘요. 추천이 있거나 가이드가 제목을 정했으면 비어 있어요
const titleAsk = r => { const t = r && r.click && r.click.title; return t && !t.locked && !t.text && !titlesOf(r).length ? t.note || '' : ''; };
function markedText(text, marks) {
  const spans = titleMarks(text, marks).map(p => [text.indexOf(p), p.length]).sort((a, b) => a[0] - b[0]);
  const out = [];
  let at = 0;
  for (const [i, n] of spans) {
    if (i < at) continue;
    if (i > at) out.push(text.slice(at, i));
    out.push(h('mark', { class: 'example', text: text.slice(i, i + n) }));
    at = i + n;
  }
  if (at < text.length) out.push(text.slice(at));
  return out;
}
// id: 칸 이름의 앞머리, titles: 고를 제목들(없으면 제목 칸만), now: { text, marks } 지금 제목,
// at: { change(text, marks, picked) 고르거나 고쳤을 때, copy(text, button, done) }
function titlePicker(id, titles, now, at) {
  let marks = now.marks || [];
  const input = h('input', { type: 'text', id: `${id}-text`, class: 'title-input', autocomplete: 'off', maxlength: '100', 'aria-describedby': `${id}-fix` });
  input.value = now.text;
  const fix = h('p', { class: 'hint title-fix', id: `${id}-fix` });
  const say = () => {
    const left = titleMarks(input.value, marks), parts = left.filter(p => p.length * 2 < input.value.trim().length);      // 제목이 거의 통째로 고칠 자리면 되풀이하지 않아요 (2026-12-19)
    fix.replaceChildren(...parts.flatMap(p => [h('mark', { class: 'example', text: p }), ' ']), left.length ? TITLE_FIX : '');
    fix.hidden = !left.length;
  };
  say();
  input.addEventListener('input', say);
  input.addEventListener('change', () => at.change(input.value.trim(), titleMarks(input.value, marks), false));
  const picks = titles.length ? h('fieldset', { class: 'title-picks', id: `${id}-picks` },
    h('legend', { class: 'd-h2', text: '추천 제목' }),
    titles.map((t, i) => {
      const radio = h('input', { type: 'radio', name: `${id}-pick`, id: `${id}-pick-${i}`, checked: t.text === now.text });
      radio.addEventListener('change', () => {
        input.value = t.text;
        marks = t.marks;
        say();
        at.change(t.text, t.marks, true);
        const again = document.getElementById(radio.id);      // 화면을 다시 그렸으면 고른 칸으로 초점을 되돌려요
        if (again && again !== radio) again.focus();
      });
      return h('label', { class: 'd-opt', for: radio.id }, radio, h('span', {}, markedText(t.text, t.marks)));
    })) : null;
  const size = h('p', { class: 'd-meta title-size', id: `${id}-size` });
  const count = () => { size.textContent = `제목 ${Array.from(input.value.trim()).length}자`; };
  count();
  input.addEventListener('input', count);
  if (picks) picks.addEventListener('change', count);
  return h('div', { class: 'title-pick', id: `${id}-pick` }, picks,
    h('div', { class: 'title-line' }, input, button('제목 복사', 'quiet', e => at.copy(input.value.trim(), e.currentTarget, '복사했어요'), { id: `${id}-copy` })),
    fix, size);
}
// 점검 결과의 추천 카드에서 고르거나 고친 제목 (그 추천 결과에만 붙여 둬요)
const TITLE_NOW = new WeakMap();
// 고르거나 고친 추천 제목을 코드로 다시 본 결과 (2026-12-07 카티 결정): 제목 칸 아래에만 보여 줘요.
// 블로거가 적은 제목과 내 글 점검 결과("고칠 것" 개수)는 바꾸지 않아요. 걸린 것이 없거나 아직 고르지 않았거나 못 받았으면 아무 줄도 없어요
const titleSeen = left => (left || []).map(i => h('p', { class: 'hint title-left', 'data-code': i.code, text: `${i.label}: ${i.note}` }));
// PromReader(독자 유형, 2026-12-05): 유형 이름과 축 이름은 서버가 보내요 (이름표는 서버 한 곳). 옛 추천(0.1)에는 없어서 그 줄 없이 그려요
// 결과 칸 맨 위 (2026-12-05 카티 결정): 네 글자와 쉬운 이름, 네 축의 이름으로 만든 한 줄. 누르면 축마다 까닭 한 줄씩 펼쳐요.
// 서버가 설명 한 줄을 따로 주지 않아서 한 줄은 받은 축 이름으로만 만들어요 (새 낱말을 짓지 않아요)
// 이름 다시 붙이기 (2026-12-06 카티 결정): 이 기기에 저장된 추천은 받을 때의 글자와 이름 그대로예요. 서버가 health 답에 같이 준 이름표(지금 이름)로,
// 축의 안쪽 값(axis·side)을 보고 네 글자·축 이름·유형 이름을 다시 붙여요. AI를 부르지 않고 저장된 것도 고치지 않아요.
// 이름표가 없거나(예시 모드, 서버에 못 닿음) 모르는 값이 하나라도 있으면 받은 그대로 둬요. 축마다 까닭 문장(say)은 받을 때의 문장 그대로예요
// names: 서버가 준 이름표 (app.js가 넘겨요. 이 파일은 서버를 몰라요)
function renamed(t, names) {
  if (!t || !names || !names.axes || !Array.isArray(t.axes)) return t;
  const now = a => { const x = names.axes[a.axis], s = x && x.sides && x.sides[a.side]; return s ? { title: x.title, letter: s.letter, label: s.label } : null; };
  const found = t.axes.map(now);
  const order = (names.order || []).map(k => t.axes.findIndex(a => a.axis === k));
  if (found.some(x => !x) || order.length !== t.axes.length || order.includes(-1)) return t;
  return { ...t, code: order.map(i => found[i].letter).join(''), name: (names.types || {})[order.map(i => t.axes[i].side).join('.')] || t.name,
    axes: t.axes.map((a, i) => ({ ...a, title: found[i].title, label: found[i].label })) };
}
// 캐릭터 그림 (2026-12-06 카티 결정): 이 서버에 둔 16장뿐이에요. 글자가 16가지 꼴일 때만 주소를 만들어요 (붙여 넣은 글의 그림 주소와 상관없어요).
// 꾸밈이라 대체 글은 비워요 (이름이 바로 옆에 글자로 있어요). 접힌 "글 설계" 줄에서는 읽을 사람이 대체 글이에요 (2026-12-19). 못 불러오면 그림 자리를 없애고 글자만 보여 줘요
const READER_CODE = /^[QT][GP][VM][JB]$/;
function readerFace(code, alt = '', size = '64') {
  if (!READER_CODE.test(String(code))) return null;
  const face = h('img', { class: 'reader-face', src: `assets/promreader/${code}.png`, alt, width: size, height: size, decoding: 'async' });
  face.addEventListener('error', () => face.remove());
  return face;
}
const typeLine = t => {
  const at = k => (t.axes.find(a => a.axis === k) || {}).label;
  return [at('read'), at('time'), at('value')].filter(Boolean).join(' · ') + (at('shape') ? ` · 글 구성: ${at('shape')}` : '');
};
// 유형 한 줄 (2026-12-13 카티 결정: 접지 않아요): 캐릭터, "이 글을 읽을 사람", 쉬운 이름, 네 기준 이름. 기준마다의 까닭과 네 글자 코드는 화면에 없어요
const readerType = t => h('div', { class: 'reader-strip', id: 'reader-strip' }, readerFace(t.code),
  h('span', { class: 'reader-strip-text' },
    h('small', { class: 'reader-kicker', text: '이 글을 읽을 사람' }),
    h('span', { class: 'reader-type', id: 'reader-type' }, h('strong', { text: t.name })),
    h('small', { class: 'reader-type-line', id: 'reader-type-line', text: typeLine(t) })));
// 가이드에 없어서 추천이 비워 둔 것 (2026-12-13): "직접 확인할 것"에 한 장으로 보여 줘요. 이름만 이어 붙여요 (옛 추천의 안내 문장은 빼요)
const eunNeun = w => { const c = String(w).charCodeAt(String(w).length - 1) - 0xAC00; return c < 0 || c >= 11172 ? '은(는)' : c % 28 ? '은' : '는'; };
function readerToCheck(r) {
  const list = ((r && r.to_check) || []).map(x => String(x).trim().replace(/[.!?。]+$/, '')).filter(x => x && !x.includes('○○'));
  return list.length ? { label: '가이드에 없는 정보', note: `${list.join(', ')}${eunNeun(list[list.length - 1])} 저희가 확인할 수 없어요. 직접 확인해 주세요` } : null;
}
// 띠의 네 칸 [{ id, name, line 한 줄, body 펼친 내용 }] (2026-12-15 카티 결정). 차례: 읽을 사람 → 고를 이유 → 제목·미리보기 → 글 차례. 내용이 없는 칸은 빼요.
// 독자 유형은 읽을 사람에, 대표 사진과 찍을 사진은 제목·미리보기에 있어요. 들어오는 검색어(path)는 화면에 보이지 않아요
// open: 초안 결과 화면이에요. 제목 고르기가 초안에 있어서 여기서는 지금 제목(titleNow)을 보기만 해요
// names: PromReader 이름표 (renamed). 저장된 옛 추천에 지금 이름을 다시 붙여요
function readerParts(r, { copy, open = false, names: namesOf = null, checkTitle = null, titleNow = null }) {
  const names = namesOf && namesOf();
  const lockedRow = (key, name) => h('li', { 'data-slot': key }, h('strong', { text: `${name}: ` }), LOCKED_SAY[key]);
  const slot = ([key, name]) => {
    const s = r.click[key];
    if (!s) return null;                                     // 옛 추천(0.1)에는 미리보기 첫 두 줄이 없어요
    if (key === 'first_lines') return previewRow(s, name);
    // 제목이 잠겼는지는 서버 값(click.title.locked, 점검기의 title_lock)만 봐요. 화면이 따로 판단하지 않아요 (2026-12-10)
    if (s.locked) return lockedRow(key, name);
    if (open && key === 'title') return nowTitle ? h('li', { 'data-slot': key }, h('strong', { text: `${name}: ` }), h('span', { 'data-title-now': '', text: nowTitle })) : null;
    const picks = key === 'title' ? titlesOf(r) : [];
    if (picks.length) {
      // 고르거나 고치면 그 제목만 코드로 다시 봐요 (2026-12-07. AI로 가지 않아요). 처음 보이는 첫째는 고른 것이 아니라서 보지 않아요.
      // 못 받았거나 그 사이 제목을 또 바꿨으면 그대로 둬요. 기다리는 동안 화면을 다시 그렸으면 새로 그린 칸에 적어요
      const now = TITLE_NOW.get(r.click) || picks[0];
      const seen = h('div', { class: 'title-seen', id: 'reader-title-seen', role: 'status' }, titleSeen(now.left));
      const change = async (text, marks) => {
        TITLE_NOW.set(r.click, { text, marks });
        titleInBar(text);
        seen.replaceChildren();
        const left = text && checkTitle ? await checkTitle(text) : null;
        const cur = TITLE_NOW.get(r.click);
        if (!left || cur.text !== text) return;
        TITLE_NOW.set(r.click, { ...cur, left });
        (document.getElementById('reader-title-seen') || seen).replaceChildren(...titleSeen(left));
      };
      return h('li', { 'data-slot': key }, h('label', { for: 'reader-title-text' }, h('strong', { text: `${name}` })), ' ',
        titlePicker('reader-title', picks, now, { copy, change }), seen);
    }
    if (!s.text) return null;
    const text = s.text.startsWith('[예시]') ? h('mark', { class: 'example' }, h('span', { class: 'example-prefix', text: '[예시]' }), s.text.slice('[예시]'.length)) : s.text;
    return h('li', { 'data-slot': key }, h('strong', { text: `${name}: ` }), text, ' ',
      open || key === 'cover_photo' ? null : button('복사하기', 'quiet', e => copy(s.text, e.currentTarget, '복사했어요'), { 'data-copy': key }),
      s.note ? h('p', { class: 'hint', text: s.note }) : null);
  };
  // 미리보기 첫 두 줄 (2026-12-05): 협찬 줄은 코드가 넣은 그대로, AI 줄은 [예시]면 노란색이에요. 복사는 두 줄 모두 ([예시] 표시는 빼요. 2026-12-10)
  const previewRow = (s, name) => {
    if (s.locked) return lockedRow('first_lines', name);
    const lines = s.lines;
    if (!lines.length) return null;
    return h('li', { 'data-slot': 'first_lines' }, h('strong', { text: `${name}:` }),
      lines.map(x => h('p', { class: 'reader-line', 'data-from': x.from }, x.text.startsWith('[예시]') ? h('mark', { class: 'example' }, h('span', { class: 'example-prefix', text: '[예시]' }), x.text.slice('[예시]'.length)) : x.text)),
      open ? null : button('복사하기', 'quiet', e => copy(previewCopy(lines), e.currentTarget, '복사했어요'), { 'data-copy': 'first_lines' }),
      s.note ? h('p', { class: 'hint', text: s.note }) : null);
  };
  const end = r.read_to_end;
  const t = renamed(r.promreader || null, names);
  // 지금 제목: 초안 화면은 초안의 제목, 점검 결과는 고르거나 고친 제목(없으면 첫째)이에요
  const own = TITLE_NOW.get(r.click) || titlesOf(r)[0], plain = s => String(s || '').replace(/^\[예시\]\s*/, '');
  const locked = !!(r.click.title && r.click.title.locked);
  const nowTitle = locked ? '' : (open && titleNow && titleNow()) || (own && own.text) || plain(r.click.title && r.click.title.text);
  const slots = READER_SLOTS.map(slot).filter(Boolean), shots = t ? t.shots : [], set = (t && t.order_locked) || end.locked;
  const firstLine = ((r.click.first_lines || {}).lines || []).find(x => x.from === 'guess');
  const order = end.order.map(x => x.part).join(' › ');
  const line = (text, attrs = {}) => h('span', { class: 'reader-tab-line', ...attrs, text });
  const body = {
    who: [t ? readerType(t) : null, r.readers.length ? h('ul', { class: 'reader-list', id: 'reader-who' },
      r.readers.map((x, i) => h('li', {}, h('strong', { text: i ? '함께 읽을 사람: ' : '가장 많이 읽을 사람: ' }), readerWho(x)))) : null],
    why: h('ul', { class: 'reader-list', id: 'reader-why' }, r.reasons.map(x => h('li', { text: x.text }))),
    click: [h('ul', { class: 'reader-list', id: 'reader-click' }, slots),
      shots.length ? [h('h3', { text: '찍을 사진' }), h('ul', { class: 'reader-list', id: 'reader-shots' }, shots.map(x => h('li', { text: `${x.scene} ${x.count}장` })))] : null],
    order: h('p', { class: 'reader-order', id: 'reader-order-line', text: set ? '가이드가 정한 차례예요.' : order }),
  };
  return [
    r.readers.length || t ? { id: 'who', name: '읽을 사람', line: line(r.readers.length ? readerWho(r.readers[0]) : t.name) } : null,
    r.reasons.length ? { id: 'why', name: '고를 이유', line: line(r.reasons[0].text) } : null,
    slots.length || shots.length ? { id: 'click', name: '제목과 미리보기', line: nowTitle ? line(titleUse(nowTitle, titlesOf(r)), { 'data-title-now': '' }) : line(locked ? LOCKED_SAY.title : firstLine ? plain(firstLine.text) : '펼쳐 보기') } : null,
    set || order ? { id: 'order', name: '글 차례', line: line(set ? '가이드가 정한 차례예요.' : orderLine(end.order.map(x => x.part)) || '펼쳐 보기') } : null,
  ].filter(Boolean).map(x => ({ ...x, body: body[x.id] }));
}
// 띠의 글 차례 (2026-12-16): 본문 소제목만 넷까지. 협찬 표시·사진·지도·태그 같은 자리와 앞뒤 정리 칸은 전체 차례에만 있어요 (이름은 packages/reader/promreader.py)
const NOT_HEAD = new Set(['협찬 표시', '협찬 문구', '가이드가 정한 첫 문단', '총평', '대표 사진', '위치 한 줄', '한눈에 정리', '정리', '동영상', '지도', '링크', '마무리 · 태그']);
function orderLine(parts) {
  const heads = parts.filter(p => !NOT_HEAD.has(p)), more = heads.length - 4;
  return heads.slice(0, 4).join(' › ') + (more > 0 ? ` 외 ${more}개` : '');
}
// 글 설계 띠 (2026-12-15 카티 결정. 전에는 오른쪽 칸의 "글 설계" 묶음): 점검 결과와 초안 화면의 맨 위에 네 칸을 한 줄씩 보여 줘요.
// 칸을 누르면 띠 아래에 그 칸의 내용이 펼쳐지고, 다시 누르면 접혀요. 한 번에 하나만 펴요. 화면을 다시 그려도 펴 둔 칸은 그대로예요
// "자세히 보기"는 네 칸을 모두 펴요('all'). 점검 결과에서는 띠가 한 줄로 접혀 있고(barOpen), 누르면 네 칸이 보여요 (2026-12-16)
let readerOpen = '', barOpen = false;
const partOpen = id => readerOpen === id || readerOpen === 'all';
function openReader(id) {
  readerOpen = id;
  for (const b of document.querySelectorAll('#reader-card .reader-tab')) b.setAttribute('aria-expanded', String(partOpen(b.dataset.part)));
  for (const p of document.querySelectorAll('#reader-card .reader-panel')) p.hidden = !partOpen(p.dataset.part);
  const more = document.getElementById('reader-more');
  if (more) more.textContent = id ? '접기' : '자세히 보기';
  const tab = id && document.querySelector(`#reader-card .reader-tab[data-part="${id}"]`);
  if (tab) tab.scrollIntoView({ block: 'nearest', inline: 'nearest' });      // 좁은 화면: 옆으로 밀려 있던 칸을 보이게 해요
}
// 제목을 고르거나 고치면 띠의 제목도 같이 바꿔요 (다시 그리지 않아서 초점이 그대로예요)
// 띠의 한 줄: 추천 제목을 쓰고 있으면 몇 번째인지, 고친 제목이면 그 제목이에요 (2026-12-16 시안)
// barPost: 점검 결과에서는 내 글의 제목이 추천 제목일 때만 "사용 중"이에요 (초안 화면은 null)
let barTitles = [], barPost = null;
const titleUse = (text, titles) => { const i = titles.findIndex(t => t.text === (barPost === null ? text : barPost)); return i < 0 ? text : `추천 제목 ${titles.length}개 중 ${i + 1}번 사용 중`; };
const titleInBar = text => { for (const el of document.querySelectorAll('#reader-card [data-title-now]')) el.textContent = el.closest('.reader-panel') ? text : titleUse(text, barTitles); };
function readerBar(onReader, more = null) {                // more: 머리 줄에 같이 둘 단추 (초안 화면의 "검색어 바꾸기")
  const done = onReader.got();
  barTitles = titlesOf(done);
  barPost = onReader.open ? null : onReader.postTitle();
  const bar = (...kids) => h('section', { class: 'd-card reader-card', id: 'reader-card', 'aria-label': '글 설계' }, kids);
  const ask = onReader.ask ? onReader.ask() : null;      // 업종을 골라야 하거나 업종이 바뀌었어요 (2026-12-30)
  if (ask) return bar(h('div', { class: 'd-kind' }, h('span', { id: 'reader-hint', role: 'status', text: ask.text }), ask.act), more);
  if (!done) {
    // 단추 없이 자동으로 받아요 (2026-12-06 밤 카티 결정). 받는 중이거나 못 받았을 때는 한 줄만 보여요. 아직 부르지 않았으면 띠가 없어요
    const at = onReader.state ? onReader.state() : null;
    return !at ? more : bar(at.state === 'busy' ? loadNode('reader', { id: 'reader-hint', title: at.text, small: true, tag: 'p', steps: ['가이드 살펴보기', '읽을 사람 고르기', '글 설계 정리하기'] })
      : h('p', { class: 'hint', id: 'reader-hint', role: 'status', text: at.text }), more);
  }
  // 점검 결과의 접힌 띠에는 "펼치기"가 이미 있어서 "자세히 보기"를 두지 않아요 (2026-12-19)
  const parts = readerParts(done, onReader), detail = onReader.open && parts.length ? button(readerOpen ? '접기' : '자세히 보기', 'd-small-link', () => openReader(readerOpen ? '' : 'all'), { id: 'reader-more' }) : null;
  const folds = !onReader.open && !!parts.length, inside = h('div', { id: 'reader-body', hidden: folds && !barOpen });
  // 접힌 한 줄: 읽을 사람과 고를 이유
  const sum = folds && h('span', { class: 'd-fold-sum', hidden: barOpen }, parts.filter(p => ['who', 'why'].includes(p.id)).map(p => h('span', {}, h('b', { text: p.name }), ` ${p.line.textContent}`)));
  // "글 설계" 왼쪽의 작은 캐릭터 (2026-12-19 카티 결정. 초안 화면에도 붙여요: 2026-12-21). 유형을 모르면 그림 없이 그대로예요
  const type = renamed(done.promreader || null, onReader.names && onReader.names());
  const face = type && readerFace(type.code, parts.find(p => p.id === 'who').line.textContent, '40');
  const fold = folds && h('button', { type: 'button', class: 'd-fold', id: 'reader-fold', 'aria-expanded': String(barOpen), 'aria-controls': 'reader-body', onclick: () => {
    barOpen = !barOpen;
    inside.hidden = !barOpen;
    sum.hidden = barOpen;
    fold.setAttribute('aria-expanded', String(barOpen));
    fold.lastChild.textContent = barOpen ? '접기' : '펼치기';
  } }, face, h('span', { class: 'd-h2', text: '글 설계' }), sum, h('span', { class: 'd-fold-go', text: barOpen ? '접기' : '펼치기' }));
  inside.append(h('div', { class: 'd-strip reader-tabs' }, parts.map(p => h('button', { type: 'button', class: 'd-plan reader-tab', 'data-part': p.id,
      'aria-expanded': String(partOpen(p.id)), 'aria-controls': `reader-panel-${p.id}`, onclick: () => openReader(readerOpen === p.id ? '' : p.id) },
      h('span', { class: 'reader-tab-name', text: p.name }), p.line))),
    ...parts.map(p => h('div', { class: 'reader-panel', id: `reader-panel-${p.id}`, 'data-part': p.id, hidden: !partOpen(p.id) }, h('p', { class: 'reader-panel-name', text: p.name }), p.body)));
  return bar(folds ? h('h2', { class: 'd-fold-h' }, fold) : h('div', { class: 'd-plan-top' }, face, h('h2', { class: 'd-h2', text: '글 설계' }), more, detail),
    folds && more ? h('div', { class: 'd-fold-acts' }, more) : null, inside);
}

// "더 많이 눌리게" 카드는 화면에서 숨겨요 (2026-12-05 카티 결정: 클릭률 서브 엔진으로 옮길 후보). 서버 카드는 그대로 둬요
const ADVICE_HIDDEN = ['click'];
