// 웹 화면의 틀 (2026-12-16 새 시안). 웹(index.html)만 이 파일을 불러와요. 크롬 확장 패널은 불러오지 않아요.
//
// - 처음 화면(랜딩, index.html)과 앱 화면(왼쪽 메뉴 + 본문)을 열고 닫아요. 본문은 app.js가 그리는 #main이에요.
// - 입력 화면(S.view === 'input')은 네 쪽이에요 (S.pane): list(내 캠페인) · guide(가이드 넣기) · post(글 붙여 넣기) · voice(말투 카드).
//   네 쪽을 모두 그려 두고 하나만 보여 줘요. 칸과 단추는 app.js가 만든 것을 받아서 자리만 잡고, 보관함 일은 vault.js에 맡겨요.
// - 모양은 design.css예요 (시안의 값 그대로). 그림 파일을 쓰지 않아요. 아이콘은 화면 안에 선으로 그려요.
// - 알림·프로필·로그인은 없어요. 서버로 보내는 코드와 저장소를 만지는 코드도 여기에 없어요.
'use strict';

const PromPatchWeb = (() => {
  let find = '';               // 내 캠페인의 찾는 말 (이 화면이 열려 있는 동안만)

  // 아이콘: 글자 색을 따라가는 선 그림
  const NS = 'http://www.w3.org/2000/svg';
  const ICONS = {
    search: [16, 'M2 7a5 5 0 1 0 10 0a5 5 0 1 0-10 0M11 11l3 3', 1.6],
    dots: [24, 'M6 12h.01M12 12h.01M18 12h.01', 3],
    paste: [24, 'M8 4h8a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2M9 4.5V3.5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v1M9 11h6M9 15h4', 1.6],
    out: [24, 'M12 4v11m-5-4 5 5 5-5M5 20h14', 1.8],
    into: [24, 'M12 16V5M7 9l5-5 5 5M5 20h14', 1.8],
    sheet: [26, 'M8 3.5h10a3 3 0 0 1 3 3v13a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3v-13a3 3 0 0 1 3-3M9 9h8M9 13h8M9 17h5', 1.8],
    trash: [24, 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6', 1.8],
  };
  function icon(name, size = 16) {
    const [box, d, width] = ICONS[name], svg = document.createElementNS(NS, 'svg'), path = document.createElementNS(NS, 'path');
    for (const [k, v] of Object.entries({ viewBox: `0 0 ${box} ${box}`, width: size, height: size, fill: 'none', stroke: 'currentColor', 'stroke-width': width,
      'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false', class: `ico ico-${name}` })) svg.setAttribute(k, v);
    path.setAttribute('d', d);
    svg.append(path);
    return svg;
  }
  // 2026-12-04 카티 결정: "데이터" 탭(파일로 내보내기·가져오기·모두 지우기)은 사이트에서 가려요. dataPage는 그대로 둬요.
  // 모두 지우기(vault.js의 files)는 사이트에서 가려요. vault.js와 menuOf는 그대로 둬요
  // 보관함의 파일 단추(vault.js가 만든 것)를 메뉴 모양으로: 아이콘을 붙여요. 하는 일은 그대로예요
  function menuOf(files) {
    for (const [id, name] of [['vault-export', 'out'], ['vault-import', 'into'], ['vault-clear', 'trash']]) {
      const b = files.querySelector(`#${id}`);
      if (b) { b.className = 'side-item'; b.prepend(icon(name, 20)); }
    }
    return files;
  }
  // "칸 비우기": 고른 캠페인을 내려놓고 가이드 칸과 내 글 칸(제목·본문·사진 수)을 비워요.
  function clearFields() {
    Object.assign(S, { draft: '', base: null, pasted: null, pasteInfo: null, info: null, scenario: null, extra: fresh() });
    if (typeof Draft === 'object') Draft.forget();
    S.pane = 'guide';
    forgetSaved(S.campaign);
    $('guide').focus();
  }
  // "사용 가이드": 첫 사용 안내를 다시 펼쳐요 (따로 만든 안내 쪽은 없어요). 사용 가이드를 가려서 지금은 부르는 곳이 없어요 (12/5 카티 결정: 코드는 남겨요)
  function openGuide() {
    S.onboarded = false;
    show('input', 'page-title');
    $('onboard').scrollIntoView({ block: 'center' });
  }

  // ── 화면 맨 위의 줄: 내 캠페인 / 캠페인 이름 · 마감까지 N일, 그리고 세 단계 ──
  // 캠페인 이름 (2026-12-11 결정): 넣어 둔 캠페인 이름 → 이름 칸에 적은 이름 → 가이드에서 찾은 이름(2026-12-19) → 가이드 첫 줄 차례예요
  const campName = (c, guide) => {
    const line = String(guide || '').split(/\r?\n/).map(s => s.trim()).find(s => s && !/^[-*#\s]+$/.test(s));
    return (c && c.name) || VAULT.typed() || foundName(guide) || (line || '').replace(/^#{1,6}\s*/, '').replace(/[\[\]]/g, '').trim() || '새 캠페인';
  };
  const picked = () => S.campaign && VAULT.get(S.campaign);
  // 아직 넣지 않은 캠페인에서 가이드나 이름 칸을 고치면 맨 위의 이름만 바꿔요 (화면을 다시 그리지 않아서 칸의 초점이 그대로예요).
  // vault.js의 이름 칸도 불러서 전역에 둬요 (확장 패널에는 이 줄이 없어서 이 함수도 없어요)
  const retitle = globalThis.retitle = (guide = S.guide) => {
    if (S.campaign) return;
    for (const el of document.querySelectorAll('[data-camp-name]')) el.textContent = campName(null, guide);
  };
  const NEAR = 3;              // 마감까지 이만큼 남으면 주황색으로 보여요 (우리 기준. 시안은 3일이 주황, 8일이 검정이에요)
  function due(day, always = false) {
    const left = Calendar.left(day);
    if (!left) return null;
    const { n, kids } = left;
    return h('span', { class: n >= 0 && (always || n <= NEAR) ? 'd-due' : n < 0 ? 'd-late' : 'd-far' }, kids);
  }
  // 세 단계: 지난 단계는 누르면 그 화면으로 가요
  function steps(now) {
    const drafted = typeof Draft === 'object' && Draft.has();
    const list = [['guide', '가이드', () => show('input', 'guide')], ['draft', now === 'check' && !drafted ? '초안 건너뜀' : '초안', () => show('draft', 'draft-page-title')], ['check', '점검', null]];
    const at = list.findIndex(([id]) => id === now);
    return h('ol', { class: 'd-steps', 'aria-label': '진행 단계' }, list.flatMap(([id, name, go], i) => {
      const skipped = id === 'draft' && name !== '초안', done = i < at && !skipped, state = i === at ? 'now' : done ? 'done' : skipped ? 'skip' : 'later';
      const mark = h('span', { class: 'd-d', text: done ? '✓' : String(i + 1) });
      return [i ? h('li', { class: `d-line${i <= at && !(i === at && !drafted && now === 'check') ? ' d-on' : ''}`, 'aria-hidden': 'true' }) : null,
        h('li', { class: `d-${state}`, 'aria-current': state === 'now' ? 'step' : null }, done ? h('button', { type: 'button', class: 'd-go', onclick: go }, mark, name) : [mark, name])];
    }));
  }
  // dueDay: 아직 넣지 않은 캠페인은 마감 칸의 날짜예요
  function topBar(step) {
    const c = picked(), day = c ? c.deadline : (step === 'guide' ? null : Calendar.deadline(S.guide));
    return h('header', { class: 'd-top' },
      h('div', { class: 'd-crumb' }, button('내 캠페인', 'd-up', showDashboard, { 'data-up': '' }), h('span', { class: 'd-sep', text: '/' }),
        h('b', { class: 'd-name', 'data-camp-name': '', text: campName(c, S.guide) }), due(day, true)),
      steps(step));
  }
  const pad = (...kids) => h('div', { class: 'd-pad' }, h('div', { class: 'd-wrap d-stack' }, kids));

  // ── 02 내 캠페인 ──
  // 지금 단계: 점검했으면 고칠 것 수, 초안이 있으면 "초안 완료", 아니면 "가이드만 넣음" (보관함에 둔 것으로 세요)
  function stage(c) {
    const kept = c.last && checkKept(c);               // 둔 결과가 있으면 결과 화면과 같은 셈이에요 (예시는 문장마다 한 곳)
    const left = kept ? fixSpots([...kept.result.results, ...kept.result.principles].filter(r => r.status === 'missing')) : c.last ? Object.values(c.last).filter(s => s === 'missing').length : 0;
    if (c.last) return { kids: ['점검 완료, ', h('b', { class: 'd-c-fix', text: `고칠 것 ${left}` })], act: '결과 보기', go: () => seeResult(c) };
    if (VAULT.made(c.id)) return { kids: ['초안 완료, 점검 전'], act: '이어서 쓰기', go: () => openSaved(c, true) };
    return { kids: ['가이드만 넣음'], act: '열기', go: () => openSaved(c, false) };
  }
  // 캠페인에 둔 마지막 점검 결과를 열어요 (2026-12-18). 결과가 없는 옛 캠페인은 글을 다시 붙여 넣는 화면으로 가요
  function seeResult(c) {
    if (S.campaign !== c.id || !S.res) openSaved(c, false);
    if (S.res) show('result', 'summary'); else show('input', 'draft');
  }
  function row(c) {
    const s = stage(c), kind = (((c.reader || {}).promreader || {}).industry || {}).kind;
    const tools = h('div', { class: 'd-row-tools', id: `tools-${c.id}`, hidden: true }, VAULT.tools(c));
    const more = h('button', { type: 'button', class: 'd-more', 'aria-label': `${c.name}: 마감일 고치기, 캘린더, 지우기`, 'aria-expanded': 'false', 'aria-controls': tools.id, onclick: () => {
      tools.hidden = !tools.hidden;
      more.setAttribute('aria-expanded', String(!tools.hidden));
    } }, icon('dots', 20));
    return h('div', { class: 'd-row', 'data-campaign': c.id, role: 'listitem' },
      h('div', {}, h('p', { class: 'd-nm' }, button(c.name, 'd-open vault-name', s.go)),
        h('p', { class: 'd-meta', text: [kind, `${Calendar.say(c.savedAt)} 저장`].filter(Boolean).join(', ') })),
      h('div', {}, due(c.deadline) || h('span', { class: 'd-late', text: '마감일 모름' })),
      h('span', { class: 'd-st' }, s.kids),
      h('div', { class: 'd-act' }, button(s.act, 'd-btn d-sec d-sm', s.go), more),
      tools);
  }
  function rows() {
    const all = VAULT.all(), q = find.trim().toLowerCase();
    if (!all.length) return h('p', { class: 'd-empty', id: 'vault-empty', text: '저장한 캠페인이 없어요. 새 캠페인을 시작해 보세요.' });
    const hit = all.filter(c => !q || c.name.toLowerCase().includes(q));
    if (!hit.length) return h('p', { class: 'd-empty', id: 'vault-none', text: '찾는 캠페인이 없어요.' });
    return h('div', { id: 'vault-list', role: 'list' }, hit.map(row));
  }
  function listPane() {
    const search = h('input', { type: 'search', id: 'vault-find', placeholder: '캠페인 이름으로 찾기', 'aria-label': '캠페인 검색', autocomplete: 'off' });
    search.value = find;
    search.addEventListener('input', () => { find = search.value; $('shelf-body').replaceChildren(rows()); });
    const link = (text, go) => button(text, 'd-inlink', go);
    return [h('header', { class: 'd-top' },
      h('h1', { class: 'd-page-t', id: 'vault-label', tabindex: '-1' }, '내 캠페인 ', h('span', { class: 'd-count', id: 'vault-count', text: `${VAULT.all().length}개` })),
      h('div', { class: 'd-tools' }, h('label', { class: 'd-search' }, icon('search'), search),
        h('button', { type: 'button', class: 'd-btn d-pri', id: 'new-camp', onclick: openNewCampaign }, h('span', { class: 'd-plus', 'aria-hidden': 'true', text: '+' }), '새 캠페인'))),
    h('div', { class: 'd-pad' }, h('div', { class: 'd-wrap' },
      h('section', { class: 'd-tbl', id: 'vault', 'aria-labelledby': 'vault-label' },
        h('div', { class: 'd-row d-head', 'aria-hidden': 'true' }, h('span', { text: '캠페인' }), h('span', { text: '리뷰 마감' }), h('span', { class: 'd-st', text: '지금 단계' }), h('span')),
        h('div', { id: 'shelf-body' }, rows())),
      h('p', { class: 'd-after' }, '초안은 ', link('말투 카드', () => show('input', 'voice')), '에 저장된 내 말투로 써요. 네이버 에디터에서 바로 점검하려면 ',
        link('크롬 확장', openExtension), '을 설치해 주세요.'),
      h('p', { class: 'd-after' }, VAULT.keepNote())))];
  }

  // ── 03 가이드 넣기 ──
  // 조건 한 줄의 오른쪽 글: 가이드에 적힌 값(문구, 태그, 표기)이 있으면 그 값이고, 세는 조건은 짧게 줄여 써요. 나머지는 서버가 준 항목 이름 그대로예요
  function condText(c) {
    const p = c.params || {}, n = v => Number(v).toLocaleString();
    const some = p.pick === 'any' ? 1 : Number.isInteger(p.pick) ? p.pick : 0;
    const words = list => (list || []).join(', ') + (some && list.length > some ? ` 중 ${some}개` : '');
    const size = unit => (p.min != null ? `${n(p.min)}${unit} 이상` : p.max != null ? `${n(p.max)}${unit} 이하` : '');
    const place = { top: '글 맨 위', bottom: '글 맨 아래' }[p.position];
    if (p.unverified) return c.label;
    if (c.type === 'title_keyword' && (p.keywords || []).length) return words(p.keywords);
    if (c.type === 'keyword_count' && (p.keywords || []).length && size('회')) return `${words(p.keywords)} ${size('회')}`;
    if (c.type === 'length' && size('자')) return `${p.count_spaces === false ? '공백 제외 ' : ''}${size('자')}`;
    if (c.type === 'photo_count' && p.subject) return p.min > 1 ? `${p.subject} ${size('장')}` : p.subject;
    if (c.type === 'photo_count' && size('장')) return size('장');
    if (['required_phrase', 'disclosure'].includes(c.type) && p.phrase) return `${place ? `${place}, ` : ''}"${p.phrase}"`;
    if (['map', 'disclosure'].includes(c.type) && place) return place;
    if (c.type === 'hashtag' && (p.tags || []).length) return words(p.tags);
    if (c.type === 'exact_phrase' && p.allowed) return `"${p.allowed}"`;
    if (c.type === 'banned_terms' && (p.terms || []).length) return p.terms.join(', ');
    return c.label;
  }
  const condKind = c => (c.type === 'photo_count' && !(c.params || {}).subject && !(c.params || {}).unverified ? '사진' : kindName(c));
  // 오른쪽 위 카드 (2026-12-16 시안 2): 분석 전 → 분석하는 동안의 로딩 → "지킬 조건 N개". 못 읽었으면 까닭이에요
  const reading = () => VAULT.reading() || (draftReady() && S.aiState === 'reading');
  const failure = () => VAULT.failure() || (draftReady() && S.aiState === 'failed' ? S.aiMsg || '가이드를 끝까지 읽지 못했어요.' : '');
  function condCard() {
    const read = analyzed(), list = read ? S.doc.conditions : [], why = read || reading() ? '' : failure();
    const ban = read && S.doc.ai_ban && S.doc.ai_ban.banned;
    const drafted = draftReady() && S.guide.trim() && typeof Draft === 'object' && Draft.has();
    const card = (...kids) => h('section', { class: 'd-card', id: 'cond-card', 'aria-label': '지킬 조건', 'aria-live': 'polite' }, kids,
      drafted ? button('만든 초안 보기', 'd-btn d-sec d-wide', () => show('draft', 'draft-page-title'), { id: 'draft-open' })
        : S.draftStale && S.guide.trim() ? staleLine() : null);
    const title = text => h('h2', { class: 'd-h2', id: 'cond-title', text });
    if (reading()) return card(loadNode('guide', { id: 'cond-title', title: '가이드를 분석하고 있어요', steps: ['가이드 읽기', '지킬 조건 찾기', '조건 정리하기'] }));
    if (why) return card(title('지킬 조건'), h('div', { class: 'd-read-fail', id: 'read-fail', role: 'alert' }, h('b', { text: '가이드를 분석하지 못했어요' }), h('p', { text: why }), h('p', { text: '"다시 분석"을 눌러 주세요.' })));
    if (!read) return card(title('지킬 조건'), h('div', { class: 'd-empty-cond' }, h('span', { class: 'd-ic' }, icon('sheet', 26)), '가이드 분석을 누르면', h('br'), '글에서 지킬 조건을 여기에 정리해요.'));
    return card(h('div', { class: 'd-card-top' }, title(`지킬 조건 ${list.length}개`), h('span', { class: 'd-tags' }, ban ? h('span', { class: 'd-ban', text: 'AI 사용 금지' }) : null, h('span', { class: 'd-done-chip', text: '분석 끝' }))),
      list.length ? h('div', { class: 'd-conds', id: 'read-conds' }, list.map(c => h('div', { class: 'd-cond' }, h('span', { text: condKind(c) }), h('span', { text: condText(c) }))))
        : h('p', { class: 'd-lead', text: '가이드에서 지킬 조건을 찾지 못했어요. 체험단 가이드가 맞는지 확인해 주세요.' }),
      h('p', { class: 'd-meta d-cond-note', text: '잘못 읽은 조건은 점검 결과의 "결과가 이상해요"로 알려 주세요.' }));
  }
  // 가이드 칸 아래의 단추: 누를 때만 가이드를 서버로 보내 조건을 읽어요
  function readButton() {
    if (reading()) return h('button', { type: 'button', class: 'd-btn d-pri d-read', id: 'vault-put', 'aria-disabled': 'true', 'aria-busy': 'true' }, h('span', { class: 'd-spin', 'aria-hidden': 'true' }), '분석하는 중');
    const read = analyzed();
    return button(read || failure() ? '다시 분석' : '가이드 분석', `d-btn ${read ? 'd-sec' : 'd-pri'} d-read`, analyze, { id: 'vault-put' });
  }
  async function analyze() {
    S.error = null;
    S.needRead = false;
    if (!S.guide.trim()) return fail('가이드를 붙여 넣어 주세요.', 'guide');
    if (S.guide.replace(/\r\n?/g, '\n').length > MAX_GUIDE) return fail(`가이드가 너무 길어요. ${MAX_GUIDE.toLocaleString()}자까지 분석할 수 있어요.`, 'guide');
    await VAULT.save();
    if (S.view === 'input' && S.pane === 'guide' && $('vault-put') && [document.body, $('guide')].includes(document.activeElement)) $('vault-put').focus({ preventScroll: true });      // 다시 그려져도 누른 단추에 그대로 있어요
  }
  // "초안 만들기" 옆의 한 줄: 분석 전에 눌렀으면 빨간 안내, 끝났으면 다음에 할 일
  function draftWhy() {
    if (analyzed()) return h('span', { class: 'd-meta d-why', id: 'choose-draft-why', text: `조건 ${S.doc.conditions.length}개에 맞춰 몇 가지를 물어본 뒤 초안을 만들어요` });
    return S.needRead ? h('span', { class: 'd-warn', id: 'choose-draft-why', role: 'alert', text: '가이드 분석부터 해 주세요. 분석이 끝나야 초안을 만들 수 있어요.' })
      : h('span', { class: 'd-meta d-why', id: 'choose-draft-why' });
  }
  // 가이드를 고쳤을 때: 칸은 그대로 두고 이름·마감 칸과 오른쪽 카드만 다시 그려요 (가이드 칸의 초점이 그대로예요)
  function guideChanged(unpicked) {
    if (unpicked) $('guide-fields').replaceWith(VAULT.fields(null));
    else VAULT.guessDay();
    $('cond-card').replaceWith(condCard());
    $('vault-put').replaceWith(readButton());
    S.needRead = false;
    $('choose-draft-why').replaceWith(draftWhy());
    if (analyzed()) $('choose-draft').removeAttribute('aria-disabled'); else $('choose-draft').setAttribute('aria-disabled', 'true');
    retitle();
  }
  // 서버에 못 닿는 것 같은 까닭은 지금 보는 쪽의 위에 보여요
  const topError = pane => (S.error && S.error.where === 'top' && (S.pane === 'post') === (pane === 'post')
    ? h('p', { class: 'form-error', id: 'form-error', role: 'alert', tabindex: '-1', text: S.error.text }) : null);
  // "체험단 가이드" 옆의 ?: 마우스를 올리거나 키보드로 가면 설명이 열려요 (모양은 design.css. Esc로 닫아요)
  function guideTip() {
    const q = h('button', { type: 'button', class: 'd-help-q', id: 'guide-help', 'aria-label': '체험단 가이드가 뭔가요?', 'aria-describedby': 'tip-guide', text: '?', onkeydown: e => { if (e.key === 'Escape') q.blur(); } });
    return h('span', { class: 'd-help' }, q, h('span', { class: 'd-tipbox', role: 'tooltip', id: 'tip-guide' }, h('b', { text: '체험단 가이드가 뭔가요?' }),
      '광고주가 체험단 블로거에게 주는 작성 안내예요. 글에서 지켜야 할 조건이 적혀 있어요.',
      h('ul', {}, ['제목·본문에 넣을 키워드', '글자 수와 사진 장수', '협찬 문구와 지도 위치'].map(text => h('li', { text }))),
      h('span', { class: 'd-tip-more', text: '캠페인 페이지나 선정 안내 메일에서 복사해 오면 돼요.' })));
  }
  function guidePane(p) {
    return [topBar('guide'), pad(
      topError('guide'),
      p.onboard,
      h('div', { class: 'd-cols d-cols-guide' },
        h('section', { class: 'd-card' },
          h('div', { class: 'd-card-top' }, h('h1', { class: 'd-ttl', id: 'page-title', tabindex: '-1', text: '체험단 가이드를 붙여 넣어 주세요' }),
            button('칸 비우기', 'd-small-link', clearFields, { id: 'clear-fields' })),
          h('p', { class: 'd-lead', text: '캠페인 페이지의 가이드를 처음부터 끝까지 복사해 넣고, 가이드 분석을 눌러 주세요.' }),
          VAULT.fields(S.campaign),
          h('div', { class: 'd-guide-field' }, h('div', { class: 'd-lbl' }, h('label', { id: 'guide-label', for: 'guide', text: '체험단 가이드' }), guideTip()), p.guide),
          h('div', { class: 'd-meta d-between d-read-row' },
            counter(p.guide, 'guide-count', v => { const n = v.replace(/\r\n?/g, '\n').length; return [`${n.toLocaleString()} / ${MAX_GUIDE.toLocaleString()}자`, n > MAX_GUIDE]; }), readButton()),
          h('p', { class: 'field-err', id: 'guide-err', role: 'alert', text: fieldError('guide') })),
        h('aside', { class: 'd-stack' }, condCard(),
          h('section', { class: 'd-card' }, h('h2', { class: 'd-h2', text: '이미 다 쓴 글이 있나요?' }), h('p', { class: 'd-lead', text: '초안 없이 바로 점검할 수 있어요.' }),
            button('내 글 붙여 넣고 점검하기', 'd-btn d-sec d-wide', toPost, { id: 'to-post' })))))];
  }
  function toPost() {
    S.error = null;
    if (!S.guide.trim()) return fail('가이드를 붙여 넣어 주세요.', 'guide');
    show('input', 'draft');
  }
  // 글자 수 표시: 점검할 때 세는 법과 같게 세요. say(글) → [보여 줄 글, 넘쳤는지]
  function counter(el, id, say) {
    const out = h('span', { class: 'd-n', id, 'aria-hidden': 'true' });
    const draw = () => { const [text, over] = say(el.value); out.textContent = text; out.classList.toggle('over', !!over); };
    el.addEventListener('input', draw);
    el.addEventListener('paste', () => setTimeout(draw));
    draw();
    return out;
  }

  // ── 09 이미 쓴 글 붙여 넣기, 10 고치고 다시 점검 ──
  // 점검한 결과가 남아 있으면 10이에요: 지난 결과의 고칠 것을 위에 보여 줘요
  const checked = () => !!S.res && S.readGuide === currentGuide();
  function lastFixes() {
    const notes = checked() ? fixNotes() : [];
    if (!notes.length) return null;
    return h('div', { class: 'd-card d-last', id: 'last-fixes' }, h('b', { text: '지난 점검에서 고칠 것' }),
      notes.map(({ r, n }) => h('span', { class: 'd-chip2' }, n ? h('span', { class: 'd-no d-fix', text: String(n) }) : null, r.label)),
      button('지난 결과 보기', 'd-last-go', () => show('result', 'summary'), { id: 'last-result' }));
  }
  const key = text => h('kbd', { text });
  // 초안에서 온 글 (2026-12-22 카티 결정): 글의 [예시] 문장에 초안 화면과 같은 밑줄과 번호를 붙이고, 오른쪽에 바꿀 곳과 초안 점검 결과를 둬요.
  // 글자는 textarea만 그려요. 뒤에 똑같이 깐 층(.d-ghost)은 밑줄과 번호만 보여서, 한글을 치는 동안에도 글자가 사라지거나 두 겹이 되지 않아요.
  // 글을 고칠 때마다 층과 카드만 바꾸고 textarea는 건드리지 않아요 (커서, 한글 입력, 실행 취소가 그대로예요).
  // 글 전체를 바꿔 붙여 넣으면 모두 걷고, 되돌리면 다시 붙여요
  let sideOpen = false;                                 // 좁은 화면에서 목록을 펼쳤는지
  function fromDraftParts(ta, title) {
    if (!fromDraftNow()) return null;
    const layer = h('div', { class: 'd-ghost', id: 'draft-ghost', 'aria-hidden': 'true', inert: true });      // inert: 화면 읽기, 선택, 페이지에서 찾기에서도 빠져요
    // 초안 점검 결과를 누르면 그 문장을 골라 보여 줘요 (2026-12-22 카티 결정). 마우스로 눌렀을 때만 글 칸으로 옮겨 가요:
    // 키보드로는 단추에 남아야 Enter로 다음 자리에 가고(칸에 있으면 고른 문장이 지워져요), 휴대폰은 자판이 글을 가리지 않아요
    const spots = {
      find: places => [...(places.some(p => p.field === 'title' && p.text === title.value.trim()) ? [{ start: -.5 }] : []), ...Draft.spotsIn(ta.value, places).map(([start, end]) => ({ start, end }))],
      clear() { Draft.wipe(layer); title.classList.remove('at-spot'); },
      show(hits, i, { byHand, focus }) {
        const { start, end } = hits[i], box = end ? ta : title;
        if (end) ta.setSelectionRange(start, end); else { box.classList.add('at-spot'); box.setSelectionRange(0, box.value.length); }
        flashAt(end ? Draft.paint(layer, [start, end]) : box, byHand && matchMedia('(pointer: fine)').matches ? box : focus);
      } };
    const reader = aiReader(true), check = Draft.checkCard(draftTools(), readerToCheck(reader && reader.got()), '초안을 만들었을 때 결과예요.', spots);
    const body = h('div', { class: 'd-stack', id: 'post-side-body' }), left = h('span', { class: 'd-fold-sum' }), sign = h('span', { class: 'd-fold-go' });
    const fold = h('button', { type: 'button', class: 'd-fold', id: 'post-side-fold', 'aria-controls': 'post-side-body', onclick: () => { sideOpen = !sideOpen; if (check && !sideOpen) { spots.clear(); check.recount(); } turn(); } }, h('span', { class: 'd-h2', text: '남은 일' }), left, sign);
    const side = h('aside', { class: 'd-stack side d-post-side', id: 'side', 'aria-label': '초안에서 남은 일' }, h('div', { class: 'd-card' }, fold), body);
    const turn = () => { side.classList.toggle('on', sideOpen); fold.setAttribute('aria-expanded', String(sideOpen)); sign.textContent = sideOpen ? '접기' : '펼치기'; };
    const go = ({ part, block }, now) => {
      const at = part.start ?? now.blocks[block].start;
      flashAt(layer.querySelector(`[data-todo-at="${at}"]`), ta);
      ta.setSelectionRange(at, at);
    };
    const tip = h('p', { class: 'd-lead', id: 'swap-tip', text: '글 전체를 바꾸려면 전체를 선택한 뒤 붙여 넣어 주세요.' });
    let cols = null;
    const draw = () => {
      const on = !!fromDraftNow();                      // app.js의 input이 먼저 돌아서 정해요
      cols = side.parentElement || cols;
      if (cols && layer.isConnected !== on) {
        ta.parentElement.classList.toggle('d-marked', on);
        for (const name of ['d-cols', 'd-cols-draft']) cols.classList.toggle(name, on);
        if (on) { ta.before(layer); cols.append(side); } else { layer.remove(); side.remove(); }
      }
      tip.hidden = !on;
      if (!on) return;
      const now = Draft.reread(ta.value), n = Draft.todos(now).filter(t => t.n).length;
      layer.replaceChildren(...Draft.ghost(ta.value, now));
      if (check) check.recount();
      body.replaceChildren(...tidy(Draft.todoCard(now, t => go(t, now)), check));
      left.textContent = n ? `[예시] ${n}곳` : '';
      side.hidden = !body.children.length;
    };
    turn();
    draw();
    ta.addEventListener('input', draw);
    if (check) title.addEventListener('input', () => { spots.clear(); check.recount(); });
    return { layer, side, tip };
  }
  function postPane(p) {
    const drafted = fromDraftParts(p.draft, p.title.querySelector('textarea'));
    const again = checked(), zone = h('div', { class: 'd-zone', 'aria-hidden': 'true' }, icon('paste', 44),
      h('p', { class: 'd-zone-t', text: '여기를 누르고 본문을 붙여 넣어 주세요' }),
      h('p', { class: 'd-zone-key' }, key('Ctrl'), ' + ', key('V'), ' ', h('span', { text: '맥은' }), ' ', key('⌘'), ' + ', key('V')),
      h('p', { class: 'd-zone-how' }, '블로그 글쓰기 화면에서 본문을 클릭하고', h('br'), key('Ctrl'), ' + ', key('A'), ' 로 전체를 고른 뒤 ', key('Ctrl'), ' + ', key('C'), ' 로 복사해 오세요.',
        h('br'), '사진은 [사진] 자리로 바뀌어 들어와요.'));
    return [topBar('check'), pad(p.back,
      h('div', {}, h('h1', { class: 'd-ttl', id: 'post-page-title', tabindex: '-1', text: S.fromDraft ? '초안을 내 글로 고쳐 주세요' : again ? '고친 글을 다시 붙여 넣어 주세요' : '다 쓴 글을 붙여 넣어 주세요' }),
        h('p', { class: 'd-lead', text: S.fromDraft ? '[예시] 문장을 내 말로 바꾸고 점검해 보세요.' : again ? '에디터에서 고친 글을 전체 복사해 붙여 넣거나, 아래에서 바로 고쳐도 돼요.' : '블로그 에디터에서 글 전체를 복사해 오면 가이드 조건과 맞춰 봐요.' }), drafted && drafted.tip),
      topError('post'), p.warn, lastFixes(),
      withSide(drafted, h('div', { class: 'd-paper' },
        h('label', { class: 'offscreen', for: 'post-title', text: '글 제목' }), p.title,
        h('div', { class: `d-pbody${drafted ? ' d-marked' : ''}` }, h('label', { class: 'offscreen', id: 'draft-label', for: 'draft', text: '본문' }), drafted && drafted.layer, p.draft, zone),
        h('div', { class: 'd-meta d-paper-foot' }, h('span', {}, h('span', { 'data-camp-name': '', text: campName(picked(), S.guide) }), ' 가이드로 점검해요'),
          h('span', {}, '공백 제외 ', counter(p.draft, 'draft-count', v => [Array.from(v.replace(/\s/g, '')).length.toLocaleString(), Array.from(v).length > MAX_DRAFT]), '자'))),
      h('div', { class: 'd-said' }, p.read, p.draftErr, p.live)))];
  }
  const withSide = (drafted, ...kids) => (drafted ? h('div', { class: 'd-cols d-cols-draft' }, h('div', { class: 'd-stack' }, kids), drafted.side) : kids);

  // ── 07 말투 카드 ──
  function voicePane(p) {
    return [h('header', { class: 'd-top' },
      h('div', {}, h('h1', { class: 'd-page-t d-voice-t', id: 'voice-page-title', tabindex: '-1', text: '말투 카드' }), h('p', { class: 'd-page-s', text: '내 블로그 글에서 읽은 말투예요. 초안은 이 말투로 써요.' })),
      h('button', { type: 'button', class: 'd-btn d-pri', id: 'voice-new', onclick: () => (S.guide.trim() ? show('input', 'draft') : openNewCampaign()) },
        h('span', { class: 'd-plus', 'aria-hidden': 'true', text: '+' }), '내 글로 카드 만들기')),
    h('div', { class: 'd-pad' }, h('div', { class: 'd-wrap' }, p.voice))];
  }

  // 왼쪽 메뉴 (app.js의 topButtons가 불러요)
  function nav(box) {
    const at = S.view === 'input' && S.pane === 'voice' ? 'voice' : 'list';
    const item = (id, text, on, go, more = {}) => h('button', { type: 'button', class: `d-link${on ? ' d-on' : ''}`, id, 'aria-current': on ? 'page' : null, onclick: go, ...more }, text);
    box.replaceChildren(item('side-vault', '내 캠페인', at === 'list', showDashboard), item('top-voice', '말투 카드', at === 'voice', () => show('input', 'voice')),
      item('side-ext', '크롬 확장', false, openExtension, { 'aria-haspopup': 'dialog' }));
  }

  // "데이터" 탭: 보관함과 말투 카드를 파일로 옮기거나 지워요
  function dataPage() {
    return h('div', { class: 'web-page', id: 'web-data' },
      h('h1', { id: 'page-title', tabindex: '-1', text: '데이터' }),
      h('p', { class: 'lead', text: '보관함과 말투 카드는 이 브라우저 안에만 있어요. 파일로 옮기거나 지울 수 있어요.' }),
      h('section', { class: 'w-card' },
        menuOf(VAULT.files()),
        h('p', { class: 'hint', text: VAULT.keepNote() }),
        h('p', { class: 'hint', text: '내보낸 파일에는 가이드와 만든 초안, 적은 답, 점검 결과가 들어 있어요. 다른 사람에게 보내지 마세요. 파일은 저희 서버로 가지 않아요.' })));
  }

  // 어느 칸으로 가는지 보고 입력 화면의 쪽을 골라요 (app.js의 show)
  const PANE = { vault: 'list', voice: 'voice', draft: 'post', 'post-title': 'post', 'choose-check': 'post' };
  return {
    openGuide, nav, topBar, guideChanged,
    paneOf: id => (id === 'form-error' ? (S.pane === 'post' ? 'post' : 'guide') : PANE[id] || 'guide'),
    dataPage,                  // 사이트에서는 가려 둔 "데이터" 쪽 (부르는 곳이 없어요)
    // 처음 화면 (app.js의 viewInput이 불러요). bar: 쪽마다의 아래 막대는 app.js의 chooseBar예요
    input(p) {
      const panes = { list: listPane(), guide: guidePane(p), post: postPane(p), voice: voicePane(p) };
      return Object.entries(panes).map(([name, kids]) => h('div', { class: 'd-pane', id: `pane-${name}`, hidden: S.pane !== name }, kids));
    },
    draftWhy,
  };
})();

// 처음 화면(랜딩) ↔ 앱 화면
function openShell() {
  document.getElementById('landing-top').hidden = true;
  document.getElementById('shell').hidden = false;
}
function showDashboard() {
  openShell();
  show('input', 'vault');
  if (typeof VAULT === 'object' && VAULT) VAULT.load().then(() => { if (S.view === 'input' && S.pane === 'list') render(); });
}
// 크롬 확장 설치 창 (app.js의 getExtension). 예시 모드에는 받을 확장이 없어요
function openExtension() {
  const box = document.getElementById('get-ext');
  if (box) box.showModal();
}

function resetComposer() {
  if (typeof Draft === 'object' && Draft) Draft.forget();
  Object.assign(S, {
    view: 'input', guide: '', draft: '', base: null, pasted: null, scenario: null,
    pasteInfo: null, info: null, doc: null, original: null, dropped: [], form: null,
    request: null, readGuide: null, aiState: 'idle', aiMsg: '',
    edits: {}, res: null, error: null, busy: '', aiOff: '',
    tipsOpen: false, extra: { title: '', photo: null, video: null, map: null, tags: '', mine: '' },
    judging: false, judgeMsg: '', judged: null, last: null, changed: null, reader: null,
    draftStale: false, photo: { state: 'idle' }, photoDone: null, selected: null, campaign: null,
    needRead: false,
    fromDraft: null,                 // 앞 캠페인의 "이 초안으로 점검" 표시가 남으면, 새로 친 글이 누르기 전에 서버로 가요 (2026-12-15)
  });
}

function openNewCampaign() {
  resetComposer();
  openShell();
  show('input', 'guide');
}

// 처음 화면의 단추와 좁은 화면의 메뉴. 주소의 #은 바꾸지 않아요
for (const [name, go] of [['open-dashboard', showDashboard], ['open-voice', () => { openShell(); show('input', 'voice'); }], ['get-ext', openExtension]]) {
  document.querySelectorAll(`[data-${name}]`).forEach(el => el.addEventListener('click', e => { e.preventDefault(); go(); }));
}
// 개인정보 처리방침의 "시작하기"와 꼬리말 링크(index.html#campaigns, #voice-card)로 오면 그 화면을 바로 열어요
document.addEventListener('DOMContentLoaded', () => {
  if (['#campaigns', '#voice-card'].includes(location.hash)) document.querySelector(`.l-foot a[href="${location.hash}"]`).click();
});
