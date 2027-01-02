// 화면 자체 시험. index.html#selftest 로 열면 지어낸 예시로 흐름을 끝까지 눌러 보고 결과를 화면 아래에 적어요.
// index.html#shot-0 … #shot-9 는 그 화면까지만 가요 (캡처할 때). 평소에는 불러오지 않아요 (app.js 맨 아래).
'use strict';

(async () => {
  const checks = [];
  const ok = (name, pass) => checks.push([name, !!pass]);
  const wait = () => new Promise(r => setTimeout(r, 0));
  const settle = async () => { for (let i = 0; i < 6; i++) await wait(); };
  const until = async test => { for (let i = 0; i < 1000 && !test(); i++) await new Promise(r => setTimeout(r, 10)); return test(); };
  const q = sel => document.querySelector(sel);
  const all = sel => [...document.querySelectorAll(sel)];
  const type = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); };
  const paste = (el, html, plain) => {
    const dt = new DataTransfer();
    if (html) dt.setData('text/html', html);
    if (plain) dt.setData('text/plain', plain);
    el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
  };
  // 처음에는 랜딩이 떠요. 블로거처럼 "시작하기" → "새 캠페인"을 눌러 가이드 넣기 화면을 열고 시작해요
  // 업종은 아래의 업종 시험에서만 비우거나 바꿔요 (2026-12-30). 예시 자료에 업종이 없으면 하나 넣어 둬요
  JSON.stringify(MOCK, (key, v) => { if (key === 'doc' && v && !v.industry) v.industry = { kind: '음식점', meet: 'visit', by: 'ai' }; return v; });
  const landingFirst = !!q('.landing') && !q('.landing').hidden && $('shell').hidden;
  const pane = () => all('#main .d-pane').filter(e => !e.hidden).map(e => e.id).join();
  q('[data-open-dashboard]').click();
  const listFirst = pane() === 'pane-list';
  $('new-camp').click();
  ok('처음에는 랜딩이 보이고, "시작하기"로 내 캠페인이, "새 캠페인"으로 가이드 넣기 화면이 열림', landingFirst && q('.landing').hidden && !$('shell').hidden && listFirst && pane() === 'pane-guide');
  // 캠페인 이름 (2026-12-11 결정): 화면 맨 위의 이름은 이름 칸에 적은 이름이 먼저이고, 없으면 가이드 첫 줄이에요. 가이드를 고쳐도 적은 이름이 남아요.
  // 같은 가이드로 이미 넣어 둔 캠페인(점검 중에 저절로 넣은 것)도 적은 이름으로 바뀌어 내 캠페인에 같은 이름이 보여요
  {
    const g = '지어낸 캠페인 첫 줄\n- 사진 10장 이상', doc = { version: '0.4', conditions: [] };
    type($('guide'), g);
    const top = () => q('#pane-guide [data-camp-name]').textContent;
    const fromGuide = top();
    type($('vault-name'), '내가 정한 캠페인');
    const typed = top();
    type($('guide'), g + '\n- 지도 넣기');
    const stays = top();
    type($('guide'), g);
    const typedName = VAULT.typed();
    type($('vault-name'), '');
    const back = top();
    await VAULT.load();                          // 처음 여는 보관함 읽기가 끝난 뒤에 넣어요 (넣은 것을 읽기가 덮지 않게)
    const id = await VAULT.keep(null, { guide: g, doc });
    const first = VAULT.get(id).name;
    type($('vault-name'), '내가 정한 캠페인');
    await VAULT.keep(null, { guide: g, doc });
    const renamed = VAULT.get(id).name, cleared = VAULT.typed();
    type($('vault-name'), '다른 이름');
    await VAULT.keep(id, { guide: g, doc });                 // 보관함에서 연 캠페인을 점검할 때: 적어 둔 이름으로 바꾸지 않아요
    const kept = VAULT.get(id).name;
    type($('vault-name'), '');
    render();
    const onList = all('#vault-list .vault-name').some(e => e.textContent === '내가 정한 캠페인');
    await VAULT.remove(id);
    type($('guide'), '');
    render();
    ok('캠페인 이름: 맨 위의 이름은 적은 이름이 먼저(가이드를 고쳐도 남음), 비우면 가이드 첫 줄. 이미 넣은 같은 가이드 캠페인도 적은 이름으로 바뀌어 내 캠페인에 같은 이름',
      fromGuide === '지어낸 캠페인 첫 줄' && typed === '내가 정한 캠페인' && stays === '내가 정한 캠페인' && typedName === '내가 정한 캠페인'
      && back === '지어낸 캠페인 첫 줄' && first === '지어낸 캠페인 첫 줄' && renamed === '내가 정한 캠페인' && cleared === '' && kept === '내가 정한 캠페인' && onList && !VAULT.get(id));
  }
  // 예시 가이드와 원고를 칸에 넣어요 (2026-12-04: 화면의 "예시로 해 보기"는 뺐고, 시험은 예시 데이터(mock-data.js)를 그대로 써요)
  const sample = async id => {
    const s = MOCK.scenarios.find(x => x.id === id);
    Object.assign(S, { guide: s.guide, base: JSON.parse(JSON.stringify(s.request)), pasteInfo: null, draft: s.request.draft_text, pasted: s.request.draft_text,
      scenario: s.id, error: null });
    S.extra.title = s.request.title || '';
    render();
    await wait();
  };
  // 아래 막대의 "가이드 지켰는지 점검하기" (2026-12-07: 고르는 창을 없앴어요) → (서버 모드) 동의 창의 "점검 시작" (2026-12-05). 예시 모드는 동의 창 없이 바로 점검해요
  // 창이 닫힌 뒤에 이어져서(close 이벤트) 조금 기다려요. 점검 중 화면을 거쳤는지는 views에 남겨요
  const views = [];
  const realShow = window.show;
  window.show = (view, focusId) => { views.push(view); const out = realShow(view, focusId); if (view === 'busy') views.live = $('busy') && $('busy').getAttribute('aria-live'); return out; };
  // 화면은 입력 → 결과예요. 입력은 쪽마다 할 일 단추가 하나예요 (가이드 넣기: 초안 만들기, 글 붙여 넣기: 점검하기). 적은 칸은 그대로예요
  const toInput = async () => { if (S.view !== 'input') { show('input', 'guide'); await wait(); } };
  const toPost = async () => { if (S.view !== 'input' || S.pane !== 'post') { show('input', 'draft'); await wait(); } };
  // 서버 모드: 점검 단추를 눌러 동의 창(세부 항목 점검)까지 열어요
  const openConsent = async () => { views.length = 0; await toPost(); $('choose-check').click(); await until(() => !!$('use-ai')); };
  // 가이드 넣기의 "초안 만들기"
  // 가이드 분석이 끝나야 켜져요 (2026-12-16): 분석 전이면 "가이드 분석"부터 눌러요
  const readNow = async () => { $('vault-put').click(); await until(() => !VAULT.reading()); await settle(); };
  const pickDraft = async () => { await toInput(); if (!analyzed()) await readNow(); $('choose-draft').click(); await until(() => !!q('dialog.modal')); await settle(); };
  // 질문을 모두 지나 초안 화면까지 (성공이든 실패든)
  const makeNow = async () => { await pickDraft(); await passAsk(() => S.view === 'draft' && !$('draft-busy') && !q('dialog.modal')); };
  // 뜨는 확인 창을 지나요: 확인 칸이 있으면 누르고, 창의 할 일 단추를 눌러요. seen: 창마다 불러요
  const passAsk = async (done = () => false, seen = null) => {
    const met = new Set();                                // 위에 뜬 창을 닫고 돌아온 창은 같은 창이에요
    for (let i = 0; i < 14 && !done(); i++) {
      for (let j = 0; j < 80 && !done() && !q('dialog.modal'); j++) await new Promise(r => setTimeout(r, 25));
      const dlg = all('dialog.modal').pop();              // 질문 창 위에 확인 창이 뜨면 맨 위의 것
      if (done() || !dlg) break;
      if (seen && !met.has(dlg)) seen();
      met.add(dlg);
      if (dlg.classList.contains('d-run')) {              // 만드는 중: 답이 오면 "초안 보기"(못 만들었으면 "닫기")를 눌러요
        await until(() => all('dialog.modal').pop() !== dlg || !!$('draft-ask-see') || !!$('draft-ask-close'));
        const end = $('draft-ask-see') || $('draft-ask-close');
        if (end) end.click();
        await settle();
        continue;
      }
      const agree = q('#draft-ask .d-agree input');
      if (agree && !agree.checked) agree.click();
      const press = [...dlg.querySelectorAll('.modal-row .primary')].find(b => !b.hidden);
      press.click();
      if (press.id === 'draft-ask-next') continue;        // 다음 질문은 바로 나와요
      await settle();
    }
    return done();
  };
  const pressCheck = async () => {
    views.length = 0;
    await toPost();
    $('choose-check').click();
    await settle();
    if ($('check-go')) { $('check-go').click(); await settle(); }
  };
  const go = pressCheck;
  // 가이드의 나머지(AI 몫)까지 다 읽을 때까지 기다려요 (예시 모드는 60ms쯤 걸리는 것처럼 흉내 내요)
  const ready = async () => { for (let i = 0; i < 300 && (S.view !== 'result' || S.aiState === 'reading' || S.checking); i++) await new Promise(r => setTimeout(r, 10)); };
  const run = async id => {
    if (id && S.view !== 'input') { $('edit').click(); await wait(); }
    if (id) await sample(id);
    await pressCheck();
    await ready();
  };
  const key = k => q(`[data-key="${k}"]`);
  // 자리로 갈 때 부드럽게 움직이지 않고 바로 가게 해요 (움직임을 줄인 설정처럼. results.js의 calmNow). 움직이는 동안에는 간 자리를 잴 수 없어요
  const realMedia = window.matchMedia.bind(window);
  window.matchMedia = query => (/prefers-reduced-motion/.test(query) ? { matches: true } : realMedia(query));
  // 묶음 칩 (2026-12-07): 칩을 누르면 그 묶음만 보여요. shown은 지금 보이는 묶음 이름들이에요
  const chip = (name, view = 'result') => q(`#${view}-groups [data-group="${name}"]`);
  const groupsShown = () => all('#side .group-panel').filter(e => !e.hidden).map(e => e.dataset.panel).join();
  // 웹의 붙박이 머리 띠(.top)에 가리지 않았는지: 그 자리의 위 끝이 띠의 아래 끝보다 아래에 있어요 (2026-12-09). 띠가 붙어 있지 않으면(확장 패널) 늘 참이에요
  const clearOfHead = el => { const top = q('.top'); return !top || getComputedStyle(top).position !== 'sticky' || el.getBoundingClientRect().top >= top.getBoundingClientRect().bottom - 1; };
  // 아래 막대에 가리지 않았는지: 그 자리의 아래 끝이 막대의 위 끝보다 위에 있어요. 위의 머리 띠에도 가리지 않아야 해요 (2026-12-09)
  const clearOfBar = el => { const bar = q('#main > .bar'); return !!el && (!bar || getComputedStyle(bar).display === 'none' || el.getBoundingClientRect().bottom <= bar.getBoundingClientRect().top + 1) && clearOfHead(el); };
  const A = 'https://example.invalid/';
  const HTML = `<div class="se-component se-text"><p>업체에서 제품을 받아 쓴 글이에요 🍵</p><p>둘째 줄 <a href="${A}a">링크</a></p></div>`
    + `<script>window.__pasted_script_ran = 1</script><p onclick="window.__pasted_script_ran = 1">굵은 <b style="background:url(${A}bg.png)">글</b></p>`
    + `<div class="se-component se-image"><img src="${A}1.jpg" onerror="window.__pasted_script_ran = 1" onload="window.__pasted_script_ran = 1"></div>`
    + `<div class="se-component se-image"><img src="${A}2.jpg"></div><iframe src="${A}frame"></iframe><a href="javascript:window.__pasted_script_ran = 1">누르지 마세요</a>`
    + `<div class="se-component se-sticker"><img src="${A}s.png"></div><div class="se-component se-text"><p>#본문태그</p></div>`;

  // ── 캡처용: 그 화면까지만 가요 ──
  const shot = /^#shot-(\d)$/.exec(location.hash);
  if (shot) {
    const n = Number(shot[1]);
    if (n === 0) {                 // 보관함에 캠페인 셋이 있는 처음 화면 (캡처용, 지어낸 예시 가이드)
      const today = Calendar.today(), camps = {};
      [['sample-2', '바다숲 녹차 스틱', 10], ['sample-1', '봄날 브런치 카페', 4], ['sample-3', '물결 수분 크림', 16]].forEach(([id, name, d], i) => {
        const sc = MOCK.scenarios.find(x => x.id === id);
        camps[`cshot${i}aaaa`] = { id: `cshot${i}aaaa`, savedAt: today, name, deadline: Calendar.addDays(today, d), deadlineFrom: 'manual',
          guide: sc.guide, doc: sc.doc, form: sc.form, full: true, edits: {}, gone: [], last: null };
      });
      await Store.set({ 'pp.campaigns': camps, 'pp.onboarded': true });
      S.onboarded = true;                                   // 캡처에서는 첫 사용 안내를 닫은 상태로
      await PromPatchVault.load();
      render();
      show('input', 'vault');
      await wait();
      window.scrollTo(0, 0);
    }
    if (n === 1) { await run('sample-1'); }      // 도움이 될 팁을 펼친 결과 화면
    if (n === 2) await sample('sample-2');
    if (n === 3) await run('sample-2');
    if (n === 4) { await run('sample-3'); q('#notes .pick').click(); }
    if (n === 5) { await sample('sample-2'); S.busy = 'extract'; show('busy', 'busy-title'); }
    if (n === 6) { await toPost(); $('choose-check').click(); await settle(); }
    if (n === 7) await run('sample-4');
    if (n === 8) {                 // 모두 지킨 결과 (캡처용: 예시 2의 결과에서 빠짐을 지킴으로 바꿔 그려요)
      await run('sample-2');
      for (const r of [...S.res.result.results, ...S.res.result.principles]) if (r.status === 'missing') r.status = 'kept';
      render();
    }
    if (n === 9) { await sample('sample-2'); fail('서버에 닿지 못했어요. 인터넷 연결을 확인하고 다시 해 주세요.'); }   // 서버 오류 (캡처용)
    return;
  }

  // ── 서버에서 열었을 때: 진짜 서버를 불러 끝까지 가요 (be/test_server.py가 가짜 AI로 서버를 띄워서 돌려요) ──
  if (location.hash === '#selftest-server') {
    const two = MOCK.scenarios.find(s => s.id === 'sample-2');
    ok('서버 모드에서는 예시 모드 안내가 없고, 처음 화면에는 AI 체크가 없음 (점검하기를 누를 때 물어요)', !Api.mock && $('mode').hidden && !$('use-ai') && !$('ask-ai'));
    // 2026-12-02 결정: 왼쪽 메뉴의 "크롬 확장"을 누르면 설치 창이 떠요
    const closedFirst = !!$('get-ext') && $('get-ext').tagName === 'DIALOG' && !$('get-ext').open;
    $('side-ext').click();
    ok('웹에서는 왼쪽 메뉴의 "크롬 확장"을 누르면 설치 창이 뜨고, "크롬 확장 프로그램 설치" 링크와 설치하는 법 여섯 줄이 있음', closedFirst && $('get-ext').open
      && $('get-ext-link').getAttribute('href') === 'extension.zip' && all('#get-ext-steps li').length === 6);
    $('get-ext-close').click();
    type($('guide'), two.guide);
    // 글쓰기 화면 복사처럼 제목 없이 온 원고 + 처음 화면 제목 칸에 적은 제목
    const noTitle = JSON.parse(JSON.stringify(two.request));
    noTitle.title = null;
    Object.assign(S, { base: noTitle, draft: noTitle.draft_text, pasted: noTitle.draft_text });
    type($('post-title'), two.request.title);
    await openConsent();
    ok('점검하기에서 점검을 고르면 가운데 동의 창이 뜨고, "AI로 확인하기"가 기본으로 켜져 있음', $('ask-ai').tagName === 'DIALOG' && $('ask-ai').open && $('use-ai').checked && !$('use-ai').disabled
      && $('ask-ai').textContent.includes('AI로 확인하기') && $('ask-ai').textContent.includes('켜면 내 글이 AI 서비스(Anthropic)로 전송돼요.')
      && !$('ask-ai').textContent.includes('사진') && S.view === 'input' && !$('choose') && document.activeElement === $('check-go'));
    $('check-cancel').click();
    await settle();
    ok('"취소"를 누르면 동의 창이 닫히고 점검하지 않으며 입력 화면의 "점검하기"로 초점이 돌아옴', !$('ask-ai') && !q('dialog.modal') && S.view === 'input' && document.activeElement === $('choose-check'));
    await openConsent();
    $('use-ai').click();                                  // 이번에는 끄고 점검해요 (AI를 끈 결과를 먼저 봐요)
    $('check-go').click();
    ok('누르면 점검 중 화면이 먼저 나옴', await until(() => views.includes('busy')) && views.live === 'polite');
    ok('코드 결과를 먼저 보이고, 가이드의 나머지까지 읽으면 교정지가 채워짐 (협찬 문구를 뺀 조건 13개)',
      await until(() => S.view === 'result' && S.aiState === 'done' && !S.checking) && !$('mock-banner')
      && all('#conds-list .cond').length === 13 && S.doc.conditions.length === 14 && !all('#conds-list .kind').some(k => ['협찬 문구', '사진 수'].includes(k.textContent)));
    // 내 글 제목 줄의 제목 글자 (2026-12-07): 글 설계가 오면 제목 앞에 추천 번호표가 붙어요. 번호표는 빼고 봐요
    const msTitle = () => $('ms-title').textContent;
    ok('처음 화면 제목 칸에 적은 제목으로 제목 키워드를 판정함', S.res.request.title === two.request.title
      && msTitle() === two.request.title && !!key('condition:c1') && !key('condition:c1').classList.contains('hold') && !$('need-title'));
    // 점검하면 글 설계를 자동으로 받아요 (2026-12-06 밤. 시험 서버의 독자 엔진은 가짜 답이에요). 추천이 와도 블로거가 적은 제목은 그대로예요.
    // 예시 가이드 2의 제품명 표기는 제목을 정한 게 아니라서 추천 제목도 와요 (2026-12-10 코디네이터 판단). 그래도 적은 제목은 그대로예요
    ok('글 설계가 와도 적은 제목 그대로 판정하고, 글에는 추천 표시가 붙지 않음', await until(() => !!S.reader) && !q('#manuscript .rec')
      && msTitle() === two.request.title && S.extra.title === two.request.title && S.res.request.title === two.request.title
      && !key('condition:c1').classList.contains('hold'));
    ok('첫 결과·전체 결과까지 걸린 시간을 숫자로 서버에 남김', await until(() =>
      performance.getEntriesByType('resource').some(e => e.name.endsWith('/api/timing'))));
    ok('사진 설명은 늘 글자 수에 넣어서 점검 요청에 끄는 값이 없음', !('count_captions' in S.res.request) && !S.ai);
    ok('점검 요청에 가이드 글을 같이 보내고, 가이드 문장을 그대로 옮긴 곳 항목이 결과에 보임',
      S.res.request.guide_text === currentGuide() && S.res.result.principles.some(p => p.rule_id === 'p8') && !!key('principle:p8'));
    const row = id => key(`condition:${id}`);
    $('kept-list').open = true;
    row('c3').querySelector('.pick').click();
    // 본문 글 4번 + 본문 해시태그(#바다숲녹차) 1번 (2026-11-27부터 해시태그 안도 세요)
    ok('강조 위치가 원고와 맞음', all('#ms-body mark.on').map(m => m.textContent).join() === Array(5).fill('바다숲녹차').join());
    $('report-open').click();
    for (const el of [q('#report [data-report="c3"]'), $('report-why-verdict'), $('report-agree')]) el.click();
    $('report-send').click();
    ok('"결과가 이상해요"를 서버가 받음', await until(() => $('report-said').textContent.includes('고마워요')) && !q('dialog.modal'));
    // 셀 수 없는 조건은 켰을 때만 AI로. 코드 결과를 먼저 보여 준 뒤 이어 붙여요
    const quote = S.doc.conditions[0].guide_quote;
    S.doc.conditions.push({ id: 'c99', type: 'judgment', label: '비교 내용 없음', countable: false,
      params: { question: '다른 브랜드와 비교하는 내용이 없는가' }, guide_quote: { ...quote } });
    const judgeCalls = () => performance.getEntriesByType('resource').filter(e => e.name.endsWith('/api/judge')).length;
    const noJudge = judgeCalls();
    check();
    ok('AI를 끈 채로는 판단 보류 메모에 "켜면 같이 볼게요"가 보이고 판단 요청이 가지 않음', await until(() => S.view === 'result' && !S.checking && row('c99'))
      && row('c99').classList.contains('hold') && row('c99').textContent.includes('AI로 확인하기를 켜면 같이 볼게요') && judgeCalls() === noJudge);
    $('edit').click();
    await openConsent();
    $('use-ai').click();                                  // 동의 창의 체크로 다시 켜요
    $('check-go').click();
    ok('처음 화면에서 AI로 살펴보기를 켜고 점검하면 판단 요청이 가고 AI 결과를 이어 붙임', await until(() => S.view === 'result' && !S.checking
      && !S.judging && judgeCalls() > noJudge && row('c99') && row('c99').querySelector('.say').textContent.startsWith('지킨 것 같아요'))
      && !row('c99').textContent.includes('켜면 같이 볼게요'));
    ok('AI 판단은 늘 직접 확인할 것이고, AI가 어떻게 봤는지와 직접 확인해 달라는 말이 카드에 보임', row('c99').classList.contains('hold')
      && row('c99').textContent.includes('직접 확인해 주세요') && !$('main').textContent.includes('AI 참고'));
    const before = judgeCalls();
    check();
    ok('조건과 원고가 그대로면 AI를 다시 부르지 않음', await until(() => S.view === 'result' && !S.judging)
      && judgeCalls() === before && row('c99').querySelector('.say').textContent.startsWith('지킨 것 같아요'));
    ok('다시 점검하면 달라진 결과 없음 표시가 없음', !q('.tag.changed'));
    $('edit').click();
    type($('guide'), '가'.repeat(20001));
    await go();
    ok('너무 긴 가이드는 보내기 전에 이유를 알려 줌', S.view === 'input' && $('guide-err').textContent.includes('너무 길어요'));
    type($('guide'), '오늘 점심은 국수를 먹었어요.');
    await go();
    // 서버가 AI를 부르기 전에 거절하거나(위쪽 안내), 조건이 하나도 없으면(가이드 칸 옆 안내) 이유를 말해 줘요
    const why = () => ($('guide-err') && $('guide-err').textContent) || ($('form-error') && $('form-error').textContent) || '';
    ok('가이드가 아닌 글이면 사람이 알아들을 말로 알려 줌', await until(() => S.view === 'input' && why())
      && /가이드 글이 맞는지|가이드에서|확인할 수 없어요/.test(why()));
    // 원고만 고쳐 다시 점검: 진짜 버튼으로. 가이드가 그대로면 조건을 다시 뽑지 않고, 결과 화면에서 적은 제목도 남아요
    const extracts = () => performance.getEntriesByType('resource').filter(e => e.name.endsWith('/api/extract')).length;
    type($('guide'), two.guide);
    const untitled = JSON.parse(JSON.stringify(two.request));
    untitled.title = null;
    Object.assign(S, { base: untitled, draft: untitled.draft_text, pasted: untitled.draft_text, ai: false });
    render();
    type($('post-title'), '');
    await go();
    await until(() => S.view === 'result' && !S.checking);
    ok('제목 칸을 비우면 "제목을 몰라요"가 뜨고 제목 키워드는 판단 보류', msTitle() === '제목을 몰라요'
      && !!row('c1') && row('c1').classList.contains('hold') && !!$('need-title'));
    type($('need-title'), '바다숲녹차 후기');
    $('recheck').click();
    ok('결과 화면에서 적은 제목이 점검 요청에 실림', await until(() => S.view === 'result' && S.res.request.title === '바다숲녹차 후기'));
    const calls = extracts();
    $('edit').click();
    type($('draft'), $('draft').value + '\n덧붙인 문장이에요.');
    await go();
    ok('원고만 고쳐 다시 점검하면 조건을 다시 뽑지 않고 적은 제목도 남음', await until(() => S.view === 'result' && S.res.request.draft_text.includes('덧붙인'))
      && extracts() === calls && S.res.request.title === '바다숲녹차 후기');
    // 태그 칸까지 세는 키워드(제목 + 본문 + 태그 칸): 붙여 넣은 글에 태그 칸이 없으면 판단 보류 + 태그 입력칸. 적은 태그는 tag_area로 (지어낸 키워드)
    S.doc.conditions.push({ id: 'c98', type: 'keyword_count', label: '제목·본문·태그 칸에 지정 키워드 1회 이상', countable: true,
      params: { keywords: ['지어낸태그말'], min: 1, pick: 'any', scope: 'title_body_tags' }, guide_quote: { ...quote } });
    check();
    ok('태그 칸까지 세는 키워드: 태그 칸이 없으면 판단 보류 + 태그 칸 입력칸', await until(() => S.view === 'result' && !S.checking && row('c98'))
      && row('c98').classList.contains('hold') && !!$('need-tags')
      && row('c98').textContent.includes('태그'));
    type($('need-tags'), '#지어낸태그말');
    $('recheck').click();
    ok('태그 칸까지 세는 키워드: 적은 태그는 tag_area로 가고 지킴', await until(() => S.view === 'result' && !S.checking
      && (S.res.request.tag_area || []).includes('#지어낸태그말')) && row('c98').classList.contains('kept'));
    // 추천 제목 (2026-12-07 카티 결정): 블로거가 제목을 적었어도 점검 결과에 추천 제목 셋을 보여 줘요. 고르기 전에는 적은 제목을 건드리지 않아요.
    // 고르거나 고치면 그 제목만 코드로 다시 봐서 추천 카드 안에만 보여 줘요 (적은 제목과 내 글 점검 결과는 그대로). 예시 가이드 1은 제목이 자유예요
    const one = MOCK.scenarios.find(s => s.id === 'sample-1'), mine = '내가 적은 제목';
    const sent = path => performance.getEntriesByType('resource').filter(e => e.name.endsWith(path)).length;
    const untouched = () => S.extra.title === mine && S.res.request.title === mine && msTitle() === mine;
    const at = id => $(id) || document.createElement('input');      // 칸이 없으면 빈 칸으로 (시험이 멈추지 않고 실패로 적히게)
    const seen = () => at('reader-title-seen').textContent;
    $('edit').click();
    type($('guide'), one.guide);
    Object.assign(S, { base: JSON.parse(JSON.stringify(one.request)), draft: one.request.draft_text, pasted: one.request.draft_text, ai: false });
    render();
    type($('post-title'), mine);
    await go();
    ok('블로거가 제목을 적었어도 점검 결과에 추천 제목 셋을 보여 주고, 적은 제목 그대로 판정함',
      await until(() => S.view === 'result' && !S.checking && all('#reader-title-picks input[type="radio"]').length === 3) && untouched()
      && at('reader-title-pick-0').checked && !seen() && sent('/api/title-check') === 0);
    const res = S.res, checked = sent('/api/check');
    at('reader-title-pick-1').click();
    ok('추천 제목을 고르면 그 제목만 코드로 다시 보고 추천 카드 안에만 보여 줌', await until(() => sent('/api/title-check') === 1)
      && !seen()
      && at('reader-title-text').value === '매장 외관부터 창가 쪽 좌석까지 천천히 둘러보기 좋은 전포동 카페의 오후 풍경' && untouched() && S.res === res && sent('/api/check') === checked);
    type(at('reader-title-text'), '모래알 좌석 후기');
    at('reader-title-text').dispatchEvent(new Event('change', { bubbles: true }));
    const left = () => q('#reader-title-seen [data-code="keyword"]');
    ok('추천 제목을 고쳐서 키워드가 빠지면 추천 카드 안에서만 알리고, 적은 제목과 내 글 점검 결과는 그대로임', await until(() => !!left())
      && left().textContent.startsWith('제목 키워드: ') && !seen().includes('제목이 짧아요') && sent('/api/title-check') === 2 && untouched() && S.res === res && sent('/api/check') === checked);
    render();
    ok('화면을 다시 그려도 고친 추천 제목과 다시 본 결과가 남음', at('reader-title-text').value === '모래알 좌석 후기' && !!left() && untouched());
    // 초안 → 점검 (2026-12-11 카티 결정): 초안에서 가져온 글을 내 글 칸에서 고치다 멈추면 서버의 코드 점검만 한 번 다시 불러 요약 한 줄을 바꿔요.
    // AI 세부 점검(judge)은 부르지 않아요. 남은 [예시]는 고칠 것으로 세요. 직접 붙여 넣은 글은 다시 세지 않아요
    {
      const was = { draft: S.draft, base: S.base, pasted: S.pasted, fromDraft: S.fromDraft };
      show('input', 'draft');
      await settle();
      const id = S.campaign;
      const one = '[예시] 지어낸 문장이에요.';
      if (id) await PromPatchVault.keepMade(id, { version: '0.6', model: 'claude-sonnet-5-5', title: '지어낸 제목', examples: 1,
        blocks: [{ kind: 'text', text: one, parts: [{ text: one, from: ['example'], example: true }] }], progress: { items: 1, kept: 1, examples: 1, chars_short: 0, photos: 0 }, fix: [], left: [] }, '');
      Object.assign(S, { base: null, pasted: null, fromDraft: id || 'c시험' });
      const checks0 = sent('/api/check'), judges0 = sent('/api/judge');
      const body = `${two.request.draft_text}\n\n[예시] 라떼가 고소했어요.\n\n[예시] 다시 가고 싶어요.`;
      type($('draft'), body.slice(0, -3));
      type($('draft'), body);                              // 이어 쳐도 멈춘 뒤 한 번만 불러요
      const span = k => q(`#draft-live [data-k="${k}"]`);
      await until(() => !!span('examples'));
      const fix = span('fix') && +((span('fix').textContent.match(/고칠 것 (\d+)개/) || [])[1]);
      const savedEdit = !!id && (PromPatchVault.made(id) || {}).edited === body;
      ok('초안에서 온 글을 고치면 멈춘 뒤 코드 점검만 한 번 다시 불러 요약(고칠 것·글자·남은 예시)을 바꾸고, 남은 [예시]는 고칠 것에 셈. AI 판단은 부르지 않고, 고친 글은 그 캠페인에 둠',
        !!span('examples') && span('examples').textContent === '남은 예시 2곳' && fix >= 1 && !!span('chars')
        && sent('/api/check') === checks0 + 1 && sent('/api/judge') === judges0 && savedEdit);
      S.fromDraft = null;
      type($('draft'), body + ' 붙여 넣은 글');
      await new Promise(r => setTimeout(r, 1200));
      ok('직접 넣은 글(초안에서 온 표시가 없는 글)은 고쳐도 다시 세지 않고 캠페인에 두지 않음', sent('/api/check') === checks0 + 1 && (!id || PromPatchVault.made(id).edited === body));
      Object.assign(S, was);
      if (id) await PromPatchVault.keep(id, { made: undefined });      // 다른 시험에 남지 않게 지워요
    }
    // 분석 전에 "초안 만들기"를 누르면 분석부터 하라고 알려요. 골라 둔 캠페인이 있을 때 가이드를 고쳐
    // 만들면 고친 가이드의 캠페인으로 만들고, 골라 둔 캠페인은 그대로예요. 초안과 글 설계는 지어낸 실패로 바꿔서 AI로 가지 않아요
    {
      const picked = S.campaign, before = JSON.stringify(PromPatchVault.get(picked) || null);
      const realDraft = Api.draft, realReader = Api.reader, realExtract = Api.extract;
      let sentDoc = null, reads = 0;
      Api.extract = async (...a) => { reads += 1; const d = await realExtract(...a); if (d) d.doc.suggested_chars = 1800; return d; };      // 가이드를 읽을 때 정한 글 길이
      Api.draft = async doc => { sentDoc = doc; throw new Error('지어낸 실패'); };
      Api.reader = async () => { throw new Error('지어낸 실패'); };
      Draft.forget();
      await toInput();
      type($('guide'), two.guide);
      $('choose-draft').click();
      const sent0 = await until(() => pane() === 'pane-guide') && S.view === 'input' && !q('dialog.modal') && reads === 0 && $('choose-draft-why').getAttribute('role') === 'alert'
        && $('choose-draft').getAttribute('aria-disabled') === 'true';
      await makeNow();
      const now = S.campaign && PromPatchVault.get(S.campaign);
      ok('"초안 만들기"는 분석 전이면 만들지 않고 까닭을 알림. 가이드를 고쳐 만들면 골라 둔 캠페인은 그대로이고, 고친 가이드의 캠페인으로 만듦', sent0 && reads === 1 && !!$('draft-fail') && !!picked && !!sentDoc
        && JSON.stringify(PromPatchVault.get(picked)) === before && S.campaign !== picked && !!now && now.guide === two.guide.replace(/\r\n?/g, '\n'));
      ok('가이드를 읽으면서 정한 글 길이가 초안 요청까지 그대로 감', !!sentDoc && sentDoc.suggested_chars === 1800);
      Api.draft = realDraft;
      Api.extract = realExtract;
      Api.reader = realReader;
    }
    // 초안에서 온 표시는 다른 캠페인으로 넘어가지 않아요 (2026-12-15): "이 초안으로 점검" 뒤에 "새 캠페인"으로 새로 시작하면,
    // 점검하고 "다시 점검"으로 돌아와 글을 고쳐도 누르기 전에는 서버로 가지 않아요. 표시를 손으로 넣지 않고 단추를 눌러서 가요
    {
      const realDraft = Api.draft, realReader = Api.reader, line = '[예시] 지어낸 문장이에요.';
      Api.reader = async () => { throw new Error('지어낸 실패'); };
      Api.draft = async () => ({ version: '0.6', model: 'claude-sonnet-5-5', title: '지어낸 제목', examples: 1,
        blocks: [{ kind: 'text', text: line, parts: [{ text: line, from: ['example'], example: true }] }],
        progress: { items: 1, kept: 1, examples: 1, chars_short: 0, photos: 0 }, fix: [], left: [] });
      await toInput();                                     // 바로 앞 시험에서 연 캠페인 그대로예요 (가이드 칸에 다시 치면 캠페인이 풀려요)
      $('choose-draft').click();
      const made = await passAsk(() => !!$('draft-to-check'));
      S.draft = '';                                        // 직접 넣은 글이 남아 있으면 먼저 물어요
      if (made) $('draft-to-check').click();
      await settle();
      const marked = !!S.fromDraft && S.fromDraft === S.campaign;
      $('side-vault').click();
      $('new-camp').click();
      await settle();
      const cleared = S.fromDraft === null && !$('guide').value && !$('draft').value;
      type($('guide'), one.guide);
      type($('draft'), one.request.draft_text);
      $('choose-check').click();
      const checked = await passAsk(() => !!$('edit'));
      await until(() => S.aiState === 'done' && !S.judging);
      const before = sent('/api/check');
      const typeOwn = async text => { $('edit') && $('edit').click(); await settle(); type($('draft'), text); await new Promise(r => setTimeout(r, 1200)); };
      await typeOwn('내가 직접 쓴 글이에요.');
      ok('초안에서 온 표시는 새 캠페인으로 넘어가지 않고, 다시 점검으로 돌아와 글을 쳐도 누르기 전에는 서버로 가지 않음',
        made && marked && cleared && checked && sent('/api/check') === before);
      S.fromDraft = 'c다른캠페인';                          // 다른 길에서 표시가 남아도 지금 캠페인의 것이 아니면 보내지 않아요
      await typeOwn('내가 직접 쓴 글이에요. 한 줄 더 썼어요.');
      ok('다른 캠페인의 표시가 남아 있어도 글을 쳐서 서버로 가지 않음', S.campaign !== S.fromDraft && sent('/api/check') === before);
      S.fromDraft = null;
      Api.draft = realDraft;
      Api.reader = realReader;
    }
    const local = location.origin;
    ok('우리 서버 말고는 요청이 없음', performance.getEntriesByType('resource').every(e => e.name.startsWith(local)));
    const pass = checks.filter(c => c[1]).length;
    document.body.append(h('section', { id: 'selftest-report' },
      h('h2', { id: 'selftest', class: pass === checks.length ? 'ok' : 'bad', text: `서버 자체 시험 ${pass}/${checks.length} 통과` }),
      h('ol', {}, checks.map(([name, good]) => h('li', { 'data-pass': String(good), text: `${good ? '통과' : '실패'}: ${name}` })))));
    return;
  }

  const logs = [];
  const realLog = console.log;
  try {
  console.log = (...args) => logs.push(args);
  const stray = () => /(^|[^가-힣\w])(false|null|undefined|NaN)([^가-힣\w]|$)/.test($('main').textContent);

  // ── 1. 처음 화면: 가이드 넣기와 글 붙여 넣기 ──
  // 2026-12-16 새 시안: 두 칸이 쪽으로 나뉘고 할 일 단추도 쪽마다 하나예요. 숫자 칸은 없어요 (사진 수는 결과 화면에서 물어요)
  const guideFirst = !!q('#pane-guide #guide') && pane() === 'pane-guide' && !!$('choose-draft').getClientRects().length && !$('choose-check').getClientRects().length
    && $('choose-draft').textContent === '초안 만들기' && $('to-post').textContent === '내 글 붙여 넣고 점검하기';
  $('to-post').click();
  const needGuide = pane() === 'pane-guide' && $('guide-err').textContent === '가이드를 붙여 넣어 주세요.';
  type($('guide'), '지어낸 가이드');
  $('to-post').click();
  ok('가이드 넣기에는 "초안 만들기"가, "내 글 붙여 넣고 점검하기"로 간 글 붙여 넣기에는 "점검하기"가 아래 막대에 있음. 가이드가 없으면 넘어가지 않음',
    guideFirst && needGuide && pane() === 'pane-post' && $('choose-check').textContent === '점검하기' && !!$('choose-check').getClientRects().length && !$('choose-draft').getClientRects().length
    && $('main').lastElementChild === $('choose-bar') && getComputedStyle($('choose-bar')).position === 'sticky' && all('#main input[type="number"], #main select').length === 0);
  // 2026-11-27: 글쓰기 화면 복사에는 제목이 오지 않아서 원고 칸 위에 제목 한 줄 (필수 아님)
  ok('원고 칸 위에 제목 한 줄 입력칸이 있고 비워도 됨',
    all('#pane-post input, #pane-post textarea').map(i => i.id).join() === 'post-title,draft' && !$('post-title').required
    && !!($('post-title').compareDocumentPosition($('draft')) & Node.DOCUMENT_POSITION_FOLLOWING));
  $('post-back').click();
  ok('글 붙여 넣기의 "가이드로 돌아가기"는 적은 가이드를 그대로 둠', pane() === 'pane-guide' && $('guide').value === '지어낸 가이드');
  type($('guide'), '');
  // 사용 가이드는 가렸어요 (12/5 카티 결정: 새 흐름은 화면만 보고 알 수 있어서). 처음 온 사람에게도 안내 칸·다시 보기 단추·메뉴 항목이 없어요. 코드는 남아요
  await settle();
  ok('사용 가이드는 가려서 처음 온 사람에게도 안내 칸, 다시 보기 단추, 메뉴의 "사용 가이드"가 없음 (코드는 남음)',
    S.onboarded === false && !$('onboard') && !$('onboard-open') && !$('onboard-close') && ONBOARD_HIDDEN === true && typeof onboard === 'function'
    && !all('button, a').some(b => /사용 (가이드|안내)/.test(b.textContent)));
  ok('웹에도 캠페인 보관함이 있음', !!$('vault') && Store.web);
  // 시험에 쓸 캠페인 하나를 저장소에 두고 보관함이 읽게 해요
  {
    await Store.set({ 'pp.campaigns': { cselftest1: { id: 'cselftest1', savedAt: Calendar.today(), name: '시험 캠페인', deadline: null, deadlineFrom: 'guide', guide: '지어낸 가이드',
      doc: { industry: { kind: '음식점', meet: 'visit', by: 'ai' }, conditions: [] }, form: null, full: true, edits: {}, gone: [], last: null, product: '시험 제품' } } });
    await PromPatchVault.load();
    render();
    ok('저장소에 둔 캠페인이 보관함에 보임', await until(() => all('#vault-list [data-campaign]').length === 1 && !!q('[data-campaign="cselftest1"]')));
    // 왼쪽 메뉴 (2026-12-16 새 시안): 내 캠페인 · 말투 카드 · 크롬 확장
    ok('메뉴에 내 캠페인·말투 카드·크롬 확장이 있고, 로그인·알림·프로필은 없음', all('#tabs button').map(b => b.textContent).join() === '내 캠페인,말투 카드,크롬 확장'
      && !!$('clear-fields') && !$('onboard-open') && !q('[id*="login"], [id*="profile"], [id*="bell"], [id*="account"]'));
    $('top-voice').click();
    const voiceAt = pane() === 'pane-voice' && $('top-voice').getAttribute('aria-current') === 'page' && !$('side-vault').hasAttribute('aria-current');
    $('side-vault').click();
    await until(() => !!$('vault-list'));
    ok('메뉴를 누르면 그 쪽만 보이고 지금 쪽이 표시됨', voiceAt && pane() === 'pane-list' && $('side-vault').getAttribute('aria-current') === 'page' && $('choose-bar').hidden);
    $('vault-find').value = '없는 이름';
    $('vault-find').dispatchEvent(new Event('input'));
    const none = !!$('vault-none') && !$('vault-list');
    $('vault-find').value = '시험';
    $('vault-find').dispatchEvent(new Event('input'));
    const dots = q('[data-campaign="cselftest1"] .d-more'), tools1 = $('tools-cselftest1'), shut = tools1.hidden && dots.getAttribute('aria-expanded') === 'false';
    dots.click();
    ok('내 캠페인 목록은 진짜 보관함 내용이고, 이름으로 찾을 수 있음 (개수, 마감, 지금 단계). 점 셋을 누르면 마감일 고치기와 지우기가 나옴', none && $('vault-count').textContent === '1개'
      && all('#vault-list [data-campaign]').length === 1 && q('[data-campaign="cselftest1"]').textContent.includes('마감일 모름') && q('[data-campaign="cselftest1"] .d-st').textContent === '가이드만 넣음'
      && shut && !tools1.hidden && dots.getAttribute('aria-expanded') === 'true' && !!tools1.querySelector('[data-drop]') && !!tools1.querySelector('input[type="date"]'));
    $('vault-find').value = '';
    $('vault-find').dispatchEvent(new Event('input'));
    ok('글자 수 칸은 빈 칸에서 0으로 시작함', $('guide-count').textContent === '0 / 20,000자' && $('draft-count').textContent === '0');
    // 2026-12-04 카티 결정: 데이터 탭은 가리고, 사진 설명·팁 설정을 없애서 설정 탭과 점검 설정 단추도 없어요
    ok('데이터 탭·설정 탭·점검 설정 단추가 없음 (사진 설명은 늘 세고 팁은 늘 보여요)', !q('[data-tab="data"]') && !q('[data-tab="settings"]')
      && !$('settings') && !$('opt-captions') && !$('opt-tips') && !$('samples'));
    $('new-camp').click();
    type($('guide'), '지어낸 가이드 한 줄');
    $('clear-fields').click();
    ok('가이드 넣기의 "칸 비우기"를 누르면 가이드 칸이 비고 그 칸으로 감', $('guide').value === '' && S.guide === '' && document.activeElement === $('guide'));
    type($('post-title'), '지어낸 제목');
    type($('draft'), '지어낸 내 글 한 줄');
    S.extra.photo = 5;
    // 직접 넣은 원고는 저장하지 않아서, 사라지기 전에 한 번 물어요 (2026-12-30)
    $('clear-fields').click();
    await until(() => !!$('leave-post'));
    const warned = $('leave-post').textContent.includes('내 글은 저장하지 않아요') && $('draft').value === '지어낸 내 글 한 줄';
    $('leave-post-cancel').click();
    await settle();
    ok('직접 넣은 원고가 있으면 "칸 비우기"와 "새 캠페인"이 먼저 묻고, "계속 쓰기"를 누르면 그대로임', warned && !$('leave-post') && $('draft').value === '지어낸 내 글 한 줄' && postUnsaved());
    $('clear-fields').click();
    await until(() => !!$('leave-post'));
    $('leave-post-ok').click();
    await settle();
    ok('"칸 비우기"를 누르면 내 글 칸(제목·본문)과 알고 있던 사진 수도 빔 (2026-12-02)', $('draft').value === '' && S.draft === '' && $('post-title').value === ''
      && S.extra.title === '' && S.extra.photo === null && !S.base);
    ok('말투 카드는 따로 쪽에 있고, 경험 메모 칸은 입력 화면에 없음 (초안 칸은 만들기 전에는 없음)',
      $('pane-voice').contains($('voice')) && !!$('voice-empty') && !$('draft-memo') && !$('draft-memo-text') && !$('draft-box') && !$('voice-agree') && !$('voice-paste'));
    // 내 글이 없으면 점검은 꺼지고 까닭이 한 줄. 꺼진 단추도 초점을 받고, 눌러도 아무것도 하지 않아요
    type($('guide'), '지어낸 가이드 한 줄');
    $('to-post').click();
    const offNow = $('choose-check').getAttribute('aria-disabled') === 'true' && !$('choose-check').disabled && $('choose-check-why').textContent.includes('내 글이 없어서')
      && $('choose-check-why').classList.contains('why-on') && $('choose-draft').getAttribute('aria-disabled') === 'true' && !$('choose-draft').disabled;      // 초안도 분석 전이라 꺼져 있어요
    $('choose-check').focus();
    $('choose-check').click();
    await settle();
    ok('내 글이 없으면 점검은 꺼지고 까닭이 한 줄 보이며 눌러도 화면이 그대로임',
      S.view === 'input' && offNow && !q('dialog.modal') && document.activeElement === $('choose-check') && $('guide').value === '지어낸 가이드 한 줄');
    type($('draft'), '지어낸 내 글 한 줄');
    const onNow = !$('choose-check').hasAttribute('aria-disabled') && $('choose-check-why').textContent === '' && $('draft-count').textContent === '7';
    type($('draft'), '');
    ok('내 글을 넣으면 점검 단추가 켜지고(글자 수는 공백을 빼고 셈), 지우면 다시 꺼지며 적은 가이드는 그대로임', onNow && $('choose-check').getAttribute('aria-disabled') === 'true'
      && $('guide').value === '지어낸 가이드 한 줄' && S.view === 'input');
    ok('칸마다 이름이 있고 할 일 단추 옆에 한 줄 설명이 이어짐', $('guide-label').htmlFor === 'guide' && $('draft-label').htmlFor === 'draft' && $('guide').getAttribute('aria-describedby') === 'guide-err'
      && $('choose-check').getAttribute('aria-describedby') === 'choose-check-why' && $('choose-draft').getAttribute('aria-describedby') === 'choose-draft-why'
      && $('choose-draft-why').textContent === '');
    // 가이드 분석 (2026-12-16 시안 2): 분석 전에는 "초안 만들기"가 회색이고 누르면 빨간 안내. 분석하는 동안 로딩, 못 하면 까닭과 "다시 분석", 끝나면 개수
    {
      const realExtract = Api.extract, g = MOCK.scenarios.find(x => x.id === 'sample-2').guide;
      const read = () => $('vault-put'), why = () => $('choose-draft-why');
      let calls = 0, end = null;
      Api.extract = () => { calls += 1; return new Promise((yes, no) => { end = { yes, no }; }); };
      $('post-back').click();
      type($('guide'), g);
      const tip = $('guide-help').getAttribute('aria-describedby') === 'tip-guide' && getComputedStyle($('tip-guide')).visibility === 'hidden' && $('tip-guide').textContent.includes('광고주가 체험단 블로거에게 주는 작성 안내예요.');
      $('guide-help').focus();
      const tipOpen = getComputedStyle($('tip-guide')).opacity !== '' && document.activeElement === $('guide-help');
      const before = read().textContent === '가이드 분석' && $('cond-card').textContent.includes('가이드 분석을 누르면') && calls === 0;
      $('choose-draft').click();
      await settle();
      const gated = !q('dialog.modal') && calls === 0 && why().getAttribute('role') === 'alert' && why().textContent === '가이드 분석부터 해 주세요. 분석이 끝나야 초안을 만들 수 있어요.'
        && document.activeElement === $('choose-draft');
      ok('분석 전: "체험단 가이드" 옆 ?에 설명이 이어져 있고, "초안 만들기"는 회색이며 누르면 AI를 부르지 않고 빨간 안내만 뜸', tip && tipOpen && before && gated);
      read().click();
      await settle();
      const steps = () => all('#cond-card .d-lsteps li').map(li => li.className).join();
      const bar = q('#cond-card [role="progressbar"]'), started = read().textContent === '분석하는 중' && read().getAttribute('aria-disabled') === 'true' && $('guide').readOnly
        && $('cond-title').textContent === '가이드를 분석하고 있어요' && steps() === 'now,,' && why().getAttribute('role') !== 'alert' && all('#cond-card .d-lsteps li').map(li => li.textContent).join() === '가이드 읽기,업종과 지킬 조건 찾기,조건 정리하기';
      read().click();
      render();
      const same = q('#cond-card [role="progressbar"]') === bar && calls === 1;      // 다시 눌러도 또 부르지 않고, 다시 그려도 로딩이 이어져요
      end.no(new Error('지어낸 실패'));
      await until(() => !!$('read-fail'));
      const failed = $('read-fail').textContent.includes('지어낸 실패') && read().textContent === '다시 분석' && !read().hasAttribute('aria-disabled') && !$('guide').readOnly && !q('#cond-card .d-load')
        && $('choose-draft').getAttribute('aria-disabled') === 'true' && !Object.values(PromPatchVault.all()).some(c => c.guide === g);
      ok('분석하는 동안: 단추가 "분석하는 중"이고 다시 눌러도 또 부르지 않으며 로딩 세 단계가 보임. 못 하면 멈추고 까닭과 "다시 분석"이 나오며 캠페인을 넣지 않음', started && same && failed);
      read().click();
      await settle();
      end.yes(await realExtract(g));
      await until(() => analyzed());
      const n = S.doc.conditions.length, done = n > 0 && $('cond-title').textContent === `지킬 조건 ${n}개` && all('#read-conds .d-cond').length === n && q('#cond-card .d-done-chip').textContent === '분석 끝'
        && read().textContent === '다시 분석' && !$('choose-draft').hasAttribute('aria-disabled') && why().textContent === `조건 ${n}개에 맞춰 몇 가지를 물어본 뒤 초안을 만들어요` && calls === 2;
      type($('guide'), g + '\n- 지어낸 한 줄');
      const changed = read().textContent === '가이드 분석' && $('choose-draft').getAttribute('aria-disabled') === 'true';
      ok('분석이 끝나면 "지킬 조건 N개"와 "다시 분석"이 나오고 "초안 만들기"가 켜짐. 가이드를 고치면 다시 분석 전으로 돌아감', done && changed);
      Api.extract = realExtract;
      const added = PromPatchVault.all().find(c => c.guide === g);
      if (added) await PromPatchVault.remove(added.id);
      // 로딩은 시간으로 끝나지 않아요: 마지막(또는 to가 정한) 단계에서 기다려요
      const l = loading({ id: 'x-load', title: '지어낸 로딩', steps: ['하나', '둘', '셋', '넷'], every: 5 }), at = () => [...l.node.querySelectorAll('li')].map(li => li.className || '-').join();
      l.to(0, 1);
      await new Promise(r => setTimeout(r, 60));
      const held = at() === 'done,now,-,-';
      l.to(2, 3);
      await new Promise(r => setTimeout(r, 60));
      ok('로딩: 시간에 따라 나아가지만 정한 단계에서 기다리고, 혼자 끝나지 않음', held && at() === 'done,done,done,now' && l.node.querySelector('[role="progressbar"]').getAttribute('aria-valuenow') === '88');
      l.stop();
    }
    type($('guide'), '');
    q('[data-campaign="cselftest1"] .vault-name').click();
    await settle();
    // 확인 창 하나 (2026-12-16 새 시안. 전에는 이름, 가이드 확인, AI 안내가 하나씩 떴어요). 처음 본 안내를 다시 묻게 하려면 이렇게 지워요
    const unsee = () => { localStorage.removeItem('pp.aiNotice'); S.aiNotice = false; };
    const okBtn = () => $('draft-ask-ok');
    // AI 금지 캠페인: 조건 목록의 ai_ban 칸이 금지면 금지로 본 가이드 문장과 경고가 창 안에 보이고, "알겠습니다"를 눌러야 만들 수 있어요
    {
      const kept = S.doc.ai_ban;
      S.doc.ai_ban = { banned: true, quotes: [{ text: '- 생성형 AI 이용 불가', start: 0, end: 14 }] };
      let called = 0;
      const realDraft = Api.draft;
      Api.draft = async () => { called += 1; throw new Error('지어낸 실패'); };
      await pickDraft();
      const agree = $('ban-warn-ok'), ask1 = $('draft-ask-next');
      for (let i = 0; i < 3; i++) if (!ask1.hidden) ask1.click();      // 마지막 질문까지 (경험 질문은 비워 둬요)
      const warned = $('draft-ask').open && $('draft-product').value === '시험 제품' && $('ban-warn').textContent.includes('이 캠페인은 AI 사용을 막고 있어요.')
        && $('ban-warn').textContent.includes('가이드 문장: "- 생성형 AI 이용 불가"') && q('#draft-ask .d-agree').textContent === '알겠습니다' && !$('draft-ban-ok')
        && !agree.checked && okBtn().disabled && !Draft.banAck();
      agree.click();
      ok('AI 금지 캠페인에서 초안 만들기를 고르면 금지로 본 가이드 문장과 경고가 창에 보이고, "알겠습니다"를 눌러야 만들 수 있음',
        warned && !okBtn().disabled && called === 0);
      q('#draft-ask .d-dlg-x').click();
      await settle();
      ok('확인 창을 취소하면 AI를 부르지 않고, 안내를 본 것도 "알겠습니다"도 남기지 않음', called === 0 && !q('dialog.modal') && !localStorage.getItem('pp.aiNotice') && !Draft.banAck() && !$('draft-box'));
      Api.draft = realDraft;
      if (kept) S.doc.ai_ban = kept; else delete S.doc.ai_ban;
      Draft.forget();
      render();
    }
    // 최대를 읽지 못하던 때 저장한 캠페인 (2026-12-29): 열면 조건 이름과 숫자를 바로잡고, 그 항목의 지난 결과는 다시 점검하라고 해요
    {
      const realConditions = Api.conditions, was = clone(VAULT.get('cselftest1')), quote = { text: '사진은 20장 이하', start: 0, end: 9 };
      const row = (id, params, label) => ({ id, type: 'photo_count', label, countable: true, params, guide_quote: quote });
      const old = { ...was.doc, version: '0.4', conditions: [row('c1', { min: 20 }, '사진 20장 이상')] };
      const now = { ...old, version: '0.5', conditions: [row('c1', { max: 20 }, '사진 20장 이하')] };
      await VAULT.edit('cselftest1', { doc: old, made: null, check: { mine: null, result: { version: '0.4', results: [{ condition_id: 'c1', label: '사진 20장 이상', status: 'missing', group: 'fix', note: '옛 숫자로 본 결과', draft_spans: [] }], principles: [], tips: [] } } });
      Api.conditions = async () => now;
      openSaved(VAULT.get('cselftest1'), false);
      const fixed = await until(() => S.original && S.original.version === '0.5');
      const kept = VAULT.get('cselftest1'), first = kept.check.result.results[0];
      ok('0.4로 저장한 캠페인을 열면 "이상"으로 잘못 읽은 최대를 바로잡고, 지난 결과는 직접 확인으로 바꿈', fixed && kept.doc.conditions[0].label === '사진 20장 이하' && first.status === 'hold' && first.label === '사진 20장 이하');
      await VAULT.edit('cselftest1', { doc: old });
      Api.conditions = async () => { throw new Error('지어낸 실패'); };
      openSaved(VAULT.get('cselftest1'), false);
      await settle();
      ok('바로잡기에 실패해도 저장한 캠페인은 그대로 열림', S.campaign === 'cselftest1' && S.original.version === '0.4');
      Api.conditions = realConditions;
      await VAULT.edit('cselftest1', was);
      openSaved(VAULT.get('cselftest1'), false);
      await settle();
    }
    // "검색어 바꾸기" (2026-12-15 결정): 이름과 검색어는 캠페인마다 처음 한 번만 물어요. 그 뒤에는 "초안 만들기" 옆의 링크로 바꿔요
    {
      const first = !$('words-change');
      await pickDraft();
      type($('draft-words'), '처음 검색어');
      await passAsk(() => !!$('draft-fail') && !q('dialog.modal'));
      openSaved(VAULT.get('cselftest1'), false);          // 캠페인을 다시 열어도 본 것으로 남아요
      await settle();
      const link = $('words-change'), beside = !!link && link.textContent === '검색어 바꾸기' && link.parentElement === $('choose-draft').parentElement;
      await pickDraft();
      const skipped = $('draft-product').value === '시험 제품' && $('draft-words').value === '처음 검색어' && !$('draft-ban-ok').checked;      // 다시 물을 때는 적은 이름과 검색어가 채워져 있어요. 확인은 다시 해요
      $('draft-ask-cancel').click();
      await until(() => !q('dialog.modal'));
      $('words-change').click();
      await until(() => !!$('draft-words'));
      const was = $('draft-words').value, noAi = !$('draft-ban-ok') && !$('ai-notice');
      type($('draft-words'), '');
      okBtn().click();
      await until(() => !q('dialog.modal') && VAULT.get('cselftest1').words === '');
      ok('다시 초안을 만들 때 적어 둔 이름과 검색어는 채워져 있고 가이드 확인만 빈 채로 시작함. 초안을 만들지 않고도 "초안 만들기" 옆의 "검색어 바꾸기"로 바꿈',
        first && beside && skipped && noAi && was === '처음 검색어' && S.view === 'input' && !$('draft-busy'));
      Draft.forget();
      unsee();
      render();
    }
    // 제품 이름 칸 (#142): 보관함의 이름을 채워 두고, 비우면 단추가 꺼지고, 적으면 켜지며 보관함 캠페인에 같이 저장해요
    {
      await pickDraft();
      const filled = $('draft-product').value === '시험 제품' && $('draft-product-help').textContent === '이 이름으로 초안을 써요.'      // 가이드에서 찾은 이름이 아니에요;
      const pageOf = id => $(id).closest('.d-qpage'), shown = () => all('#draft-ask .d-qpage').findIndex(p => !p.hidden);
      const firstPage = shown() === 0 && pageOf('draft-product').hidden === false && !all('#draft-ask .d-choice').some(b => b.getAttribute('aria-pressed') !== 'false') && !$('draft-ask-next').disabled && $('draft-ask-skip').hidden;
      $('draft-ask-next').click();
      const second = shown() === 1 && $('draft-ask-moment').placeholder === '예: 처음 봤을 때 생각보다 커서 놀랐어요' && !$('draft-ask-skip').hidden && !$('draft-ask-moment').value;
      $('draft-ask-skip').click();
      ok('질문 창: 이름은 채워 두고 나머지는 안 고른 채로 시작하며, 안 골라도 "다음"으로 감. 꼭 넣을 조건이 없는 가이드는 그 질문을 빼고 셋. 이름·확인 질문에는 건너뛰기가 없음', firstPage && second && shown() === 2
        && all('#draft-ask .d-qbar i').length === 3 && q('#draft-ask .d-qn').textContent === '질문 3 / 3' && $('draft-ask-skip').hidden && !okBtn().hidden);
      const waited = okBtn().disabled && !$('draft-ban-ok').checked && !Draft.banOk() && $('draft-ask').textContent.includes('가이드에 AI 사용 금지가 없는지 확인해 주세요.');
      $('draft-ban-ok').click();
      const enabled = !okBtn().disabled;
      ok('가이드 확인: 칸을 누르기 전에는 단추가 꺼져 있고, 누르면 켜짐', waited && enabled);
      ok('처음 초안을 만들 때는 생성형 AI를 쓴다는 것과 무엇이 가는지를 보여 주고, 아직 AI를 부르지 않음',
        $('ai-notice').textContent.includes('생성형 AI(Claude)') && $('ai-notice').textContent.includes('가이드와 제품 이름, 적은 검색어, 말투 카드, 적은 답')
        && !$('draft-busy') && !$('draft-fail') && !localStorage.getItem('pp.aiNotice'));
      type($('draft-product'), '');
      const off = okBtn().disabled && $('draft-ask-next').disabled && $('draft-product-help').textContent.includes('못 찾았어요');
      type($('draft-product'), '지어낸 빵집');
      const on = !okBtn().disabled;
      $('draft-words').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));      // Enter는 확인이에요
      await passAsk(() => !!$('draft-fail') && !q('dialog.modal'));
      const kept = VAULT.get('cselftest1').product === '지어낸 빵집' && VAULT.get('cselftest1').words === '';      // 검색어는 비웠어도 창을 본 표시로 남아요
      const read = Draft.guessProduct('[광고] 물결 찻집 2인 이용권 안내', { conditions: [], product_name: '물결 찻집' }) === '물결 찻집';      // 가이드를 읽으면서 찾은 이름 (2026-12-19)
      const guessed = read && Draft.guessProduct('지어낸 안내\n- 제품명 : 솔빛 크림\n', null) === '솔빛 크림' && Draft.guessProduct('업체명: ○○베이커리', null) === ''
        && Draft.guessProduct('안내만 있어요', { conditions: [{ type: 'exact_phrase', params: { allowed: '이슬결' } }] }) === '이슬결';
      ok('제품 이름 칸: 보관함의 이름을 채워 두고, 비우면 단추가 꺼지고, 적고 Enter를 누르면 넘어가며 보관함 캠페인에 같이 저장함. 가이드의 "제품명:" 줄과 정한 표기에서 찾고 빈자리(○○)는 채우지 않음',
        filled && off && on && kept && guessed && Draft.banOk());
      ok('확인하면 안내를 본 것만 이 기기에 기억하고, 예시 모드에서는 AI 초안을 만들 수 없다고 알려 줌',
        $('draft-fail').textContent.includes('체험용 예시') && localStorage.getItem('pp.aiNotice') === 'true' && !q('dialog.modal'));
      {
        // 못 만들었을 때 (2026-12-06): "다시 만들기"를 누르면 이미 본 확인 창 없이 한 번 더 해요
        const realDraft = Api.draft;
        let again = 0, lines = false;                  // 만드는 동안에는 로딩 네 단계가 보여요 (2026-12-16)
        Api.draft = async () => { again += 1; lines = !!$('draft-busy') && all('#main .d-load .d-lsteps li').length === 4; throw new Error('지어낸 실패'); };
        const had = !!$('draft-retry') && $('draft-retry').textContent === '다시 만들기' && !$('draft-out');
        $('draft-retry').click();
        ok('초안을 못 만들면 "다시 만들기" 단추가 있고, 누르면 확인 창을 다시 띄우지 않고 한 번 더 만듦',
          had && await until(() => again === 1 && !!$('draft-fail') && $('draft-fail').textContent === '지어낸 실패') && !q('dialog.modal') && !!$('draft-retry')
          && lines && !q('#main .d-load'));
        Api.draft = realDraft;
      }
      setProduct('시험 제품', true);
      await settle();
    }
    // 캠페인 이름 (2026-12-19 카티 결정): 가이드에서 이름을 못 찾아 가이드 첫 줄이 이름이면 질문 창에 적은 이름으로. 블로거가 적은 이름은 그대로예요
    {
      const id = S.campaign, was = PromPatchVault.get(id), name0 = was.name, product0 = S.product, found0 = S.doc.product_name, now = () => PromPatchVault.get(id).name;
      delete S.doc.product_name;
      await PromPatchVault.keep(id, { name: Calendar.nameOf(was.guide) });
      setProduct('지어낸 이름', true);
      await settle();
      const first = now();
      await PromPatchVault.keep(id, { name: '내가 적은 이름' });
      setProduct('다른 이름', true);
      await settle();
      ok('가이드 첫 줄이 이름이 된 캠페인은 질문 창에 적은 이름으로 바꾸고, 블로거가 적은 캠페인 이름은 바꾸지 않음', first === '지어낸 이름' && now() === '내가 적은 이름', `${first} / ${now()}`);
      // 글 설계도 질문 창의 답이 바뀌면 다시 받아요
      const reader0 = S.reader;
      S.reader = { guide: readerGuide(), result: {} };
      answered();
      ok('질문 창의 답이 바뀌면 받아 둔 글 설계를 다시 받게 함', S.reader.old === true && S.readerRun === null);
      S.reader = reader0;
      if (found0 !== undefined) S.doc.product_name = found0;
      S.product = product0;
      await PromPatchVault.keep(id, { name: name0 });
    }
    // 질문 넷 → 메모 → 같은 창의 로딩과 끝 (2026-12-16 시안 2)
    {
      const realDraft = Api.draft, conds = S.doc.conditions, guide0 = S.readGuide, quote = { text: '지어낸', start: 0, end: 3 };
      const topic = (id, type, label, params) => ({ id, type, label, countable: type !== 'judgment', params, guide_quote: quote });
      const doc = { conditions: [topic('q1', 'judgment', '메뉴 언급', { question: '있는가' }), topic('q2', 'judgment', '창가 자리 언급', { question: '있는가' }),
        topic('q8', 'photo_count', '착용샷 사진', { subject: '착용샷', min: 1 }), topic('q9', 'judgment', '컵을 든 모습', { question: '있는가', about: 'photo' }), topic('q10', 'judgment', '받은 컵으로 단독 촬영', { question: '있는가' }),
        topic('q3', 'judgment', '다른 가게와 비교하지 않기', { question: '없는가' }), topic('q4', 'judgment', '1인 좌석에 대한 느낌', { question: '있는가' }), topic('q5', 'photo_count', 'GIF 1개', { gif: true, min: 1 }),
        topic('q6', 'link', '링크 1개', {}), topic('q7', 'judgment', '밝은 분위기의 사진', { question: '밝은가', about: 'photo' })] };
      const made = Draft.asksOf(doc);
      ok('질문 칸은 가이드 조건에서 코드로 만듦: 글로 적을 조건만이고 사진 조건·금지·링크는 뺌 (2026-12-19). 맞는 질문이 없으면 어느 조건에나 맞는 말로 물음', made.map(a => `${a.topic}|${a.q}`).join(' / ')
        === '메뉴|무엇을 먹었고, 맛은 어땠나요? / 창가 자리|창가 자리에서 무엇이 보였나요? / 1인 좌석|\'1인 좌석\', 어땠나요?'
        && made[2].hint === '눈에 띈 점이나 좋았던 점을 한두 문장으로 적어 주세요'
        && Draft.asksOf({ conditions: [topic('s1', 'photo_count', '손등 사진', { subject: '제품을 손등에 바른 사진', min: 1 }), topic('s2', 'photo_count', '책상 사진', { subject: '책상 위에서 찍은 제품', min: 1 }),
          topic('s3', 'judgment', '글 순서: 외관, 메뉴판, 빵, 음료', { question: '순서' }), topic('s4', 'judgment', '직접 방문해 솔직하게 작성', { question: '솔직한가' })] }).map(a => a.q).join(' / ')
          === '외관에서 무엇이 먼저 눈에 들어왔나요? / 메뉴판에서 무엇을 골랐고, 빵 맛은 어땠나요? / 음료는 무엇을 골랐고, 맛은 어땠나요?'
        && Draft.asksOf({ conditions: ['가', '나', '다', '라', '마'].map((x, i) => topic(`r${i}`, 'judgment', `${x}${x} 코너 언급`, { question: '있는가' })) }).length === 4);
      const asked = (...labels) => Draft.asksOf({ conditions: labels.map((l, i) => (Array.isArray(l) ? topic(`m${i}`, 'judgment', l[0], { question: `가이드의 이 내용을 글에 적었는가: ${l.slice(1).join(' / ')}` }) : topic(`m${i}`, 'judgment', l, { question: '적었는가' }))) }).map(a => a.topic).join(' | ');
      ok('묶은 미션은 겪은 일을 묻는 줄을 먼저 묻고, 글 조건은 가운뎃점에서 나누지 않으며, 끝의 "언급"은 뗌 (2026-12-19)', asked('반죽 재료 언급', ['매듭 순서 등 4가지', '평매듭·감기매듭 같은 종류별 순서 소개', '부록 도안으로 컵 받침을 엮은 경험 소개', '전에 보던 책과 견줘 좋았던 점 작성', '저자 이름 소개'])
        === '부록 도안으로 컵 받침을 엮은 경험 | 전에 보던 책과 견줘 좋았던 점 | 반죽 재료 | 매듭 순서' && asked('짧은형·긴형 매듭 순서', '체험단 배너 넣기') === '짧은형·긴형 매듭 순서');
      // 글 순서는 이름이 아니라 가이드 줄에서 읽어, 겪어야 쓸 수 있는 장면만 나눠 물어요 (2026-12-22)
      {
        const from = (text, label = '글 순서', more = []) => Draft.asksOf({ conditions: [{ ...topic('o1', 'judgment', label, { question: '순서' }), guide_quote: { text, start: 0, end: text.length } }, ...more] });
        const topics = (...a) => from(...a).map(x => x.topic).join(' | ');
        ok('이름이 "글 순서"뿐이어도 가이드의 순서 줄을 읽어 많아야 네 칸으로 나눠 물음 (2026-12-22)', topics('- 글 순서: 외관 → 메뉴판 → 빵 → 음료 → 테라스') === '외관 | 메뉴판, 빵 | 음료 | 테라스'
          && topics('주차장, 입구, 작업실, 가마, 완성품, 총평 순으로 써 주세요') === '주차장, 입구 | 작업실, 가마 | 완성품'
          && topics('본문 구성은 인사 > 상자 > 물레 > 지도') === '상자 | 물레', topics('- 글 순서: 외관 → 메뉴판 → 빵 → 음료 → 테라스'));
        const asMission = (...lines) => Draft.asksOf({ conditions: [{ ...topic('o9', 'judgment', '글 순서', { question: `가이드의 이 내용을 글에 적었는가: ${lines.join(' / ')}` }), guide_quote: { text: lines[0], start: 0, end: lines[0].length } }] }).map(a => a.topic).join(' | ');
        ok('글 순서가 묶은 미션으로 와도 장면을 나눠 묻고, "과정을 순서대로"는 글 순서로 읽지 않음 (2026-12-22)', asMission('글 순서: 외관 → 물레 → 가마') === '외관 | 물레 | 가마'
          && !asMission('흙 고르기, 물레 과정을 순서대로 담아 주세요').includes('|'), [asMission('글 순서: 외관 → 물레 → 가마'), asMission('흙 고르기, 물레 과정을 순서대로 담아 주세요')]);
        ok('내용 없는 이름과, 장면이 없는 순서 줄은 묻지 않음 (2026-12-22)', from('글 순서대로 써 주세요').length === 0 && from('글 순서: 인사 → 가게 소개 → 지도').length === 0
          && Draft.asksOf({ conditions: ['글 순서', '필수 문장', '제목 형식', '강조 내용', '필수 언급 내용'].map((l, i) => topic(`e${i}`, 'judgment', l, { question: '있는가' })) }).length === 0);
        ok('글 순서로 이미 물은 것은 다른 조건으로 또 묻지 않음 (2026-12-22)', topics('글 순서: 외관 → 물레', '글 순서', [topic('o2', 'judgment', '외관 언급', { question: '있는가' }), topic('o3', 'judgment', '유약 고르기', { question: '있는가' })]) === '외관 | 물레 | 유약 고르기');
      }
      // 2026-12-19 카티 결정: 특장점은 맨 앞에서 묻고, 같은 것은 한 번만, 짧게. 그런 사정이 있는 사람에게만 하는 줄은 묻지 않아요. 모두 지어낸 조건이에요
      {
        const row = (i, label, text, question = '적었는가') => ({ ...topic(`n${i}`, 'judgment', label, { question }), guide_quote: { text, start: 0, end: text.length } });
        const missions = list => `가이드의 이 내용을 글에 적었는가: ${list.join(' / ')}`;
        const got = Draft.asksOf({ conditions: [row(1, '고양이 사용 모습', '고양이가 있는 분들은 같이 쓰는 모습을 넣어 주세요', '있는가'), row(2, '소개할 내용', '지어낸 묶음',
          missions(['책 속 매듭 도안을 소품에 이용했던 방식', '매듭 도안으로 직접 만든 소품', '다른 매듭책과 비교해 편했던 점'])),
          row(3, '제품 특장점 소개', '특장점 꼭 적기'), row(4, '가게 특징 반영', '특징을 반영해 주세요')] });
        ok('특장점을 쓰라는 조건은 맨 앞에서 묻고, 겹치는 줄은 한 번만 짧게 물으며, "있는 분들은" 줄과 "반영"은 묻지 않음 (2026-12-19)', got.map(a => `${a.topic}|${a.q}`).join(' / ')
          === '특장점|어떤 점이 가장 좋았나요? / 책 속 매듭 도안을 소품에 이용했던 방식|도안, 어떻게 써 봤나요? / 다른 매듭책과 비교해 편했던 점|비교해 보니 무엇이 달랐나요?', got.map(a => a.q).join(' / '));
      }
      ok('방문인지 제품인지는 업종 값으로만 나눔: 가이드의 낱말은 보지 않고, 모르면 방문, 기자단은 따로 (2026-12-30)', ['visit', 'ship', 'online'].map(meet => Draft.tripOf({ industry: { kind: '교육·도서', meet } }, '택배 배송')).join() === 'visit,product,online'
        && Draft.tripOf({}, '제품은 택배로 배송돼요') === 'visit' && Draft.tripOf({ campaign_type: '기자단', industry: { kind: '기타', meet: 'ship' } }) === 'press');
      {
      const row = (text, from) => ({ kind: 'text', text, parts: [{ text, from: [from], example: from === 'example' }] }), ex = [1, 2, 3, 4, 5, 6].map(i => row(`[예시] ${i}번 문장이에요.`, 'example'));
      const spots = blocks => [...new Set(Draft.todos({ blocks }).map(t => t.head))].join('|');
      ok('소제목이 없는 초안의 바꿀 곳은 문단 다섯씩 묶고, 여는 문장은 소제목으로 보지 않음 (2026-12-19)', spots([row('모래알 공방을 소개해 드릴게요.', 'head'), ...ex]) === '1~5번째 문단|6~7번째 문단'
        && spots(ex) === '1~5번째 문단|6번째 문단' && spots([row('찾아가는 길', 'head'), ...ex]) === '찾아가는 길');
      }
      {
        const n = (kind, meet, said = '') => Draft.nudgeOf({ industry: { kind, meet } }, said).join('|');
        ok('더 떠올리게 묻는 질문은 그 업종의 칸에서 고르고, 이미 답한 것은 빼며, 기자단이면 아무것도 묻지 않음 (2026-12-30)',
          n('음식점', 'visit') === '무엇을 먹었고, 맛은 어땠나요?|앉은 자리에서 무엇이 보였나요?|양은 어느 정도였나요?' && n('음식점', 'visit', '국수가 매콤했고 다 먹었어요') === '앉은 자리에서 무엇이 보였나요?|양은 어느 정도였나요?'
          && n('반려동물', 'ship', '강아지가 바로 달려왔어요').startsWith('언제 얼마나 줬나요?') && n('숙박·여행', 'visit').startsWith('방에 들어가서') && n('없는 업종', 'visit') === n('기타', 'visit')
          && Draft.nudgeOf({ campaign_type: '기자단', industry: { kind: '카페·디저트', meet: 'visit' } }, '').length === 0, n('반려동물', 'ship', '강아지가 바로 달려왔어요'));
        const first = (kind, meet) => { const t = Draft.asksFor({ industry: { kind, meet } }); return `${t.when[0]} ${t.who[0]} ${t.when[2](t.when[1][0])} ${t.who[2](t.who[1][0])}`; };
        ok('언제와 누구를 묻는 말과 고른 답의 문장이 업종과 방문·배송에 맞고, 병원은 누구에게 추천할지 묻지 않음 (2026-12-30)',
          first('카페·디저트', 'visit') === '언제 다녀왔나요? 누구와 갔나요? 평일 오전에 다녀왔어요 혼자 갔어요' && first('생활·리빙', 'ship') === '언제부터 써 봤나요? 누가 썼나요? 오늘 처음 써 봤어요 제가 썼어요'
          && ['식품', '음식점', '카페·디저트'].every(k => first(k, 'ship') === '언제 먹어 봤나요? 누가 먹었나요? 아침에 먹어 봤어요 제가 먹었어요') && first('숙박·여행', 'visit') === '언제 묵었나요? 누구와 갔나요? 평일에 묵었어요 혼자 갔어요'
          && first('교육·도서', 'online') === '언제부터 들었나요? 누가 들었나요? 오늘 처음 들었어요 제가 들었어요' && first('반려동물', 'ship') === '언제부터 써 봤나요? 누구에게 줬나요? 오늘 처음 써 봤어요 강아지에게 줬어요'
          && !Draft.asksFor({ industry: { kind: '병원', meet: 'visit' } }).fans && !!Draft.asksFor({ industry: { kind: '숙박·여행', meet: 'visit' } }).fans, first('식품', 'ship'));
        const told = [['콩고물 쏟음, 창가 못 앉음', 2], ['카페에 감. 고양이 있음.', 2], ['밤, 대추, 잣이 들어 있었어요', 1], ['줄을 15분 섰어요. 비빔국수가 매콤했어요. 김치가 시원했어요.', 3], ['라떼 마심, 케이크 먹음, 사진 찍음', 3], ['라떼가 고소했어요 또 시켰어요', 2],
          ['양이 많아서, 반은 포장했어요', 1], ['무게 1.8kg, 폭 12cm였어요', 1], ['떡볶이, 튀김, 순대 먹음', 1], ['주차 불편함, 창가 자리 좋음', 2], ['콩고물 쏟음\n창가 못 앉음', 2], ['', 0], ['ㅋㅋㅋ', 0]].filter(([s, want]) => Draft.deedsOf(s) !== want);
        ok('겪은 일은 끊어 적어도 하나씩 세고, 늘어놓은 것은 하나로 셈 (2026-12-30)', !told.length, JSON.stringify(told));
      }
      let sent = null, answer = null;
      Api.draft = (d, request) => { sent = request; return new Promise((yes, no) => { answer = { yes, no }; }); };
      const open = async () => { S.doc.conditions = [...conds, ...doc.conditions]; await pickDraft(); };
      const press = text => all('#draft-ask .d-choice').find(b => b.textContent === text).click();
      const bigText = () => q('#draft-ask .d-load-t').textContent;
      Draft.forget();                       // 앞 시험에서 안내를 이미 봤어요
      await open();
      const four = q('#draft-ask .d-qn').textContent === '질문 1 / 4' && $('draft-ask').getAttribute('aria-labelledby') === 'draft-ask-title';
      press('평일 오전'); press('평일 오후'); press('친구'); press('친구');           // 하나만 고르고, 다시 누르면 풀려요
      $('draft-ask-next').click();
      const tags = all('#draft-ask .d-from').map(e => e.textContent).join() === '가이드: 메뉴,가이드: 창가 자리,가이드: 1인 좌석' && document.activeElement === $('draft-ask-0');
      type($('draft-ask-0'), '라떼가 고소했어요\n또 시켰어요');
      $('draft-ask-next').click();
      press('아이와 갈 곳 찾는 사람'); press('혼자 쉬고 싶은 사람');
      type($('draft-ask-moment'), '내돈내산으로 다녀왔어요');
      const told = $('draft-ask-denial').textContent.includes('"내돈내산"') && $('draft-ask-denial').textContent.includes('협찬 글에는 이 말을 쓸 수 없어요');           // 대가를 숨기는 말은 바로 알려요
      type($('draft-ask-moment'), '문을 열자 빵 냄새가 났어요');
      const quiet = $('draft-ask-denial').textContent === '';
      $('draft-ask-next').click();
      $('draft-ban-ok').click();
      // 답이 적으면 창 안의 한 줄로만 알려요 (2026-12-30 카티 결정. 전에는 만들기 전에 창이 하나 더 떴어요)
      const light = $('draft-ask-enough').textContent, ideas = $('draft-more-asks').textContent;
      okBtn().click();
      await until(() => !!answer);
      ok('답이 적으면 겪은 일의 수와 "더 적으면 [예시]가 줄어요"를 한 줄로 알리고, 막거나 다시 묻지 않고 바로 만듦', light === '겪은 일 3개 적었어요. 더 적으면 [예시]가 줄어요.' && ideas.startsWith('이런 것도 떠올려 보세요. ') && !ideas.includes('맛은 어땠나요') && !q('#draft-nudge'), `${light} / ${ideas}`);
      const tail = '혼자 쉬고 싶은 사람에게 추천해요\n아이와 갈 곳 찾는 사람에게 추천해요', kept0 = `평일 오후에 다녀왔어요\n[메뉴] 라떼가 고소했어요 또 시켰어요\n[첫 문단] 문을 열자 빵 냄새가 났어요\n${tail}`;
      const want = `첫 문단에 쓸 경험: 문을 열자 빵 냄새가 났어요\n평일 오후에 다녀왔어요\n라떼가 고소했어요 또 시켰어요\n${tail}`;      // 보낼 때는 이름표를 빼요 (지어낸 "메뉴가 …"가 메모의 말로 세어지지 않게)
      ok('질문 넷: 조건마다 "가이드: ○○"가 붙고, 적은 답만 경험 메모 줄로 처음 초안 요청에 실림 (비운 칸은 안 실림). 대가를 숨기는 말은 창에서 알림', four && tags && told && quiet && !!sent && sent.memo === want && !('previous' in sent));
      const wait4 = bigText() === '초안을 만들고 있어요' && all('#draft-ask .d-lsteps li').map(li => li.textContent).join() === '답을 글 재료로 정리하기,글 설계 만들기,초안 쓰기,가이드와 맞춰 보기'
        && all('#draft-ask .d-lsteps li')[2].className === 'now' && !$('draft-ask-see') && !q('#draft-ask .d-q .modal-row') && S.view === 'input';
      answer.no(new Error('지어낸 실패'));
      await until(() => !!$('draft-ask-fail'));
      const fail1 = $('draft-ask-fail-line').textContent === '지어낸 실패' && $('draft-ask-retry').textContent === '다시 만들기' && !q('#draft-ask .d-load-bar');
      answer = sent = null;
      $('draft-ask-retry').click();
      await until(() => !!answer);
      const again = !!sent && sent.memo === want;                                   // 다시 만들 때 질문을 다시 묻지 않아요
      const ex = '[예시] 지어낸 문장이에요.';
      answer.yes({ version: '0.7', model: 'claude-sonnet-5-5', title: '지어낸 제목', examples: 1, blocks: [{ kind: 'text', text: ex, parts: [{ text: ex, from: ['example'], example: true }] }],
        progress: { items: 1, kept: 1, examples: 1, chars_short: 0, photos: 0 }, left: [] });
      await until(() => !!$('draft-ask-see'));
      const readyNow = bigText() === '초안이 준비됐어요' && $('draft-ask-ready-line').textContent === '[예시] 문장 1곳을 내 경험으로 바꿔 주세요.' && all('#draft-ask .d-lsteps li').every(li => li.className === 'done') && S.view === 'input';
      $('draft-ask-see').click();
      await settle();
      ok('만드는 동안 같은 창에 로딩 네 단계가 보이고 끝은 답이 왔을 때. 못 만들면 까닭과 "다시 만들기", 다 되면 "초안 보기"로 초안 화면에 가며 적은 답이 캠페인에 남음', wait4 && fail1 && again && readyNow
        && S.view === 'draft' && !!$('draft-text') && PromPatchVault.made(S.campaign).memo === kept0 && !q('dialog.modal'));
      // "답 고쳐서 다시 만들기" (2026-12-18 카티 결정): 질문 창이 전에 적은 답으로 채워져 열려요. 예전에 메모 칸에 적어 둔 줄(이름표가 없는 줄)은
      // 마지막 쪽의 칸에 보여 줘요 (보이지 않는 채로 AI로 가지 않게). 건너뛰면 고치던 것만 되돌려요
      const firstDraft = Draft.current();
      Draft.restore({ result: firstDraft, memo: `${kept0}\n주차가 불편했음` }, true);
      render();
      S.doc.conditions = [...conds, ...doc.conditions];
      $('draft-redo-go').click();
      await until(() => !!$('draft-ask'));
      const back = all('#draft-ask .d-choice').filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent).join() === '평일 오후,혼자 쉬고 싶은 사람,아이와 갈 곳 찾는 사람'
        && $('draft-ask-0').value === '라떼가 고소했어요 또 시켰어요';
      $('draft-ask-next').click();
      type($('draft-ask-0'), '');
      type($('draft-ask-1'), '고치다 만 말');
      $('draft-ask-skip').click();
      $('draft-ask-skip').click();
      $('draft-ban-ok').click();
      const oldLine = $('draft-ask-more').value === '주차가 불편했음';
      // 끝의 "더 적고 싶은 이야기" 칸과 글자 수 안내 (2026-12-22 카티 결정)
      {
        const say = () => $('draft-ask-enough').textContent, keptConds = S.doc.conditions, more = $('draft-ask-more');
        const roomy = all('#draft-ask textarea').every(t => t.maxLength === 400) && q('label[for="draft-ask-more"]').textContent === '더 적고 싶은 이야기';
        S.doc.conditions = [{ id: 'c90', type: 'length', label: '글자 수', countable: true, params: { min: 1000, count_spaces: true }, guide_quote: { text: '1000자', start: 0, end: 5 } }];
        const need = Draft.answerNeed(S.doc);
        S.doc.conditions = keptConds;
        const before = say();
        type(more, `${more.value}, 창가 못 앉음`);
        const grows = Number(before.match(/겪은 일 (\d+)개/)[1]) + 1 === Number(say().match(/겪은 일 (\d+)개/)[1]);
        type(more, '주차가 불편했음');
        ok('질문 칸은 400자까지이고, 맨 끝에 "더 적고 싶은 이야기" 칸과 겪은 일을 몇 개 적었는지가 있음', roomy && grows && need === 1000, JSON.stringify([before, say(), need]));
      }
      answer = sent = null;
      // 새로 만들기 전에 한 번 더 물어요. 취소하면 질문 창으로 돌아오고 초안은 그대로예요
      okBtn().click();
      await until(() => !!$('draft-redo'));
      const warns = $('draft-redo').textContent.includes('지금 초안에서 고친 내용은 사라져요') && !sent;
      $('draft-redo').querySelector('.modal-row button:not(.primary)').click();
      await until(() => !$('draft-redo'));
      await settle();
      const stayed = !!$('draft-ask') && !okBtn().hidden && !sent && Draft.current() === firstDraft;
      okBtn().click();
      await until(() => !!$('draft-redo'));
      $('draft-redo-ok').click();
      await until(() => !!answer);
      ok('다시 만들기 전에 "지금 초안에서 고친 내용은 사라져요"를 묻고, 취소하면 질문 창으로 돌아와 초안이 그대로임. 전에 적어 둔 메모는 칸으로 보임', oldLine && warns && stayed && !('previous' in sent));
      const kept = !!sent && sent.memo === `${want}\n주차가 불편했음`;
      // 만드는 동안 창을 닫으면 초안 화면에서 이어서 보여요
      q('#draft-ask .d-dlg-x').click();
      await until(() => S.view === 'draft' && !q('dialog.modal'));
      const follows = !!$('draft-busy') && all('#main .d-lsteps li').length === 4;
      answer.no(new Error('지어낸 실패'));
      await until(() => !$('draft-busy'));
      ok('다시 물을 때는 적은 답이 채워져 있고, 건너뛰면 고치던 것만 되돌리며 전에 적어 둔 메모 줄은 그대로임. 만드는 동안 창을 닫으면 초안 화면에서 로딩이 이어짐', back && kept && follows);
      // "직접 적기" (2026-12-19 카티 결정): 고르는 질문마다 짧은 칸이 열리고, 적은 말은 고른 답처럼 보내고, 다시 열면 채워져 있어요
      {
        await toInput();
        Draft.forget();
        await open();
        const own = i => all('#draft-ask .d-choice').filter(b => b.textContent === '직접 적기')[i], on = b => b.getAttribute('aria-pressed') === 'true', when = $('draft-own-when'), who = $('draft-own-who'), fans = $('draft-own-fans');
        const shut = all('#draft-ask .d-own').length === 3 && all('#draft-ask .d-own').every(e => e.hidden && e.maxLength === 30);
        press('평일 오전');
        own(0).click();
        const swapped = on(own(0)) && !on(all('#draft-ask .d-choice')[0]) && !when.hidden && document.activeElement === when;
        type(when, '지난주 토요일');
        own(1).click();
        type(who, '직장 동료');
        press('친구');                                    // 다른 답을 고르면 칸이 닫히고 적던 말은 보내지 않아요
        const closed = who.hidden && !on(own(1));
        $('draft-ask-next').click();
        $('draft-ask-next').click();
        press('데이트 장소 찾는 사람');
        own(2).click();
        type(fans, ' 캠핑을  좋아하는 사람 ');
        const both = on(own(2)) && all('#draft-ask .d-qpage:not([hidden]) .d-choice').filter(on).length === 2;      // 여러 개 고르는 질문은 같이 골라요
        $('draft-ask-next').click();
        $('draft-ban-ok').click();
        answer = sent = null;
        okBtn().click();
        await until(() => !!answer);
        const memo = '다녀온 때: 지난주 토요일\n친구와 같이 갔어요\n데이트 장소 찾는 사람에게 추천해요\n이런 사람에게 추천해요: 캠핑을 좋아하는 사람', first = !!sent && sent.memo === memo;
        answer.no(new Error('지어낸 실패'));
        await until(() => !!$('draft-ask-close'));
        $('draft-ask-close').click();
        await settle();
        await open();
        const back = !$('draft-own-when').hidden && $('draft-own-when').value === '지난주 토요일' && on(own(0)) && $('draft-own-who').hidden && $('draft-own-fans').value === '캠핑을 좋아하는 사람' && on(own(2)) && $('draft-ask-more').value === '';
        $('draft-ask-next').click();
        $('draft-ask-next').click();
        type($('draft-own-fans'), '고치다 만 말');
        $('draft-ask-skip').click();                       // 건너뛰면 고치던 말만 되돌려요
        $('draft-ban-ok').click();
        answer = sent = null;
        okBtn().click();
        await until(() => !!answer);
        ok('고르는 질문마다 "직접 적기"가 있고, 누르면 30자 칸이 열리며, 적은 말이 고른 답처럼 요청에 실리고 다시 열어도 남아 있음', shut && swapped && closed && both && first && back && sent.memo === memo);
        answer.no(new Error('지어낸 실패'));
        await until(() => !!$('draft-ask-close'));
        $('draft-ask-close').click();
        await settle();
      }
      // 조건이 적은 가이드처럼 메모가 한도를 넘으면 자르지 않고 막아요
      await toInput();
      Draft.forget();
      // 적다 만 답 (2026-12-30): 창을 닫아도 그 캠페인에 남아서 다시 열면 그대로예요. 저장소에서 다시 읽어도 같아요
      {
        await PromPatchVault.edit(S.campaign, { asked: undefined });
        await open();
        const blank = $('draft-ask-moment').value === '';
        type($('draft-ask-moment'), '적다 만 답이에요');
        type($('draft-words'), '적다 만 검색어');
        q('#draft-ask').dispatchEvent(new Event('close'));      // Esc로 닫으면 오는 신호예요
        await settle();
        await PromPatchVault.load();
        const left = (PromPatchVault.get(S.campaign) || {}).asked || {}, words0 = wordsNow();
        await open();
        ok('질문 창에 적다가 닫아도 답과 검색어가 그 캠페인에 남아 다시 열면 그대로임. 지금 검색어는 초안을 만들 때까지 그대로임', blank && left.memo === '[첫 문단] 적다 만 답이에요' && left.words === '적다 만 검색어'
          && words0 !== '적다 만 검색어' && $('draft-ask-moment').value === '적다 만 답이에요' && $('draft-words').value === '적다 만 검색어', JSON.stringify(left));
        $('draft-ask-cancel').click();
        await settle();
      }
      await PromPatchVault.edit(S.campaign, { asked: undefined });      // 적다 만 답이 있으면 그것부터 보여 줘서 비우고 봐요
      Draft.restore({ result: { title: '', blocks: [], examples: 0 }, memo: '가'.repeat(2990) }, true);
      await open();
      type($('draft-ask-0'), '나'.repeat(40));
      $('draft-ban-ok').click();
      ok('적은 답과 메모가 한도를 넘으면 잘라 보내지 않고 줄여 달라고 알림', okBtn().disabled && $('draft-ask-denial').textContent.includes('3,000자까지'));
      $('draft-ask-cancel').click();
      await settle();
      await PromPatchVault.edit(S.campaign, { asked: undefined });
      Draft.restore({ result: { title: '', blocks: [], examples: 0 }, memo: '라떼\n'.repeat(200) }, true);
      await open();
      $('draft-ban-ok').click();
      ok('답이 너무 잘게 나뉘면 만들기 전에 줄여 달라고 알리고 적은 답은 그대로 둠', okBtn().disabled && $('draft-ask-denial').textContent.includes('너무 잘게 나뉘어 있어요') && $('draft-ask-more').value.split('\n').length >= 200);
      $('draft-ask-cancel').click();
      await settle();
      Api.draft = realDraft;
      S.doc.conditions = conds;
      Draft.forget();
      if (S.campaign && PromPatchVault.get(S.campaign)) await PromPatchVault.keep(S.campaign, { made: undefined, aiPrints: undefined, asked: undefined });
      Draft.restore(null, true);
      render();
      await settle();
    }
    // 글 설계 띠의 자리: 화면 맨 위 (두 칸 바로 위의 카드). 오른쪽 칸 안이 아니에요
    const onTop = () => !!$('reader-card') && !$('side').contains($('reader-card')) && q('#main .d-cols').previousElementSibling === $('reader-card');
    // 초안 요청: 질문에 적은 답만 메모로 가고 지난 초안은 보내지 않아요
    {
      await toInput();
      let sent = null;
      const realDraft = Api.draft;
      Api.draft = async (doc, request) => { sent = request; throw new Error('지어낸 실패'); };
      await makeNow();                                    // 경험 질문을 모두 비우면 메모 칸이 요청에 없어요
      Api.draft = realDraft;
      ok('질문을 비우고 만든 처음 초안 요청에는 메모와 지난 초안이 없고, 못 만든 화면에는 "답 고쳐서 다시 만들기"가 없음',
        !!sent && !('memo' in sent) && !('previous' in sent) && !('fix' in sent) && sent.version === '0.10' && sent.product_name === '시험 제품'      // 확인한 제품 이름도 실려요 (#142)
        && !('size' in sent) && !$('draft-size') && !$('draft-grow')      // 글 길이는 가이드를 읽을 때 정해요 (2026-12-13)
        && sent.guide_text === '지어낸 가이드' && !('reader' in sent) && !q('dialog.modal') && !$('draft-redo-go'));
      await toInput();
      ok('처음 화면으로 돌아오면 "만든 초안 보기" 단추가 생기고 "답 고쳐서 다시 만들기"는 없음', !$('draft-redo-go') && !!$('draft-open') && !$('draft-box'));
      // 글 설계를 받았으면 (#155) 초안 요청에 실리고, 그렇다고 한 줄 알려요. 초안 결과 오른쪽에도 그 카드가 그려져서 계약의 칸을 다 채운 지어낸 추천이에요
      const slot = text => ({ text, locked: false, source: 'guess', note: null });
      const heldReader = { version: '0.1', model: 'claude-haiku-5-5', readers: [{ who: '근처 직장인', situation: '점심시간이 짧은', source: 'guide' }],
        reasons: [{ text: '매일 새로 무친 반찬', source: 'guide' }], search: { words: [{ word: '지어낸 동네 백반', source: 'blogger' }], note: null },
        click: { title: slot('[예시] 지어낸 제목'), cover_photo: slot('반찬이 놓인 한 상') },
        read_to_end: { order: [{ part: '반찬 소개', why: '고를 이유예요' }], locked: false, note: null },
        hypothesis: { sentence: '지어낸 문장이에요.', links: {}, grade: 'tentative' }, to_check: [], failed: null };
      S.reader = { guide: readerGuide(), result: heldReader };
      sent = null;
      Api.draft = async (doc, request) => { sent = request; throw new Error('지어낸 실패'); };
      await makeNow();
      Api.draft = realDraft;
      ok('받은 글 설계는 초안 요청에 실림 (#155)', !!sent
        && JSON.stringify(sent.reader) === JSON.stringify({ who: '근처 직장인', situation: '점심시간이 짧은', reasons: ['매일 새로 무친 반찬'], order: ['반찬 소개'], title: '지어낸 제목' }));      // 추천 제목은 표시([예시])를 떼고 실어요 (2026-12-06 밤)
      // 초안 결과 오른쪽 칸 (2026-12-05 카티 결정): 가이드만 넣고 만든 초안도, 받아 둔 추천을 점검 결과와 같은 카드로 보여 줘요.
      // 다시 연 캠페인으로 점검 없이 초안을 만들면 스위치 표시가 오지 않아요. 그래도 받아 둔 것은 보이고, AI를 다시 부르지 않아요
      {
        const realOn = Api.readerOn, realReader = Api.reader;
        let readerCalls = 0;
        Api.reader = async () => { readerCalls += 1; throw new Error('지어낸 실패'); };
        Api.readerOn = () => false;
        S.reader = { guide: readerGuide(), result: heldReader };
        const parts = ['reader-who', 'reader-why', 'reader-order-line'];
        sent = null;
        Api.draft = async (doc, request) => { sent = request; throw new Error('지어낸 실패'); };
        await makeNow();
        ok('가이드만 넣고 만든 초안도 화면 맨 위의 띠에 받아 둔 글 설계(읽을 사람·고를 이유·글 차례)가 보이고 AI를 다시 부르지 않음 (스위치 표시가 없어도)',
          S.chooseWhy.includes('내 글이 없어서') && S.view === 'draft' && onTop()
          && parts.every(id => $('reader-card').contains($(id))) && !$('reader-ask') && readerCalls === 0 && !!sent && !!sent.reader && !q('#reader-click input, #reader-click button'));
        // 서버 답이 스위치가 꺼져 있다고 했으면 초안 결과에도 받아 둔 카드를 보이지 않아요 (점검 결과와 같아요. 스위치가 꺼지면 화면이 전과 같아요)
        const realOff = Api.readerOff;
        Api.readerOff = () => true;
        render();
        await settle();
        ok('서버가 스위치가 꺼져 있다고 알려 줬으면 초안 결과에 받아 둔 글 설계 카드가 없음', S.view === 'draft' && !$('reader-card') && readerCalls === 0);
        Api.readerOff = realOff;
        // 처음 열 때 health로 스위치를 물어요 (2026-12-05): 다시 연 캠페인도 켜져 있으면 받기 단추, 꺼져 있으면 카드 없음. 못 닿으면 전과 같아요
        {
          const realHealth = Api.health, realOnH = Api.readerOn, realOffH = Api.readerOff, held = S.reader;
          let said = null;
          Api.readerOn = () => said === 'on';
          Api.readerOff = () => said === 'off';
          S.reader = null;
          render();
          await settle();
          const before = S.view === 'draft' && !$('reader-card');
          Api.health = async () => { said = 'on'; };
          await askSwitch();
          await settle();
          const onShown = !$('reader-card') && !$('reader-ask') && readerCalls === 0;      // 켜져 있어도 그리기만으로는 부르지 않고, 받아 둔 것이 없으면 카드가 없어요 (2026-12-06 밤)
          S.reader = held;
          said = null;
          Api.health = async () => {};                   // 못 닿음: 모르는 채로 둬요
          await askSwitch();
          await settle();
          const failKept = !!$('reader-who') && readerCalls === 0;
          Api.health = async () => { said = 'off'; };
          await askSwitch();
          await settle();
          const offHidden = !$('reader-card') && readerCalls === 0;
          ok('처음 열 때 health로 스위치를 물음: 켜져 있어도 받아 둔 추천이 없으면 카드 없이 AI를 부르지 않음(그리기만으로는), 꺼져 있으면 카드 없음, 못 닿으면 전과 같음',
            before && onShown && failKept && offHidden);
          Object.assign(Api, { health: realHealth, readerOn: realOnH, readerOff: realOffH });
        }
        // 받아 둔 추천이 없으면 (2026-12-06 밤 카티 결정): 초안을 쓰기 전에 독자 엔진을 한 번 불러요. 못 받으면 추천 없이 초안을 이어 가고 한 줄로 알려요.
        // 스위치 표시가 없으면 부르지 않고 카드도 없어요 (전과 같아요)
        S.reader = null;
        S.readerRun = null;
        Api.readerOn = () => true;
        await makeNow();
        const failedLine = '글 설계를 받지 못했어요.';
        const asking = onTop() && $('reader-hint').textContent === failedLine && !$('reader-ask') && !$('reader-who') && readerCalls === 1
          && !!$('draft-reader-off') && $('draft-reader-off').textContent === failedLine && !!sent && !sent.reader;
        Api.readerOn = () => false;
        render();
        await settle();
        ok('독자 엔진이 실패하면 추천 없이 초안을 이어 가고 한 줄로 알림 (받기 단추 없음). 스위치 표시가 없으면 카드도 없음',
          asking && !$('reader-card') && readerCalls === 1 && !sent.reader);
        S.readerRun = null;
        // 오늘 쓸 양을 다 써서 서버가 AI를 멈췄으면 까닭을 그대로 보여 줘요 (2027-01-02)
        Api.readerOn = () => true;
        Api.reader = async () => { throw Object.assign(new Error('오늘은 여기까지예요.'), { status: 503 }); };
        await makeNow();
        ok('서버가 AI를 멈췄으면 글 설계 자리에 서버가 말한 까닭을 보여 줌', $('reader-hint').textContent === '오늘은 여기까지예요.');
        S.readerRun = null;
        // 엔진이 답하면 그 결과를 실어 초안을 만들고, 같은 가이드로 다시 만들 때는 엔진을 다시 부르지 않아요
        Api.readerOn = () => true;
        Api.reader = async () => { readerCalls += 1; return heldReader; };
        await makeNow();
        const carried = readerCalls === 2 && !!sent && !!sent.reader && sent.reader.who === '근처 직장인' && sent.reader.title === '지어낸 제목' && !$('draft-reader-off');
        sent = null;
        await makeNow();
        ok('초안을 쓰기 전에 독자 엔진을 한 번 불러 그 결과(읽을 사람·추천 제목)를 실어 보내고, 같은 가이드로 다시 만들 때는 다시 부르지 않음',
          carried && readerCalls === 2 && !!sent && !!sent.reader);
        Api.draft = realDraft;
        Api.readerOn = realOn;
        Api.reader = realReader;
      }
      S.reader = null;
      render();
      await settle();
    }
    // AI 초안 화면: 서버 대신 지어낸 초안 결과(0.6)를 돌려주게 하고 그려 봐요 (안내는 위에서 이미 봤어요)
    {
      const realDraft = Api.draft, top = '본 포스팅은 업체로부터 제품 또는 서비스를 제공받아 작성했습니다.';
      const kw = '달빛정원';       // 가이드 키워드 항목을 하나 잠깐 더해요 (아래에서 빼요)
      S.doc.conditions.push({ id: 'c97', type: 'keyword_count', label: '키워드 1회 이상', countable: true, params: { keywords: [kw], min: 1, pick: 'any', scope: 'body' },
        guide_quote: { text: kw, start: 0, end: kw.length } });
      // 사진 조건 둘 (params.about이 photo, 2026-12-08): 초안 점검의 항목에는 조건 번호가 없어서 이름으로 찾아 "사진에서 확인할 것"에 모아요
      for (const [id, label] of [['c95', '음식 사진'], ['c94', '가게 사진']]) S.doc.conditions.push({ id, type: 'judgment', label, countable: false,
        params: { question: `${label}이 있는가`, about: 'photo' }, guide_quote: { text: label, start: 0, end: label.length } });
      const a = '[예시] 라떼를 마셨어요.', b = `[예시] ${kw} 찾다가 알게 됐어요.`;
      Api.draft = async () => ({ version: '0.8', model: 'claude-sonnet-5-5', title: '시험 제목', examples: 2,
        blocks: [{ kind: 'text', text: top, fixed: true, parts: [{ text: top, from: ['guide'], example: false }] },
          { kind: 'text', text: `${a} ${b}`, parts: [{ text: a, from: ['example'], example: true }, { text: b, from: ['example'], example: true }] },
          { kind: 'text', text: '주차가 불편했어요.', parts: [{ text: '주차가 불편했어요.', from: ['memo'], example: false }] }],
        progress: { items: 3, kept: 2, examples: 2, chars_short: 120, photos: 0 },
        fix: [{ label: '사진 10장 이상', note: '사진을 10장 더 넣어 주세요' }],
        left: [{ label: '남은 예시 문장', status: 'missing', group: 'fix', rule_id: 'p9', note: '예시 문장이 2곳 남아 있어요. 본인 경험으로 바꿔 써 주세요' },
          { label: '사진 10장 이상', status: 'missing', group: 'fix', note: '사진을 10장 더 넣어 주세요' }, { label: '제목이 말한 내용', status: 'hold', group: 'look', note: '제목의 "주차"가 본문에 없어요' },
          { label: '키워드 반복', status: 'hold', group: 'advice', rule_id: 'p3', note: '이어진 두 문장에 같은 키워드가 반복돼요' },
          { label: '음식 사진', status: 'hold', group: 'photo', note: '사진을 보고 직접 확인해 주세요' },
          { label: '가게 사진', status: 'hold', group: 'photo', note: '사진을 보고 직접 확인해 주세요' }],
        advice: [{ kind: 'subheads', group: 'search', label: '소제목', note: '소제목이 없어요. 2~3개로 나눠 보세요' }, { kind: 'title_number', group: 'click', label: '제목의 숫자', note: '지어낸 조언' }] });
      await makeNow();
      const looks = () => all('#draft-look .draft-left > li').map(li => li.textContent);
      ok('AI 초안 화면: 왼쪽 초안에 "AI로 만든 초안이에요"와 번호가 붙은 [예시] 둘. 오른쪽에 바꿀 곳 → 답 고쳐서 다시 만들기 → 초안 점검 결과(사진·직접 확인할 것·조언. 고칠 것은 없음)',
        await until(() => !!$('draft-ai-mark')) && $('draft-ai-mark').textContent === 'AI로 만든 초안이에요.' && !$('draft-ai-mark').hasAttribute('data-level')
        && S.view === 'draft' && q('.draft-main').contains($('draft-box')) && $('back-input').textContent === '가이드 고치기'
        && [...$('side').children].map(e => e.id).join() === 'draft-todos,draft-redo-card,draft-check'
        && /^120자 모자라요\. .+ 더 적으면 채워져요\.$/.test($('draft-short').textContent)      // 짧은 글을 그대로 보여 주고 알려요 (2026-12-22)
        // 내 경험으로 바꿀 곳 (2026-12-16): 소제목마다 한 줄이고 몇 곳인지 보여요
        && $('draft-todos-count').textContent === '2곳' && all('#draft-todos .d-todo').map(b => b.textContent).join('|') === '1~3번째 문단 2곳'
        && all('#draft-text mark.example').map(m => m.dataset.todoAt).join() === '1,2'
        && all('#draft-groups .group-chip').map(b => b.dataset.group).join() === 'photos,look,advice-list'
        && all('#draft-groups .group-chip').map(b => b.textContent).join('|') === '사진에서 확인 2개|직접 확인할 것 1개|조언 2개'
        && chip('photos', 'draft').getAttribute('aria-selected') === 'true' && groupsShown() === 'photos' && !$('draft-out').textContent.includes('개 반영')
        && $('draft-bar').contains($('draft-copy')) && $('draft-copy').textContent === '본문 복사' && all('#draft-box button').filter(x => x.textContent.includes('본문 복사')).length === 0      // 본문 복사 단추는 아래 막대에 하나뿐
        && all('#draft-text mark.example').map(m => m.textContent).join('|') === `${a}|${b}`
        && !!kw && all('#draft-text mark.example strong.keyword').map(s => s.textContent).join('|') === kw      // [예시] 안의 키워드는 굵게
        && $('draft-text').textContent.includes('주차가 불편했어요.') && !all('#draft-text mark').some(m => m.textContent.includes('주차'))      // 메모에서 온 문장은 표시 없이
        && $('draft-check-title').textContent === '초안 점검 결과' && !$('draft-check').textContent.includes('사진을 10장 더') && !$('draft-check').textContent.includes('남은 예시 문장')
        && all('#draft-text .draft-block.place').length === 1 && all('#draft-text .draft-block.fixed .keep').length === 1
        // 묶음은 서버가 준 값 그대로예요. 같은 말은 한 번만 써요. 검색 조언은 "조언"에 같이 있고 클릭 조언은 없어요 (2026-12-13)
        && $('group-look').hidden && looks().length === 1 && looks()[0].startsWith('제목이 말한 내용')
        && all('#draft-photos .same-labels li').map(li => li.textContent).join('|') === '음식 사진|가게 사진' && $('draft-photos').textContent.split('사진을 보고 직접').length === 2
        && q('#draft-advice-list .draft-left > li').textContent.startsWith('키워드 반복') && all('#draft-advice-list .draft-left > li').length === 2 && q('#draft-advice-list [data-advice]').textContent.endsWith('소제목이 없어요. 2~3개로 나눠 보세요')
        && !/우리 기준|자세히|더 다듬기|고칠 것/.test($('draft-check').textContent)
        // 모자란 키워드만 한 줄로 보여 줘요 (2026-12-29 카티 결정). 다른 고칠 것은 그대로 없어요
        && !$('draft-words-short') && (() => {
          const was = S.doc.conditions, d = Draft.current(), left = d.left, note = '"해변 카페"를 2번 더 넣어 주세요 (지금 1번 · 가이드 3번 이상)';
          S.doc.conditions = [...was, { id: 'kw9', type: 'keyword_count', label: '본문에 해변 카페 3번 이상', countable: true, params: { keywords: ['해변 카페'], min: 3 }, guide_quote: { text: '', start: 0, end: 0 } }];
          d.left = [...left, { label: '본문에 해변 카페 3번 이상', status: 'missing', group: 'fix', note }]; render();
          const line = $('draft-words-short') && $('draft-words-short').textContent, chips = all('#draft-groups .group-chip').length;
          d.left = left; S.doc.conditions = was; render();
          return line === `모자란 키워드 ${note}` && chips === 3;
        })()
        && (() => {                                                  // 기자단은 겪은 장면 대신 소개하는 문장을 더 적으라고 알려요 (2026-12-29)
          const was = S.doc.campaign_type; S.doc.campaign_type = '기자단'; render();
          const said = $('draft-short').textContent; S.doc.campaign_type = was; render();
          return said === '120자 모자라요. 가게나 제품을 소개하는 문장을 글에 직접 더 적어 주세요.' && $('draft-short').textContent !== said;
        })()
        && $('draft-redo-go').textContent === '답 고쳐서 다시 만들기' && !q('#main textarea') && !$('main').textContent.includes('메모로 다듬기') && !$('draft-shape') && !q('#draft-out #experience'));
      {
        // 칩을 누르면 그 묶음만 보이고, 화면을 다시 그려도 고른 묶음이 남아요
        chip('look', 'draft').click();
        const picked = groupsShown() === 'look' && chip('look', 'draft').getAttribute('aria-selected') === 'true' && chip('photos', 'draft').getAttribute('aria-selected') === 'false'
          && chip('look', 'draft').getAttribute('aria-controls') === 'group-look';
        render();
        const stays = groupsShown() === 'look' && chip('look', 'draft').getAttribute('aria-selected') === 'true';
        chip('photos', 'draft').click();
        ok('초안 점검 결과의 칩을 누르면 그 묶음만 보이고, 화면을 다시 그려도 고른 묶음이 남음', picked && stays && groupsShown() === 'photos');
        q('#draft-todos .d-todo').click();
        ok('바꿀 곳의 소제목을 누르면 글의 그 문단으로 초점이 감', document.activeElement === q('#draft-text [data-todo-at="1"]').closest('[data-block]') && document.activeElement.classList.contains('flash')
          && await until(() => clearOfBar(document.activeElement)));
      }
      {
        // 초안의 제목 칸 (2026-12-06 밤 카티 결정): 추천 제목 셋에서 하나 고르면 초안 제목이 되고, 칸에서 바로 고칠 수 있어요.
        // 고칠 자리(가이드에 없는 횟수)는 노랗게 표시하고 "실제와 다르면 고쳐 주세요"를 붙여요. 고치면 표시가 없어져요
        const before = $('draft-title-text').value, alone = !$('draft-title-picks') && $('draft-title-fix').hidden;
        const slot = text => ({ text, locked: false, source: 'guess', note: null });
        const keptReader = S.reader;
        S.reader = { guide: readerGuide(), result: { version: '0.1', model: 'claude-haiku-5-5', readers: [{ who: '근처 직장인', situation: '점심시간이 짧은', source: 'guide' }],
          reasons: [{ text: '매일 새로 무친 반찬', source: 'guide' }], search: { words: [], note: null },
          click: { title: slot('[예시] 지어낸 백반, 두 번 가 본 점심'), cover_photo: slot('반찬이 놓인 한 상'),
            titles: [{ text: '지어낸 백반, 두 번 가 본 점심', marks: [{ start: 8, end: 11 }] }, { text: '점심이 짧은 날의 지어낸 백반', marks: [] }] },
          read_to_end: { order: [{ part: '반찬 소개', why: '고를 이유예요' }], locked: false, note: null },
          hypothesis: { sentence: '지어낸 문장이에요.', links: {}, grade: 'tentative' }, to_check: [], failed: null } };
        render();
        const radios = all('#draft-title-picks input[type="radio"]');
        radios[0].checked = true;
        radios[0].dispatchEvent(new Event('change'));
        const picked = $('draft-title-text').value === '지어낸 백반, 두 번 가 본 점심' && $('draft-title-fix').textContent === '두 번 실제와 다르면 고쳐 주세요.'
          && q('#draft-title-picks mark.example').textContent === '두 번' && $('draft-title-size').textContent === '제목 18자'
          && document.activeElement === $('draft-title-pick-0') && $('draft-title-pick-0').checked;
        const box = $('draft-title-text');
        box.value = '지어낸 백반, 세 번 가 본 점심';
        box.dispatchEvent(new Event('input'));
        const fixed = $('draft-title-fix').hidden;
        box.value = before;
        box.dispatchEvent(new Event('input'));
        box.dispatchEvent(new Event('change'));
        S.reader = keptReader;
        render();
        ok('초안의 제목 칸: 추천 제목에서 하나 고르면 초안 제목이 되고 고칠 자리가 노랗게 보임. 칸에서 고치면 표시가 없어짐. 추천 제목이 없으면 제목 칸만',
          !!before && alone && radios.length === 2 && picked && fixed && $('draft-title-text').value === before && !$('draft-title-picks')
          && $('draft-title-copy').textContent === '제목 복사');
      }
      {
        // 추천 제목을 하나도 못 만들었으면 (2026-12-17 카티 결정): 안내 한 줄을 보여 줘요. 추천이 있거나 가이드가 제목을 정했으면 안내가 없어요
        const none = { text: null, locked: false, source: 'guess', note: '제목을 직접 써 주세요.' };
        ok('추천 제목이 없으면 직접 써 달라고 알리고, 추천이 있거나 가이드가 제목을 정했으면 알리지 않음', titleAsk({ click: { title: none, titles: [] } }) === none.note
          && titleAsk({ click: { title: none, titles: [{ text: '지어낸 제목', marks: [] }] } }) === '' && titleAsk({ click: { title: { ...none, locked: true }, titles: [] } }) === '' && titleAsk(null) === '');
      }
      {
        // 제목 다시 점검 (2026-12-06 밤 카티 결정): 제목을 고치면 제목 쪽만 서버의 코드로 다시 봐요 (여기서는 가짜 답). 걸린 것은 "직접 확인할 것"에 붙고, 고치면 없어져요
        const realCheck = Api.titleCheck, before = $('draft-title-text').value, asked = [];
        const miss = { code: 'keyword', label: '제목 키워드', status: 'missing', note: "제목에 '지어낸 백반'이 없어요. 넣어 주세요." };
        const short = t => ({ code: 'length', label: '제목 길이', status: 'hold', group: 'advice', note: `제목이 짧아요 (지금 ${t.length}자). 20~30자로 늘려 보세요` });
        Api.titleCheck = async (doc, request) => { asked.push(request); return { version: '0.2', items: [...(request.title.includes('백반') ? [] : [miss]), ...(request.title.length < 20 ? [short(request.title)] : [])] }; };
        // 길이 조언 (2026-12-13): 처음 제목의 글자 수가 남지 않고, 바꾼 제목의 것으로 바뀌어요
        const tips = () => all('#draft-advice-list .draft-left > li').map(li => li.textContent).filter(t => t.includes('제목 길이')).join('|'), first = Draft.current().left;
        Draft.current().left = [...first, { label: '제목 길이', status: 'hold', group: 'advice', note: '제목이 짧아요 (지금 3자). 20~30자로 늘려 보세요', about: 'title' }];
        render();
        const tip0 = tips();
        const type = async text => { const box = $('draft-title-text'); box.focus(); box.value = text; box.dispatchEvent(new Event('change')); await settle(); };
        const fixes = () => all('#draft-look .draft-left > li').map(li => li.textContent);
        const was = fixes().length;
        await type('점심이 짧은 날 다녀온 곳');
        const flagged = fixes().length === was + 1 && fixes().some(t => t === `제목 키워드${miss.note}`)
          && $('draft-look-title').textContent === `직접 확인할 것 ${was + 1}개` && document.activeElement === $('draft-title-text') && $('draft-title-text').value === '점심이 짧은 날 다녀온 곳';
        await type('점심이 짧은 날의 백반');
        const cleared = fixes().length === was && !fixes().some(t => t.includes('제목 키워드'));
        const tip1 = tips();
        await type('점심이 짧은 날에 천천히 다녀온 지어낸 골목 백반');
        const tip2 = tips();
        Api.titleCheck = async () => { throw new Error('지어낸 실패'); };
        await type('짧은 백반');
        const tip3 = tips();
        await type(before);
        Api.titleCheck = realCheck;
        Draft.current().left = first;
        render();
        ok('제목 길이 조언: 제목을 바꾸면 처음 제목의 글자 수가 남지 않고 바꾼 제목의 것으로 바뀜. 범위에 들면 없어지고, 다시 보지 못하면 처음 숫자를 보여 주지 않음',
          tip0.includes('지금 3자') && tip1.includes('지금 12자') && !tip1.includes('지금 3자') && tip2 === '' && tip3 === '');
        ok('제목 다시 점검: 제목을 고치면 제목 쪽만 다시 보고 걸린 것이 "직접 확인할 것"에 붙음. 고치면 없어짐. 제목만 보내고 쓰던 칸의 초점은 그대로',
          flagged && cleared && asked.length === 3 && asked.every(r => r.version === '0.2' && !('text' in r) && !('blocks' in r)) && $('draft-title-text').value === before);
      }
      // 초안 지문 (2026-12-05): 만든 초안은 지문(숫자)만 그 캠페인에 두고, 그 초안을 거의 그대로 넣은 글로는 말투 카드를 쌓지 않아요
      const camp = S.campaign && PromPatchVault.get(S.campaign), cards = PromPatchVoice.list().length;
      const posted = ['시험 제목', top, a.replace('[예시] ', ''), b.replace('[예시] ', ''), '주차가 불편했어요.'].join('\n');
      ok('만든 초안은 지문(숫자)만 그 캠페인에 남고, 그 초안을 거의 그대로 넣은 글로는 말투 카드를 쌓지 않음',
        !!camp && Array.isArray(camp.aiPrints) && camp.aiPrints.length === 1 && camp.aiPrints[0].length > 0 && camp.aiPrints[0].every(Number.isInteger)
        && !JSON.stringify(camp.aiPrints).includes('라떼') && await PromPatchVoice.stack(posted, '', '') === false && PromPatchVoice.list().length === cards);
      let copied = '';
      const realClip = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
      try { Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async t => { copied = t; } } }); } catch { /* 바꿀 수 없는 브라우저 */ }
      $('draft-copy').click();
      ok('AI 초안을 복사하면 안내 두 줄(AI로 만든 초안, 남은 예시 문장)이 단추 가까이에 뜨고, 복사한 글에는 [예시] 표시가 남고 "AI로 만든" 줄은 없음',
        await until(() => $('draft-copied').textContent === 'AI로 만든 초안을 복사했어요. 본인 경험으로 바꿔 쓴 뒤 올려 주세요.')
        && $('draft-copied-examples').textContent === '예시 문장이 2곳 남아 있어요. 본인 경험으로 바꿔 써 주세요.'
        && !!$('draft-ai-mark') && (!copied || (copied.startsWith(top) && copied.includes(a) && !copied.includes('AI로 만든'))));
      // 서식까지 복사하기 (2027-01-01 카티 결정): 글자는 전과 똑같고, 서식에는 글자와 단순한 태그만 들어가요
      {
        const run = document.execCommand, ex = (text, example) => ({ text, from: [example ? 'example' : 'memo'], example });
        const odd = { blocks: [{ kind: 'text', text: '고른 <까닭>', parts: [{ text: '고른 <까닭>', from: ['head'], example: false }] },
          { kind: 'text', text: '국물 & 면이 3<5였어요.  <b>진짜</b>예요. [예시] "한 그릇"을 비웠어요.', parts: [ex('국물 & 면이 3<5였어요.  <b>진짜</b>예요.'), ex('[예시] "한 그릇"을 비웠어요.', true)] },
          { kind: 'photo', text: '[사진 1: 그릇 & 컵]', parts: [] }, { kind: 'map', text: '[지도]', parts: [] }, { kind: 'text', text: '#하나\n#둘', parts: [] }] };
        const html = Draft.htmlOf(odd), doc = new DOMParser().parseFromString(html, 'text/html'), lines = [...doc.body.children];
        const back = lines.map(p => { p.querySelectorAll('br').forEach(b => b.replaceWith('\n')); return p.textContent; });
        ok('서식 복사: 태그를 걷으면 글자 복사와 같고(문단 사이 빈 줄도), 적은 <, >, &는 글자로 남음',
          back.map(t => (t === '\n' ? '' : t)).join('\n').replace(/\u00a0/g, ' ') === Draft.textOf(odd) && !lines.some(p => p.localName !== 'p'), html);
        ok('서식 복사: 소제목은 굵고 크게, 사진·지도 자리는 다른 색, [예시] 문장만 굵게. 단순한 태그와 style뿐이고 주소·글꼴·서비스 이름은 없음',
          lines[0].firstChild.localName === 'b' && lines[0].firstChild.getAttribute('style') === 'font-size:19px' && [4, 6].every(i => /^color:#\w{6}$/.test(lines[i].firstChild.getAttribute('style')))
          && lines[2].querySelectorAll('b').length === 1 && lines[2].querySelector('b').textContent.startsWith('[예시]') && !lines[2].querySelector('b').textContent.includes('진짜')
          && [...doc.body.querySelectorAll('*')].every(el => ['p', 'b', 'span', 'br'].includes(el.localName) && [...el.attributes].every(a => a.name === 'style'))
          && !/https?:|url\(|font-family|helpry|script/i.test(html));
        const again = Reader.fromPaste(html, Draft.textOf(odd)), bare = Reader.fromPaste('', Draft.textOf(odd));
        ok('서식 복사: 복사한 초안을 내 글 칸에 다시 붙이면 글자만 붙인 것과 똑같이 읽음', JSON.stringify(again) === JSON.stringify(bare));
        ok('서식 복사: 에디터를 거쳐 온 글이면 우리 문단 모양이 남아 있어도 서식으로 읽음', Reader.fromPaste(`<div class="se-component se-text"><div class="se-module se-module-text">${html}</div></div>`, Draft.textOf(odd)).request.input_mode === 'html');
        const btn = h('button', { text: '본문 복사' }), got = {};
        try {
          document.execCommand = () => {
            const e = new ClipboardEvent('copy', { clipboardData: new DataTransfer(), bubbles: true, cancelable: true });
            document.dispatchEvent(e);
            Object.assign(got, { plain: e.clipboardData.getData('text/plain'), html: e.clipboardData.getData('text/html'), stopped: e.defaultPrevented });
            return true;
          };
          copied = '';
          await copyText(Draft.textOf(odd), btn, '복사했어요', html);
          const both = got.plain.replace(/\r\n/g, '\n') === Draft.textOf(odd) && got.plain.includes('\r') === /^Win/.test(navigator.platform) && got.html === html && got.stopped && copied === '' && btn.textContent === '복사했어요';
          document.execCommand = () => false;
          await copyText(Draft.textOf(odd), btn, '복사했어요', html);
          const fell = copied === Draft.textOf(odd);
          copied = '';
          document.execCommand = () => { throw new Error('서식을 쓰면 안 돼요'); };
          await copyText('제목만', btn, '복사했어요');
          ok('서식 복사: 글자와 서식을 같이 넣고, 서식 복사가 안 되면 글자만. 제목과 태그 복사는 전처럼 글자만', both && fell && copied === '제목만');
        } finally { document.execCommand = run; }
      }
      if (realClip) Object.defineProperty(navigator, 'clipboard', realClip); else delete navigator.clipboard;
      // 답 고쳐서 다시 만들기 (2026-12-18 카티 결정): 적은 답으로 초안을 새로 만들어요. 지난 초안은 AI로 가지 않아요
      {
        const first = Api.draft, me = '라떼가 고소했어요.', line = `[첫 문단] ${me}`;
        let calls = 0, sent = null;
        Api.draft = async (doc, request) => {
          calls += 1;
          sent = request;
          const d = await first();
          return { ...d, examples: 1, progress: { ...d.progress, examples: 1 },
            blocks: [d.blocks[0], { kind: 'text', text: `${me} ${b}`, parts: [{ text: me, from: ['memo'], example: false }, d.blocks[1].parts[1]] }, d.blocks[2]] };
        };
        // 질문 창을 열어 마지막 쪽까지 가요 (moment: 첫 문단 칸에 적을 말). 다음은 passAsk가 확인 칸과 확인 창을 지나요
        const redo = async moment => {
          $('draft-redo-go').click();
          await until(() => !!$('draft-ask'));
          if (moment) type($('draft-ask-moment'), moment);
        };
        await redo(me);
        const asked = calls === 0;
        await passAsk(() => calls === 1 && S.view === 'draft' && !$('draft-busy') && !q('dialog.modal'));
        ok('"답 고쳐서 다시 만들기": 질문 창을 지나야 AI를 부르고, 적은 답만 보내고 지난 초안은 보내지 않으며, 초안이 새 초안으로 바뀜',
          asked && calls === 1 && sent.memo === `첫 문단에 쓸 경험: ${me}` && !('previous' in sent) && !('fix' in sent) && !('reader' in sent) && sent.product_name === '시험 제품' && !q('dialog.modal')
          && all('#draft-text mark.example').length === 1 && $('draft-text').textContent.includes(me)
          && $('draft-todos-count').textContent === '1곳' && all('#draft-todos .d-todo').map(b => b.textContent).join().endsWith('번째 문단 1곳'));
        // 마지막 초안과 적은 답은 그 캠페인에 남아요 (이 기기 안에만). 보관함에서 캠페인을 다시 열면 그대로 보이고,
        // 다시 만들려면 확인 칸(가이드 확인)을 다시 지나요
        const kept = PromPatchVault.made(S.campaign);
        // 받는 동안 다른 가이드·캠페인으로 가면(화면이 초안을 잊으면) 늦게 온 초안은 버려요. 화면에도, 캠페인에도 두지 않아요
        const counting = Api.draft;
        let late = null;
        Api.draft = () => new Promise(r => { late = r; });
        await redo();
        const filled = $('draft-ask-moment').value === me;
        await passAsk(() => !!late);
        const busyNow = !!late && $('draft-ask').classList.contains('d-run');
        Draft.forget();
        late({ ...kept.result, title: '늦게 온 제목' });
        await settle();
        ok('다시 열린 질문 창에는 전에 적은 답이 채워져 있음. 만드는 동안 화면이 초안을 잊으면 늦게 온 초안은 버리고 캠페인에 둔 것도 그대로',
          filled && busyNow && !Draft.has() && PromPatchVault.made(S.campaign).result.title === '시험 제목');
        all('dialog.modal').forEach(d => d.dispatchEvent(new Event('close')));
        await settle();
        Api.draft = counting;
        await toInput();
        openSaved(PromPatchVault.get(S.campaign));
        await settle();
        const stays = S.view === 'input' && !!$('draft-open') && !$('draft-redo-go');       // 눌러 연 것이 아니면 처음 화면 그대로
        // 만든 초안이 있는 캠페인을 보관함에서 눌러 다시 열면 초안 화면으로 바로 가요 (2026-12-06). 맨 위에 "입력으로 돌아가기"가 있어요
        q(`#vault [data-campaign="${S.campaign}"] .vault-name`).click();
        await settle();
        const again = stays && S.view === 'draft' && !$('draft-open') && $('back-input').textContent === '가이드 고치기' && document.activeElement === $('draft-page-title');
        const shown = S.view === 'draft' && $('draft-text').textContent.includes(me) && all('#draft-text mark.example').length === 1;
        await redo();
        const reasked = $('draft-ask-moment').value === me && !!$('draft-ban-ok') && !$('draft-ban-ok').checked && calls === 1;
        await passAsk(() => calls === 2 && S.view === 'draft' && !$('draft-busy') && !q('dialog.modal'));
        ok('마지막 초안과 적은 답은 그 캠페인에 남고, 캠페인을 다시 열면 그대로 보임. 다시 만들 때는 확인 칸을 다시 지남. 모양이 다른 저장 값은 버림',
          !!kept && kept.memo === line && kept.result.examples === 1 && kept.result.title === '시험 제목' && again && shown && reasked && calls === 2
          && PromPatchVault.made('c없는캠페인') === null);
        Api.draft = first;
      }
      // 초안 → 점검 (2026-12-11 카티 결정): "이 초안으로 점검"은 아래 막대에 있고, 누르면 초안 글([예시] 표시째)과 제목이 내 글 칸에 들어가요.
      // 그 글을 고치면 그 캠페인에 두고(다시 누르면 고친 글), 직접 붙여 넣은 글은 두지 않아요. 예시 모드에서는 다시 세지 않아요 (서버 시험에서 봐요)
      {
        const id = S.campaign, cur = Draft.current();
        const inBar = !!$('draft-to-check') && !!q('.bar #draft-to-check');
        $('draft-to-check').click();
        await settle();
        const put = S.view === 'input' && $('draft').value === Draft.textOf(cur) && $('draft').value.includes('[예시]')
          && $('post-title').value === Draft.titleText(cur) && S.fromDraft === id && !!id;
        const edited = $('draft').value + '\n\n내가 고친 문장이에요.';
        type($('draft'), edited);
        const quietMock = !!$('draft-live') && $('draft-live').textContent === '';
        await PromPatchVault.keepEdited(id, edited);           // 멈춘 뒤 저절로 두는 길은 서버 시험에서 봐요 (여기는 시간이 짧아요)
        show('draft', 'draft-page-title');
        await settle();
        $('draft-to-check').click();
        await settle();
        const again = $('draft').value === edited;
        $('draft').select();                                   // 전체를 골라 붙여 넣으면 전체를 바꿔요
        paste($('draft'), '', '내가 직접 쓴 글이에요. 붙여 넣었어요.');
        ok('"이 초안으로 점검": 아래 막대의 단추를 누르면 초안 글([예시] 표시째)과 제목이 내 글 칸에 들어가고, 그 캠페인에 고친 글이 있으면 그 글이 들어감. 전체를 바꿔 붙여 넣으면 초안에서 온 표시가 풀림',
          inBar && put && quietMock && again && S.fromDraft === null);
        // 초안에서 온 글의 [예시] 표시와 남은 일 (2026-12-22 카티 결정). 붙여 넣은 글에는 층도 오른쪽 칸도 없어요
        const tipped = () => !!$('swap-tip') && !$('swap-tip').hidden, bare = () => !tipped() && !$('draft-ghost') && !$('side') && !q('.d-marked, #pane-post .d-cols'), pasted = bare();
        show('input', 'draft');
        await settle();
        const plain = bare();                                 // 직접 쓴 글로 다시 그려도 전과 같아요
        const X = '[예시] ', part = (text, from) => ({ text, from: [from], example: text.startsWith(X) });
        const block = (from, ...texts) => ({ kind: 'text', text: texts.join(' '), parts: texts.map(x => part(x, from)) });
        // 초안 점검 결과를 누르면 그 문장으로 (2026-12-22 카티 결정). 두 화면이 같은 알림을 써요
        {
          const keep = Draft.current(), told = ['이 초안의 첫 말이에요ㅋㅋ', '라떼가 진했어요.', '또 갈래요.'];
          const rows = { ...keep, title: '솔바람 카페 후기', title_left: undefined, blocks: [block('memo', told[0], `${X}라떼가 정말 라떼가 진했어요.`), block('memo', `${X}라떼가 진했어요.`, '창이 컸어요.'), block('memo', told[2])], advice: [], left: [
            { label: '가이드와 같은 문장', status: 'hold', group: 'advice', note: '같은 문장이 3곳 있어요', places: told.map(text => ({ text })) },
            { label: '소제목 없음', status: 'hold', group: 'advice', note: '소제목이 없어요' },
            { label: '메뉴 소개', status: 'hold', group: 'look', note: '직접 확인해 주세요', places: [{ text: told[1] }] }, { label: '제목 길이', status: 'hold', group: 'look', note: '제목이 길어요', places: [{ text: '솔바람 카페 후기', field: 'title' }] }] };
          const tab = GROUP.draft;
          await PromPatchVault.keepMade(id, rows, '');
          Draft.restore(PromPatchVault.made(id));
          show('draft', 'draft-page-title');
          await settle();
          const pick = label => { const b = all('#draft-check .at-pick').find(x => x.textContent.startsWith(label)); if (b) $(b.closest('[data-panel]').getAttribute('aria-labelledby')).click(); return b; }, spots = sel => all(`${sel} mark.at-spot`).map(m => m.textContent).join('|');
          const a = pick('가이드와 같은 문장');
          a.focus();
          a.click();
          const lit = q('#draft-text mark.at-spot');
          ok('초안 화면: 점검 결과를 누르면 그 문장을 모두 칠하고 첫 자리로 감 (더 긴 문장의 일부는 빼고, 색은 결과 화면 그대로임). 자리가 없는 항목은 단추가 아님', spots('#draft-text') === told.join('|') && lit.classList.contains('flash')
            && lit.matches('mark.on.m-hold') && a.getAttribute('aria-pressed') === 'true' && a.querySelector('.at-n').textContent === '1 / 3' && $('at-said').textContent === '1 / 3' && document.activeElement === a
            && all('#draft-check .at-pick').length === 3 && !pick('소제목 없음') && $('draft-text').textContent.includes(`${X}라떼가 정말 라떼가 진했어요.`) && ($('at-bar').getClientRects().length > 0) === (innerWidth <= 1080));
          pick('제목 길이').click();
          const titled = $('draft-title-text').classList.contains('at-spot') && !spots('#draft-text') && a.getAttribute('aria-pressed') === 'false';
          $('at-list').click();
          ok('제목에 대한 알림은 제목 칸을 칠하고, "목록"을 누르면 표시를 걷고 그 항목으로 돌아감', titled && $('at-bar').hidden && !$('draft-title-text').classList.contains('at-spot') && document.activeElement === pick('제목 길이'));
          S.draft = '';                                   // 직접 넣은 글이 남아 있으면 먼저 물어요
          $('draft-to-check').click();
          await settle();
          $('post-side-fold').click();                    // 좁은 화면에서는 펼쳐야 보여요
          const t = pick('제목 길이'), head = $('post-title'), was = head.value, live = !t.disabled;
          t.click();
          const lit2 = head.classList.contains('at-spot') && head.value.slice(head.selectionStart, head.selectionEnd) === was;
          type(head, '새로 쓴 제목');
          const fixed = t.disabled && t.textContent.endsWith('고쳤어요') && !head.classList.contains('at-spot');
          type(head, was);
          ok('글 고치는 화면의 제목 알림: 누르면 제목 칸으로 가고, 제목을 바꾸면 "고쳤어요". 되돌리면 다시 눌림', live && lit2 && fixed && !t.disabled);
          const box = $('draft'), b = pick('가이드와 같은 문장'), n = () => b.querySelector('.at-n').textContent, chosen = () => box.value.slice(box.selectionStart, box.selectionEnd), seen = [];
          b.focus();
          for (let i = 0; i < 4; i += 1) { b.click(); seen.push(`${n()} ${chosen()} ${spots('#draft-ghost')}`); }
          const stays = document.activeElement === b;      // 키보드로 누르면 단추에 남아요 (칸으로 가면 Enter가 고른 문장을 지워요)
          b.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1 }));
          const byMouse = document.activeElement === (matchMedia('(pointer: fine)').matches ? box : b) && chosen() === told[1];
          ok('글 고치는 화면: 누를 때마다 다음 문장을 골라 보여 주고 "2 / 3"처럼 알림. 끝까지 가면 처음으로', byMouse && stays
            && seen.join() === [0, 1, 2, 0].map(i => `${i + 1} / 3 ${told[i]} ${told[i]}`).join() && $('draft-ghost').textContent === `${box.value}\u200b`);
          // 고친 뒤: 없어진 문장은 건너뛰고, 모두 없으면 "고쳤어요". 되돌리면 다시 눌려요
          type(box, `앞에 더 쓴 말이에요. ${box.value.replace(`${X}${told[1]}`, `${X}우유 맛이 났어요.`)}`);
          const cleared = !spots('#draft-ghost') && b.getAttribute('aria-pressed') === 'false' && !n();
          b.click();
          const skipped = `${n()} ${chosen()}`;
          const half = box.value;
          type(box, '모두 새로 쓴 글이에요.');
          const gone = b.disabled && n() === '고쳤어요' && !$('at-said').textContent;
          type(box, half);
          ok('글을 고친 뒤에도 문장을 다시 찾아 없어진 자리는 건너뛰고, 모두 없으면 "고쳤어요". 되돌리면 다시 눌림', cleared && skipped === `2 / 2 ${told[2]}` && gone && !b.disabled && !n());
          b.click();
          const up = $('at-bar').getClientRects().length > 0, down = () => $('choose-bar').getClientRects().length > 0, swapped = innerWidth <= 1080 ? up && !down() : !up && down();
          $('post-side-fold').click();
          ok('좁은 화면에서는 고른 항목의 띠가 아래 막대 자리에 뜨고, 목록을 접으면 띠와 표시를 걷어 아래 막대가 다시 보임', swapped && down() && $('at-bar').hidden && !spots('#draft-ghost'));
          GROUP.draft = tab;
        }
        const kept = PromPatchVault.made(id), long = `${X}라떼가 진했어요. 얼음이 녹아도 그대로였어요.`;
        const mine = { ...cur, blocks: [block('memo', '토요일에 다녀왔어요.', `${X}불빛을 보고 들어갔어요`, '친구와 갔어요.'), { kind: 'photo', text: '[사진 1: 외관]', parts: [] }, block('head', '메뉴와 맛'),
          block('memo', long, `${X}달지 않았어요.`), block('memo', '큰길에서 ○○분 거리예요.')] };
        await PromPatchVault.keepMade(id, mine, '');
        Draft.restore(PromPatchVault.made(id));
        show('draft', 'draft-page-title');
        await settle();
        const marksOf = sel => all(`${sel} mark.example`).map(m => m.querySelector('b').dataset.n + m.textContent).join('|'), todoOf = () => $('draft-todos').textContent;
        const there = [marksOf('#draft-text'), todoOf(), $('draft-check').textContent], real = { check: Api.check, reader: Api.reader };
        let asked = 0;
        for (const k of Object.keys(real)) Api[k] = (...a) => { asked += 1; return real[k](...a); };
        $('draft-to-check').click();
        await settle();
        const ta = $('draft'), ghost = $('draft-ghost'), size = e => { const b = e.getBoundingClientRect(); return `${Math.round(b.width)}x${Math.round(b.height)}`; };
        ok('초안에서 온 글: [예시] 문장의 끝과 번호, 바꿀 곳, 초안 점검 결과가 초안 화면과 같고, 글 설계와 "내 경험 더 넣기"는 없음. 다시 점검하지 않음',
          pasted && plain && marksOf('#draft-ghost') === there[0] && there[0].includes(`2${long}`) && todoOf() === there[1] && $('draft-check-when').textContent === '초안을 만들었을 때 결과예요.'
          && $('draft-check').textContent.replace($('draft-check-when').textContent, '') === there[2] && !$('reader-card') && !$('draft-redo-card') && asked === 0);
        Object.assign(Api, real);
        ok('표시하는 층은 textarea와 폭·높이·글이 같고, 화면 읽기와 누르기에서 빠짐', size(ta) === size(ghost) && ghost.textContent === `${ta.value}\u200b` && ghost.inert && ghost.getAttribute('aria-hidden') === 'true'
          && getComputedStyle(ghost).pointerEvents === 'none' && ghost.nextElementSibling === ta && ['fontSize', 'lineHeight', 'fontFamily', 'letterSpacing', 'wordBreak', 'overflowWrap', 'whiteSpaceCollapse'].every(k => getComputedStyle(ta)[k] === getComputedStyle(ghost)[k])
          && getComputedStyle(q('#draft-ghost .example-prefix')).fontWeight === getComputedStyle(ta).fontWeight);
        // 좁은 화면에서는 글 위에 접혀 있고, 누르면 펼쳐져요. 넓은 화면에서는 늘 글 오른쪽이에요
        const fold = $('post-side-fold'), narrow = innerWidth <= 1180, seen = () => $('post-side-body').getClientRects().length > 0;
        const first = seen();
        fold.click();
        const side = $('side').getBoundingClientRect(), paper = q('.d-paper').getBoundingClientRect();
        ok('남은 일 목록: 좁은 화면에서는 글 위에 접혀 있다가 누르면 펼쳐지고, 넓은 화면에서는 글 오른쪽에 늘 보임', seen() && fold.getAttribute('aria-expanded') === 'true'
          && (narrow ? !first && side.bottom <= paper.top && fold.getClientRects().length > 0 : first && side.left >= paper.right && !fold.getClientRects().length));
        all('#draft-todos .d-todo').find(b => b.textContent.startsWith('메뉴와 맛')).click();
        const went = document.activeElement === ta && ta.selectionStart === ta.value.indexOf(long) && ta.selectionEnd === ta.selectionStart && q('#draft-ghost .flash').textContent === long;
        fold.click();
        // 고친 문장은 그 문장의 끝까지, 지운 [예시]는 바로 빠지고 번호를 다시 매겨요
        type(ta, ta.value.replace(`${X}불빛을`, '불빛을').replace(`${X}달지 않았어요.`, `${X}단맛은 적었어요! 또 갈래요.`));
        const once = marksOf('#draft-ghost') === `1${long}|2${X}단맛은 적었어요!` && todoOf() === '내 경험으로 바꿀 곳2곳메뉴와 맛 2곳비어 있는 ○○ 1곳';
        type(ta, `${ta.value.replace('메뉴와 맛', '메뉴 이야기')}\n\n${X}끝말${X.trim()}붙은 말\n`);
        ok('바꿀 곳을 누르면 그 [예시] 문장으로 가고, 글을 고치면 표시·번호·곳 수가 바로 바뀜. 표시는 점검처럼 "[예시]" 글자마다 하나', went && once
          && marksOf('#draft-ghost') === `1${long}|2${X}단맛은 적었어요!|3${X}끝말|4${X.trim()}붙은 말` && todoOf().includes('4곳메뉴 이야기 4곳') && $('draft') === ta && size(ta) === size($('draft-ghost')));
        // 붙여 넣기와 되돌리기 (2026-12-22 카티 결정): 초안을 고치는 중이면 그 자리에 글자만, 전체를 골랐으면 전체를 바꿔요. 되돌리면 글과 글에서 읽은 것이 같이 돌아가요
        const undo = () => document.execCommand('undo'), redo = () => document.execCommand('redo'), held = ta.value, title = $('post-title').value;
        const post = (n, text) => `${'<div class="se-component se-image"><img class="se-image-resource" src="https://example.invalid/1.jpg"></div>'.repeat(n)}<div class="se-component se-text"><p class="se-text-paragraph"><span>${text}</span></p></div>`;
        const whole = () => tipped() && $('swap-tip').textContent === '글 전체를 바꾸려면 전체를 선택한 뒤 붙여 넣어 주세요.' && ta.value === held && marksOf('#draft-ghost').split('|').length === 4 && $('draft-todos-count').textContent === '4곳' && $('side').isConnected && S.fromDraft === id && S.base === null && S.draft === held;
        ta.setSelectionRange(3, 3);
        paste(ta, '<b>굵은</b><img src=x>', '굵은\r\n말. ');
        const inside = ta.value === `${held.slice(0, 3)}굵은\n말. ${held.slice(3)}` && ta.selectionStart === 9 && marksOf('#draft-ghost').split('|').length === 4 && S.fromDraft === id && ghost.textContent === `${ta.value}\u200b`;
        undo();
        const insideBack = whole();
        ta.setSelectionRange(held.indexOf(long), held.indexOf(long) + long.length);
        paste(ta, '', '내가 쓴 문장이에요.');
        const fewer = $('draft-todos-count').textContent === '3곳' && marksOf('#draft-ghost').startsWith(`1${X}단맛은`);
        undo();
        ok('초안을 고치다 붙여 넣으면 커서나 고른 자리에 글자만 들어가고, 표시와 목록은 남아 곳 수만 다시 셈. Ctrl+Z로 전 글이 돌아옴', inside && insideBack && fewer && whole() && $('draft') === ta);
        ta.select();
        paste(ta, post(2, '지어낸 첫 글이에요.'), '지어낸 첫 글이에요.');
        const swappedAll = bare() && S.fromDraft === null && S.base.photo_count === 2 && S.draft === S.pasted && ta.value.includes('지어낸 첫 글');
        undo();
        const allBack = whole() && $('draft-read').textContent === '';
        redo();
        const allAgain = bare() && S.fromDraft === null && S.base.photo_count === 2 && S.draft === S.pasted;
        // 직접 쓴 글: 커서만 두어도 지금처럼 전체를 바꾸고, 되돌리면 앞 글의 사진 수와 제목이 돌아와요
        type($('post-title'), '');
        const firstText = ta.value;
        ta.focus();
        ta.setSelectionRange(1, 1);
        paste(ta, '', '솔바람 후기\n프로파일\n가나다 ・ 2026. 1. 2. 10:00\n둘째 글이에요.');
        const second = S.base.input_mode === 'text' && $('post-title').value === '솔바람 후기' && !ta.value.includes('지어낸 첫 글');
        undo();
        const firstBack = ta.value === firstText && draftRequest().photo_count === 2 && $('post-title').value === '' && S.extra.title === '';
        redo();
        const secondBack = S.base.input_mode === 'text' && $('post-title').value === '솔바람 후기';
        undo();
        ok('전체를 바꾼 붙여 넣기를 되돌리면 글, 표시와 목록, 사진 수, 제목이 함께 돌아가고, 다시 실행하면 함께 바뀜 (앞 글의 사진 수로 점검하지 않음)',
          swappedAll && allBack && allAgain && second && firstBack && secondBack);
        // 긴 제목은 다음 줄로 이어져 다 보이고, 줄바꿈은 들어가지 않아요
        const name = $('post-title'), low = name.offsetHeight, wide = '지어낸 긴 제목이에요 '.repeat(12).trim();
        paste(name, '', `${wide}\r\n끝\n`);
        ok('긴 제목이 잘리지 않고 다 보이고, 붙여 넣은 줄바꿈은 제목에 들어가지 않음', name.value === `${wide} 끝` && S.extra.title === name.value && name.offsetHeight > low
          && name.scrollHeight <= name.offsetHeight && name.scrollWidth <= name.offsetWidth);
        type(name, title);
        // 점검한 뒤 초안을 새로 만들고 다시 열면, 옛 초안의 글을 새 초안에서 온 글로 보지 않아요
        const mark = { result: { results: [], principles: [], tips: [] }, mine: { draft_text: '옛 초안의 글이에요.', hashtags: [] }, exact: false };
        await PromPatchVault.keep(id, { check: mark });
        S.res = null;
        openSaved(PromPatchVault.get(id), true);
        const own = S.fromDraft === id;
        await PromPatchVault.keepMade(id, { ...mine, blocks: [block('memo', `${X}새 초안이에요.`)] }, '');
        S.res = null;
        openSaved(PromPatchVault.get(id), true);
        ok('점검한 뒤 초안을 새로 만든 캠페인을 다시 열면 옛 초안의 글을 새 초안에서 온 글로 보지 않음', own && S.fromDraft === null && S.draft === '옛 초안의 글이에요.' && Draft.textOf(Draft.current()) === `${X}새 초안이에요.`);
        await PromPatchVault.keep(id, { check: null });
        await PromPatchVault.keepMade(id, kept ? kept.result : cur, kept ? kept.memo : '');
        openSaved(PromPatchVault.get(id), true);
        Object.assign(S, { draft: '', base: null, pasted: null, pasteInfo: null, fromDraft: null });
        S.extra.title = '';
        show('draft', 'draft-page-title');
        await settle();
      }
      {
        // 추천 제목이 없을 때의 초안 (2026-12-17 카티 결정): 제목 칸을 비우고 직접 써 달라고 알려요. 서버가 준 제목과 그 제목을 본 줄은 쓰지 않고, 적으면 그 제목이 초안 제목이에요
        const keptReader = S.reader, realCheck = Api.titleCheck, none = { text: null, locked: false, source: 'guess', note: '제목을 직접 써 주세요.' };
        Api.titleCheck = async () => ({ version: '0.2', items: [] });
        S.reader = { guide: readerGuide(), result: { version: '0.6', model: 'claude-haiku-5-5', readers: [{ who: '근처 직장인', situation: '점심시간이 짧은', source: 'guide' }],
          reasons: [{ text: '매일 새로 무친 반찬', source: 'guide' }], search: { words: [], note: null }, click: { title: none, cover_photo: { ...none, note: null }, titles: [] },
          read_to_end: { order: [], locked: false, note: null }, hypothesis: { sentence: null, links: {}, grade: 'tentative' }, to_check: [], failed: null } };
        await makeNow();
        const blank = await until(() => !!$('draft-title-ask')) && $('draft-title-text').value === '' && $('draft-title-ask').textContent === none.note && !$('draft-title-picks');
        const own = $('draft-title-text');
        if (own) { own.value = '내가 쓴 제목'; own.dispatchEvent(new Event('input')); own.dispatchEvent(new Event('change')); }
        const gone = !$('draft-title-ask');
        render();
        ok('추천 제목이 없으면 초안의 제목 칸을 비우고 직접 써 달라고 알림. 적으면 초안 제목이 되고 안내가 없어짐',
          blank && gone && Draft.titleText(Draft.current()) === '내가 쓴 제목' && $('draft-title-text').value === '내가 쓴 제목' && !$('draft-title-ask'));
        S.reader = keptReader;
        Api.titleCheck = realCheck;
      }
      Api.draft = realDraft;
      S.doc.conditions = S.doc.conditions.filter(c => !['c97', 'c95', 'c94'].includes(c.id));
    }
    // 내 말투 카드 (2026-12-05 카티 결정): 초안이나 점검을 고를 때 내 글이 있으면 그 글로 카드가 한 장 쌓여요. 카드만 이 브라우저에 남아요
    const mine = '안녕하세요 모카예요. 오늘은 동네 카페에서 라떼를 마셨어요. 진짜 고소했어요. 다음에 또 갈 거예요.';
    // 보기 화면에서 복사한 모양(머리 줄과 [출처] 줄)으로 넣고 제목은 제목 칸에 (지어낸 글과 제목)
    const titled = '[서면 카페] 봄날 라떼 솔직 후기 ☕';
    const viewCopy = ['일상 기록', titled, '', '프로파일', '가나다 ・ 2026. 1. 2. 10:00', 'URL 복사  이웃추가', '본문 기타 기능', '', mine, `[출처] ${titled}|작성자 가나다`].join('\n');
    await toInput();
    type($('post-title'), titled);
    type($('draft'), viewCopy);
    await makeNow();
    await toInput();                                      // 쌓인 말투 카드는 말투 카드 쪽에 있어요
    await until(() => !!$('voice-list'));
    const saved = () => localStorage.getItem('pp.voices') || '';
    ok('초안을 고르면 넣은 글로 말투 카드가 한 장 쌓이고, 카드만 이 브라우저에 남고 원문·제목·머리 줄은 남지 않음',
      all('#voice-list .d-pick').length === 2 && !!localStorage.getItem('pp.style') && !saved().includes('동네 카페') && !saved().includes('봄날')
      && !saved().includes('프로파일') && !localStorage.getItem('pp.style').includes('동네 카페') && !$('voice').textContent.includes('동네 카페')
      && q('#voice-list .d-pick').textContent.includes('글 1편에서 읽었어요'));
    await makeNow();
    await toInput();
    ok('같은 글로 다시 고르면 새로 쌓지 않고 그 카드를 바꿈', all('#voice-list .d-pick').length === 2);
    $('top-voice').click();
    const traits = all('#voice-card dt').map(e => e.textContent), titleTrait = all('#voice-card .d-trait').find(e => e.querySelector('dt').textContent === '제목');
    ok('말투 카드 쪽에는 합친 카드가 먼저 보이고, 찾은 갈래만 줄로 있으며 못 찾은 갈래는 이름만 한 줄로 알림. 제목은 대괄호·끝맺음을 모으고 제목 글자는 없음',
      pane() === 'pane-voice' && $('voice-card-title').textContent === '합친 카드' && !q('[data-voice-drop]') && traits.includes('끝맺음') && !traits.includes('태그') && traits.includes('문장 길이') && !traits.includes('태그')
      && ['끝맺음', '자주 쓰는 인사', '감정 표현', '문장 길이', '자주 쓰는 표현', '제목'].every(n => traits.includes(n) !== q('#voice-card .d-none').textContent.includes(n))
      && all('#voice-card .d-chip').length >= 5 && titleTrait.textContent.includes('대괄호 [ ]로 시작') && titleTrait.textContent.includes('끝맺음 "솔직 후기"') && !$('voice-card').textContent.includes('봄날'));
    // 무엇을 센 값인지 보이게, 같은 두 값은 하나만 (2026-12-16). 저장하는 값은 그대로예요
    ok('말투 칩: 끝 글자는 "요로 끝남"처럼 쓰고, 제목 길이의 두 값이 같으면 하나만 보임', all('#voice-card .d-chip').some(c => /^길이 \d+자$/.test(c.textContent))
      && !$('voice-card').textContent.includes('끝 글자') && VOICE.get().title.length.min === VOICE.get().title.length.max);
    ok('남은 날 글자: 앞이면 "마감까지 N일", 오늘이면 "오늘 마감", 지났으면 "마감 N일 지남"', ['2026-12-19', '2026-12-16', '2026-12-15'].map(d => { const p = document.createElement('p'); p.append(...Calendar.left(d, '2026-12-16').kids); return p.textContent; }).join('|') === '마감까지 3일|오늘 마감|마감 1일 지남'
      && Calendar.left(null) === null);
    all('#voice-list .d-pick')[1].click();
    const oneCard = /^\d+월 \d+일 카드$/.test($('voice-card-title').textContent) && all('#voice-list .d-pick')[1].getAttribute('aria-current') === 'true' && document.activeElement === all('#voice-list .d-pick')[1]
      && q('#voice-card .d-voice-drop #voice-mine').textContent === '내 글이 아니면 지워 주세요.';
    q('#voice-card [data-voice-drop]').click();
    ok('목록에서 고른 카드의 "카드 지우기"를 누르면 그 카드가 지워지고 저장소에도 남지 않음', oneCard && await until(() => !$('voice-list')) && !!$('voice-empty')
      && !localStorage.getItem('pp.voices') && !localStorage.getItem('pp.style'));
    await makeNow();
    await toInput();
    await until(() => !!$('voice-list'));
    type($('post-title'), '');
    type($('draft'), '');
    localStorage.removeItem('pp.aiNotice');
    S.aiNotice = false;
    for (const c of PromPatchVault.all()) await PromPatchVault.remove(c.id);
    ok('캠페인을 하나씩 다 지우면 보관함이 비고 저장소에도 남지 않으며, 열어 둔 캠페인의 초안 칸도 닫힘. 말투 카드는 그대로임',
      await until(() => !!$('vault-empty')) && localStorage.getItem('pp.campaigns') === '{}' && !$('draft-box') && !!$('voice-list') && !!localStorage.getItem('pp.voices'));
    // 전에 저장해 둔 캠페인과 말투 카드는 새로 열어도 저장된 그대로 남아요 (2026-12-23)
    const card = Style.card(['라떼가 고소했어요. 창가 자리가 좋았어요. 또 가고 싶어요!']);
    const stay = { 'pp.campaigns': { ckeep01: { id: 'ckeep01', savedAt: Calendar.today(), name: '남는 캠페인', deadline: '2099-01-05', deadlineFrom: 'manual', guide: '지어낸 가이드', doc: { industry: { kind: '음식점', meet: 'visit', by: 'ai' }, conditions: [] },
      form: null, full: true, edits: {}, gone: [], last: null, aiPrints: [[1, 2, 3]],
      made: { result: { title: '지어낸 제목', examples: 0, progress: {}, blocks: [{ kind: 'memo', text: '지어낸 글', parts: [{ text: '지어낸 글' }] }] }, memo: '적은 답' } } },
    'pp.voices': [{ id: '0000abcd', guide: '', at: '2026-12-01', card }], 'pp.style': card };
    for (const [k, v] of Object.entries(stay)) localStorage.setItem(k, JSON.stringify(v));
    await PromPatchVault.load();
    await VOICE.load();
    render();
    await settle();
    ok('저장해 둔 캠페인, 만든 초안, 말투 카드는 새로 열어도 그대로 남음', Object.entries(stay).every(([k, v]) => localStorage.getItem(k) === JSON.stringify(v))
      && all('#vault-list [data-campaign]').map(e => e.dataset.campaign).join() === 'ckeep01' && PromPatchVault.made('ckeep01').memo === '적은 답' && VOICE.list().length === 1);
    // 다른 탭과 같이 쓰기 (2026-12-30): 저장소를 바로 고쳐서 다른 탭인 척해요
    {
      const disk = k => JSON.parse(localStorage.getItem(k)), put = (k, v) => localStorage.setItem(k, JSON.stringify(v)), mine = disk('pp.campaigns').ckeep01;
      put('pp.campaigns', { ckeep01: { ...mine, product: '다른 탭에서 적은 이름' }, cother: { ...mine, id: 'cother', name: '다른 탭 캠페인', guide: '다른 탭 가이드' } });
      await Promise.all([PromPatchVault.edit('ckeep01', { deadline: '2099-02-02' }), PromPatchVault.addPrint('ckeep01', [9])]);      // 잇따라 저장해도 하나가 사라지지 않아요
      const both = disk('pp.campaigns'), merged = Object.keys(both).join() === 'ckeep01,cother' && both.ckeep01.deadline === '2099-02-02' && both.ckeep01.product === '다른 탭에서 적은 이름' && both.ckeep01.aiPrints.length === 2;
      const { ckeep01: _, ...without } = both;
      put('pp.campaigns', without);
      if ($('store-fail')) $('store-fail').remove();
      await PromPatchVault.edit('ckeep01', { deadline: '2099-03-03' });
      const told = !!$('store-fail') && $('store-fail').textContent === '다른 창에서 지운 캠페인이라 저장하지 않아요';
      await PromPatchVault.keep('ckeep01', { guide: mine.guide, doc: mine.doc });
      ok('다른 탭에서 넣은 캠페인과 고친 칸은 남고, 다른 탭에서 지운 캠페인은 되살아나지 않으며 저장하지 않는다고 알림', merged && told && Object.keys(disk('pp.campaigns')).join() === 'cother' && !PromPatchVault.get('ckeep01'));
      // 다른 탭이 지운 것을 먼저 읽어 들인 뒤에 저장해도 되살아나지 않아요 (지운 캠페인을 연 채 목록을 봤다가 점검한 때)
      const c2 = { ...mine, id: 'copened', guide: '연 채로 둔 가이드' };
      put('pp.campaigns', { ...disk('pp.campaigns'), copened: c2 });
      await PromPatchVault.load();
      put('pp.campaigns', { cother: disk('pp.campaigns').cother });
      await PromPatchVault.load();
      if ($('store-fail')) $('store-fail').remove();
      const sameId = await PromPatchVault.keep('copened', { guide: c2.guide, doc: c2.doc });
      await PromPatchVault.edit('copened', { asked: { memo: '답', words: '' } });
      ok('다른 탭에서 지운 캠페인은 그새 목록을 다시 읽었어도 되살아나지 않고 알림이 뜸', sameId === 'copened' && Object.keys(disk('pp.campaigns')).join() === 'cother' && !!$('store-fail'));
      put('pp.voices', [{ id: '0000ffff', guide: '', at: '2026-12-02', card }]);      // 다른 탭에서 0000abcd를 지우고 0000ffff를 쌓았어요
      await VOICE.stack('국물이 진했어요. 반찬이 네 가지였어요. 천천히 먹었어요.');
      ok('다른 탭에서 쌓은 말투 카드는 남고 지운 카드는 되살아나지 않음', disk('pp.voices').length === 2 && disk('pp.voices')[1].id === '0000ffff' && VOICE.list().length === 2);
      // 분석이 끝나기 전의 가이드: 잠깐 두고, 캠페인이 되면 지워요. 하루가 지난 것도 지워요
      const was = S.guide, today = Calendar.today();
      S.guide = '지어낸 분석 중 가이드';
      await PromPatchVault.hold();
      const mark = PromPatchVault.held(), held = Object.values(disk('pp.pending'))[0].guide === S.guide, back = PromPatchVault.refill(mark) === S.guide && PromPatchVault.refill('없는 번호') === '';
      await PromPatchVault.keep(null, { guide: S.guide, doc: mine.doc });
      await settle();
      const done = localStorage.getItem('pp.pending') === null && PromPatchVault.held() === '';
      put('pp.pending', { gold: { guide: '옛 가이드', name: '', day: null, at: Calendar.addDays(today, -2) }, gnew: { guide: '어제 가이드', name: '', day: null, at: Calendar.addDays(today, -1) } });
      await PromPatchVault.load();
      ok('분석하는 동안의 가이드는 잠깐 두고 캠페인이 되면 지우며, 하루가 지나면 지움', held && back && done && Object.keys(disk('pp.pending')).join() === 'gnew');
      S.guide = was;
      // 새로 고침과 뒤로 가기: 방문 기록에는 화면 이름과 번호만 있고 주소는 그대로예요
      const url = location.href, c = PromPatchVault.get('cother'), at = () => (history.state || {}).place || {};
      openSaved(c, false);
      const one = at();
      show('input', 'voice');
      const two = at();
      await goTo(one);
      const there = S.view === 'input' && S.pane === 'guide' && S.campaign === 'cother';
      await goTo({ view: 'input', pane: 'guide', id: 'c없는번호', held: '' });
      ok('방문 기록에는 화면 이름과 캠페인 번호만 적고 주소는 바꾸지 않으며, 그 기록으로 보던 캠페인을 다시 엶. 지운 캠페인이면 목록으로 감', there && S.pane === 'list' && location.href === url
        && Object.keys(one).join() === 'view,pane,id,held' && one.id === 'cother' && two.pane === 'voice' && two.id === '' && !JSON.stringify(history.state).includes('다른 탭'), JSON.stringify([one, two]));
      // 직접 넣은 원고가 있을 때만 나가기 전에 물어요
      const kept0 = { ...c, check: { result: { results: [], principles: [], tips: [] }, mine: { draft_text: '초안에서 온 글', hashtags: [] } } };
      Object.assign(S, { campaign: c.id, res: null });
      ok('같은 캠페인을 다시 열어도 내 글 칸이 바뀌는 때는 먼저 묻는 길로 가고, 바뀌지 않는 때는 묻지 않음', clearsPost(kept0) && !clearsPost(c) && !clearsPost({ ...kept0, check: { ...kept0.check, mine: null } }));
      const asks = text => { S.draft = text; const e = new Event('beforeunload', { cancelable: true }); dispatchEvent(e); S.draft = ''; return e.defaultPrevented; };
      ok('직접 넣은 원고가 있을 때만 새로 고치거나 닫기 전에 묻고, 원고는 저장소에 없음', asks('지어낸 원고예요') && !asks('') && !Object.values(localStorage).some(v => v.includes('지어낸 원고예요')));
      startNew();
      await settle();
    }
    await Store.set({ 'pp.campaigns': null, 'pp.voices': null, 'pp.style': null, 'pp.pending': null });
    await PromPatchVault.load();
    await VOICE.load();
    render();
    await settle();
  }
  ok('점검 설정 칸이 없고, AI 확인은 기본으로 켜져 있음 (예시 모드에서는 묻는 칸도 AI 체크도 없음)',
    !$('settings') && !$('opt-captions') && !$('opt-tips') && S.ai === true && !$('ask-ai') && !$('use-ai'));
  {
    // 사진을 봐야 아는 항목(about: photo)은 글 AI에 묻지 않고 사진 확인이 봐요. 글로 보는 항목은 그 반대예요
    const mood = { id: 'm1', type: 'judgment', countable: false, params: { question: '사진이 밝은 분위기인가', about: 'photo' } };
    const words = { id: 'm2', type: 'judgment', countable: false, params: { question: '매장 분위기를 글로 소개했는가' } };
    const front = { id: 'm3', type: 'photo_count', countable: false, params: { min: 1, subject: '외관' } };
    const banner = { id: 'm4', type: 'judgment', countable: false, params: { question: '본문 맨 위에 체험단 배너를 넣었는가', banner: 'top' } };
    ok('사진을 봐야 아는 항목은 글 AI에 묻지 않고 사진 확인으로 감', qualitative({ conditions: [mood, words, front, banner] }).map(c => c.id).join() === 'm2'
      && [mood, words, front, banner].filter(isSubject).map(c => c.id).join() === 'm1,m3');
    ok('체험단 배너 항목은 글 AI에도 사진 내용 확인에도 묻지 않음 (서버의 코드가 맨 위 배너로 봐요)', isBannerItem(banner) && !isBannerItem(words));
    ok('조건 목록의 종류 이름: 배너 항목과 사진을 봐야 아는 항목은 "사진에서 확인할 것", 글로 보는 항목은 "직접 확인할 것"',
      [banner, mood, front, words].map(kindName).join() === '사진에서 확인할 것,사진에서 확인할 것,사진에서 확인할 것,직접 확인할 것');
  }
  $('side-ext').click();
  ok('예시 모드에서는 설치 창이 없고, 메뉴의 "크롬 확장"을 눌러도 멈추지 않음 (받을 서버가 없어요)', !$('get-ext') && !q('dialog'));
  ok('주소(URL) 입력칸이 없음', !q('input[type="url"]'));
  {
    // 시험 기간이 끝났어요 (2026-12-12): 열쇠를 묻지 않고, 기기에 남은 열쇠와 동의는 화면을 열 때 지워요
    await Store.set({ 'pp.accessKey': 'Ab3dEf7h', 'pp.testerOk': true });
    await Store.set(GONE_KEYS);
    ok('열쇠 창이 없고, 기기에 남은 시험 기간 열쇠와 동의 값은 지워짐', !$('key-gate') && !document.body.textContent.includes('이용 열쇠')
      && localStorage.getItem('pp.accessKey') === null && localStorage.getItem('pp.testerOk') === null);
  }
  // 여기부터는 말투 카드를 쌓지 않아요: 쌓으면 점검 요청에 제목 습관(title_habit)이 실려서 미리 계산한 예시 결과와 달라져요. 쌓기는 위에서 봤어요
  await Store.set({ 'pp.voices': null, 'pp.style': null });
  await PromPatchVoice.load();
  PromPatchVoice.stack = async () => {};
  $('choose-check').click();
  await settle();
  ok('빈 칸으로 누르면 무엇이 빠졌는지 칸 옆에 알려 줌 (예시 모드는 묻는 칸 없이 바로)', !$('ask-ai') && S.view === 'input' && $('guide-err').textContent === '가이드를 붙여 넣어 주세요.'
    && $('guide').getAttribute('aria-invalid') === 'true');
  type($('guide'), '가'.repeat(20001));
  $('choose-check').click();
  await settle();
  ok('너무 긴 가이드는 보내기 전에 알려 줌', $('guide-err').textContent.includes('너무 길어요') && S.view === 'input');
  type($('guide'), '예시가 아닌 가이드');
  type($('draft'), '그냥 쓴 원고예요.');
  await pressCheck();
  ok('예시가 아닌 가이드는 예시 모드 안내가 나옴', S.view === 'input' && $('form-error').textContent.includes('예시 가이드만'));

  // ── 2. 원고 붙여 넣기 ──
  paste($('draft'), HTML, '업체에서 제품을 받아 쓴 글이에요 🍵');
  ok('서식째 붙여 넣으면 무엇을 읽었는지 한 줄로 알려 줌 (사진 2장, 스티커 제외)',
    S.base.input_mode === 'html' && S.base.photo_count === 2 && $('draft-read').textContent.includes('사진 2장'));
  ok('붙여 넣은 서식이 화면에 들어가지 않음 (우리 로고 말고 img·iframe·video 0개, 칸에는 글자만)',
    !q('img:not(.brand-logo), iframe, video') && !$('draft').value.includes('<') && $('draft').value.includes('업체에서 제품을 받아'));
  ok('붙여 넣은 서식의 스크립트와 이벤트 속성이 실행되지 않음',
    window.__pasted_script_ran === undefined && !q('[onclick], [onerror], [onload], script:not([src])')
    && !all('a').some(a => (a.getAttribute('href') || '').startsWith('javascript:')));
  ok('javascript: 주소는 링크로 세지 않음', !S.base.links.some(l => l.url.startsWith('javascript:')));
  type($('draft'), $('draft').value + ' 덧붙임');
  ok('붙여 넣은 뒤 글을 고치면 글자만으로 점검하고, 다시 붙여 넣으라고 알려 줌', $('draft-read').textContent.includes('다시 붙여 넣어'));
  const VIEW = ['일상 기록', '솔바람 녹차 후기 | 녹차추천', '', '프로파일', '가나다 ・ 2026. 1. 2. 10:00', 'URL 복사  이웃추가',
    '본문 기타 기능', '', '녹차를 마셨어요.', '[출처] 솔바람 녹차 후기 | 녹차추천|작성자 가나다'].join('\n');
  const before = S.base;
  paste($('draft'), '', VIEW + '\n\n다음 글\n프로파일\n가나다 ・ 2026. 1. 3. 10:00\n본문');
  ok('글이 여러 개 들어오면 점검하지 않고 알려 줌', S.base === before && $('draft-err').textContent === Reader.MANY_POSTS);
  paste($('draft'), '', VIEW);
  ok('보기 화면에서 복사한 글은 [출처] 줄에서 제목을 찾음', S.base.title === '솔바람 녹차 후기 | 녹차추천' && $('draft-err').textContent === '');
  {
    // 모바일 보기 화면 (2026-11-27): 머리 줄 "프로필", 작성자 이름 줄과 날짜 줄이 따로 와요 (지어낸 글)
    const mobile = ['[서울 종로] 솔바람 찻집 후기', '', '프로필', '가나다', '2026. 11. 9. 21:40', '', '본문이에요.'].join('\n');
    ok('모바일 보기 화면 글도 제목과 글 개수를 알아봄',
      Reader.guessTitle(mobile) === '[서울 종로] 솔바람 찻집 후기' && Reader.countPosts(mobile) === 1 && Reader.countPosts(mobile + '\n' + mobile) === 2);
  }
  const banner = `<div class="se-component se-image"><img class="se-image-resource" src="//www.revu.net/campaign/img.php?p=1"></div>`
    + `<img class="img" src="//blogpfthumb-phinf.pstatic.net/x.jpg"><p>본문이에요</p>`
    + `<div class="se-component se-imageGroup"><img class="se-image-resource" src="${A}g1.jpg"><img class="se-image-resource" src="${A}g2.jpg"></div>`
    + `<div class="se-component se-image"><img class="se-image-resource" src="${A}3.jpg"></div><div class="se-component se-oglink"><img src="${A}thumb.jpg"></div>`;
  paste($('draft'), banner, '본문이에요');
  ok('사진 수에서 캠페인 배너·프로필 사진·링크 카드 썸네일은 빼고, 묶음 안의 사진은 하나씩 셈', S.base.photo_count === 3);
  ok('원고 읽기(Reader)와 결과 그리기(results.js)가 따로 있음', typeof Reader.fromPaste === 'function' && typeof proofSheet === 'function');

  // ── 글자 수 기준 (2026-11-27): 스마트에디터 글 블록만 세요. 같은 글을 글자로 붙여 넣은 be/test_engine.py의 SE_TEXT_PASTE와 같은 수 ──
  const T = t => `<div class="se-component se-text"><div class="se-module se-module-text"><p class="se-text-paragraph"><span>${t}</span></p></div></div>`;
  const SE_HTML = `<div class="blog-head"><p>일상 기록</p><p>솔바람 녹차 후기</p><p>프로파일</p></div>`
    + T('솔바람 녹차를 한 달 마셨어요.')
    + `<div class="se-component se-image"><img class="se-image-resource" src="${A}1.jpg">`
    + `<div class="se-module se-module-text se-caption"><p class="se-text-paragraph"><span>아침에 우린 녹차</span></p></div></div>`
    + T(`${A}item`)
    + `<div class="se-component se-oglink"><a href="${A}item"><strong class="se-oglink-title">솔바람 녹차 30포</strong>`
    + `<p class="se-oglink-summary">녹차 전문</p><p class="se-oglink-url">example.invalid</p></a></div>`
    + `<div class="se-component se-imageGroup"><img class="se-image-resource" src="${A}2.jpg"><button>Previous image</button><button>Next image</button></div>`
    + T('향이 좋았어요.') + T('#녹차 #아침차')
    + `<div class="post-tags"><span>태그</span><a>#녹차</a><a>#태그칸만</a></div>`;
  const se = analyze(SE_HTML), seReq = toRequest(se);
  ok('스마트에디터 서식: 글 블록 글자만 세요 (머리·꼬리·태그 칸·링크 카드·단추 빠짐, 본문 해시태그·주소·사진 설명 들어감)',
    JSON.stringify(Reader.counts(se.draft)) === JSON.stringify({ spaces: 70, noSpaces: 62 })        // 줄바꿈은 안 세요 (11/28)
    && !se.draft.includes('프로파일') && !se.draft.includes('30포') && !se.draft.includes('Previous') && !se.draft.includes('태그칸만'));
  ok('사진 설명 자리를 captions로 알려 줌', seReq.captions.length === 1
    && Array.from(seReq.draft_text).slice(seReq.captions[0].start, seReq.captions[0].end).join('') === '아침에 우린 녹차');
  ok('맨 아래 태그 칸의 태그도 해시태그로는 찾음', seReq.hashtags.includes('#태그칸만') && seReq.photo_count === 2);
  const head = '일상 기록\n솔바람 녹차 후기\n\n프로파일\n 가나다 ・ 2026. 1. 2. 10:00\n솔바람 녹차를 한 달 마셨어요.';
  const one = Reader.fromPaste(SE_HTML, head);
  ok('스마트에디터 서식: 제목을 함께 온 글자에서 찾음', one.request && one.request.title === '솔바람 녹차 후기');
  ok('스마트에디터 서식: 글이 여러 개면 함께 온 글자로 알아봄', Reader.fromPaste(SE_HTML, head + '\n' + head).error === Reader.MANY_POSTS);

  // ── 3. 예시 2로 점검: 교정지 ──
  await sample('sample-2');
  ok('예시를 고르면 두 칸이 채워짐', $('guide').value.length > 0 && $('draft').value === S.base.draft_text);
  await pressCheck();
  ok('점검 단추를 누르면 점검 중 화면이 나옴', views.includes('busy') && views.live === 'polite');
  ok('코드가 읽은 결과를 먼저 보여 주고 나머지는 읽는 중이라고 알려 줌',
    S.view === 'result' && S.aiState === 'reading' && $('ai-status').textContent === '가이드를 마저 읽고 있어요.'
    && S.doc.conditions.every(c => c.source === 'rule') && !$('mock-banner'));
  const firstCount = S.doc.conditions.length;
  await ready();
  ok('AI 결과가 오면 이어 붙이고 읽는 중 안내가 사라짐', S.aiState === 'done' && !$('ai-status') && S.doc.conditions.length > firstCount);
  ok('교정지가 보이고 예시 그대로라 안내가 없음', S.view === 'result' && !$('mock-banner'));
  ok('가이드 형식은 묻지도 보여 주지도 않음', !$('form-line') && !$('change-form') && !$('form-pick') && !$('conds-list').open);
  ok('결과 화면에 false, null 같은 글자가 새어 나오지 않음', !stray());
  const fix = S.res.result.results.filter(r => r.status === 'missing' && r.condition_id !== 'c14').length
    + S.res.result.principles.filter(p => p.status === 'missing').length;
  // 요약 (2026-12-16 새 시안): 제목은 "N곳만 고치면 돼요", 그 옆에 숫자 셋(고칠 것·확인할 것·통과). 칩을 누르면 그 묶음만 보여요. 처음에는 고칠 것이 보여요.
  // 사진에서 확인할 것과 조언은 0이면 칩이 없어요. 통과는 가이드 조건 전체 가운데 지킨 조건이에요
  const groupN = k => allItems().inside.filter(([, r]) => groupOf(r) === k).length;
  const photoN = groupN('photo'), adviceN = groupN('advice') + all('#advice > [data-tip]').length, lookN0 = all('#look > li').reduce((n, li) => n + (li.querySelectorAll('.sub-cards > li').length || 1), 0) + all('#outside > li').length;      // 글 밖에서 할 일도 같은 묶음에 보여서 같이 세요 (2026-12-19)
  const passN = S.res.result.results.filter(r => r.status === 'kept').length;
  ok('요약은 고칠 것 수를 말하고, 숫자 셋과 칩의 수가 서로 같으며, 0인 묶음 칩은 없고, 처음에는 고칠 것 묶음만 보임',
    $('summary').textContent === `${fix}곳${fix > 3 ? '을' : '만'} 고치면 돼요` && $('summary-line').textContent.startsWith(`가이드 조건 ${S.doc.conditions.length}개 중 ${passN}개는 문제없어요.`)
    && all('#summary-counts > div').map(e => e.textContent).join() === `${fix}고칠 것,${photoN + lookN0}확인할 것,${passN}문제없음`
    && all('#result-groups .group-chip').map(b => b.textContent).join() === [`고칠 것 ${fix}`, photoN ? `사진에서 확인 ${photoN}` : '', `직접 확인할 것 ${lookN0}`, adviceN ? `조언 ${adviceN}` : ''].filter(Boolean).join()
    && all('#result-groups .group-chip').map(b => b.dataset.group).join() === ['fix', photoN ? 'photo-check' : '', 'look', adviceN ? 'advice' : ''].filter(Boolean).join()
    && adviceN > 0 && chip('fix').getAttribute('aria-selected') === 'true' && groupsShown() === 'fix' && all('#notes [data-key]').length === fix);
  {
    // 제목 칸에 적은 제목이 점검 요청에 실려요. 비우면 받은 원고의 제목(없으면 null)
    const kept = S.extra.title, base = S.request.title;
    S.extra.title = '적은 제목';
    const typed = finalRequest().title;
    S.extra.title = '';
    const blank = finalRequest().title;
    S.extra.title = kept;
    ok('제목 칸에 적은 제목이 요청에 실리고, 비우면 받은 원고의 제목', typed === '적은 제목' && blank === (base || null));
    ok('가이드 글은 서버가 있을 때만 점검 요청에 넣음 (예시 모드에는 넣지 않아요)', ('guide_text' in finalRequest()) === !Api.mock);
  }
  {
    // 글 설계 카드 (#155): 스위치가 꺼져 있으면(예시 모드도) 카드도 초안 요청 칸도 없어요.
    // 켜면 단추 없이 자동으로 한 번 받아서 결과 칸 맨 위에 생겨요 (2026-12-06 밤 카티 결정. 서버 대신 지어낸 결과)
    const off = !$('reader-card') && !Api.readerOn() && readerForDraft() === null;
    const realOn = Api.readerOn, realReader = Api.reader, keptProduct = S.product;
    const slot = (text, locked = false, note = null) => ({ text, locked, source: locked ? 'guide' : 'guess', note });
    const axis = (axis, side, title, label, by, say, quote = null) => ({ axis, side, title, label, by, say, quote });
    const fake = { version: READER_VERSION, model: 'claude-haiku-5-5',
      readers: [{ who: '근처 직장인', situation: '점심시간이 짧은', when: '평일 점심 전에', wants: '빨리 나오는지', alternative: '근처 다른 백반집', source: 'guide', quote: '근처 직장인' },
        ...['시장 구경 온 손님', '혼자 사는 사람'].map(who => ({ who, situation: '', when: '주말 낮에', wants: '먹기 편한지', alternative: '분식집', source: 'guess', quote: null }))],
      reasons: [{ text: '매일 새로 무친 반찬', source: 'guide', quote: '반찬을 매일 무쳐요' }],
      search: { words: [], note: '가이드에 키워드가 없어요. 넣고 싶은 검색어는 "초안 만들기" 창에 적어 주세요' },
      click: { title: slot(null, true, '가이드가 제목을 정했어요. 가이드대로 써요'), cover_photo: slot('반찬이 놓인 한 상'),
        first_lines: { lines: [{ text: '지어낸 백반집에서 식사를 제공받아 썼어요.', from: 'guide' }, { text: '[예시] 점심이 짧은 날 찾았어요.', from: 'guess' }], locked: false, note: null } },
      promreader: { code: 'QGVJ', name: '지어낸 유형 이름',
        axes: [axis('read', 'skim', '읽는 법', '훑어봐요', 'code', '바로 정하려는 사람이라 빠르게 훑어볼 것으로 봤어요'), axis('time', 'now', '찾는 때', '지금 쓸 것', 'code', '키워드를 보면 바로 갈 곳을 찾는 사람으로 봤어요'),
          axis('value', 'worth', '고르는 기준', '실속', 'code', '고를 이유가 실제로 도움이 되는 점이에요'),
          axis('shape', 'story', '글 구성', '경험 위주', 'ai', '가이드 문장을 보고 골랐어요', '방문 후기로 써 주세요')],
        industry: { kind: '음식점', meet: 'visit', claims: 'none' },
        layout: [{ part: '협찬 문구', chars: 0, photos: 0, locked: false }, { part: '총평', chars: 50, photos: 0, locked: false }, { part: '대표 사진', chars: 0, photos: 1, locked: true }],
        order_locked: false, shots: [{ scene: '가이드가 정한 대표 사진', part: '대표 사진', count: 1, from: 'guide', cover: true }],
        notes: ['다른 손님 얼굴이 나오지 않게 찍어요'], size: { chars: 650, photos: 5, chars_from: 'guide', photos_from: 'ours' } },
      read_to_end: { order: [{ part: '협찬 표시', why: '첫 부분에 둬요' }, { part: '반찬 소개', why: '고를 이유예요' }], locked: false, note: null },
      hypothesis: { sentence: '점심시간이 짧은 근처 직장인은 검색해 볼 것이고, 매일 새로 무친 반찬을 보고 여기를 고를 것이다.',
        links: { problem: 'ok', versus: 'ok', search: 'unknown', facts: 'ok' }, grade: 'holds' },
      to_check: ['가격', '영업시간'], failed: null };
    let asked = null, readerAsks = 0, release = null;
    const gate = new Promise(r => { release = r; });
    Api.readerOn = () => true;
    Api.reader = async (doc, request) => { readerAsks += 1; asked = request; await gate; return fake; };
    Draft.forget();
    setProduct('지어낸 백반집', false);
    S.reader = null;
    S.readerRun = null;
    render();
    await settle();
    // 단추가 없어요 (2026-12-06 밤 카티 결정). 그리기만으로는 부르지 않고, 점검이 가이드를 다 읽으면 autoReader가 확인 창 없이 한 번 받아요.
    // 받는 동안에는 결과 칸 맨 위에 한 줄이 보이고, 그동안 또 불러도 같은 요청이에요
    const placed = !$('reader-card') && !$('reader-ask') && asked === null;
    const going = autoReader(), same = autoReader();
    await settle();
    const card = $('reader-card');
    const ready = going === same && !!card && q('#main .d-cols').previousElementSibling === card && !$('side').contains(card)
      && $('reader-hint').textContent === '글 설계를 만들고 있어요.' && !$('reader-who') && !q('dialog.modal');
    release();
    await going;
    Api.reader = async (doc, request) => { readerAsks += 1; asked = request; return fake; };
    await until(() => !!$('reader-who'));
    const once = readerAsks === 1 && (await autoReader()) === fake && readerAsks === 1;      // 받아 뒀으면 다시 부르지 않아요
    // 2026-12-13 카티 결정: 접는 칸 없이 유형 → 읽을 사람 → 고를 이유 → 첫 화면 → 찍을 사진 → 글 차례. 까닭·검색어·요약 문장·"참고용" 안내는 없어요
    const cardText = $('reader-card').textContent;
    const shown = !q('#reader-card details') && !/가설|성립|임시|못 세움|추정|우리 기준|블록|끼니|쓰임|짐작|참고용|검색어|곁 독자|가이드 문장|QGVJ/.test(cardText) && !cardText.includes(fake.hypothesis.sentence)
      && all('#reader-card .reader-tab').map(b => [...b.children].map(x => x.textContent).join('=')).join('|') === '읽을 사람=점심시간이 짧은 근처 직장인|고를 이유=매일 새로 무친 반찬|제목과 미리보기=가이드가 정한 제목이에요.|글 차례=반찬 소개'
      && all('#reader-card .reader-panel').length === 4 && all('#reader-card .reader-panel').every(p => p.hidden) && all('#reader-card h3').map(x => x.textContent).join() === '찍을 사진'
      && all('#reader-who li').map(li => li.textContent).join('|') === '가장 많이 읽을 사람: 점심시간이 짧은 근처 직장인|함께 읽을 사람: 시장 구경 온 손님|함께 읽을 사람: 혼자 사는 사람'      // 상황은 사람 앞의 꾸밈말로 한 줄 (2026-12-10)
      && q('#reader-click [data-slot="title"]').textContent.endsWith('가이드가 정한 제목이에요.') && !q('#reader-click [data-slot="title"] [data-copy]')
      && q('#reader-click mark.example').textContent === '[예시] 점심이 짧은 날 찾았어요.'
      && $('reader-order-line').textContent === '협찬 표시 › 반찬 소개' && all('#reader-shots li').map(li => li.textContent).join('|') === '가이드가 정한 대표 사진 1장'
      && all('#reader-click [data-slot="first_lines"] .reader-line').length === 2
      && q('#reader-click [data-slot="first_lines"] .reader-line').textContent.startsWith('지어낸 백반집에서 식사를 제공받아 썼어요.')
      && !!q('#reader-click [data-copy="first_lines"]');
    // 가이드에 없어서 추천이 비워 둔 것은 "직접 확인할 것"에 한 장이에요 (2026-12-13)
    const asksCard = $('group-look').contains($('reader-check')) && $('reader-check').querySelector('.say').textContent === '가격, 영업시간은 저희가 확인할 수 없어요' && $('reader-check').textContent.includes('직접 확인해 주세요')
      && readerToCheck({ to_check: ['주차', '빈칸(○○)은 가서 확인하고 채워 주세요'] }).note === '주차는 저희가 확인할 수 없어요. 직접 확인해 주세요' && readerToCheck({ to_check: [] }) === null;
    const tab = part => q(`#reader-card .reader-tab[data-part="${part}"]`), panels = () => all('#reader-card .reader-panel').filter(p => !p.hidden).map(p => p.id).join();
    tab('who').click();
    const open1 = panels() === 'reader-panel-who' && tab('who').getAttribute('aria-expanded') === 'true' && tab('who').getAttribute('aria-controls') === 'reader-panel-who';
    tab('order').click();
    const open2 = panels() === 'reader-panel-order' && tab('who').getAttribute('aria-expanded') === 'false';
    render();                                            // 늦게 온 답으로 다시 그려도 펴 둔 칸은 그대로예요
    const kept2 = panels() === 'reader-panel-order';
    tab('order').click();
    ok('글 설계 띠: 칸을 누르면 그 칸만 펼쳐지고, 다른 칸을 누르면 바뀌고, 다시 그려도 그대로이며, 한 번 더 누르면 접힘', open1 && open2 && kept2 && panels() === '');
    // 점검 결과에서는 한 줄로 접혀 있고, 누르면 네 칸이 보여요. "펼치기"가 있어서 "자세히 보기"는 초안 화면에만 있어요 (2026-12-19)
    const folded = $('reader-body').hidden && $('reader-fold').getAttribute('aria-expanded') === 'false' && !$('reader-more') && $('reader-fold').textContent.includes('점심시간이 짧은 근처 직장인');
    const small = q('#reader-fold > img');               // 줄 왼쪽의 작은 캐릭터 (2026-12-19). 대체 글은 읽을 사람이에요
    const faced = !!small && small === $('reader-fold').firstChild && small.getAttribute('src') === 'assets/promreader/QGVJ.png' && small.alt === '점심시간이 짧은 근처 직장인' && small.getBoundingClientRect().width === 40;
    $('reader-fold').click();
    const unfolded = !$('reader-body').hidden && $('reader-fold').getAttribute('aria-expanded') === 'true' && q('.d-fold-sum').hidden;
    openReader('all');
    const allOpen = all('#reader-card .reader-panel').every(p => !p.hidden) && $('reader-order-line').textContent === '협찬 표시 › 반찬 소개';
    openReader('');
    const shutAgain = panels() === '';
    $('reader-fold').click();
    ok('점검 결과의 글 설계는 한 줄로 접혀 있고 누르면 펼쳐지며, "자세히 보기"를 겹쳐 두지 않음. 줄 왼쪽에 읽을 사람의 작은 캐릭터가 있음', folded && faced && unfolded && allOpen && shutAgain && $('reader-body').hidden);
    ok('글 차례 한 줄은 본문 소제목만 넷까지이고 더 있으면 "외 N개"', orderLine(['협찬 표시', '대표 사진', '위치 한 줄', '자리', '주문', '지도', '마무리 · 태그']) === '자리 › 주문'
      && orderLine(['협찬 표시', '가', '나', '다', '라', '마', '바', '지도']) === '가 › 나 › 다 › 라 외 2개');
    const typed = $('reader-panel-who').children[1] === $('reader-strip') && $('reader-type').textContent === '지어낸 유형 이름'
      && q('#reader-strip .reader-kicker').textContent === '이 글을 읽을 사람' && $('reader-type-line').textContent === '훑어봐요 · 지금 쓸 것 · 실속 · 글 구성: 경험 위주';
    // 가이드가 차례를 정했으면 그 말만 해요
    const locked = JSON.parse(JSON.stringify(fake));
    locked.promreader.order_locked = true;
    const lone = document.createElement('div');
    lone.append(...tidy(readerParts(locked, { copy: copyText }).map(p => [p.line, p.body])));
    const orderLocked = lone.querySelector('#reader-order-line').textContent === '가이드가 정한 차례예요.';
    ok('글 설계: 꺼져 있으면 카드가 없고, 켜면 단추 없이 한 번만 받아 화면 맨 위의 띠로 생기며(받는 동안 한 줄), 칸마다 한 줄이 보이고, 잠긴 자리는 가이드가 정했다고·[예시]는 노란색, 비워 둔 것은 직접 확인할 것에',
      off && placed && ready && once && shown && asksCard && typed && orderLocked && !!asked && asked.version === '0.9' && asked.product_name === '지어낸 백반집' && !('keywords' in asked));
    {
      // 이름 다시 붙이기 (2026-12-06 카티 결정): 저장된 옛 추천(옛 글자·옛 이름)에 서버가 준 지금 이름표로 이름을 다시 붙여요. AI를 부르지 않고 저장된 것도 고치지 않아요
      const keep = S.reader, realNames = Api.readerNames, askedBefore = asked;
      const old = JSON.parse(JSON.stringify(fake));
      const names = { order: fake.promreader.axes.map(a => a.axis), axes: {}, types: { [fake.promreader.axes.map(a => a.side).join('.')]: '서둘러 고르는 사람' } };
      fake.promreader.axes.forEach((a, i) => { names.axes[a.axis] = { title: a.title, sides: { [a.side]: { letter: 'QGVJ'[i], label: a.label } } }; });
      Object.assign(old.promreader, { code: 'GHWV', name: '옛 이름' });
      old.promreader.axes.forEach(a => { a.label = '옛 말'; a.title = '옛 축'; });
      S.reader = { guide: readerGuide(), result: old };
      Api.readerNames = () => names;
      render();
      await settle();
      const sent = readerForDraft();
      const relabeled = $('reader-type').textContent === '서둘러 고르는 사람' && $('reader-type-line').textContent === '훑어봐요 · 지금 쓸 것 · 실속 · 글 구성: 경험 위주'
        && !$('reader-card').textContent.includes('옛 말') && S.reader.result.promreader.code === 'GHWV' && sent.type.code === 'QGVJ' && sent.type.name === '서둘러 고르는 사람';
      Api.readerNames = () => null;
      render();
      await settle();
      const face = readerFace('QGVJ');
      ok('저장된 옛 추천은 서버가 준 이름표로 글자와 이름을 다시 붙이고(초안 요청에도), 이름표가 없으면 받은 그대로 보여 주며 AI를 다시 부르지 않음. 그림은 16가지 글자일 때만',
        relabeled && $('reader-type').textContent === '옛 이름' && !q('#reader-card img') && asked === askedBefore
        && face.tagName === 'IMG' && face.getAttribute('src') === 'assets/promreader/QGVJ.png' && face.alt === '' && readerFace('GHWV') === null && readerFace('../QGVJ') === null);
      Api.readerNames = realNames;
      S.reader = keep;
      render();
      await settle();
    }
    // 추천 제목 셋 (2026-12-06 밤 카티 결정): 점검 결과에서는 추천 카드에서 하나 고르고 제목 칸에서 고쳐서 복사해요. 고르지 않으면 첫째예요
    {
      const keptClick = fake.click;
      fake.click = { ...keptClick, title: slot('[예시] 지어낸 백반, 두 번 가 본 점심'),
        titles: [{ text: '지어낸 백반, 두 번 가 본 점심', marks: [{ start: 8, end: 11 }] }, { text: '점심이 짧은 날의 지어낸 백반', marks: [] }, { text: '지어낸 백반에서 고른 반찬', marks: [] }] };
      render();
      await until(() => !!$('reader-title-text'));
      const box = $('reader-title-text'), radios = all('#reader-title-picks input[type="radio"]');
      const first = radios.length === 3 && radios[0].checked && box.value === '지어낸 백반, 두 번 가 본 점심'
        && q('#reader-title-picks mark.example').textContent === '두 번' && $('reader-title-fix').textContent === '두 번 실제와 다르면 고쳐 주세요.';
      radios[1].checked = true;
      radios[1].dispatchEvent(new Event('change'));
      const picked = box.value === '점심이 짧은 날의 지어낸 백반' && $('reader-title-fix').hidden;
      ok('추천 제목 셋: 추천 카드에 세 개가 보이고 첫째가 골라져 있음. 고칠 자리는 노랗게, 다른 제목을 고르면 제목 칸이 바뀜',
        first && picked && $('reader-title-copy').textContent === '제목 복사');
      // 내 글의 제목이 추천 제목일 때만 "사용 중"이라고 해요
      const was = S.extra.title, now = () => all('#reader-card [data-title-now]').find(e => !e.closest('.reader-panel')).textContent;
      S.extra.title = '지어낸 다른 제목';
      render();
      const other = now();
      S.extra.title = '점심이 짧은 날의 지어낸 백반';
      render();
      ok('점검 결과의 글 설계: 내 글 제목이 추천 제목일 때만 "사용 중"이고, 다르면 고른 추천 제목을 보여 줌', other === '점심이 짧은 날의 지어낸 백반' && now() === '추천 제목 3개 중 2번 사용 중');
      S.extra.title = was;
      fake.click = keptClick;
      render();
    }
    // 글 설계에 보내는 키워드 (2026-12-06 밤: 키워드 칸은 단추와 같이 없앴어요): 가이드에 키워드가 있으면 보내지 않아요.
    // 없으면 블로거가 확인 창에서 확인한 제품 이름만 키워드로 가요 (코드가 가이드에서 찾은 어림 이름은 키워드로 보내지 않아요). 적은 키워드가 있으면 그것이 가요
    {
      const keep = S.reader, conds = S.doc.conditions;
      const words = c => ['title_keyword', 'keyword_count'].includes(c.type);
      const askNow = async () => { asked = null; S.reader = null; S.readerRun = null; await autoReader(); await settle(); };
      // 금지 가이드 (2026-12-06 밤 카티 결정): 점검만 할 때는 경고 창 없이 받지 않고 한 줄로만 알려요. 경고 창은 초안을 만들 때만 떠요
      {
        const banKept = S.doc.ai_ban;
        S.doc.ai_ban = { banned: true, quotes: [{ text: '- 생성형 AI 이용 불가', start: 0, end: 14 }] };
        await askNow();
        ok('AI 금지 캠페인에서 점검만 하면 경고 창 없이 글 설계를 받지 않고 결과 화면에 한 줄로 알림',
          !Draft.banAck() && asked === null && !$('ban-warn') && !!$('reader-hint')
          && $('reader-hint').textContent === 'AI 사용을 막는 가이드라서 글 설계를 만들지 않았어요.');
        if (banKept) S.doc.ai_ban = banKept; else delete S.doc.ai_ban;
      }
      setProduct('지어낸 백반집', false);
      await askNow();
      const guideWords = conds.some(words) && !!asked && !('keywords' in asked);                                    // 이 예시 가이드는 키워드가 있어요
      S.doc.conditions = conds.filter(c => !words(c));                                                              // 키워드 항목을 잠깐 빼요
      await askNow();
      const unsure = !Draft.named() && !!asked && asked.product_name === '지어낸 백반집' && !('keywords' in asked);
      const sure = confirmAi();                                                                                     // 확인 창: 제품 이름과 가이드 확인
      await passAsk(() => !q('dialog.modal') && Draft.named());
      const passed = await sure;
      await askNow();
      const sentName = passed && Draft.named() && !!asked && JSON.stringify(asked.keywords) === '["지어낸 백반집"]';
      S.extra.mine = '적은 키워드';
      await askNow();
      const typedWords = !!asked && JSON.stringify(asked.keywords) === '["적은 키워드"]';
      S.extra.mine = '';
      render();
      await settle();
      ok('글 설계의 키워드: 가이드에 키워드가 있으면 보내지 않고, 없으면 확인한 제품 이름만 키워드로 감 (어림 이름은 안 감), 적은 키워드가 있으면 그것. 키워드 칸은 없음',
        guideWords && unsure && sentName && typedWords && !$('reader-keywords') && !$('reader-ask'));
      // "초안 만들기" 창의 검색어 칸 (2026-12-15 카티 결정): 비워도 넘어가고, 적으면 글 설계를 그 검색어로 다시 받아요. 안 바꾸면 다시 받지 않아요
      const openWords = async text => {
        const seen = Draft.askName(confirmAt, null, true);      // "검색어 바꾸기"의 길이에요 ("초안 만들기"의 질문 창은 위에서 봐요)
        await until(() => !!$('draft-words'));
        const box = $('draft-words'), link = $('words-trend'), was = box.value, agree = q('#draft-ask .d-agree input');
        if (text !== null) type(box, text);
        if (agree) agree.click();
        const shape = !$('draft-ask-ok').disabled && link.textContent === '검색어 찾아보기' && link.target === '_blank' && link.rel === 'noopener noreferrer';
        $('draft-ask-ok').click();
        await settle();
        return { was, shape, passed: await seen };
      };
      await askNow();
      asked = null;
      const blank = await openWords(null);
      await autoReader();
      const same = asked === null && blank.was === '' && blank.shape && blank.passed;
      await openWords('적은 검색어, 둘째');
      const held = S.reader.result;                        // 다시 받기 전에는 지난 글 설계가 그대로 있어요
      await autoReader();
      const again = !!held && !!asked && JSON.stringify(asked.keywords) === '["적은 검색어","둘째"]' && !S.reader.old;
      asked = null;
      const third = await openWords(null);
      await autoReader();
      ok('"초안 만들기" 창의 검색어 칸: 비워도 넘어가고, 적으면 그 검색어로 글 설계를 다시 받고, 그대로 두면 다시 받지 않음. 찾아보기는 새 탭',
        same && again && third.was === '적은 검색어, 둘째' && asked === null && !$('my-keywords') && !$('keyword-view') && !('my_keywords' in finalRequest()));
      S.extra.mine = '';
      // 읽을 사람이 모자라면 나온 만큼만 보여 줘요 (2026-12-13 카티 결정). 고르는 칸은 없어요
      const fewEl = document.createElement('div');
      fewEl.append(...tidy(readerParts({ ...fake, readers: fake.readers.slice(0, 2) }, { copy: copyText, open: true }).map(p => p.body)));
      ok('읽을 사람: 나온 만큼만 보이고 고르는 칸이 없음',
        [...fewEl.querySelectorAll('#reader-who li')].map(li => li.textContent).join('|') === '가장 많이 읽을 사람: 점심시간이 짧은 근처 직장인|함께 읽을 사람: 시장 구경 온 손님'
        && !fewEl.querySelector('#reader-who input, #reader-who button'));
      S.doc.conditions = conds;
      S.reader = keep;
      render();
      await settle();
    }
    const forDraft = readerForDraft();
    render();
    await settle();
    await until(() => !!S.campaign && !!VAULT.get(S.campaign) && !!VAULT.get(S.campaign).reader);
    const saved = VAULT.get(S.campaign);
    ok('받은 추천은 보관함 캠페인과 같이 이 기기에 두고(다시 그려도 그대로), 초안·제목 요청에는 읽을 사람 한 명·고를 이유·글 차례·AI가 쓴 미리보기 줄(잠긴 제목과 협찬 줄은 빼고)과 PromReader·글 꼴만 실음 (#162)',
      !!$('reader-who') && JSON.stringify(forDraft) === JSON.stringify({ who: '근처 직장인', situation: '점심시간이 짧은', reasons: ['매일 새로 무친 반찬'], order: ['협찬 표시', '반찬 소개'],
        first_lines: ['점심이 짧은 날 찾았어요.'], type: { code: 'QGVJ', name: '지어낸 유형 이름' },
        layout: [{ part: '협찬 문구', chars: 0, photos: 0 }, { part: '총평', chars: 50, photos: 0 }, { part: '대표 사진', chars: 0, photos: 1 }], photos: 5,
        shots: [{ scene: '가이드가 정한 대표 사진', count: 1 }] })
      && saved.reader.readers[0].who === '근처 직장인' && saved.guide === S.readGuide);
    // 같은 글로 다른 캠페인을 점검해요: 캠페인을 바꾸면 앞 글이 비워져서(2026-12-18) 이 시험의 글을 다시 넣어요
    const post = { draft: S.draft, base: S.base, pasted: S.pasted, pasteInfo: S.pasteInfo, info: S.info, scenario: S.scenario };
    const openWithPost = (c, ...more) => { openSaved(c, ...more); Object.assign(S, post); };
    // 보관함에서 다시 열면 AI를 다시 부르지 않고 저장한 카드를 보여 줘요. 가이드가 다른 캠페인에는 그 카드가 따라가지 않아요
    const calls = { n: 0 };
    Api.reader = async () => { calls.n++; return fake; };
    S.reader = null;
    S.res = null;
    openSaved(saved, true);                               // 눌러 열면 지난 점검 결과 화면이에요 (2026-12-18)
    await settle();
    const reopened = S.view === 'result' && !!$('reader-who') && !$('reader-ask') && calls.n === 0;
    const other = { ...saved, id: 'cother1', guide: saved.guide + '\n다른 줄', reader: undefined };
    openWithPost(other);
    await check();
    await settle();
    const fresh = !$('reader-card') && readerForDraft() === null;
    // 옛 판 추천을 둔 캠페인 (2026-12-11 카티 결정. 전에는 옛 추천도 다시 부르지 않고 그렸어요): 지금 서버와 판이 다르면 쓰지 않고 다시 받아요.
    // 같은 가이드로 새 캠페인을 넣는 길(VAULT.keep이 같은 가이드의 캠페인을 찾아 고쳐요)에서도 그래요. 옛 추천의 제목 잠금이 남았던 일이에요
    const lockedOld = { ...JSON.parse(JSON.stringify(fake)), version: '0.3' };          // fake.click.title은 잠긴 제목이에요
    const unlocked = JSON.parse(JSON.stringify(fake));
    unlocked.click.title = slot('지어낸 새 추천 제목');
    Api.reader = async () => { calls.n++; return JSON.parse(JSON.stringify(unlocked)); };
    await VAULT.keep(saved.id, { reader: lockedOld });
    const sameId = await VAULT.keep(null, { guide: saved.guide, doc: JSON.parse(JSON.stringify(saved.doc)), form: saved.form, full: true });
    const asked0 = calls.n, onBefore = Api.readerOn;
    Api.readerOn = () => true;
    S.reader = null;
    openWithPost(VAULT.get(sameId));
    await autoReader();                                                   // 점검·초안이 추천을 청하는 길과 같아요
    await settle();
    const oldShown = sameId === saved.id && calls.n === asked0 + 1 && !!S.reader && S.reader.result.version === READER_VERSION
      && !S.reader.result.click.title.locked && !(($('reader-card') || {}).textContent || '').includes('가이드가 정한 제목이에요');
    await VAULT.keep(saved.id, { reader: saved.reader });
    Api.reader = async () => { calls.n++; return fake; };
    Api.readerOn = onBefore;
    Api.readerOn = realOn;
    openWithPost(saved);
    await check();
    await settle();
    const hiddenOff = !$('reader-card') && readerForDraft() !== null;        // 꺼지면 카드를 그리지 않아요 (둔 것은 지우지 않아요)
    {
      // 초안 결과 (2026-12-05 카티 결정): 받아 둔 추천은 초안 요청에 실려 가니까, 오른쪽 맨 위에 점검 결과와 같은 카드로 보여요 (PromReader와 다섯 갈래 모두)
      const realDraft = Api.draft, before = calls.n;
      let sentDraft = null;
      Api.draft = async (doc, request) => { sentDraft = request; throw new Error('지어낸 실패'); };
      $('draft-go-result').click();
      await passAsk(() => S.view === 'draft');
      await until(() => !!$('draft-fail'));
      const parts = ['reader-type', 'reader-who', 'reader-why', 'reader-order-line'];
      // "글 설계" 왼쪽의 작은 캐릭터 (2026-12-21 카티 결정. 점검 결과와 같은 그림). 유형을 모르는 옛 추천은 그림 없이 제목부터예요
      const small = q('#reader-card .d-plan-top').firstElementChild;
      const faced = small.tagName === 'IMG' && small.getAttribute('src') === 'assets/promreader/QGVJ.png' && small.alt === '점심시간이 짧은 근처 직장인'
        && small.getBoundingClientRect().width === 40 && small.nextElementSibling.textContent === '글 설계';
      const bare = readerBar({ open: true, got: () => ({ ...S.reader.result, promreader: null }), copy: copyText }).querySelector('.d-plan-top');
      ok('초안 화면의 "글 설계" 왼쪽에 읽을 사람의 작은 캐릭터가 있고, 유형을 모르면 그림 없이 제목부터임', faced && !bare.querySelector('img') && bare.firstElementChild.textContent === '글 설계');
      ok('점검 결과에서 만든 초안: 화면 맨 위의 띠에 받아 둔 글 설계(유형·읽을 사람·고를 이유·글 차례)가 보이고 AI를 다시 부르지 않음. 제목은 보기만 하고(고르는 칸과 복사 단추 없음) 대표 사진과 찍을 사진은 펼치면 있음. 비워 둔 것은 직접 확인할 것에',
        S.view === 'draft' && q('#main .d-cols').previousElementSibling === $('reader-card') && parts.every(id => $('reader-card').contains($(id)))
        && $('reader-panel-click').contains($('reader-shots')) && !!q('#reader-click [data-slot="cover_photo"]') && !q('#reader-click input, #reader-click button') && !q('#reader-card details') && !q('#reader-card .step-box') && !$('reader-ask') && calls.n === before && !!sentDraft && !!sentDraft.reader);
      Api.draft = realDraft;
      await toInput();
    }
    ok('보관함에서 다시 연 캠페인은 저장한 카드를 다시 부르지 않고 보여 주고, 가이드가 다른 캠페인에는 그 카드가 따라가지 않으며, 꺼지면 카드가 없음 (#162)',
      reopened && fresh && hiddenOff);
    ok('같은 가이드로 새 캠페인을 넣어도 보관함의 옛 판 추천(제목 잠금)은 쓰지 않고 다시 받아서 제목이 잠기지 않음 (2026-12-11)', oldShown);
    {
      Api.readerOn = () => true;
      // 아래 시험은 짧게 기다려요: 고치기 전 코드에서 기다림이 길면 시험 시간(가상 12초)을 넘겨 결과가 안 나와요
      const soon = async test => { for (let i = 0; i < 40 && !test(); i++) await new Promise(r => setTimeout(r, 25)); return test(); };
      // AI 금지 캠페인 (2026-12-11 급한 버그): 초안 때 경고를 확인했는데, 보관함에서 다시 연 뒤 AI를 부르면 경고 없이 가서 서버가 막았어요.
      // 경고를 이 캠페인에서 확인했으면 AI 요청마다 확인 표시(ban_ack)가 가고, 확인하지 않았으면 경고 창이 먼저 떠요
      {
        const BAN = { banned: true, quotes: [{ text: '- 지어낸 금지 줄: 생성형 AI 쓰지 않기', start: 0, end: 20 }] };
        const realDraft = Api.draft;
        const sentAi = [];
        const gate = (kind, req) => {
          sentAi.push(`${kind}:${req.ban_ack === true}`);
          if (req.ban_ack !== true) { const e = new Error('이 캠페인은 가이드가 AI 사용을 막고 있어요. 까닭을 보고 다시 눌러 주세요.'); e.ai_ban = BAN; throw e; }
        };
        const one = '[예시] 지어낸 문장이에요.', head = { kind: 'text', text: '찾아가는 길', parts: [{ text: '찾아가는 길', from: ['head'], example: false }] };
        const drafted = () => ({ version: '0.7', ai_banned: true, model: 'claude-sonnet-5-5', title: '지어낸 금지 캠페인 제목', examples: 1,
          blocks: [head, { kind: 'text', text: one, parts: [{ text: one, from: ['example'], example: true }] }], progress: { items: 1, kept: 1, examples: 1, chars_short: 0, photos: 0 }, left: [] });
        Api.draft = async (doc, req) => { gate('draft', req); return drafted(); };
        Api.reader = async (doc, req) => { gate('reader', req); const next = JSON.parse(JSON.stringify(fake)); next.reasons[0].text = '금지 캠페인의 새 고를 이유'; return next; };
        // 가이드 글을 달리해서 보관함에 따로 들어가요 (다른 시험의 캠페인에 초안이 남지 않게. 끝에 지워요)
        openSaved({ ...saved, id: 'cban11', guide: `${saved.guide}\n- 지어낸 금지 줄: 생성형 AI 쓰지 않기`, doc: { ...JSON.parse(JSON.stringify(saved.doc)), ai_ban: BAN },
          reader: { ...JSON.parse(JSON.stringify(fake)), reasons_thin: true } });
        S.campaign = null;                                    // 저장소에 없는 번호로는 새로 넣지 않아서(다른 탭에서 지운 것으로 봐요) 새 캠페인으로 시작해요
        await check();
        await settle();
        let warns = 0;
        const pass = done => passAsk(done, () => { if (all('dialog.modal').pop().querySelector('#ban-warn')) warns += 1; });
        $('draft-go-result').click();
        await pass(() => S.view === 'draft' && !!$('draft-text'));
        ok('바꿀 곳은 소제목마다 "이름 N곳"으로 묶임', all('#draft-todos .d-todo').map(b => b.textContent).join('|') === '찾아가는 길 1곳' && $('draft-todos-count').textContent === '1곳');
        const firstWarn = warns === 1 && S.view === 'draft' && !!$('draft-text');
        // 금지 캠페인의 초안 (2026-12-11 카티 결정): "AI로 만든 초안이에요" 줄 대신 경고이고, "이 초안으로 점검"으로 넘어가도 같은 경고가 위에 있어요.
        // 서버의 금지 판단(ai_banned)을 쓰고, 그 칸이 없는 옛 초안은 조건 목록의 ai_ban으로 봐요. 표시는 data-level="warn"뿐이에요
        const banLine = !!$('draft-ai-mark') && $('draft-ai-mark').textContent === '이 캠페인은 AI 사용을 막고 있어요. 초안은 참고만 하고 내 글로 다시 써 주세요.'
          && $('draft-ai-mark').dataset.level === 'warn';
        const before = { draft: S.draft, base: S.base, pasted: S.pasted, pasteInfo: S.pasteInfo, scenario: S.scenario, title: S.extra.title };
        $('draft-to-check').click();
        await settle();
        const banOnCheck = S.view === 'input' && !!$('check-ban-mark') && $('check-ban-mark').textContent === Draft.AI_BAN_MARK && $('check-ban-mark').dataset.level === 'warn'
          && $('pane-post').contains($('check-ban-mark')) && !!($('check-ban-mark').compareDocumentPosition($('post-title')) & Node.DOCUMENT_POSITION_FOLLOWING);
        Object.assign(S, { draft: before.draft, base: before.base, pasted: before.pasted, pasteInfo: before.pasteInfo, scenario: before.scenario, fromDraft: null });
        S.extra.title = before.title;
        show('draft', 'draft-page-title');
        await settle();
        ok('AI 금지 캠페인의 초안: 위 줄이 경고 문구(경고 표시)로 바뀌고, 그 초안으로 점검하는 화면 위에도 같은 경고. 금지 판단이 없는 옛 초안은 가이드의 금지 칸으로 봄',
          banLine && banOnCheck && Draft.banMarked({}, { ai_ban: { banned: true } }) === true && Draft.banMarked({ ai_banned: false }, { ai_ban: { banned: true } }) === false
          && Draft.banMarked({}, {}) === false);
        // 보관함에서 다시 열어요 (확인한 것은 저장하지 않아서 다시 물어요)
        await soon(() => S.campaign !== 'cban11' && !!PromPatchVault.get(S.campaign));
        const back = PromPatchVault.get(S.campaign);
        if (back) openSaved(back, true);
        await settle();
        const sent0 = sentAi.length;
        if ($('draft-redo-go')) $('draft-redo-go').click();
        await pass(() => sentAi.length > sent0 && S.view === 'draft' && !$('draft-busy') && !q('dialog.modal'));
        await settle();
        const redone = sentAi.length > sent0 && warns === 2;
        ok('AI 금지 캠페인: 경고 확인 → 초안 → (보관함에서 다시 열고) 답 고쳐서 다시 만들기가 끊기지 않고, 모든 AI 요청에 확인 표시가 가며 다시 연 뒤에는 경고가 한 번 더 뜸',
          !!back && firstWarn && redone && warns === 2 && sentAi.filter(x => x.startsWith('draft:')).length === 2 && sentAi.every(x => x.endsWith(':true')));
        Api.draft = realDraft;
        Draft.forget();
        if (back) forgetSaved(back.id);
        await toInput();
        openWithPost(saved);                                               // 아래 시험은 이 캠페인의 점검 결과 화면에서 이어져요
        await check();
        await settle();
      }
      // 업종 (2026-12-30 카티 결정): 모르면 고르게 하고, 고른 값은 다시 분석해도 남고, 바꾸는 것만으로는 AI를 부르지 않아요
      {
        const names = ['reader', 'extract', 'judge', 'draft'], real = {}, count = {}, guide = `${saved.guide}\n- 지어낸 업종 시험 줄`;
        for (const n of names) { real[n] = Api[n]; count[n] = 0; }
        const made = (kind, meet) => { const next = JSON.parse(JSON.stringify(fake)); next.promreader.industry = { kind, meet, claims: 'none' }; return next; };
        Api.reader = async doc => { count.reader += 1; return made(doc.industry.kind, doc.industry.meet); };
        Api.judge = async () => { count.judge += 1; throw new Error('지어낸 실패'); };
        Api.draft = async () => { count.draft += 1; throw new Error('지어낸 실패'); };
        const base = { ...JSON.parse(JSON.stringify(saved.doc)), version: '0.5', conditions: saved.doc.conditions.filter(c => c.type !== 'keyword_count').map(c => JSON.parse(JSON.stringify(c))) };
        Api.extract = async () => { count.extract += 1; return { doc: { ...JSON.parse(JSON.stringify(base)), version: '0.6', industry: { kind: '식품', meet: 'ship', by: 'ai' } }, dropped: [], form: null }; };
        const { industry: _, ...unknown } = base;
        const pickTo = async (opener, kind, meet) => {
          $(opener).click();
          await until(() => !!$('industry-pick'));
          const list = all('#industry-pick .d-kinds button');
          list.find(b => b.textContent === kind).click();
          if (meet) all('#industry-meet button').find(b => b.textContent === meet).click();
          await until(() => !$('industry-pick'));
          await settle();
          return list.length;
        };
        const said = () => q('#cond-card .d-kind span').textContent, mine = () => VAULT.all().find(c => c.guide === guide);
        const quiet = () => names.every(n => count[n] === 0);
        const id = await VAULT.keep(null, { guide, doc: unknown, form: null, full: true, edits: {}, gone: [], last: null, product: '지어낸 백반집', reader: fake });
        openSaved(VAULT.get(id), false);
        await settle();
        const asksKind = said() === '업종을 골라 주세요' && $('industry-change').textContent === '고르기' && readerFits() && S.reader.result === mine().reader;
        $('choose-draft').click();                       // 업종을 모르면 질문 창이 다음으로 넘어가지 않아요
        await until(() => !!$('draft-ask'));
        const stuck = $('draft-ask-next').disabled && all('#draft-ask .d-qsub')[0].textContent === '언제 다녀왔나요?';
        all('#draft-ask .d-choice').find(b => b.textContent === '친구').click();
        type($('draft-words'), '이어 갈 검색어');
        // 가서 쓰는 업종끼리는 고른 때와 사람이 새 질문으로 이어져요 (2026-12-30)
        const chip = text => all('#draft-ask .d-choice').find(b => b.textContent === text), on = b => !!b && b.getAttribute('aria-pressed') === 'true';
        chip('주말 오전').click();
        await pickTo('draft-industry', '숙박·여행');
        await until(() => !!$('draft-ask') && !$('draft-ask-next').disabled);
        const stay = all('#draft-ask .d-qsub')[0].textContent === '언제 묵었나요?' && $('draft-own-when').value === '주말 오전' && on(chip('친구')) && $('draft-ask-more').value === '' && !!$('draft-own-fans');
        chip('조용히 쉬고 싶은 사람').click();
        // 창에서 병원으로 바꾸면 안내가 먼저 떠요 (2026-12-30 카티 결정). 닫아도 적은 답은 그대로고, 추천할 사람은 보이지도 보내지도 않지만 적은 답에는 남아요
        await pickTo('draft-industry', '병원');
        await until(() => !!$('clinic-warn'));
        const told1 = q('#clinic-warn .d-ttl').textContent === '병원 체험 후기는 의료법에 걸릴 수 있어요.' && !$('draft-ask');
        q('#clinic-warn .d-dlg-x').click();
        await until(() => !!$('draft-ask') && all('#draft-ask .d-qsub')[0].textContent === '언제 다녀왔나요?');
        ok('창에서 병원으로 바꾸면 안내가 뜨고, 닫아도 적은 답이 남으며, 추천할 사람은 칸에 보이지 않음 (2026-12-30)', told1 && !Draft.clinicAck() && $('draft-ask-more').value === '' && on(chip('친구')));
        ok('업종을 바꾸면 고른 때와 같이 간 사람이 새 질문에 그대로 있고, 병원에서는 누구에게 추천할지 묻지 않음 (2026-12-30)', stay && on(chip('친구')) && $('draft-own-when').value === '주말 오전' && !$('draft-own-fans') && $('draft-words').value === '이어 갈 검색어');
        chip('직접 적기').click();
        const thirteen = await pickTo('draft-industry', '반려동물', '배송') === 13;
        await until(() => !!$('draft-ask') && !$('draft-ask-next').disabled);
        const turned = all('#draft-ask .d-qsub')[0].textContent === '언제부터 써 봤나요?' && $('draft-ask-more').value === '친구와 같이 갔어요\n조용히 쉬고 싶은 사람에게 추천해요' && $('draft-words').value === '이어 갈 검색어';
        q('#draft-ask .d-dlg-x').click();
        await settle();
        {
          // 12/30 전에 저장한 "강아지가 써 봤어요"도 새 질문의 칩으로 이어져요
          const before = S.doc.industry;
          S.doc.industry = { kind: '반려동물', meet: 'ship', by: 'blogger' };
          await VAULT.edit(S.campaign, { asked: undefined });
          Draft.restore({ result: { title: '', blocks: [] }, memo: '오늘 처음 써 봤어요\n강아지가 써 봤어요' }, true);
          $('choose-draft').click();
          await until(() => !!$('draft-ask'));
          const back = () => all('#draft-ask .d-choice').some(b => b.textContent === '강아지' && b.getAttribute('aria-pressed') === 'true');
          ok('반려동물 배송의 옛 답도 "누구에게 줬나요?"의 칩으로 이어짐 (2026-12-30)', back() && $('draft-ask-more').value === '');
          q('#draft-ask .d-dlg-x').click();
          await settle();
          Draft.forget();
          Draft.restore(null, true);
          S.doc.industry = before;
        }
        {
          // 병원 안내는 질문보다 먼저 한 번 뜨고, 본 것은 캠페인에 남아 다시 열어도 묻지 않아요. 추천할 사람은 보내지 않아요 (2026-12-30 카티 결정)
          const was = JSON.parse(JSON.stringify(S.doc.industry || null)), memo = '친구와 같이 갔어요\n조용히 쉬고 싶은 사람에게 추천해요\n이런 사람에게 추천해요: 새벽에 일하는 사람';
          Draft.forget();
          S.doc.industry = { kind: '병원', meet: 'visit', by: 'blogger' };
          $('choose-draft').click();
          await until(() => !!$('clinic-warn'));
          const first = !$('draft-ask') && $('clinic-warn-ok').textContent === '알겠습니다' && !savedNow().clinic;
          $('clinic-warn-ok').click();
          await until(() => !!$('draft-ask'));
          const seen = Draft.clinicAck() && savedNow().clinic === true;
          q('#draft-ask .d-dlg-x').click();
          await settle();
          $('choose-draft').click();
          await until(() => !!$('draft-ask') || !!$('clinic-warn'));
          const once = !$('clinic-warn');
          q('#draft-ask .d-dlg-x').click();
          await settle();
          Draft.forget();
          const fresh = !Draft.clinicAck();
          await VAULT.edit(S.campaign, { asked: undefined });
          Draft.restore({ result: { title: '', blocks: [] }, memo }, true, true);
          const sentClinic = JSON.stringify(Draft.memoPart(S.doc)), sentCafe = JSON.stringify(Draft.memoPart({ industry: { kind: '카페·디저트', meet: 'visit' } }));
          ok('병원 안내는 질문보다 먼저 한 번만 뜨고 캠페인에 남으며, 병원이면 추천할 사람을 보내지 않음 (2026-12-30)', first && seen && once && fresh && Draft.clinicAck()
            && !sentClinic.includes('추천') && sentClinic.includes('친구') && sentCafe.includes('조용히') && sentCafe.includes('새벽'), JSON.stringify([first, seen, once, fresh, sentClinic]));
          Draft.forget();
          Draft.restore(null, true);
          S.doc.industry = was;
        }
        ok('업종을 모르는 옛 캠페인도 그대로 열리고, 고르기 전에는 초안 질문이 넘어가지 않으며, 창에서 고르면 질문만 바뀌고 적은 답은 남음 (2026-12-30)', asksKind && stuck && thirteen && turned && quiet(),
          JSON.stringify([asksKind, stuck, thirteen, turned, count]));
        render();
        await settle();
        const shown = said() === '업종: 반려동물 · 배송';
        await pickTo('industry-change', '병원');           // 방문만 있는 업종은 고르면 바로 끝나요
        const one = said() === '업종: 병원 · 방문' && document.activeElement === $('industry-change') && (await soon(() => (mine().edits.industry || {}).kind === '병원'));
        await autoReader();
        const still = quiet() && !readerFits();
        openSaved(mine(), false);
        await settle();
        const reopened = said() === '업종: 병원 · 방문';
        $('vault-put').click();                          // 다시 분석: AI는 식품이라고 하지만 블로거가 고른 값이 남아요
        await until(() => !VAULT.reading());
        await settle();
        const again = count.extract === 1 && said() === '업종: 병원 · 방문' && S.doc.industry.by === 'blogger' && S.original.industry.kind === '식품';
        ok('고른 업종은 다시 열어도, 다시 분석해도 남고, 바꾸는 것만으로는 AI를 부르지 않음 (2026-12-30)', shown && one && still && reopened && again, JSON.stringify([shown, one, still, reopened, again, count]));
        // 가이드를 다시 붙여 넣고 바로 점검해도 (다른 길) 고른 업종이 남고, 글 설계는 단추를 눌러야 다시 받아요
        Object.assign(S, { campaign: null, readGuide: null, doc: null, original: null, edits: {}, reader: null, readerRun: null, guide, draft: '지어낸 글이에요. 반찬이 맛있었어요.', base: null, pasted: null });
        await start();
        await until(() => S.aiState === 'done' && !S.checking);
        await settle();
        const kept = S.doc.industry.kind === '병원' && S.doc.industry.by === 'blogger';
        S.reader = { guide: S.readGuide, result: made('식품', 'ship') };
        S.readerRun = null;
        const before = count.reader, judged = count.judge;
        await autoReader();
        render();
        const line = $('reader-hint').textContent === '업종에 맞게 글 설계를 다시 받아야 해요.' && $('reader-again').textContent === '다시 받기' && !$('reader-who') && count.reader === before;
        await autoReader(true);
        await settle();
        const got = count.reader === before + 1 && readerFits() && !!$('reader-who') && !$('reader-again');
        S.doc.industry = undefined;
        S.reader = null;
        S.readerRun = null;
        await autoReader();
        render();
        const waits = count.reader === before + 1 && $('reader-hint').textContent === '업종을 골라 주시면 글을 설계해요.' && !!$('reader-kind');
        ok('업종이 바뀌면 옛 글 설계 대신 "다시 받기"가 보이고 누를 때만 받으며, 업종을 모르면 글 설계를 받지 않고 고르게 함 (2026-12-30)', kept && line && got && waits && count.judge === judged, JSON.stringify([kept, line, got, waits, count]));
        for (const n of names) Api[n] = real[n];
        const left = mine();
        if (left) await VAULT.remove(left.id);
        Draft.forget();
        openWithPost(saved);
        await check();
        await settle();
      }
      Api.readerOn = realOn;
    }
    await VAULT.keep(saved.id, { reader: undefined });                         // 다른 시험에 남지 않게 지워요
    Object.assign(S, { reader: null, product: keptProduct });
    Api.readerOn = realOn;
    Api.reader = realReader;
    Draft.forget();
    render();
    await settle();
  }
  // 점검 결과도 캠페인에 남아요 (2026-12-18 카티 결정: 새로 고침해도 남게). 이 기기 안에만 두고 내 글 원문은 두지 않아요. 캠페인을 지우면 같이 지워져요
  {
    await until(() => !!S.campaign && !!VAULT.get(S.campaign) && !!VAULT.get(S.campaign).check);
    const id = S.campaign, res = S.res, body = res.request.draft_text, verdicts = () => all('#side [data-key]').map(e => e.dataset.key).sort().join(), shown0 = verdicts(), sum0 = $('summary').textContent;
    const disk = () => localStorage.getItem('pp.campaigns') || '';
    const line = body.split('\n').map(x => x.trim()).sort((a, b) => b.length - a.length)[0];
    const noPost = line.length > 10 && !disk().includes(JSON.stringify(line).slice(1, -1));
    S.res = null;
    await VAULT.load();                                     // 새로 고친 것처럼 저장소에서 다시 읽어요
    openSaved(VAULT.get(id), true);
    await settle();
    const same = S.view === 'result' && !!S.res && S.res.request === null && $('summary').textContent === sum0 && verdicts() === shown0 && !!$('post-gone') && !q('#manuscript button.n') && groupsShown() === 'fix';
    const copy = await VAULT.keep(null, { guide: `${S.guide}\n- 지어낸 다른 줄`, doc: clone(S.original), full: true, check: { result: { results: 1 } } });
    openSaved(VAULT.get(copy), true);
    await settle();
    const odd = S.view !== 'result' && !S.res;            // 모양이 다른 결과는 없는 것으로 봐요
    await VAULT.remove(copy);
    const gone = !disk().includes('지어낸 다른 줄');
    // 글 없이 둔 다른 캠페인의 결과를 열면 앞 캠페인의 글이 내 글 칸에 남지 않아요
    const mine = { draft: S.draft, base: S.base, pasted: S.pasted, pasteInfo: S.pasteInfo, info: S.info, scenario: S.scenario };
    Object.assign(S, { campaign: copy, draft: '앞 캠페인의 지어낸 글이에요.' });
    openSaved(VAULT.get(id), true);
    const clean = S.view === 'result' && S.draft === '' && S.base === null;
    Object.assign(S, mine, { res });
    show('result');
    await settle();
    ok('점검 결과는 캠페인에 남아서 저장소에서 다시 읽어 열어도 그대로 보임. 내 글 원문은 저장하지 않고, 모양이 다른 결과는 버리며, 캠페인을 지우면 같이 지워짐. 다른 캠페인의 글은 칸에 남지 않음', noPost && same && odd && clean && gone);
    // 저장이 안 되면 멈추지 않고 한 줄만 알려요
    const put = Storage.prototype.setItem;
    Storage.prototype.setItem = () => { throw new Error('지어낸 저장 실패'); };
    const product0 = VAULT.get(id).product;
    let threw = false;
    try { await VAULT.keep(id, { product: '못 쓴 이름' }); } catch { threw = true; }
    Storage.prototype.setItem = put;
    await VAULT.edit(id, { deadline: VAULT.get(id).deadline });      // 다음 저장 때 못 쓴 것도 같이 써요
    ok('저장하지 못하면 화면은 그대로 두고 "이 기기에 저장하지 못했어요"만 알림', !threw && !!$('store-fail') && $('store-fail').textContent === '이 기기에 저장하지 못했어요' && S.view === 'result' && disk().includes('못 쓴 이름'));
    if ($('store-fail')) $('store-fail').remove();
    await VAULT.keep(id, { product: product0 });
  }
  ok('고칠 것은 보이는 차례대로 1번부터 번호가 붙고 (남은 예시 문장은 번호 없이 맨 뒤), 글에 자리가 있으면 글에도 같은 번호가 붙음',
    all('#notes [data-key]').map(c => c.dataset.n).join() === fixNotes().map((x, i) => isExamples(x.r) ? undefined : i + 1).join() && all('#notes [data-key]').map(c => c.dataset.key).join() === fixNotes().map(x => keyOf(x.kind, x.r)).join()
    && fixNotes().filter(x => x.n).every(x => all(`#manuscript button.n[data-n="${x.n}"]`).length === x.r.draft_spans.length) && !q('#manuscript .rec'));
  {
    const s = sayParts('키워드 하나를 3번 넣어 주세요 (지금 0번 · 가이드 3번 이상). 고를 키워드: "가 나. 다", "라"'), t = sayParts('제목에 "가", "나"도 넣어 주세요'), u = sayParts('#가, #나 태그를 넣어 주세요');
    ok('항목은 제목 한 줄, 설명, 작은 글씨의 나열로 나뉨 (따옴표 안의 마침표에서는 나누지 않음)', JSON.stringify(s) === JSON.stringify({ say: '키워드 하나를 3번 넣어 주세요', more: ['지금 0번 · 가이드 3번 이상'], list: ['고를 키워드: "가 나. 다", "라"'] })
      && t.say === '제목에 키워드 2개도 넣어 주세요' && t.list.join() === '"가", "나"' && u.say === '태그 2개를 넣어 주세요' && u.list.join() === '#가, #나' && sayParts('쓰면 안 되는 말이 다른 낱말 안에 있어요: "가", "나". 직접 확인해 주세요').say === '쓰면 안 되는 말이 다른 낱말 안에 있어요'
      && sayParts('문구는 있어요. "가" 아래에 있는지 직접 확인해 주세요').more.join() === '"가" 아래에 있는지 직접 확인해 주세요' && sayParts('"가", "물"이 없어요').say === '키워드 2개가 없어요' && sayNodes('첫 줄이에요. 홀로 있는 # 표시', '이름').flat().length === 3);
  }
  // 2026-12-02 카티 결정: 숫자를 우리가 정한 원칙 점검(키워드 반복 등)은 고칠 것이 아니라서 빨간 표시를 하지 않아요. 묶음은 "조언"이에요 (2026-12-13)
  ok('키워드 반복은 조언이고 원고에 빨간 표시가 없음', all('#ms-body mark.m-miss').length === 0
    && !!q('#advice [data-key="principle:p3"]') && !q('#look [data-key="principle:p3"]') && !q('#notes [data-key="principle:p3"]')
    && $('advice-list-title').textContent === `${chip('advice').textContent}개`);
  ok('문제없는 항목은 결과 맨 아래에 접혀 있고 "문제없는 항목 N개 보기"로 펼침. "통과" 탭은 없음', $('kept-list') && !$('kept-list').open && $('side').lastElementChild === $('kept-list') && !chip('kept') && !$('group-kept')
    && q('#kept-list summary').textContent === `문제없는 항목 ${all('#kept .row').length}개 보기` && all('#kept .row').length === S.res.result.results.filter(r => r.status === 'kept').length
    + S.res.result.principles.filter(p => p.status === 'kept').length);
  // 결과 차례 (2026-12-05 카티 결정): 고칠 것 → 직접 볼 것 → 추천(글 방향, 조언) → 잘 지킨 것. 묶음 이름표(가이드 점검·조언)는 없어요.
  // 2026-12-07 카티 결정: 한 줄로 이어 보이지 않고, 요약 숫자 칩을 누르면 그 묶음만 보여요. 할 일 단추는 아래 막대에 있어요
  {
    const lookN = Number(chip('look').textContent.match(/\d+/)[0]);
    const photoP = $('group-photo-check') ? 'photo-check,' : '';      // 사진 항목(장수를 정한 것도)이 있으면 고칠 것 다음이에요 (2026-12-08)
    const order = [...$('side').children].map(e => e.dataset.panel || e.id).filter(Boolean).join() === `result-groups,fix,${photoP}look,advice,${$('needs') ? 'needs,' : ''}conds-list,disclosure,${$('due-line') ? 'due-line,' : ''}report-row,kept-list`
      && $('look').lastElementChild === $('bait-line') && all('#result-bar button').map(e => e.id).join() === 'back-input,to-list,edit'
      && $('edit').textContent === '고치고 다시 점검' && !!$('draft-go-result') && !!$('reset')
      && $('main').lastElementChild === $('result-bar') && getComputedStyle($('result-bar')).position === 'sticky'
      && $('look-title').textContent === `직접 확인할 것 ${lookN}개`;
    chip('look').click();
    const picked = groupsShown() === 'look' && chip('look').getAttribute('aria-selected') === 'true' && chip('fix').getAttribute('aria-selected') === 'false'
      && chip('look').getAttribute('aria-controls') === 'group-look' && await until(() => clearOfBar($('look-title')));
    render();
    const stays = groupsShown() === 'look';                     // 다시 그려도(가이드의 나머지가 올 때처럼) 고른 묶음이 남아요
    chip('fix').click();
    ok('결과 차례: 고칠 것 → 직접 확인할 것(개수는 칩과 같음) → 조언 → 접어 둔 가이드 항목·협찬 문구 → "결과가 이상해요" → 문제없는 항목. 칩을 누르면 그 묶음만 보이고 다시 그려도 남으며, 할 일 단추는 아래 막대에 있음',
      order && picked && stays && groupsShown() === 'fix');
    // "더 많이 눌리게" 카드는 숨겨요 (2026-12-05 카티 결정). 코드는 남겨 둬서 묶음 표에는 있어요.
    // 이 예시 결과에는 조언 카드가 없어서 지어낸 카드(첫 두세 줄)를 잠깐 넣어 봐요
    {
      const res = shownResult(), keptTips = res.tips;
      res.tips = [...(keptTips || []),
        { tip_id: 'a91', kind: 'first_lines', group: 'click', label: '첫 두세 줄에 결론', note: '지어낸 조언이에요', templates: [], draft_spans: [{ field: 'body', start: 0, end: 3 }] }];
      S.tipsOpen = true;
      render();
      const marks = all('#ms-body mark.m-tip').length;
      ok('"더 많이 눌리게" 묶음은 화면에 없고(코드는 남음), 숨긴 카드는 팁 목록에서 빠져서 원고에도 자리 표시가 없음',
        ADVICE_HIDDEN.includes('click') && !$('advice-click') && !q('[data-tip="a91"]') && marks === 0
        && !shownTips().some(t => t.tip_id === 'a91'));
      res.tips = keptTips;
      S.tipsOpen = false;
      render();
    }
    ok('카드는 항목 이름과 한 줄이 바로 보이고, 펼칠 것이나 근거·출처가 없음 (2026-12-13 카티 결정)',
      all('#notes .say').length > 0 && !q('#side [data-key] details') && !/자세히|글에서 보기|가이드에서 보기|우리 기준|공정위가|근거/.test(['group-fix', 'group-look', 'group-advice', 'conds-list', 'disclosure', 'kept-list'].map(g => $(g).textContent).join()));
    const same = sameNote([{ r: { note: '사진 내용은 직접 확인해 주세요', label: '외관' } }, { r: { note: '다른 말이에요', label: '맛' } },
      { r: { note: '사진 내용은 직접 확인해 주세요', label: '메뉴' } }]);
    ok('직접 확인할 것은 같은 말끼리 묶고 항목 이름은 하나하나 둠', same.map(l => l.map(e => e.r.label).join('+')).join() === '외관+메뉴,맛');
  }
  ok('원고 밖 조건은 직접 볼 것 안에 따로 보여 줌', $('outside-list') && $('group-look').contains($('outside-list')) && !q('#look [data-key="condition:c14"]')
    && q('#outside-list h3').textContent === '글 밖에서 확인할 것 1개' && !key('condition:c14'));
  const lookNotes = all('#look > li, #photo-check > li').map(n => n.textContent);
  ok('직접 확인할 것마다 무엇을 할지 "확인해 주세요"가 카드에 보임', lookNotes.length >= 2 && lookNotes.every(t => t.includes('확인해 주세요')));
  {
    // 문제없는 항목은 "가이드 조건"과 "기본 점검" 둘로 나눠요 (2026-12-18 카티 결정)
    const heads = all('#kept .kept-head'), after = li => { const out = []; for (let e = li.nextElementSibling; e && !e.classList.contains('kept-head'); e = e.nextElementSibling) out.push(e.dataset.key); return out; };
    ok('문제없는 항목이 가이드 조건과 기본 점검 둘로 나뉨', heads.map(e => e.textContent).join() === '가이드 조건,기본 점검' && !$('kept-none') && !q('#notes .kept-head, #look .kept-head')
      && after(heads[0]).every(k => k.startsWith('condition:')) && after(heads[1]).every(k => k.startsWith('principle:')) && after(heads[1]).includes('principle:p8'));
    ok('"내 경험이 들어갔나요" 목록은 없음 (2026-12-02 카티 결정: 남은 [예시] 안내가 그 일을 해요)', !$('experience') && !q('.experience'));
    // 서버의 안내(notices)는 결과 위에 한 줄로 보여요. 안내가 없으면 줄도 없어요
    const noNotice = !q('[data-notice]');
    S.res.result.notices = [{ kind: 'flat_paste', note: '줄바꿈과 사진 정보가 빠진 채로 붙여 넣어졌어요. 글쓰기 화면에서 다시 복사하거나 확장으로 점검해 주세요.' }];
    render();
    const shown = q('[data-notice="flat_paste"]');
    ok('줄바꿈이 빠진 붙여넣기 안내가 결과 위에 보이고, 안내가 없으면 줄도 없음', noNotice && !!shown
      && shown.textContent.startsWith('줄바꿈과 사진 정보가 빠진 채로 붙여 넣어졌어요.')
      && !!(shown.compareDocumentPosition($('side')) & Node.DOCUMENT_POSITION_FOLLOWING));
    delete S.res.result.notices;
    render();
  }
  ok('가이드에서 숫자를 못 찾은 항목은 지킴·빠짐으로 정하지 않고 확인할 것으로 둠', !!q('#photo-check [data-key="condition:c12"]') && !$('need-min-c12') && !$('needs'));
  ok('화면 글자에 개발 용어가 없음', !/\b(hold|missing|kept|countable)\b|정적 분석/.test($('main').textContent));
  // 할 일이 없거나 셀 수 있는 조건이 없을 때 (2026-12-18 카티 결정). 결과를 잠깐 바꿔 그려요
  {
    const res = S.res, reader = S.reader, doc = S.doc, r = JSON.parse(JSON.stringify(res.result)), d = JSON.parse(JSON.stringify(res.doc));
    for (const x of [...r.results, ...r.principles]) Object.assign(x, { status: 'kept', group: 'kept' });
    r.tips = [];
    d.conditions = d.conditions.filter(c => !r.results.some(x => x.condition_id === c.id) || c.id !== 'c14');
    S.reader = null;
    S.doc = d;
    S.res = { ...res, doc: d, result: r };
    render();
    const empty = !!$('nothing-to-do') && $('nothing-to-do').textContent === '고칠 것이 없어요' && !$('result-groups') && $('side').firstElementChild === $('nothing-to-do') && !$('kept-none');
    d.conditions.forEach(c => { c.countable = false; });
    r.results = [];
    render();
    const none = !!$('kept-none') && $('kept-none').textContent === "이 가이드는 글자 수·키워드처럼 바로 셀 수 있는 조건이 없어요. 가이드 항목은 '직접 확인할 것'과 '사진에서 확인'에서 확인해 주세요."
      && all('#kept .kept-head').map(e => e.textContent).join() === '가이드 조건,기본 점검' && $('kept-none').closest('#kept-list') !== null;
    Object.assign(S, { res, reader, doc });
    render();
    ok('할 일이 하나도 없으면 탭 자리에 "고칠 것이 없어요"만 보이고, 셀 수 있는 조건이 없는 가이드는 문제없는 항목 안에 한 줄로 알림', empty && none && !!$('result-groups') && !$('nothing-to-do'));
  }
  // AI가 본 결과는 카드의 굵은 첫 줄이고, 묶은 미션은 몇 개가 남았는지까지 그 줄에 있어요 (2026-12-18 카티 결정)
  {
    const card = document.createElement('div');
    card.append(...sayNodes('빠진 것 같아요. 미션 4개 중 2개를 못 찾았어요: 포장 모습, 타 먹는 방법. 직접 확인해 주세요', '리뷰 미션', true).flat().filter(Boolean));
    const one = document.createElement('div');
    one.append(...sayNodes('지킨 것 같아요. 아침에 먹은 이야기가 있어요. 직접 확인해 주세요', '한 가지 미션', true).flat().filter(Boolean));
    ok('글 미션 카드의 굵은 줄에 AI가 본 결과와 남은 개수가 보이고, 못 찾은 미션 이름은 그 아래에 보임', card.querySelector('.say').textContent === '빠진 것 같아요 · 미션 4개 중 2개를 못 찾았어요'
      && card.textContent.includes('포장 모습, 타 먹는 방법') && one.querySelector('.say').textContent === '지킨 것 같아요');
  }
  $('kept-list').open = true;
  key('condition:c3').querySelector('.pick').click();
  const marks = all('#ms-body mark.on').map(m => m.textContent);
  ok('항목을 누르면 원고에서 그 자리가 강조됨 (이모지 뒤에서도 글자가 맞음)',
    marks.length === 5 && marks.every(t => t === '바다숲녹차') && key('condition:c3').classList.contains('on'));
  key('condition:c1').querySelector('.pick').click();
  ok('제목 위치는 제목 줄에서 강조됨', all('#ms-title mark.on').length === 1 && all('#ms-body mark.on').length === 0);
  ok('사진 자리는 글자로만 표시됨', all('#ms-body .media').some(m => m.textContent === '[사진]') && !q('#manuscript img'));
  ok('검색 링크와 키워드 표가 없음 (가이드가 횟수를 정한 예시예요)', !$('keyword-links') && !$('datalab-link') && !$('keyword-view'));

  ok('"결과가 이상해요" 단추는 화면에 하나뿐이고 카드에는 없음', all('#main button').filter(b => /이상해요|신고/.test(b.textContent)).map(b => b.id).join() === 'report-open');
  $('report-open').click();
  const send = $('report-send'), pickTwo = ['c3', 'c1'].map(id => q(`#report [data-report="${id}"]`));
  const steps = [send.disabled];
  for (const el of [...pickTwo, $('report-why-verdict'), $('report-agree')]) { el.click(); steps.push(send.disabled); }
  ok('항목과 이유를 고르고 동의하기 전에는 보낼 수 없고, 글 적는 칸이 없으며, 이유는 셋', steps.join() === 'true,true,true,true,false' && logs.length === 0
    && !q('#report textarea, #report input[type="text"]') && all('#report-why label').map(l => l.textContent).join('|') === '판정이 틀렸어요|조언이 안 맞아요|기타');
  send.click();
  await settle();
  const sent = logs[0] && logs[0][1];
  ok('동의하면 고른 항목의 이름과 판정, 이유만 남김 (원고 글과 note 없음)',
    logs.length === 1 && Object.keys(sent).join() === 'consent,reason,items' && sent.reason === 'verdict' && sent.items.map(x => x.id).sort().join() === 'c1,c3'
    && sent.items.every(x => Object.keys(x).join() === 'kind,id,label,status') && sent.consent === true && !JSON.stringify(sent).includes('마셔') && !!$('report-said').textContent);
  ok('원고를 내려받거나 통째로 복사하는 버튼이 배포 화면에 없음',
    !q('[download]:not([data-cal="ics"])') && !all('button, a').some(b => /내려받|다운로드|JSON/.test(b.textContent)));     // 마감일 일정(.ics)만 빼고
  ok('협찬 문구 예시: 가이드가 정한 문구가 있으면 그 문구, 없으면 고정 문구. 복사 버튼', $('disclosure-example').textContent === (S.res.result.disclosure_example || DISCLOSURE_EXAMPLE) && !!$('copy-disclosure'));
  ok('하단 고지', q('.notice').textContent === '점검 결과는 참고용이며 노출·법규 준수를 보장하지 않습니다.');
  ok('앱 화면 아래는 고지 한 줄뿐이고(개인정보 처리방침 링크는 화면에서 뺌. 2026-12-18 카티 결정), 첫 화면 꼬리말에는 고지 문장이 없음', all('.foot p').length === 1 && !q('.landing').textContent.includes('보장하지 않습니다') && !q('a[href*="privacy"]'));
  const words = document.body.textContent.replace(q('.notice').textContent, '');
  ok('보장하는 말이 화면에 없음', !/상위\s?노출|노출 보장|준수 보장|보장해|보장돼/.test(words));
  ok('누를 수 있는 것은 모두 키보드로 닿음 (버튼·링크·입력칸·접는 칸 머리)',
    all('main [data-key] .pick, main summary, main button, main a').every(el => el.tabIndex >= 0));

  // ── 5. 다른 예시들 ──
  // 직접 넣은 원고가 남아 있어서 먼저 물어요 (2026-12-30)
  const anew = async () => { $('reset').click(); await settle(); const yes = $('leave-post-ok'); if (yes) yes.click(); await settle(); return !!yes; };
  const askedFirst = await anew();
  ok('새로 점검하면 원고가 사라진다고 먼저 묻고, 두 칸이 비고 처음 화면으로', askedFirst && S.view === 'input' && $('guide').value === '' && $('draft').value === '');
  await run('sample-1');
  ok('예시 1 (글만 붙여 넣은 원고): 안내 없이 고칠 곳 4개, 숫자를 이미 넣었으면 더 묻지 않음',
    !$('mock-banner') && $('summary').textContent === '4곳을 고치면 돼요' && !$('needs'));
  ok('원고의 고칠 곳은 빨간 표시로 보임 (예시 1의 키워드 3곳)', all('#ms-body mark.m-miss').length === 3);
  ok('예시 1: 가이드가 정한 협찬 문구를 예시로 보여 줌', !!S.res.result.disclosure_example && $('disclosure-example').textContent === S.res.result.disclosure_example);
  ok('예시 1: 가이드에 등록기간이 없으면 캘린더 버튼이 없음', !$('due-line') && !q('[data-cal]'));

  // ── 도움이 될 팁: 결과와 고칠 것 개수를 바꾸지 않아요. 관련 항목 카드 바로 밑에 작게, 팁을 누르면 내 글에 차분한 색으로 ──
  {
    const tipN = S.res.result.tips.filter(t => t.condition_id).length;      // 조언 카드는 조언 묶음에 따로 있어요
    const verdict = () => [$('summary').textContent, all('#notes [data-key]').length,
      all('#manuscript mark.m-miss').length, all('#manuscript button.n').length].join('|');
    const before = verdict();
    const tipCard = q('.card-tips .tip') && q('.card-tips .tip').closest('[data-key]');
    ok('팁은 관련 항목 카드 바로 밑에 작게 붙고, 관련 항목이 없는 팁 묶음은 없음', tipN === 1 && all('.card-tips .tip').length === tipN
      && !!tipCard && tipCard.closest('#notes') && !q('#advice > .tip') && !q('#manuscript mark.m-tip') && !S.tipsOpen
      && !tipCard.querySelector('details'));
    ok('팁은 카드 개수와 고칠 것 개수에 들어가지 않음', !q('.tip[data-key]') && all('#notes [data-key]').length === Number($('summary').textContent.match(/^(\d+)곳/)[1]));
    q('[data-tip-show]').click();
    await settle();
    ok('팁을 누르면 내 글에 차분한 색 표시가 생기고, 고칠 것 개수와 빨간 표시는 그대로', S.tipsOpen && all('#manuscript mark.m-tip').length > 0
      && verdict() === before && !q('#manuscript mark.m-tip.m-miss'));
    ok('팁 표시는 빨강이 아님 (팁 색 면, 밑줄·번호 없음)', (() => {
      const style = getComputedStyle(q('#manuscript mark.m-tip'));
      const fix = getComputedStyle(document.documentElement).getPropertyValue('--c-fix').trim();
      const probe = h('span', { style: `color: ${fix}` });
      document.body.append(probe);
      const red = getComputedStyle(probe).color;
      probe.remove();
      return style.backgroundColor !== red && style.backgroundColor !== 'rgba(0, 0, 0, 0)' && !style.textDecorationLine.includes('underline');
    })());
    ok('팁의 틀은 빈칸(○○)이 있는 짧은 조각이고, 복사·결과 단추가 없음', all('.card-tips .tip-frames li').length >= 2
      && all('.card-tips .tip-frames li').every(li => li.textContent.includes('○○') && !/[.!?]|[다요]$/.test(li.textContent))
      && !q('.card-tips [data-edit], .card-tips .quiet') && !all('.card-tips button').some(b => b.textContent.includes('복사')));
    ok('팁 글은 권하는 말 ("자연스러워요")이고 "고쳐야" 같은 말이 없음', q('.card-tips .tip').textContent.includes('자연스러워요')
      && !/고쳐야 해요|빠졌어요|필요해요\./.test(q('.card-tips').textContent));
    render();                                             // 가이드의 나머지가 도착할 때처럼 화면을 다시 그려도
    await settle();
    ok('화면을 다시 그려도 팁 자리 표시가 남음', all('#manuscript mark.m-tip').length > 0 && verdict() === before);
    q('#notes .pick').click();
    ok('팁 자리를 켠 채 고칠 것을 골라도 팁 표시가 남음', all('#manuscript mark.m-tip').length > 0 && !!q('#notes .on'));
    ok('팁은 끄는 설정 없이 늘 보임 (2026-12-04)', !$('opt-tips') && !!q('.card-tips') && verdict() === before);
  }
  q('#notes .pick') && q('#notes .pick').click();
  ok('고칠 것 카드를 누르면 그 카드가 표시됨', !!q('#notes .on'));
  $('edit').click();                                      // 아래 막대의 단추
  await settle();
  ok('고치고 다시 점검: 글 붙여 넣기로 가고 두 칸은 그대로이며 지난 고칠 것이 위에 보임', S.view === 'input' && pane() === 'pane-post' && $('choose-check').textContent === '다시 점검하기' && all('#last-fixes .d-chip2').length === 4 && $('last-result').textContent === '지난 결과 보기' && $('guide').value.length > 0 && $('draft').value.length > 0);
  await run('sample-3');
  ok('예시 3: 같은 조건을 말하는 가이드 원문 두 곳이 조건 목록에 모두 보임',
    all('#conds-list .cond').filter(li => li.querySelector('.kind').textContent === '링크').length === 1
    && all('#conds-list .cond[data-id="c8"] .quote').length === 2);
  {
    {
      // 남은 예시 문장은 번호 없이 옅은 표시만 해요 (2026-12-16)
      const r = { rule_id: 'p9', label: '남은 예시 문장', status: 'missing', group: 'fix', note: '예시 문장이 2곳 남아 있어요. 내 경험으로 바꿔 주세요', draft_spans: [{ field: 'body', start: 0, end: 4 }, { field: 'body', start: 8, end: 12 }] };
      S.res.result.principles.push(r);
      const fixes = fixNotes(), last = fixes[fixes.length - 1], box = document.createElement('div');
      box.append(proofSheet({ title: '', draft_text: '[예시] 가 [예시] 나' }, [last], null), noteCard('principle', r, { n: last.n }));
      render();
      const spots = String(fixes.length + 1);                // 카드는 한 장이지만 예시가 두 곳이에요
      ok('남은 예시 문장은 문장마다 한 곳으로 세고, 제목·숫자·칩·묶음 제목이 같은 수임 (2026-12-19)', $('summary').textContent.startsWith(`${spots}곳`)
        && q('#summary-counts > div').textContent === `${spots}고칠 것` && chip('fix').textContent === `고칠 것 ${spots}` && $('fix-title').textContent === `고칠 것 ${spots}개`);
      S.res.result.principles.pop();
      render();
      ok('남은 예시 문장은 맨 뒤에 번호 없이 두고, 글에는 옅은 표시만 함', last.r === r && last.n === null && fixes.slice(0, -1).every((x, i) => x.n === i + 1)
        && box.querySelectorAll('mark.m-ex').length === 2 && !box.querySelector('button.n, mark.m-miss, [data-n]'));
    }
    // 번호표 (2026-12-06 카티 결정): 글과 카드 양쪽에 같은 번호가 붙고, 누르면 서로의 자리로 가요
    S.selected = null;
    render();
    await settle();
    const spots = fixNotes().filter(x => x.n && x.r.draft_spans.length), first = spots.find(x => x.r.draft_spans.length > 1) || spots[0];
    const n = first ? String(first.n) : '', badges = () => all(`#manuscript button.n[data-n="${n}"]`);
    const li = q(`#notes [data-n="${n}"]`), head = li && li.querySelector('button.pick');
    ok('글 속 번호표는 누를 수 있는 단추이고, 자리가 여럿이면 자리마다 같은 번호가 붙음', !!first && badges().length === first.r.draft_spans.length
      && badges().every(b => b.tagName === 'BUTTON' && b.type === 'button' && b.textContent === n && !b.hasAttribute('aria-hidden')) && !q('#manuscript sup')
      && !!head && !li.classList.contains('on') && $('pick-bar').hidden);
    showGroup('result', 'look');                          // 다른 묶음을 보고 있어도 고칠 것 묶음으로 바꿔서 보여 줘요 (2026-12-07)
    badges()[badges().length - 1].click();
    ok('글의 번호표를 누르면 그 카드가 골라지고, 초점이 카드로 가며 가려진 묶음이면 그 묶음을 보여 줌',
      await until(() => li.classList.contains('on')) && document.activeElement === head && all('#manuscript mark.on').length > 0
      && groupsShown() === 'fix' && chip('fix').getAttribute('aria-selected') === 'true' && await until(() => clearOfBar(head)));
    li.querySelector('.pick').click();
    ok('카드를 누르면 초점이 글의 같은 번호표로 가고, 간 자리가 머리 띠와 아래 막대에 가리지 않음 (키보드로 오갈 수 있음)',
      document.activeElement === badges()[0] && await until(() => clearOfBar(badges()[0])));
    // 붙박이 머리 띠 (2026-12-09): 결과 화면을 내려도 따라오는 결과 칸(넓은 화면)의 위쪽이 띠에 가리지 않아요. 좁은 화면의 결과 칸은 따라오지 않아요
    // 결과 칸이 따라오는 중간쯤(글과 결과 칸을 담은 칸의 가운데)까지 내려요. 끝까지 내리면 담은 칸이 끝나서 결과 칸도 같이 올라가요
    const proof = $('side').parentElement.getBoundingClientRect();
    window.scrollTo(0, scrollY + proof.top + (proof.height - $('side').offsetHeight) / 2);
    await settle();
    const sticks = getComputedStyle($('side')).position === 'sticky';
    ok('결과 화면을 내려도 따라오는 결과 칸의 위쪽이 머리 띠에 가리지 않음', !sticks || (scrollY > 0 && clearOfHead($('side'))));
    window.scrollTo(0, 0);
    // 좁은 화면의 아래 띠: 고른 항목 한 줄, 앞·뒤, 목록으로
    const total = spots.length, at = spots.findIndex(x => String(x.n) === n);
    const barText = q('#pick-bar .pick-bar-text').textContent, barOpen = !$('pick-bar').hidden;
    // 띠가 떠도 "고치고 다시 점검"이 보이고 눌려요 (2026-12-23. 전에는 띠가 막대를 가렸어요)
    const again = $('edit').getBoundingClientRect(), line = $('pick-bar').getBoundingClientRect();
    ok('아래 띠가 떠도 "고치고 다시 점검"이 그 아래에 보이고 눌림', document.elementFromPoint(again.left + again.width / 2, again.top + again.height / 2) === $('edit')
      && again.bottom <= innerHeight && line.bottom <= again.top && (line.height > 0) === matchMedia(STACKED).matches);
    const steps = all('#pick-bar [data-step]').length, prevOff = q('#pick-bar [data-step="-1"]').disabled;
    $('pick-bar-list').click();
    ok('아래 띠에서 고칠 것이 아닌 항목은 상태 이름으로 보임: 문제없음, 직접 확인할 것', STATUS.kept === '문제없음' && STATUS.hold === '직접 확인할 것');
    ok('아래 띠에 고른 항목과 앞·뒤·목록 단추가 있고, "목록"을 누르면 그 카드로 돌아감', barOpen
      && barText === `고칠 것 ${at + 1} / ${total} · 글에서 ${first.r.draft_spans.length}곳` && steps === 2
      && prevOff === (at === 0) && document.activeElement === head);
    ok('"목록"을 누르면 고른 것이 풀려 띠가 닫힘 (#345)',
      $('pick-bar').hidden && !li.classList.contains('on') && all('#manuscript mark.on').length === 0);
    $('kept-list').open = true;
    const other = q('#kept button.pick');
    other.click();
    ok('다른 카드를 누르면 그 카드로 바뀌어 골라지고 글의 자리가 강조됨', await until(() => other.closest('[data-key]').classList.contains('on'))
      && !li.classList.contains('on') && all('#manuscript mark.on').length > 0);
    S.selected = null;
    render();
    await settle();
  }
  await run('sample-4');
  // 확인하지 못한 항목은 한 카드에 하나씩 바로 보여요. 가이드 문장도 같이요 (2026-12-13. 전에는 "자세히" 안에 묶어 뒀어요)
  const lost = S.doc.conditions.filter(c => c.params.unverified);
  ok('예시 4: 확인하지 못한 항목이 직접 확인할 것에 가이드 문장과 같이 보임', lost.length === 1 && !!lost[0].guide_quote.text
    && key(`condition:${lost[0].id}`).closest('#look') && key(`condition:${lost[0].id}`).querySelector('q.guide-quote').textContent === lost[0].guide_quote.text
    && all('#report-open').length === 1);
  ok('예시 4: 해시태그가 빠졌으면 태그 칸 태그를 물어봄', !!$('need-tags'));
  ok('가이드 항목을 빼거나 숫자를 고치는 단추가 없음 (2026-12-13 카티 결정)', !q('[data-remove], [data-edit], [data-delete], .edit-box'));

  // ── 마감일 ──
  await anew();
  await settle();
  await run('sample-2');
  {
    // 캘린더로 보내기: 등록기간(12.02 ~ 12.09)의 뒤 날짜가 마감일. 일정에는 캠페인 이름과 "리뷰 마감"만 들어가요
    const file = q('[data-cal="ics"]'), web = q('[data-cal="google"]');
    const text = file ? decodeURIComponent(file.getAttribute('href').split(',')[1]) : '';
    const name = Calendar.nameOf(S.readGuide);
    ok('마감일을 읽으면 "캘린더에 추가"(.ics)와 "구글 캘린더에 추가"가 보임', $('due-line').textContent.startsWith('리뷰 마감 12월 9일 · 캘린더에 추가')
      && /^review-deadline-\d{4}-12-09\.ics$/.test(file.getAttribute('download')) && web.target === '_blank'
      && web.getAttribute('href') === Calendar.google(name, Calendar.deadline(S.readGuide)) && /dates=\d{4}1209\/\d{4}1210$/.test(web.href));
    ok('일정 제목은 "캠페인 이름 · 리뷰 마감"뿐이고, 내 글과 가이드 글은 들어가지 않음',
      text.includes(`SUMMARY:${name} · 리뷰 마감\r\n`) && /DTSTART;VALUE=DATE:\d{4}1209\r\nDTEND;VALUE=DATE:\d{4}1210\r\n/.test(text)
      && !/DESCRIPTION|LOCATION|ATTENDEE|ORGANIZER/.test(text) && text.split('\r\n').length === 12
      && decodeURIComponent(web.href).includes(`text=${name} · 리뷰 마감&dates=`) && !text.includes(S.draft.slice(0, 12)));
  }
  // ── 나머지 조건을 읽지 못하면: 코드 결과는 그대로, "다시 시도" ──
  const realExtract = Api.extract;
  Api.extract = async (g, o) => { if (o && o.ai) throw new Error('시간이 너무 오래 걸려서 멈췄어요. 다시 시도해 주세요.'); return realExtract(g, o); };
  await anew();
  await settle();
  await run('sample-2');
  ok('가이드의 나머지를 읽지 못하면 먼저 읽은 결과는 그대로 두고 "다시 시도"가 나옴', S.view === 'result' && S.aiState === 'failed'
    && $('ai-failed').textContent.includes('가이드를 끝까지 읽지 못했어요') && !!$('retry-ai') && all('#notes .note-card').length > 0);
  Api.extract = realExtract;
  $('retry-ai').click();
  await ready();
  ok('다시 시도하면 나머지 조건을 이어 붙임', S.aiState === 'done' && !$('ai-failed') && S.doc.conditions.some(c => c.source !== 'rule'));

  // ── 발행된 글(보기 화면) 복사 (2026-11-29): 링크 카드는 "링크 카드 N개 (도메인)", 아래 태그가 접혀 있으면 태그를 직접 받아요 ──
  await anew();
  await settle();
  const two = Api.scenarios.find(x => x.id === 'sample-2');
  type($('guide'), two.guide);
  const VIEWER = `<div class="se-viewer"><div class="se-main-container">`
    + `<div class="se-component se-text"><div class="se-module se-module-text"><p>발행된 글을 복사한 지어낸 글이에요. 녹차가 향긋했어요.</p></div></div>`
    + `<div class="se-component se-oglink"><div class="se-module se-module-oglink"><a class="se-oglink-info" href="${A}shop/1">`
    + `<strong class="se-oglink-title">예시 상품</strong><p class="se-oglink-url">example.invalid</p></a></div></div>`
    + `<div class="se-component se-image"><div class="se-module se-module-image"><video class="_gifmp4" data-gif-url="${A}m.gif"></video></div></div>`
    + `<div class="ad_slot"><iframe title="광고"></iframe></div></div></div>`
    + `<div class="tag_wrap"><ul><li><a href="${A}t1"><span>#</span>녹차</a></li><li><button class="tag_more">+10</button></li></ul></div>`;
  paste($('draft'), VIEWER, '발행된 글을 복사한 지어낸 글이에요.');
  await settle();
  ok('발행된 글 복사: 광고 칸은 동영상이 아니고, 링크 카드는 "링크 카드 N개 (도메인)"으로 보임',
    S.base.video_count === 0 && S.base.photo_count === 1 && $('draft-read').textContent.includes('사진 1장 (GIF 1개 포함)')
    && $('draft-read').textContent.includes('링크 카드 1개 (example.invalid)')
    && JSON.stringify(S.base.tag_area) === '["#녹차"]');
  await pressCheck();
  await ready();
  ok('결과에도 "링크 카드 N개 (도메인)"이 보이고, 아래 태그가 접혀 있으면 태그 칸을 보여 줌',
    S.view === 'result' && $('paste-line').textContent === 'GIF 1개 (사진 수에 포함) · 링크 카드 1개 (example.invalid)' && !!$('need-tags')
    && $('needs').textContent.includes('태그 칸에 넣은 태그를 적어 주세요.') && !$('needs').open && $('needs').querySelector('summary').textContent === '숫자 직접 넣기');

  // ── 결과 화면의 "초안 만들기" (2026-12-05): 확인 창을 지나면 초안 결과 화면으로 가요. 처음 화면에는 "만든 초안 보기"가 생기고, 가이드를 고치면 한 줄을 남겨요 ──
  {
    await anew();
    await settle();
    await run('sample-2');
    await settle();
    Draft.forget();
    $('draft-go-result').click();
    const fromResult = await until(() => !!$('draft-ask')) && S.view === 'result';
    await passAsk(() => !!$('draft-fail') && !q('dialog.modal'));
    ok('결과 화면의 "초안 만들기"는 확인 창을 지난 뒤 초안 결과 화면을 보여 줌 (예시 모드는 만들 수 없다고 알려 줌)',
      fromResult && await until(() => S.view === 'draft' && !!$('draft-fail')) && !!$('draft-box') && $('draft-fail').textContent.includes('체험용 예시'));
    $('back-input').click();
    await settle();
    const keptFields = S.view === 'input' && $('guide').value === S.guide && S.guide.length > 0 && $('draft').value.length > 0;
    $('draft-open').click();
    await settle();
    const reopened = S.view === 'draft' && !!$('draft-fail');
    $('back-input').click();
    await settle();
    ok('초안 결과 화면의 "가이드 고치기"는 적은 가이드와 글을 그대로 두고, 처음 화면의 "만든 초안 보기"로 다시 열 수 있음', keptFields && reopened);
    type($('guide'), S.guide + '\n지어낸 한 줄');
    ok('가이드를 고치면 "만든 초안 보기" 대신 "가이드가 바뀌었어요" 한 줄이 보이고 보관함 칸은 그대로 있음', !$('draft-open') && $('vault').tagName === 'SECTION' && $('draft-stale').textContent === '가이드가 바뀌었어요. 다시 읽은 뒤 초안을 만들 수 있어요.');
    render();
    ok('화면을 다시 그려도 그 한 줄이 남음', !$('draft-open') && !!$('draft-stale'));
    $('clear-fields').click();
    await settle();
    $('leave-post-ok').click();                            // 직접 넣은 원고가 남아 있어서 먼저 물어요
    await settle();
    type($('guide'), Api.scenarios.find(x => x.id === 'sample-2').guide);
    await makeNow();
    ok('새 가이드를 분석하면 보관함에 넣고, 초안 만들기는 질문 창을 지난 뒤 초안 결과 화면을 보여 줌',
      await until(() => !!$('draft-fail')) && S.view === 'draft' && !!S.campaign && PromPatchVault.get(S.campaign).guide === S.readGuide && !!$('draft-box') && !$('draft-stale'));
  }

  const local = location.protocol === 'file:' ? 'file:' : location.origin;
  ok('밖으로 나간 요청이 없음', performance.getEntriesByType('resource').every(e => e.name.startsWith(local)));
  } catch (why) {
    ok(`시험이 중간에 멈춤: ${why.message} (${checks.length}번째 확인 뒤) ${String(why.stack).split(/\n/).slice(1, 3).join(' ')}`, false);
  }

  console.log = realLog;
  const pass = checks.filter(c => c[1]).length;
  document.body.append(h('section', { id: 'selftest-report' },
    h('h2', { id: 'selftest', class: pass === checks.length ? 'ok' : 'bad', text: `자체 시험 ${pass}/${checks.length} 통과` }),
    h('ol', {}, checks.map(([name, good]) => h('li', { 'data-pass': String(good), text: `${good ? '통과' : '실패'}: ${name}` })))));
})();
