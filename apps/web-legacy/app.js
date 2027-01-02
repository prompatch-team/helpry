// 화면. 처음에는 "가이드"(꼭), "내 글"(있으면) 두 칸이 보여요 (2026-12-05: 점검·초안·말투 탭을 하나로 합쳤어요).
// 화면은 입력 → 결과 둘이에요. 할 일("가이드 지켰는지 점검하기"는 내 글이 있을 때만, "초안 만들기")은 화면 아래 막대의 두 단추로 골라요
// (2026-12-07 카티 결정. 12/6에는 입력 화면 위에 뜨는 창에서 골랐어요). 고른 뒤의 확인은 가운데 창으로 하나씩 물어요.
// 화면마다 할 일 단추는 아래 막대에, 결과의 묶음은 칩에 있어요 (칩을 누르면 그 묶음만 보여요. results.js의 groupChips).
// 결과 화면에는 "입력으로 돌아가기"가 있고, 적은 가이드와 글은 그대로예요.
// 점검 결과는 원고 위에 빨간 표시와 여백 메모를 단 "교정지"로 보여 줘요.
//
// - 원고를 읽어 오는 부분은 reader.js, 결과를 그리는 부분은 results.js예요. 이 파일은 상태와 흐름만 맡아요.
// - 붙여 넣은 글은 글자(textContent, value)로만 화면에 써요. 서식(HTML)으로 넣지 않고, 사진을 불러오지 않아요.
// - 서버와 만나는 곳은 api.js뿐이에요. 이 파일에는 요청을 보내는 코드가 없어요.
// - 점검 결과는 무엇이 빠졌고 어디인지까지만 보여 줘요. 초안(draft.js)은 가이드와 말투 카드로 만들고, 경험 부분은 [예시]로 채워서 블로거가 자기 경험으로 바꿔 써요 (2026-12-02). 예전: 블로거의 메모와 말투로만 제안하고,
//   메모에 없는 경험·평가는 만들지 않아요. 블로거가 직접 고쳐 써요.
'use strict';

const $ = id => document.getElementById(id);
const clone = v => JSON.parse(JSON.stringify(v));

// 대가성 문구 예시: 고정 문구예요. AI가 만들지 않아요.
const DISCLOSURE_EXAMPLE = '본 포스팅은 업체로부터 제품 또는 서비스를 제공받아 작성했습니다.';
const MAX_GUIDE = 20000, MAX_DRAFT = 60000;          // be/server.py의 한도와 같아요. 보내기 전에 먼저 알려 줘요
const TYPE = {
  title_keyword: '제목 키워드', keyword_count: '본문 키워드', length: '글자 수', photo_count: '사진에서 확인할 것',
  video_count: '동영상', link: '링크', map: '지도', hashtag: '해시태그', exact_phrase: '이름 표기',
  banned_terms: '쓰면 안 되는 말', required_phrase: '꼭 넣을 문구', disclosure: '협찬 문구',
  outside_draft: '글 밖에서 확인', judgment: '직접 확인할 것',
};
const fresh = () => ({ title: '', photo: null, video: null, map: null, tags: '', mine: '' });
// 크롬 확장(extension/panel.js)에서만 있어요: "점검하기"를 누른 그때, 편집 중인 글을 읽어 오는 함수. 웹에서는 null이라 붙여 넣기로 받아요
const SOURCE = typeof PromPatchSource === 'function' ? PromPatchSource : null;
// 캠페인 보관함(vault.js): 가이드와 읽은 항목을 이 기기 안(store.js)에 둬요. 내 글은 넣지 않아요. 웹과 확장 같이 써요
const VAULT = typeof PromPatchVault === 'object' ? PromPatchVault : null;
// 내 말투 카드(voice.js): 점검이나 초안을 고를 때 내 글이 있으면 그 글에서 말투만 세어 한 장씩 쌓아요. 이 기기 안에만 둬요 (2026-12-05)
const VOICE = typeof PromPatchVoice === 'object' ? PromPatchVoice : null;
// 웹 화면의 새 틀(web.js. 2026-12-01 시안): 위쪽 탭, 왼쪽 메뉴, 보관함 목록, 점검 카드. 확장 패널은 이 파일을 불러오지 않아서 예전 모양 그대로예요
const WEBUI = typeof PromPatchWeb === 'object' ? PromPatchWeb : null;
// 크롬 확장(extension/capture.js)에서만 있어요: 글쓰기 화면의 사진·스티커·배너 자리를 찍어 오는 것. 웹에서는 null이라 사진 확인이 없어요
const PHOTOS = typeof PromPatchPhotos === 'object' ? PromPatchPhotos : null;

const S = {
  pane: 'guide',                    // 웹의 입력 화면 네 쪽 가운데 하나 (web.js의 paneOf): list · guide · post · voice. 확장 패널은 한 쪽이라 쓰지 않아요
  view: 'input',                    // input(처음 화면) → busy(점검 중) → result(교정지)
  guide: '', draft: '', base: null, pasted: null, scenario: null,
  pasteInfo: null, info: null,      // 붙여 넣은 서식에서 읽은 화면용 정보(Reader의 info), 점검한 원고의 것
  doc: null, original: null, dropped: [], request: null, readGuide: null,
  // 나눠 보여 주기: 코드가 읽은 결과를 먼저 보여 주고, 가이드의 나머지(AI가 읽는 조건)는 도착하면 이어 붙여요
  aiState: 'idle', aiMsg: '',                      // idle → reading → done | failed
  edits: {},                        // 직접 고른 키워드 (조건 표시로 기억해요)
  res: null, error: null, busy: '',
  // 세부 항목 점검(AI 확인): "가이드 지켰는지 점검하기"를 고르면 뜨는 동의 창에서 골라요. 기본은 켬 (2026-12-04 카티 결정, 창은 2026-12-05).
  // 켰을 때만 원고 글이 AI 서비스로 가요. 서버가 "너무 자주"라고 답하면 끄고 까닭(aiOff)을 한 줄 보여 줘요.
  // 사진 설명은 늘 글자 수에 넣고, 도움이 될 팁은 늘 보여 줘요 (2026-12-04 카티 결정. 전에는 설정에서 끌 수 있었어요)
  ai: true, aiOff: '',
  tipsOpen: false,                  // 도움이 될 팁을 펼쳐 뒀는지 (펼쳤을 때만 원고에 표시)
  seen: null,                       // 확장이 마지막으로 읽은 글의 지문과 제목 (메모리에만)
  extra: fresh(),                   // 결과 화면의 "점검에 필요한 것"에서 받은 값
  judging: false, judgeMsg: '', judged: null, last: null, changed: null,
  aiNotice: false,                                    // 생성형 AI로 초안을 만든다는 안내를 본 적이 있는지 (저장소에서 읽어요)
  // 사진 확인(확장에서만): idle → running → done | need-icon(권한이 없어 건너뜀) | failed.
  // photoDone: 지난 사진 결과(패널이 열려 있는 동안만). 글의 사진이 그대로일 때만 써요 (사진을 넣거나 빼거나 바꾸면 버려요)
  photo: { state: 'idle' }, photoDone: null,
  selected: null,
  campaign: null,                   // 보관함에서 고른(또는 방금 넣은) 캠페인
  fromDraft: null,                  // 내 글 칸의 글이 "이 초안으로 점검"으로 온 캠페인 (그 글만 고칠 때마다 캠페인에 둬요. 붙여 넣으면 풀려요)
  reader: null,                     // 글 설계 (독자 엔진, #155): { guide, result }. 보관함 캠페인과 같이 이 기기 안에 둬요 (#162). 서버에는 두지 않아요
  draftStale: false,                // 가이드를 고쳐서 초안 칸을 닫았는지 ("가이드가 바뀌었어요" 한 줄을 보여 줘요)
  onboarded: true,                  // 첫 사용 안내를 닫았는지. 저장소에서 읽기 전에는 보이지 않게 true로 시작해요
};

// ── 공통 ─────────────────────────────────────────────────────────────────

// 사진을 봐야 아는 항목 (judgment의 about: "photo". 사진의 분위기·느낌, 장수 없는 장면. 2026-12-01). 글 AI에 묻지 않고 사진 확인이 봐요
const aboutPhoto = c => c.type === 'judgment' && (c.params || {}).about === 'photo';
// AI에게 물을 조건: 셀 수 없는 조건 중 원고로 판단할 수 있는 것 (ai/judge.py의 qualitative와 같아요)
// 체험단 배너 항목 (judgment의 banner: "top". 2026-12-01): 서버의 코드가 맨 위 배너로 판정해요. 글 AI에 묻지 않아요
const isBannerItem = c => c.type === 'judgment' && (c.params || {}).banner === 'top';
// 조건 목록에 붙이는 종류 이름 (지킬 조건 목록과 결과의 가이드 항목이 같이 써요). 사진을 봐야 아는 항목과 배너 항목은 점검 결과의 묶음 이름과 같아요 (2026-12-20)
const kindName = c => ((c.params || {}).unverified ? '직접 확인할 것' : aboutPhoto(c) || isBannerItem(c) ? '사진에서 확인할 것' : TYPE[c.type] || c.type);
const qualitative = doc => doc.conditions.filter(c => !c.countable && c.type !== 'outside_draft'
  && c.type !== 'photo_count' && !aboutPhoto(c) && !isBannerItem(c) && !(c.params || {}).unverified);
function statuses(result) {
  const m = {};
  for (const r of result.results) m[keyOf('condition', r)] = r.status;
  for (const p of result.principles) m[keyOf('principle', p)] = p.status;
  return m;
}
function markChanged(skip = new Set()) {
  const now = statuses(S.res.result);
  S.changed = S.last ? new Set(Object.keys(now).filter(k => !skip.has(k) && k in S.last && S.last[k] !== now[k])) : null;
}

// ── 캠페인 보관함 ─────────────────────────────────────────────

const currentGuide = () => S.guide.replace(/\r\n?/g, '\n');
const GUIDE_MAX = 20000;                             // 점검 요청에 같이 보내는 가이드 글의 한도 (be/server.py의 MAX_GUIDE와 같아요)
// 보관함에 둘 것: 가이드, 읽은 항목, 고친 숫자, 뺀 항목, 지난 결과의 항목별 상태. 내 글은 넣지 않아요 (점검 결과는 keepLast가 따로 둬요)
// 글 설계(#162)은 지금 가이드의 것을 받았을 때만 같이 둬요. 없으면 칸을 넣지 않아서 스위치가 꺼져 있으면 저장이 지금과 같아요
const savedNow = () => ({ guide: S.readGuide, doc: clone(S.original), full: S.aiState === 'done',
  edits: clone(S.edits), last: S.last, product: productNow(),
  ...(typeof Draft === 'object' && Draft.worded() ? { words: S.extra.mine } : {}),      // 적은 검색어. 칸이 있으면 이름·검색어 창을 이미 본 캠페인이에요
  ...(typeof Draft === 'object' && Draft.clinicAck() ? { clinic: true } : {}),      // 병원 안내를 본 캠페인 (2026-12-30)
  ...(S.reader && S.reader.guide === S.readGuide ? { reader: S.reader.result } : {}) });
// 결과가 나올 때마다 "지난 결과"로 기억해요. 보관함에도 적어서, 화면을 닫았다 열어도 "지난번과 달라졌어요"가 나와요
function keepLast(result) {
  S.last = statuses(result);
  const guide = S.readGuide;
  if (!VAULT) return;
  VAULT.keep(S.campaign, { ...savedNow(), check: checkToKeep() }).then(id => campaignIs(id, guide));
}
// 넣은 캠페인을 지금 캠페인으로 (그새 다른 가이드로 갔으면 그대로 둬요)
const campaignIs = (id, guide) => { if (S.readGuide === guide) { S.campaign = id; mark(); } };
// 점검 결과도 캠페인에 둬요 (2026-12-18 카티 결정: 새로 고침해도 남게). 기기 안에만 있고 캠페인과 같이 지워져요.
// 사진에서 본 것(읽은 글자)은 두지 않아요. 내 글 원문(제목·본문)도 두지 않아요. "이 초안으로 점검"으로 온 글만 전처럼 같이 둬요 (그 글의 자리 표시까지 그대로 보이게요). 가이드 글은 캠페인에 이미 있어서 빼요
function checkToKeep() {
  const { exact, request } = S.res, { guide_text: _, ...mine } = request;
  return clone({ result: S.res.result, exact: exact !== false, ...(S.res.own ? { mine } : {}) });
}
// 캠페인에 둔 점검 결과를 다시 그릴 수 있는 모양으로. 모양이 다르면(옛 판, 손댄 파일) 없는 것으로 봐요. saved: 다시 연 결과예요
function checkKept(c) {
  const k = c.check, row = r => r && typeof r.label === 'string' && typeof r.status === 'string' && Array.isArray(r.draft_spans);
  const ok = k && k.result && [k.result.results, k.result.principles, k.result.tips || []].every(Array.isArray)
    && [...k.result.results, ...k.result.principles].every(row) && (k.result.tips || []).every(t => t && typeof t.note === 'string' && Array.isArray(t.draft_spans));
  if (!ok) return null;
  const mine = k.mine && typeof k.mine.draft_text === 'string' && Array.isArray(k.mine.hashtags) ? clone(k.mine) : null;
  return { result: clone(k.result), doc: withEdits(c.doc), request: mine, exact: k.exact, saved: true };
}
// 제품 이름 (#142, 2026-12-04): 블로거가 적은 것 → 보관함 캠페인에 둔 것 → 가이드에서 코드가 찾은 것 (fe/draft.js의 guessProduct) 차례예요.
// 적은 것은 이 가이드를 보는 동안 기억하고, 보관함 캠페인이면 칸을 떠날 때 그 캠페인에 같이 저장해요 (우리 서버에는 저장하지 않아요)
function productNow() {
  if (S.product && S.product.guide === S.readGuide) return S.product.name;
  const saved = VAULT && S.campaign && VAULT.get(S.campaign);
  if (saved && typeof saved.product === 'string') return saved.product;
  return typeof Draft === 'object' ? Draft.guessProduct(S.readGuide, S.doc) : '';
}

// ── 업종과 만나는 방법 (2026-12-30 카티 결정) ─────────────────────────────
// 가이드를 읽을 때 AI가 같이 답하고, 블로거가 눌러서 바꿔요. 글 설계, 질문 창, 초안이 모두 이 값 하나를 써요. 낱말로 짐작하지 않아요.
// 고른 값은 고친 값(edits)에 둬서 다시 분석해도 남아요 (withEdits). 바꾸는 것만으로는 AI를 부르지 않아요
const KINDS = ['음식점', '카페·디저트', '식품', '뷰티·관리', '병원', '숙박·여행', '교육·도서', '생활·리빙', '가전·디지털', '패션·잡화', '육아·키즈', '반려동물', '기타'];      // packages/extractor/industry.py와 같아요 (시험이 대조해요)
const MEETS = { visit: '방문', ship: '배송', online: '온라인' };
const meetsOf = kind => (['병원', '숙박·여행'].includes(kind) ? ['visit'] : kind === '교육·도서' ? ['visit', 'ship', 'online'] : ['visit', 'ship']);
const kindOk = x => !!x && KINDS.includes(x.kind) && meetsOf(x.kind).includes(x.meet);
const industryNow = (doc = S.doc) => (doc && kindOk(doc.industry) ? doc.industry : null);
async function pickIndustry() {
  const was = industryNow();
  let kind = was && was.kind, done = null;
  const choice = (text, on, go) => h('button', { type: 'button', class: 'd-choice', 'aria-pressed': String(on), onclick: go }, text);
  const how = h('div', { id: 'industry-meet' });
  const drawHow = () => how.replaceChildren(...(kind && meetsOf(kind).length > 1 ? [h('p', { class: 'd-qsub', text: '어떻게 만나나요?' }),
    h('div', { class: 'd-choices', role: 'group', 'aria-label': '만나는 방법' }, meetsOf(kind).map(m => choice(MEETS[m], !!was && was.kind === kind && was.meet === m, () => done({ kind, meet: m }))))] : []));
  const kinds = h('div', { class: 'd-choices d-kinds', role: 'group', 'aria-label': '업종' }, KINDS.map(k => choice(k, k === kind, () => {
    kind = k;
    kinds.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.textContent === k)));
    if (meetsOf(k).length === 1) return done({ kind: k, meet: meetsOf(k)[0] });
    drawHow();
    const first = how.querySelector('button');
    first.focus();
    first.scrollIntoView({ block: 'nearest' });
  })));
  drawHow();
  const got = await modal({ id: 'industry-pick', title: '어떤 업종인가요?', body: [kinds, how], foot: false, over: true, onOpen: f => { done = f; } });
  if (!got || (was && was.kind === got.kind && was.meet === got.meet)) return false;
  S.edits = { ...S.edits, industry: got };
  S.doc = withEdits(S.original);
  S.readerRun = null;                                   // 받던 글 설계는 옛 업종의 것이라 버려요
  const guide = S.readGuide;
  if (VAULT) VAULT.keep(S.campaign, savedNow()).then(id => campaignIs(id, guide));
  return true;
}
// 업종 한 줄과 "바꾸기". changed: 바꾼 뒤에 할 일 (안 주면 화면을 다시 그려요)
function industryRow(id, changed = () => { render(); if ($(id)) $(id).focus(); }) {
  const now = industryNow();
  return h('div', { class: 'd-kind' }, h('span', { text: now ? `업종: ${now.kind} · ${MEETS[now.meet]}` : '업종을 골라 주세요' }),
    button(now ? '바꾸기' : '고르기', 'd-btn d-sec d-sm', async () => { if (await pickIndustry()) changed(); }, { id, 'aria-label': now ? '업종 바꾸기' : '업종 고르기' }));
}
// 받아 둔 글 설계가 지금 업종의 것인지. 업종을 모르는 옛 캠페인의 글 설계는 그대로 보여 줘요
function readerFits() {
  const now = industryNow(), was = ((S.reader && S.reader.result.promreader) || {}).industry;
  return !now || !was || (was.kind === now.kind && was.meet === now.meet);
}
// 글 설계 자리에 보여 줄 한 줄과 단추: 업종을 몰라서 못 받았거나, 업종이 바뀌어 다시 받아야 할 때. 누를 때만 받아요
function readerAsk() {
  const run = S.readerRun, here = S.reader && S.reader.guide === readerGuide();
  if (!S.doc || S.aiState === 'reading' || (run && run.state === 'busy') || (Draft.banned(S.doc) && !Draft.banAck() && !here)) return null;
  const again = () => button(here || run ? '다시 받기' : '글 설계 받기', 'd-btn d-sec d-sm', () => autoReader(true), { id: 'reader-again' });
  if (here) return readerFits() ? null : { text: '업종에 맞게 글 설계를 다시 받아야 해요.', act: again() };
  if (!industryNow()) return { text: '업종을 골라 주시면 글을 설계해요.', act: button('업종 고르기', 'd-btn d-sec d-sm', async () => { if (await pickIndustry()) render(); }, { id: 'reader-kind' }) };
  return (S.edits || {}).industry ? { text: run ? run.text : '고른 업종으로 글을 설계해요.', act: again() } : null;
}
function setProduct(name, keep) {
  S.product = { guide: S.readGuide, name: String(name) };
  if (!keep || !VAULT || !S.campaign) return;
  // 가이드에서 이름을 못 찾아 가이드 첫 줄이 이름이 된 캠페인은 적은 이름으로 바꿔요 (2026-12-19 카티 결정). 블로거가 적거나 고친 이름은 그대로예요
  const saved = VAULT.get(S.campaign), typed = Array.from(String(name).trim()).slice(0, 30).join('');
  const first = !!saved && !!typed && !foundName(S.readGuide) && saved.name === Calendar.nameOf(saved.guide);
  VAULT.keep(S.campaign, { ...savedNow(), ...(first ? { name: typed } : {}) });
}
// 리뷰 마감일과 캘린더에 적을 이름. 보관함에 있으면 그 것(블로거가 고친 날짜·이름), 없으면 가이드의 등록기간 줄과 첫 줄
function dueNow() {
  if (typeof Calendar !== 'object') return null;       // 서버가 calendar.js를 아직 내주지 않으면(be/server.py의 STATIC) 버튼 없이 그대로 돌아요
  const saved = VAULT && S.campaign && VAULT.get(S.campaign);
  const day = saved ? saved.deadline : Calendar.deadline(S.readGuide);
  return day ? { name: saved ? saved.name : nameNow(), day } : null;
}
// 아직 넣지 않은 캠페인의 이름: 이름 칸에 적은 이름, 가이드에서 찾은 가게·제품 이름, 없으면 가이드 첫 줄 (2026-12-11 카티 결정: 넣으면 보관함·대시보드에도 이 이름이에요)
const foundName = guide => (S.doc && guide === S.readGuide && S.doc.product_name) || '';
const nameNow = () => (VAULT && VAULT.typed && VAULT.typed()) || foundName(S.readGuide) || Calendar.nameOf(S.readGuide);
// 첫 사용 안내 (처음 온 사람에게 한 번). "알겠어요"를 누르면 이 기기 안(store.js)에 기억해요. 차례가 있는 일이라 번호를 붙여요
const ONBOARD_KEY = 'pp.onboarded';
const SHELF_KEY = 'pp.shelfOpen';                 // 웹: 보관함 목록 칸을 열어 뒀는지 (화면 설정 하나. 2026-12-02)
const GONE_KEYS = { 'pp.accessKey': null, 'pp.testerOk': null };      // 없앤 시험 기간 열쇠와 동의 (2026-12-12). 기기에 남은 값은 열 때 지워요
const AI_NOTICE_KEY = 'pp.aiNotice';            // 생성형 AI로 초안을 만든다는 안내를 본 적이 있는지 (AI 기본법 사전 안내. 참·거짓 하나만)
const PHOTO_NOTICE_KEY = 'pp.photoNotice';      // 사진 확인 안내를 본 적이 있는지 (확장에서만. 이미 안내를 닫은 사람에게도 한 번 다시 보여 줘요)
const PHOTO_NOTICE = '"AI로 확인하기"를 켜면 글 속 사진도 찍어 AI 서비스(Anthropic)로 보내 확인해요. 저장하지 않아요.';
// 사용 가이드(첫 사용 안내, 다시 보기 단추, 웹 메뉴의 "사용 가이드")는 가려요 (12/5 카티 결정: 새 흐름은 화면만 보고 알 수 있어서 사용 가이드를 가림).
// 코드는 남겨요. 사진이 AI로 간다는 말은 확장의 동의 창(askCheck)에 그대로 있어요
const ONBOARD_HIDDEN = true;
function onboard() {
  if (ONBOARD_HIDDEN || S.onboarded) return null;
  const close = async () => {
    S.onboarded = true;
    if (typeof Store === 'object') await Store.set({ [ONBOARD_KEY]: true, ...(PHOTOS ? { [PHOTO_NOTICE_KEY]: true } : {}) });
    render();
  };
  return h('section', { class: 'onboard', id: 'onboard', 'aria-labelledby': 'onboard-title' },
    h('h2', { id: 'onboard-title', text: '사용 가이드' }),
    h('ol', { class: 'onboard-steps' },
      h('li', { text: `체험단 가이드를 붙여 넣고 "${WEBUI ? '보관함에 저장' : '보관함에 넣기'}"를 눌러요. 마감일과 주요 항목을 읽어 둬요.` }),
      h('li', { text: SOURCE ? '네이버 블로그 글쓰기 화면을 연 채로 "점검하기"를 눌러요.' : '블로그 글쓰기 화면에서 글을 모두 복사해 "내 글" 칸에 붙여 넣어요.' }),
      h('li', { text: '고칠 것과 그 자리를 보고 고친 뒤 "다시 점검"을 눌러요.' })),
    PHOTOS ? h('p', { class: 'hint', id: 'onboard-photo', text: PHOTO_NOTICE }) : null,
    button('알겠어요', 'quiet', close, { id: 'onboard-close' }));
}

// 새 탭으로 받아요: 이 탭에서 받으면 내 글 칸의 원고가 사라진다고 물어요 (beforeunload. 2026-12-30)
// 웹에서만: 크롬 확장 받기 창. 서버가 이 서버 주소를 넣어 만들어 둔 zip(/extension.zip)으로 가는 보통 링크예요 (화면 코드가 파일을 만들지 않아요).
// 확장 패널 안(SOURCE)과 예시 모드(파일로 연 화면)에서는 없어요. 크롬 웹 스토어에는 아직 올리지 않아서 풀어서 설치해요.
// 2026-12-02 카티 결정: 점검하기 아래의 설치 칸을 빼고, 웹 왼쪽 메뉴의 크롬 확장 카드를 누르면 이 창이 떠요 (fe/web.js)
const EXT_STEPS = ['받은 zip 파일을 풀어요. 푼 폴더는 지우지 말고 그대로 둬요.', '크롬 주소창에 chrome://extensions 를 입력해요.',
  '오른쪽 위의 "개발자 모드"를 켜요.', '"압축해제된 확장 프로그램을 로드합니다"를 누르고 푼 폴더를 골라요.',
  '주소창 오른쪽 퍼즐 모양을 눌러 Helpry를 핀으로 고정해요.', '네이버 블로그 글쓰기 화면에서 Helpry 아이콘을 눌러요.'];
function getExtension() {
  if (SOURCE || Api.mock) return null;
  const box = h('dialog', { class: 'get-ext', id: 'get-ext', 'aria-labelledby': 'get-ext-title' },
    h('h2', { id: 'get-ext-title', text: '크롬 확장으로 쓰기' }),
    h('p', { class: 'hint', text: '네이버 블로그 글쓰기 화면 옆에서 바로 점검해요. 글을 복사해 붙여 넣지 않아도 돼요. PC 크롬에서 써요.' }),
    h('a', { class: 'primary', id: 'get-ext-link', href: 'extension.zip', target: '_blank', rel: 'noopener', text: '크롬 확장 프로그램 설치' }),
    h('h3', { text: '설치하는 법' }),
    h('ol', { class: 'onboard-steps', id: 'get-ext-steps' }, EXT_STEPS.map(text => h('li', { text }))),
    h('p', { class: 'hint', id: 'get-ext-update', text: '새 버전은 쓰던 폴더에 덮어쓰고 chrome://extensions에서 새로고침을 눌러요. 폴더를 바꾸거나 확장을 지우면 캠페인과 말투 카드가 사라져요.' }),
    h('p', { class: 'hint', text: '패널은 오른쪽 위 X로 닫아요. Helpry 아이콘을 다시 눌러도 닫히지 않아요.' }),
    button('닫기', 'quiet', () => box.close(), { id: 'get-ext-close' }));
  return box;
}

// 캠페인 보관함 칸: 머리의 "보관함 N개"로 펴고 접어요 (2026-12-07 카티 결정: 왼쪽 메뉴와 휴대폰의 접기 단추 대신).
// 넓은 화면은 펴 둔 것을 이 브라우저에 기억하고, 좁은 화면과 확장 패널은 접힌 채로 시작해 기억하지 않아요 (2026-12-02 결정 그대로).
// 접어도 화면에는 있어요 (hidden): 캠페인을 고른 표시와 찾는 말이 그대로예요
const NARROW = '(max-width: 860px)';
const STACKED = '(max-width: 1080px)';      // 결과 칸이 내 글 위로 올라가는 폭 (style.css의 .proof와 같은 값)
let shelfOpen = !matchMedia(NARROW).matches;
const shelfBox = (picked = S.campaign) => {
  if (!VAULT) return null;
  const box = VAULT.view(picked);
  box.hidden = !shelfOpen;
  return box;
};
// 확장 패널에서만 써요 (2026-12-16: 웹의 보관함은 "내 캠페인" 쪽이에요)
function toggleShelf() {
  const away = S.view !== 'input';                    // 결과·초안 화면에서 누르면 입력 화면으로 가서 펴요
  shelfOpen = away ? true : !shelfOpen;
  if (!away && !matchMedia(NARROW).matches && typeof Store === 'object') Store.set({ [SHELF_KEY]: shelfOpen }).catch(() => {});
  if (away) show('input');
  else {                                              // 눌러도 화면이 제자리에 있어요 (다시 그리면 맨 위로 가서)
    const y = window.scrollY;
    render();
    window.scrollTo(0, y);
  }
  const box = $('vault');
  if (shelfOpen && box) box.scrollIntoView({ block: 'nearest' });
  if ($('side-vault')) $('side-vault').focus({ preventScroll: true });
}
// 머리의 단추 (2026-12-07 카티 결정: 위쪽 탭과 왼쪽 메뉴를 없앴어요): 보관함 N개 · 내 말투 카드 N장 · 크롬 확장 프로그램(웹에서만. 예시 모드에는 받을 확장이 없어요).
// 좁은 화면에서는 짧은 이름만 보여요 (style.css의 .long).
function topButtons() {
  const nav = $('tabs');
  if (!nav) return;
  if (WEBUI) return WEBUI.nav(nav);
  const openVoice = () => {
    if (S.view !== 'input') show('input');
    const box = $('voice');
    if (!box) return;
    box.open = true;
    box.scrollIntoView({ block: 'start' });      // 편 칸이 화면보다 길어도 제목 줄이 띠 밑에 보여요 (2026-12-09. 가운데에 맞추면 제목 줄이 띠에 가렸어요)
    box.querySelector('summary').focus({ preventScroll: true });
  };
  const long = text => h('span', { class: 'long', text });
  const cards = VOICE ? VOICE.list().length : 0;
  // 캠페인 고르기 (2026-12-16 시안 08): 넣어 둔 캠페인을 열어요. 비어 있는 것을 고르면 새 캠페인이에요
  const camp = $('camp');
  if (camp && VAULT) {
    camp.replaceChildren(h('option', { value: '', text: '새 캠페인' }), ...VAULT.all().map(c => h('option', { value: c.id, text: c.name })));
    camp.value = S.campaign || '';
    camp.onchange = () => { const c = VAULT.get(camp.value); if (c) openSaved(c, true); else startNew(); };
  }
  nav.replaceChildren(...tidy([
    VAULT ? h('button', { type: 'button', class: 'top-btn', id: 'side-vault', 'aria-expanded': String(S.view === 'input' && shelfOpen), 'aria-controls': 'vault', onclick: toggleShelf },
      `내 캠페인 ${VAULT.all().length}개`) : null,
    VOICE ? h('button', { type: 'button', class: 'top-btn', id: 'top-voice', onclick: openVoice }, long('내 '), '말투', long(' 카드'), cards ? ` ${cards}장` : null) : null,
  ]));
}
// 고른 캠페인의 머리: 이름, 마감일과 주요 항목, 큰 D-day (다이어리 화면). 고른 캠페인이 없으면 없어요
function campHead() {
  const c = VAULT && S.campaign && VAULT.get(S.campaign);
  if (!c) return null;
  return h('div', { class: 'camp-head', id: 'camp-head' },
    h('div', { class: 'camp-top' }, h('p', { class: 'camp-name', text: c.name }), leftBadge(c.deadline)), industryRow('industry-change'), VAULT.facts(c), VAULT.toolButtons(c));
}
const leftBadge = day => {
  const left = Calendar.left(day);
  return left && h('p', { class: `dday${left.n < 0 ? ' late' : ''}`, id: 'dday' }, left.kids);
};
// 보관함의 캠페인을 지금 가이드로 올려요. 가이드를 다시 읽지 않아요 (AI를 다시 부르지 않아요)
// c를 열면 내 글 칸의 글이 바뀌거나 비워지는지 (아래 openSaved의 끝부분과 같은 조건)
function clearsPost(c) {
  const mine = S.campaign === c.id, res = c.check ? (mine && S.res) || checkKept(c) : null;
  return !!res && !!res.saved && (!!res.request || (!!S.campaign && !mine));
}
function openSaved(c, toDraft) {
  const was = S.campaign;
  Object.assign(S, { guide: c.guide, campaign: c.id, edits: clone(c.edits || {}), error: null, needRead: false,
    draftStale: false, fromDraft: null });
  // 다른 캠페인의 초안은 보여 주지 않고, 이 캠페인에 둔 마지막 초안과 적은 답을 다시 보여 줘요 (2026-12-06)
  if (typeof Draft === 'object') { Draft.forget(); Draft.restore(VAULT && VAULT.made(c.id), typeof c.words === 'string', c.clinic === true); }
  // 생성형 AI 금지 칸(ai_ban)이 없는 옛 저장 캠페인은 화면이 채우지 않아요 (2026-12-04). AI 초안·제목을 청할 때 서버가 가이드 글로 판단해요 (askAi)
  const doc = c.doc;
  GROUP.result = 'fix';
  // 마지막 점검 결과 (2026-12-18). 이 화면에서 방금 점검한 캠페인이면 글까지 있는 지금 결과를 그대로 써요
  const res = c.check ? (was === c.id && S.res) || checkKept(c) : null;
  Object.assign(S, { original: clone(doc), doc: withEdits(doc), dropped: [], readGuide: c.guide,
    aiState: c.full ? 'done' : 'failed', aiMsg: '',
    last: c.last || null, changed: null, judged: null, judging: false, judgeMsg: '', selected: null, photo: res && !res.saved ? S.photo : { state: 'idle' }, res, request: (res && res.request) || S.request, extra: { ...fresh(), mine: typeof c.words === 'string' ? c.words : '' }, tipsOpen: false,
    // 받아 둔 글 설계는 AI를 다시 부르지 않고 그대로 보여 줘요 (#162). 지금 서버와 판이 다른 옛 추천은 버리고 다시 받아요 (2026-12-11)
    reader: c.reader && c.reader.version === READER_VERSION ? { guide: c.guide, result: c.reader } : null });
  // 만든 초안이 있는 캠페인은 마지막에 보던 초안 화면으로 바로 열어요 (2026-12-06 카티 결정). 그 화면 맨 위의 "입력으로 돌아가기"로 처음 화면에 가요.
  // 보관함에서 눌러 열 때만이에요 (toDraft). 가이드를 읽어 보관함에 넣는 길(VAULT.save)은 하던 일이 있어서 처음 화면 그대로예요
  // 초안 없이 점검만 한 캠페인은 마지막 점검 결과를 열어요 (2026-12-18)
  if (res && res.saved && res.request) {              // "이 초안으로 점검"으로 온 글이면 고치던 글도 내 글 칸에 다시 넣어요
    // 점검한 뒤에 초안을 새로 만들었으면(old) 옛 초안의 글이에요. 새 초안에서 온 글로 보지 않아요 (2026-12-22: 새 초안의 목록이 붙고, 고치면 새 초안 옆에 옛 글을 뒀어요)
    const made = VAULT.made(c.id), edited = made && made.edited;
    Object.assign(S, { draft: edited || res.request.draft_text, base: null, pasted: null, pasteInfo: null, info: null, scenario: null, fromDraft: edited || !c.check.old ? c.id : null });
    S.extra.title = res.request.title || '';
    S.seen = null;                                     // 저장된 제목은 지금 쓰는 글에 적은 것이 아니에요
  } else if (res && res.saved && was && was !== c.id) {      // 글 없이 둔 결과예요. 앞 캠페인의 글이 내 글 칸에 남아 이 캠페인으로 점검되지 않게 비워요
    Object.assign(S, { draft: '', base: null, pasted: null, pasteInfo: null, info: null, scenario: null });
  }
  if (toDraft && typeof Draft === 'object' && Draft.has()) show('draft', 'draft-page-title');
  else if (toDraft && res) show('result', 'summary');
  else show('input', WEBUI ? 'guide' : 'choose-check');
  if (doc && doc.version === '0.4') renewSaved(c.id, doc);
}
// 최대를 읽지 못하던 때 저장한 조건 목록 (2026-12-29): 가이드를 다시 읽지 않고 서버의 코드로만 바로잡아요. 못 받으면 그대로 둬요 (점검·초안 때 서버가 다시 바로잡아요)
async function renewSaved(id, was) {
  let now;
  try { now = await Api.conditions(was); } catch { return; }
  const kept = now && VAULT.get(id);
  if (!kept || JSON.stringify(kept.doc) !== JSON.stringify(was)) return;      // 그새 지웠거나 다시 분석했어요
  const moved = new Map(now.conditions.filter((c, i) => JSON.stringify(c) !== JSON.stringify(was.conditions[i])).map(c => [c.id, c.label]));
  // 지난 점검 결과에서 숫자가 바뀐 항목은 옛 숫자로 본 것이라 다시 점검하라고 해요
  const refit = result => ({ ...result, results: result.results.map(r => (moved.has(r.condition_id)
    ? { ...r, label: moved.get(r.condition_id), status: 'hold', group: 'look', note: '가이드의 숫자를 다시 읽었어요. 다시 점검해 주세요', draft_spans: [] } : r)) });
  const checked = moved.size && kept.check && kept.check.result && Array.isArray(kept.check.result.results);
  await VAULT.edit(id, { doc: now, ...(checked ? { check: { ...kept.check, result: refit(kept.check.result) } } : {}) });
  if (S.campaign !== id || !S.original || S.original.version !== '0.4') return;
  Object.assign(S, { original: clone(now), doc: withEdits(now) });
  if (S.res && moved.size) S.res = { ...S.res, doc: S.doc, result: refit(S.res.result) };
  if (moved.size) render();
}
// 지운 캠페인이 지금 올려 둔 것이면 처음 화면을 비워요
function forgetSaved(id) {
  if (S.campaign === id && typeof Draft === 'object') Draft.forget();      // 그 캠페인의 초안과 메모도 화면에서 지워요
  if (S.campaign === id) Object.assign(S, { guide: '', campaign: null, doc: null, original: null, readGuide: null, res: null, last: null,
    changed: null, judged: null, edits: {}, gone: new Set(), aiState: 'idle', aiMsg: '', draftStale: false, reader: null, fromDraft: null });
  show('input', WEBUI && S.pane === 'list' ? 'vault' : 'page-title');      // 내 캠페인에서 지우면 그 목록에 그대로 있어요
}

// 아래 막대의 높이를 재서 CSS에 알려요 (--bar-h): 따라오는 결과 칸의 높이와, 자리로 갈 때 멈추는 여백이 이 값을 써요. 막대가 없으면 0이에요
const barSize = typeof ResizeObserver === 'function' ? new ResizeObserver(list => {
  document.documentElement.style.setProperty('--bar-h', `${Math.ceil(list[list.length - 1].target.offsetHeight)}px`);
}) : null;
function watchBar() {
  const bar = document.querySelector('#main .bar');
  if (barSize) barSize.disconnect();
  document.documentElement.style.setProperty('--bar-h', `${bar ? bar.offsetHeight : 0}px`);
  if (bar && barSize) barSize.observe(bar);
}
// 웹의 붙박이 머리 띠(.top) 높이도 재서 알려요 (--top-h, 2026-12-09): 따라오는 결과 칸·보관함과 자리로 갈 때 멈추는 여백이 띠 밑에서 시작해요.
// 띠가 붙어 있지 않으면(확장 패널) 0이라 그대로예요
const topBand = document.querySelector('.top');
const topSize = () => document.documentElement.style.setProperty('--top-h',
  `${topBand && getComputedStyle(topBand).position === 'sticky' ? Math.ceil(topBand.offsetHeight) : 0}px`);
topSize();
if (topBand && typeof ResizeObserver === 'function') new ResizeObserver(topSize).observe(topBand);
function render() {
  const mode = $('mode');
  mode.hidden = !Api.mock;
  mode.textContent = '체험용 예시예요.';
  topButtons();
  const view = { input: viewInput, busy: viewBusy, result: viewResult, draft: viewDraft }[S.view];
  // 늦게 온 응답(보관함 읽기)으로 다시 그려도 초점을 잃지 않게, 같은 id의 새 칸으로 돌려줘요
  const had = document.activeElement && $('main').contains(document.activeElement) ? document.activeElement.id : '';
  $('main').replaceChildren(...tidy(view()));
  sweepLoads();
  if (had && document.activeElement === document.body && $(had)) $(had).focus({ preventScroll: true });
  document.body.dataset.view = S.view;
  if (WEBUI) document.body.dataset.pane = S.pane;
  watchBar();
  mark();
}

function show(view, focusId) {
  S.view = view;
  if (view === 'input' && WEBUI) S.pane = WEBUI.paneOf(focusId);
  render();
  const target = focusId && $(focusId);
  if (target) target.focus({ preventScroll: true });
  // 처음 화면의 칸 오류는 그 칸으로, 나머지(점검 중, 결과)는 맨 위로 가요. 머리의 이름이 보이게요
  if (target && view === 'input' && focusId !== 'page-title' && !WEBUI) target.scrollIntoView({ block: 'center' });
  else window.scrollTo(0, 0);
}

// ── 새로 고침과 뒤로 가기 (2026-12-30) ─────────────────────────────────────
// 화면이 바뀔 때마다 브라우저의 방문 기록(history.state)에 화면 이름과 캠페인 번호만 적어요. 주소는 바꾸지 않아서 가이드나 캠페인 이름이 주소에 남지 않아요.
// 새로 고치면 그 번호로 캠페인을 다시 열고, 웹에서 뒤로 가면 앞 화면을 다시 그려요. 확장 패널은 뒤로 가기가 없어서 새로 고칠 때만 써요
const PANE_AT = { list: 'vault', guide: 'page-title', post: 'draft', voice: 'voice' };
let moving = true;                      // 다시 여는 동안에는 적지 않아요. 보관함을 읽은 뒤(맨 아래)에 풀려요
const placeNow = () => {
  const pane = S.view === 'input' ? S.pane : '', open = !['list', 'voice'].includes(pane);      // 목록과 말투 카드는 고른 캠페인과 상관없는 화면이에요
  return { view: S.view, pane, id: (open && S.campaign) || '', held: (open && !S.campaign && VAULT.held()) || '' };
};
function mark() {
  if (moving || !VAULT || S.view === 'busy' || (WEBUI && $('shell').hidden)) return;
  const was = (history.state || {}).place, now = placeNow();
  if (JSON.stringify(was) === JSON.stringify(now)) return;
  const same = !!was && was.view === now.view && was.pane === now.pane && !was.id;      // 보던 화면에서 캠페인 번호만 생긴 것
  history[!WEBUI || same ? 'replaceState' : 'pushState']({ place: now }, '');
}
// 적어 둔 화면으로 가요. 없으면 웹의 첫 화면이에요
async function goTo(to) {
  if (WEBUI && !to) { $('landing-top').hidden = false; $('shell').hidden = true; return; }
  const c = to.id && VAULT.get(to.id), other = c ? S.campaign !== c.id : !to.id && !!S.campaign && ['guide', 'post'].includes(to.pane);
  if (other && (!c || clearsPost(c)) && postUnsaved() && !await mayLeave()) { history.pushState({ place: placeNow() }, ''); return; }
  moving = true;
  try {
    if (WEBUI) openShell();
    if (to.id && !c) show('input', 'vault');             // 그새 지운 캠페인이에요
    else {
      if (c && other) openSaved(c);
      if (!c && other) resetComposer();
      if (!c && !S.guide.trim()) S.guide = VAULT.refill(to.held);
      const view = (to.view === 'draft' && !Draft.has()) || (to.view === 'result' && !S.res) ? 'input' : to.view;
      if (view !== 'input') show(view, view === 'draft' ? 'draft-page-title' : 'summary');
      else show('input', WEBUI ? PANE_AT[to.pane] || 'vault' : c ? 'choose-check' : null);
    }
  } finally { moving = false; }
  history.replaceState({ place: placeNow() }, '');
}
if (WEBUI) addEventListener('popstate', e => {
  const to = (e.state || {}).place;
  if (!to && $('shell').hidden) return;                 // 첫 화면 안의 # 링크
  for (const d of document.querySelectorAll('dialog.modal')) d.close();
  goTo(to);
});
// 직접 붙여 넣은 원고는 저장하지 않아요. 그래서 원고가 사라지는 길(새로 고침, 닫기, 새 캠페인, 다른 캠페인의 결과 열기)에서 한 번 물어요 (2026-12-30).
// 초안에서 온 글은 캠페인에 있어서 묻지 않아요. 확장은 글쓰기 화면의 글을 읽은 것이라 사라지지 않아요
const postUnsaved = () => !SOURCE && !!S.draft.trim() && !(S.fromDraft && S.fromDraft === S.campaign)
  && !(S.res && S.res.saved && S.res.request && S.res.request.draft_text === S.draft);
const mayLeave = () => {
  const answer = modal({ id: 'leave-post', title: '붙여 넣은 글이 사라져요', lines: ['내 글은 저장하지 않아요. 필요하면 먼저 복사해 주세요.'], cancel: '계속 쓰기', ok: { label: '나가기', id: 'leave-post-ok' } });
  $('leave-post-cancel').focus();                       // Enter를 잘못 눌러도 글이 남게
  return answer;
};
addEventListener('beforeunload', e => { if (postUnsaved()) e.preventDefault(); });

// html을 주면 글자와 서식을 같이 복사해요 (2027-01-01 카티 결정). 붙여 넣는 곳이 서식을 못 받으면 글자만 들어가고, 서식 복사가 안 되는 브라우저면 글자만 복사해요
function copyBoth(text, html) {
  let put = false;
  const fill = e => {
    e.preventDefault();
    e.clipboardData.setData('text/plain', /^Win/.test(navigator.platform) ? text.replace(/\n/g, '\r\n') : text);      // writeText가 윈도에서 넣는 줄바꿈과 같게
    e.clipboardData.setData('text/html', html);
    put = true;
  };
  document.addEventListener('copy', fill, { once: true });
  const ok = document.execCommand('copy');
  document.removeEventListener('copy', fill);
  return ok && put;
}

async function copyText(text, btn, done, html = '') {
  let ok = true;
  if (!html || !copyBoth(text, html)) try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = h('textarea', { class: 'offscreen' });
    ta.value = text;
    document.body.append(ta);
    ta.select();
    ok = document.execCommand('copy');
    ta.remove();
  }
  const old = btn.textContent;
  btn.textContent = ok ? done : '복사하지 못했어요';
  setTimeout(() => { btn.textContent = old; }, 1800);
}

// ── 처음 화면: 가이드, 원고, 점검하기 ─────────────────────────────────────

// 원고 칸 아래 한 줄: 무엇을 읽었는지
function readLine() {
  if (!S.draft.trim()) return '';
  if (S.base && S.draft !== S.pasted) return '글을 고쳤어요. 사진과 지도까지 점검하려면 에디터에서 다시 붙여 넣어 주세요.';
  if (!S.base) return '';
  const b = S.base;
  if (b.input_mode === 'text') return '글자만 읽었어요.';
  const cards = cardsLine(S.pasteInfo), gif = S.pasteInfo && S.pasteInfo.gifCount;
  return [`사진 ${b.photo_count}장${gif ? ` (GIF ${gif}개 포함)` : ''}`, b.banner_count ? `체험단 배너 ${b.banner_count}개` : '', `동영상 ${b.video_count}개`,
    `지도 ${b.has_map ? '있음' : '없음'}`, cards].filter(Boolean).join(' · ');
}

// "링크 카드 N개 (도메인)": 링크 카드는 사진 수에 넣지 않고 따로 보여요
const cardsLine = info => info && info.cardCount
  ? `링크 카드 ${info.cardCount}개${info.cardHosts.length ? ` (${info.cardHosts.join(', ')})` : ''}` : '';
// 결과 화면 한 줄: GIF 수(사진 수에 넣었어요)와 링크 카드
const pasteLine = info => [info && info.gifCount ? `GIF ${info.gifCount}개 (사진 수에 포함)` : '', cardsLine(info)].filter(Boolean).join(' · ');

function fieldError(id) {
  return S.error && S.error.where === id ? S.error.text : '';
}

// 입력 화면 아래 막대의 두 단추 (2026-12-07 카티 결정. 12/6에는 "점검하기"를 누르면 "무엇을 할까요?" 창이 떴어요).
// 웹: 내 글이 없으면 점검 단추는 꺼지고 까닭을 한 줄 보여 줘요 (초점은 받아요. 확인 창이 닫히면 이 단추로 돌아와요).
// 확장: 누를 때만 글을 읽어서 미리 끌 수 없어요. 누른 뒤 못 읽으면 단추 아래에 까닭을 적어요
const NO_POST = '내 글이 없어서 점검은 할 수 없어요. 글을 넣으면 켜져요.';
const CHECK_WHY = '내 글이 가이드 항목을 지켰는지 봐요.', DRAFT_WHY = '가이드에 맞춘 초안을 AI로 만들어요.';
const checkOff = () => (SOURCE ? S.chooseWhy || '' : S.draft.trim() ? '' : NO_POST);
// 내 글 칸을 고칠 때마다 점검 단추와 까닭 줄을 맞춰요 (화면을 다시 그리지 않아요)
function syncChoose() {
  const btn = $('choose-check'), line = $('choose-check-why');
  if (!btn || !line) return;
  const why = checkOff();
  if (why && !SOURCE) btn.setAttribute('aria-disabled', 'true'); else btn.removeAttribute('aria-disabled');
  line.textContent = why || (WEBUI ? '' : CHECK_WHY);
  line.classList.toggle('why-on', !!why);
}
// "검색어 바꾸기" (2026-12-15 카티 결정): 이름·검색어 창을 지난 캠페인에서만 "초안 만들기" 옆에 있어요. 같은 창을 열기만 하고, 바꾼 검색어는 다음 초안부터 써요
const wordsLink = (cls = 'link words-change') => (VAULT && typeof Draft === 'object' && draftReady() && Draft.worded()
  ? button('검색어 바꾸기', cls, () => Draft.askName(confirmAt, 'words-change', true), { id: 'words-change' }) : null);
// 웹 (2026-12-16 시안): 가이드 쪽에는 "초안 만들기", 글 쪽에는 "점검하기"가 있어요. 두 단추를 모두 그려 두고 쪽에 맞는 것만 보여요
const checkedNow = () => !!S.res && S.readGuide === currentGuide();
const postBacks = () => backs(checkedNow() ? '결과로 돌아가기' : '가이드로 돌아가기', 'post-back',
  () => { S.error = null; if (checkedNow()) show('result', 'summary'); else show('input', 'guide'); });
function webBar() {
  const why = checkOff(), again = checkedNow();
  const side = (pane, ...kids) => h('div', { class: 'd-in', hidden: S.pane !== pane }, kids);
  const act = (id, label, what, off = false) => h('button', { type: 'button', class: 'd-btn d-pri d-main-act', id, 'aria-describedby': `${id}-why`, 'aria-disabled': off ? 'true' : null, onclick: () => choose(what) }, label);
  return h('div', { class: 'bar d-foot choose-bar', id: 'choose-bar', hidden: !['guide', 'post'].includes(S.pane) },
    side('guide', h('span'), h('div', { class: 'd-acts' }, WEBUI.draftWhy(), wordsLink(), act('choose-draft', '초안 만들기', 'draft', !analyzed()))),
    side('post', postBacks()[1],
      h('div', { class: 'd-acts' }, h('span', { class: `d-meta d-why${why ? ' why-on' : ''}`, id: 'choose-check-why', 'aria-live': 'polite', text: why }), act('choose-check', again ? '다시 점검하기' : '점검하기', 'check', !!why))));
}
function chooseBar(...more) {
  if (WEBUI) return webBar();
  const why = checkOff();
  const one = (id, label, cls, what, help, off = false) => h('div', { class: 'choose-one' },
    h('button', { type: 'button', class: cls, id, 'aria-describedby': `${id}-why`, 'aria-disabled': off ? 'true' : null, onclick: () => choose(what) }, label),
    h('p', { class: `hint choose-why${help === why ? ' why-on' : ''}`, id: `${id}-why`, 'aria-live': 'polite', text: help }));
  // 좁은 화면에서는 "점검하기"만 보여요 (style.css의 .long)
  return h('div', { class: 'bar choose-bar', id: 'choose-bar' },
    one('choose-check', [h('span', { class: 'long', text: '가이드 지켰는지 ' }), '점검하기'], 'primary', 'check', why || CHECK_WHY, !!why && !SOURCE),
    one('choose-draft', '초안 만들기', 'quiet', 'draft', DRAFT_WHY), wordsLink(),
    more);
}
// 칸에 글 넣기 (2026-12-22 카티 결정): 브라우저의 넣기로 넣어서 Ctrl+Z 한 번에 돌아와요 (value를 바꾸면 되돌릴 기록이 지워져요).
// 줄마다 나는 input은 막아요. 다 넣은 뒤 부른 쪽이 told로 한 번만 알려요 (긴 글에서 줄마다 다시 그리면 몇 초씩 걸려요)
function putText(box, text, from, to) {
  const { value } = box, want = value.slice(0, from) + text + value.slice(to), hush = e => e.stopImmediatePropagation();
  // 크롬은 칸이 한순간이라도 비면 Ctrl+Y에서 첫 줄을 잃어요. 글 끝까지 바꿀 때는 마지막 낱말을 남기고 넣은 뒤 이어서 지워요 (Ctrl+Z는 그대로 한 번이에요)
  // 마지막 낱말은 뒤에서부터 찾아요. 300자가 넘으면 한 자씩 지우는 데 오래 걸려서 남기지 않아요 (Ctrl+Z는 되고 Ctrl+Y만 틀릴 수 있어요)
  const blank = i => /\s/.test(value[i - 1]);
  let cut = to;
  if (to === value.length) {
    while (cut > from && blank(cut)) cut--;
    while (cut > from && !blank(cut)) cut--;
    if (to - cut > 300) cut = to;
  }
  box.focus({ preventScroll: true });
  box.setSelectionRange(from, cut);
  addEventListener('input', hush, true);
  try {
    if (document.execCommand('insertText', false, text)) for (let i = cut; i < to && box.value.length > want.length; i++) document.execCommand('forwardDelete');
  } finally { removeEventListener('input', hush, true); }
  if (box.value === want) return;
  box.value = want;                                     // 못 넣는 브라우저에서도 글은 들어가요 (그때는 되돌리기만 안 돼요)
  box.setSelectionRange(from + text.length, from + text.length);
}
const told = box => box.dispatchEvent(new Event('input', { bubbles: true }));
const oneLine = text => text.replace(/[\r\n]+/g, ' ');

function viewInput() {
  const guide = h('textarea', { id: 'guide', class: WEBUI ? 'd-gtext' : 'paper-input', spellcheck: 'false', 'aria-describedby': 'guide-err',
    'aria-invalid': fieldError('guide') ? 'true' : null,
    placeholder: WEBUI ? null : '캠페인 페이지의 가이드를 처음부터 끝까지 복사해서 붙여 넣으세요.' });
  guide.value = S.guide;
  guide.readOnly = WEBUI ? VAULT.reading() : false;      // 분석하는 동안에는 보낸 가이드를 그대로 둬요
  guide.addEventListener('input', () => {              // 새 가이드는 형식을 다시 알아봐요. 보관함에서 고른 가이드를 고치면 새 캠페인이에요
    S.guide = guide.value;
    S.fromDraft = null;
    const was = !!S.campaign;
    S.campaign = null;
    if (WEBUI) {
      if (!draftReady() && typeof Draft === 'object' && Draft.has()) S.draftStale = true;
      WEBUI.guideChanged(was);
    } else if (was) { $('vault').replaceWith(shelfBox(null)); $('vault-picked').replaceWith(VAULT.saveRow(null)); }
    else if (VAULT) VAULT.guessDay();
    if ($('words-change') && !draftReady()) $('words-change').remove();
    if ($('draft-open') && !draftReady()) { S.draftStale = true; $('draft-open').replaceWith(staleLine()); }
  });

  const draft = h('textarea', { id: 'draft', class: WEBUI ? null : 'paper-input', spellcheck: 'false', 'aria-describedby': 'draft-read draft-err',
    'aria-invalid': fieldError('draft') ? 'true' : null,
    placeholder: WEBUI ? ' ' : '블로그 에디터에서 본문을 모두 선택(Ctrl+A)해 복사한 뒤 붙여 넣으세요.' });      // 웹은 빈칸일 때 안내 그림을 보여 줘요 (design.css의 .d-zone)
  draft.value = S.draft;
  const read = h('p', { class: 'read-line', id: 'draft-read', role: 'status', text: readLine() });
  const draftErr = h('p', { class: 'field-err', id: 'draft-err', role: 'alert', text: fieldError('draft') });
  // 글 전체를 바꾼 붙여 넣기마다 바꾸기 전과 뒤의 글, 글에서 읽은 것(사진 수, 소제목 등), 제목. 되돌리면 글과 같이 돌아가요 (앞 글의 사진 수로 점검하지 않게)
  const swaps = [];
  let swapped = 0;                                      // 지금 글에 들어 있는 바꾸기의 수 (Ctrl+Z로 줄고 Ctrl+Y로 늘어요)
  const stand = () => ({ text: draft.value, title: S.extra.title, read: { base: S.base, pasteInfo: S.pasteInfo, pasted: S.pasted, scenario: S.scenario, fromDraft: S.fromDraft } });
  const swapBack = undo => {
    const one = swaps[undo ? swapped - 1 : swapped];
    if (!one) return;
    const [from, to] = undo ? [one.after, one.before] : [one.before, one.after];
    if (draft.value !== to.text) return;                 // 친 글자를 되돌린 거예요
    swapped += undo ? -1 : 1;
    Object.assign(S, to.read);
    if (S.extra.title === from.title) setTitle(to.title);      // 그 뒤에 블로거가 고친 제목은 그대로 둬요
  };
  draft.addEventListener('paste', e => {
    e.preventDefault();                                 // 붙여 넣은 서식을 화면에 넣지 않고 분석만 해요
    const plain = e.clipboardData.getData('text/plain'), got = Reader.fromPaste(e.clipboardData.getData('text/html'), plain);
    const { value, selectionStart: from, selectionEnd: to } = draft;
    // 초안을 고치는 중이면 그 자리에 글자만 넣어요. 빈칸이거나 전체를 골랐으면 아래처럼 전체를 바꿔요
    if (fromDraftNow() && (value.slice(0, from) + value.slice(to)).trim()) {
      const text = zw(plain).replace(/\r\n?/g, '\n') || (got.request ? got.request.draft_text : '');
      draftErr.textContent = text ? '' : got.error;
      if (text) { putText(draft, text, from, to); told(draft); }
      return;
    }
    if (got.error) { draftErr.textContent = got.error; return; }
    const before = stand();
    putText(draft, got.request.draft_text, 0, value.length);      // 읽은 본문 글자만 칸에 보여 줘요
    Object.assign(S, { base: got.request, pasteInfo: got.info, scenario: null, pasted: draft.value, fromDraft: null });
    // 보기 화면 복사는 제목을 찾아 채워요. 블로거가 먼저 적은 제목이 있으면 그대로 둬요
    if (got.request.title && !S.extra.title.trim()) setTitle(got.request.title);
    swaps.splice(swapped, Infinity, { before, after: stand() });
    swapped += 1;
    draftErr.textContent = '';
    told(draft);
  });
  draft.addEventListener('input', e => {
    if (e.inputType === 'historyUndo' || e.inputType === 'historyRedo') swapBack(e.inputType === 'historyUndo');
    S.draft = draft.value;
    read.textContent = readLine();
    syncChoose();
    liveCount();
  });
  // 코드 점검 요약 한 줄 (2026-12-11 카티 결정. 웹만: 확장에는 내 글 칸이 없어요). 자리만 잡고 꾸미기는 리릭님 몫이에요
  liveBox = SOURCE ? null : h('p', { class: 'hint draft-live', id: 'draft-live', role: 'status' });
  if (S.fromDraft) liveCount();
  // 제목 한 줄 (필수 아님). 글쓰기 화면 복사에는 제목이 오지 않아서 따로 받아요. 결과 화면의 "블로그 글 제목"과 같은 값이에요
  // 웹은 긴 제목이 다음 줄로 이어져 다 보여요 (2026-12-22 카티 결정). 칸의 높이는 뒤에 깐 같은 글(design.css의 .d-tbox::after)이 잡아요
  const title = h(WEBUI ? 'textarea' : 'input', { type: WEBUI ? null : 'text', rows: WEBUI ? 1 : null, id: 'post-title', class: WEBUI ? 'd-ptitle' : 'title-input', autocomplete: 'off', 'aria-describedby': WEBUI ? null : 'post-title-help',
    placeholder: WEBUI ? '제목을 붙여 넣어 주세요' : '블로그 글 제목 (없어도 돼요)' });
  const titleBox = WEBUI ? h('div', { class: 'd-tbox' }, title) : title;
  const titleSeen = () => { S.extra.title = oneLine(title.value); titleBox.dataset.v = title.value || title.placeholder; };
  const setTitle = text => { title.value = text; titleSeen(); };
  setTitle(S.extra.title);
  title.addEventListener('input', titleSeen);
  if (WEBUI) {                                           // 제목에는 줄바꿈이 들어가지 않아요
    title.addEventListener('beforeinput', e => { if (['insertLineBreak', 'insertParagraph'].includes(e.inputType)) e.preventDefault(); });
    title.addEventListener('paste', e => {
      const text = e.clipboardData.getData('text/plain');
      if (!/[\r\n]/.test(text)) return;
      e.preventDefault();
      putText(title, oneLine(text.trim()), title.selectionStart, title.selectionEnd);
      told(title);
    });
  }
  const titleField = h('div', { class: 'title-field' },
    h('label', { class: 'title-label', for: 'post-title', text: '제목' }), titleBox,
    h('p', { class: 'hint', id: 'post-title-help', text: '복사할 때 제목은 안 따라와요. 적으면 같이 봐요.' }));

  const sheet = (id, title, input, ...after) => h('section', { class: 'sheet input-sheet', 'aria-labelledby': `${id}-label` },
    h('label', { class: 'sheet-label', id: `${id}-label`, for: id, text: title }),
    input, after);

  // 칸 위: "만든 초안 보기". 점검하기 아래: 쌓인 말투 카드(접힘). 웹의 새 틀과 아래의 다이어리 화면이 같은 것을 써요. 경험 메모는 초안 아래에서만 받아요 (2026-12-06).
  // 초안은 초안 결과 화면에 있어요 (2026-12-05). 여기는 그 화면으로 가는 단추만 둬요. 가이드를 고쳤으면 그 자리에 "가이드가 바뀌었어요" 한 줄을 둬요
  const draftBox = typeof Draft === 'object' && VAULT && draftReady() && Draft.has()
    ? button('만든 초안 보기', 'quiet', () => show('draft', 'draft-page-title'), { id: 'draft-open' })
    : (S.draftStale && S.guide.trim() ? staleLine() : null);
  // 웹: 새 틀이 자리를 잡아요 (같은 칸과 조각을 넘겨요). 아래는 확장 패널의 화면이에요
  if (WEBUI) return [WEBUI.input({ back: postBacks()[0], guide, draft, read, draftErr, live: liveBox, warn: banTop(), title: titleBox, onboard: onboard(), voice: VOICE && VOICE.view() }), chooseBar()];

  // 다이어리 화면: 왼쪽은 캠페인 인덱스 탭(보관함), 오른쪽은 종이 한 장 (2026-11-29 시안 나)
  const page = [
    h('div', { class: 'intro' },
      h('h1', { id: 'page-title', tabindex: '-1', text: '올리기 전에 가이드와 맞춰 봐요' }),
      SOURCE ? null : h('p', { class: 'lead', text: '가이드만 넣으면 초안을, 내 글도 넣으면 점검을 받아요.' })),
    S.error && S.error.where === 'top' ? h('p', { class: 'form-error', id: 'form-error', role: 'alert', tabindex: '-1', text: S.error.text }) : null,
    onboard(),
    campHead(),
    draftBox,                                          // "만든 초안 보기"는 칸 위에 둬요 (2026-12-06: 캠페인을 다시 열면 바로 보이게)
    h('div', { class: 'desk' },
      sheet('guide', '가이드', guide,
        h('p', { class: 'field-err', id: 'guide-err', role: 'alert', text: fieldError('guide') }),
        VAULT && VAULT.saveRow(S.campaign)),
      SOURCE ? h('section', { class: 'sheet input-sheet', 'aria-labelledby': 'draft-label' },
        h('p', { class: 'sheet-label', id: 'draft-label', text: '내 글' }),
        h('p', { class: 'sheet-help', id: 'draft-help', text: '"점검하기"나 "초안 만들기"를 누르면 지금 쓰는 글을 읽어요. 누를 때만 읽고, 저장하지 않아요.' }), draftErr)
        : sheet('draft', '내 글', [titleField, draft], read, draftErr)),
    // 쌓인 말투 카드는 칸 아래에 둬요
    VOICE && VOICE.view(),
    // 사용 가이드를 가려서 다시 보기 단추도 가려요 (12/5 카티 결정)
    !ONBOARD_HIDDEN && S.onboarded && button('사용 가이드', 'link', () => { S.onboarded = false; render(); $('onboard').scrollIntoView(); }, { id: 'onboard-open' }),
  ];
  // 두 단추는 종이 밖, 화면 아래에 붙어 있어요 (2026-12-07)
  return VAULT ? [shelfBox(), h('div', { class: 'page', id: 'page' }, page), chooseBar()] : [page, chooseBar()];
}

// ── 점검 중 ──────────────────────────────────────────────────────────────

function viewBusy() {
  // 코드가 읽는 단계라 금방 끝나요. 가이드의 나머지는 결과 화면에서 읽어요
  return h('section', { class: 'busy', id: 'busy', role: 'status', 'aria-live': 'polite' },
    loadNode('busy', { id: 'busy-title', title: '글을 확인하고 있어요', tag: 'h1', every: 1500, steps: ['가이드 읽기', '내 글 세기', '가이드와 맞춰 보기'] }));
}

function fail(text, where = 'top') {
  S.error = { text, where };
  show('input', where === 'top' ? 'form-error' : where);
}

function draftRequest() {
  if (S.base && S.draft === S.pasted) return clone(S.base);
  return Reader.fromPaste('', S.draft);                 // 손으로 쓰거나 고친 글: 글자만으로 읽어요
}

// 넣어 둔 캠페인의 가이드를 다시 붙여 넣어 점검해도, 블로거가 고른 업종과 키워드는 그대로 둬요
const keptEdits = guide => clone(((VAULT && VAULT.all().find(c => c.guide === guide)) || {}).edits || {});
async function start() {
  S.error = null;
  needsOpen = false;
  GROUP.result = 'fix';                               // 새로 점검하면 고칠 것부터 보여요
  const guide = S.guide.replace(/\r\n?/g, '\n');
  if (!guide.trim()) return fail('가이드를 붙여 넣어 주세요.', 'guide');
  if (guide.length > MAX_GUIDE) return fail(`가이드가 너무 길어요. ${MAX_GUIDE.toLocaleString()}자까지 점검할 수 있어요.`, 'guide');
  if (!S.draft.trim()) return fail('내 글을 붙여 넣어 주세요.', 'draft');
  if (Array.from(S.draft).length > MAX_DRAFT) return fail(`글이 너무 길어요. ${MAX_DRAFT.toLocaleString()}자까지 점검할 수 있어요.`, 'draft');
  const base = draftRequest();
  if (base.error) return fail(base.error, 'draft');
  S.info = S.base && S.draft === S.pasted ? S.pasteInfo : null;
  if (S.doc && S.readGuide === guide) {
    // 가이드가 그대로면(원고만 고쳐서 다시 점검) 조건을 다시 뽑지 않아요. AI를 다시 부르지 않고,
    // 결과 화면에서 적은 값(제목, 사진 수, 자율 키워드, 고친 조건)과 뺀 조건도 그대로 둬요
    S.request = base.request || base;
    await check();
    if (S.aiState === 'failed') readRest();           // 지난번에 나머지를 못 읽었으면 다시 읽어요
    else if (S.aiState === 'done') autoReader();      // 글 설계를 못 받아 둔 가이드면 다시 받아요 (받아 뒀으면 부르지 않아요)
    return;
  }
  if (VAULT) VAULT.hold();                             // 캠페인이 되기 전에 새로 고쳐도 가이드가 남게 잠깐 둬요
  S.busy = 'check';
  show('busy', 'busy-title');
  const t0 = performance.now();                         // 걸린 시간: 누른 때부터 (숫자만 서버 기록으로)
  let got;
  try {
    got = await Api.extract(guide, { ai: false });     // 1단계: 코드가 고정 칸에서 읽은 조건만
  } catch (why) {
    return fail(`${why.message}`);
  }
  if (!got) return fail('체험용 예시에서는 예시 가이드만 점검할 수 있어요.');
  if (typeof Draft === 'object') {
    Draft.forget();         // 다른 가이드의 초안을 보여 주지 않아요
    if (VAULT && VAULT.all().some(c => c.guide === currentGuide() && c.clinic === true)) Draft.restore(null, false, true);      // 같은 캠페인을 다시 붙여 넣으면 병원 안내를 또 묻지 않아요
  }
  Object.assign(S, { doc: got.doc, original: clone(got.doc), dropped: got.dropped,
    scenario: got.scenario || S.scenario, extra: { ...fresh(), title: S.extra.title, photo: WEBUI ? S.extra.photo : null }, last: null, changed: null, judged: null,
    request: base.request || base, readGuide: guide, draftStale: false, aiState: 'reading', aiMsg: '', edits: keptEdits(guide), tipsOpen: false });
  S.doc = withEdits(got.doc);
  await check();
  readRest({ t0, first: Math.round(performance.now() - t0) });   // 2단계: 가이드의 나머지는 AI가 읽고, 오면 이어 붙여요
}

// 확장: 누른 지금, 편집 중인 글을 읽어요 (제목·아래 태그도 함께). 아래 막대의 두 단추와 결과의 "다시 점검"을 누를 때만 불러요.
// 못 읽으면 까닭을 돌려주고, 지난번에 읽은 글은 비워요 (지금 쓰는 글만 써요)
async function readPost() {
  const got = await SOURCE();
  const paste = got.error ? got : Reader.fromPaste(got.html, '');
  if (paste.error) {
    Object.assign(S, { base: null, pasteInfo: null, draft: '', pasted: '' });
    return got.error || '글쓰기 화면에 쓴 글이 없어요. 글을 쓴 뒤 다시 눌러 주세요.';
  }
  Object.assign(S, { base: paste.request, pasteInfo: paste.info, scenario: null, draft: paste.request.draft_text, pasted: paste.request.draft_text });
  // 블로거가 결과 화면에서 적은 값(제목, 태그, 동영상 수, 지도)은 그 글에서만 남겨요 (2027-01-01 카티 결정). 같은 글인지는 메모리의 지문으로만 견주고 저장하지 않아요
  const same = !!S.seen && Style.overlap(S.seen.print, S.draft) >= Style.NEAR, read = got.title || paste.request.title || '';
  const typed = same && S.extra.title !== S.seen.title ? S.extra.title : '';      // 앞에서 읽은 제목이면 적은 것이 아니에요
  if (!same) S.extra = { ...fresh(), mine: S.extra.mine };
  S.extra.title = read || typed;
  S.seen = { print: Style.sketch(S.draft), title: read };
  if (got.tags) S.extra.tags = got.tags.join(', ');
  else S.base.tag_area = null;                        // 발행 창의 태그 칸은 읽지 못했다고 알려요 (빠졌다고 하지 않게)
  return '';
}

// 아래 막대의 두 단추 (2026-12-07 카티 결정: 고르는 창을 없앴어요). 가이드는 꼭 있어야 해요.
// 확장에서는 어느 단추든 누른 그때 편집 중인 글을 읽어요 (초안을 고르면 그 글로 말투 카드만 쌓아요. 못 읽어도 초안은 만들어요).
// 누른 뒤의 확인은 창으로 하나씩 물어요: 점검은 세부 항목 점검 동의, 초안은 질문 창(Draft.questions)
async function choose(what) {
  S.error = null;
  if (WEBUI && what === 'draft') return makeDraft();      // 웹: 분석이 끝난 가이드로만 만들어요 (못 끝났으면 makeDraft가 알려요)
  if (!S.guide.trim()) return fail('가이드를 붙여 넣어 주세요.', 'guide');
  if (S.guide.replace(/\r\n?/g, '\n').length > MAX_GUIDE) return fail(`가이드가 너무 길어요. ${MAX_GUIDE.toLocaleString()}자까지 점검할 수 있어요.`, 'guide');
  S.chooseWhy = SOURCE ? await readPost() : S.draft.trim() ? '' : NO_POST;
  if (what === 'draft') {
    if (SOURCE) S.chooseWhy = '';                       // 초안은 내 글이 없어도 만들어요. 점검 단추 아래에 까닭을 남기지 않아요
    syncChoose();
    return makeDraft();
  }
  syncChoose();
  if (S.chooseWhy) return $('choose-check') && $('choose-check').focus();      // 까닭은 단추 아래 한 줄에 있어요
  return askCheck();
}
// 점검 결과·초안 결과 화면 맨 위의 한 줄 (2026-12-07): 입력으로 돌아가기 | 캠페인 이름 | D-day | 마감일과 캘린더. more는 그 화면의 제목 같은 것이에요.
// 마감일은 읽었을 때만 보여요. 일정 제목에는 캠페인 이름과 "리뷰 마감"만 들어가요
function campLine(...more) {
  if (WEBUI) return [WEBUI.topBar(S.view === 'draft' ? 'draft' : 'check'), more];      // 웹: 시안의 맨 위 줄 (web.js)
  const due = S.readGuide ? dueNow() : null;
  const saved = VAULT && S.campaign && VAULT.get(S.campaign);
  const name = saved ? saved.name : (due ? due.name : (typeof Calendar === 'object' && S.readGuide ? nameNow() : ''));
  return h('div', { class: 'result-head camp-line' },
    backButton(),
    name && !saved ? h('p', { class: 'camp-name', id: 'camp-name', text: name }) : null,      // 넣어 둔 캠페인의 이름은 위의 캠페인 칸에 있어요
    due ? leftBadge(due.day) : null,
    more,
    due && h('div', { class: 'due-line', id: 'due-line' }, h('span', { text: `리뷰 마감 ${Calendar.say(due.day)}` }), Calendar.buttons(due.name, due.day, 'd-btn d-sec d-sm', null)));
}
// 점검 결과·초안 결과 화면 맨 위: 처음 화면으로 돌아가요. 적은 가이드와 글은 그대로예요
const backButton = () => button('입력으로 돌아가기', 'link back-input', () => { S.error = null; show('input', 'guide'); }, { id: 'back-input' });

// 돌아가는 단추 (2026-12-16 시안: 아래 막대의 왼쪽). 좁은 화면과 확장 패널은 막대에 자리가 없어서 내용 맨 위에 하나 더 둬요 (design.css가 폭에 맞춰 하나만 보여요)
const backs = (label, id, go) => [SOURCE && id === 'back-input' ? null : button(label, 'd-back-top', go, { id: SOURCE ? id : `${id}-top` }), SOURCE ? null : button(label, 'd-back', go, { id })];

// 세부 항목 점검 동의 (2026-12-04 카티 결정, 창은 2026-12-05): 기본은 켬이고 점검할 때마다 물어요.
// 이 체크는 내 글을 AI 서비스로 보내는 스위치라, 무엇이 가는지를 체크 옆에 꼭 적어요. 금지 경고와는 상관없어요.
// 예시 모드는 AI를 쓸 수 없어서 묻지 않고 바로 점검해요
const READER_SENDS = '글 설계도 같이 받아요. 가이드와 제품 이름, 적은 키워드와 답이 AI로 가요. 말투 카드가 있으면 내 제목의 글자 수도 가요.';
// 말투 카드의 제목 글자 수 (최소·최대 숫자 둘뿐이에요. 2026-12-13): 추천 제목과 제목 길이 조언이 같은 범위를 쓰게 두 요청에 실어요. 너무 긴 것은 문단을 잰 옛 카드라 빼요
const titleLength = () => {
  const size = (((VOICE && VOICE.get()) || {}).title || {}).length;
  return size && size.min >= 1 && size.max >= size.min && size.max <= Style.TITLE_LONG ? { title_length: { min: size.min, max: size.max } } : {};
};
async function askCheck() {
  if (!Api.mock) {
    const useAi = h('input', { type: 'checkbox', id: 'use-ai' });
    useAi.checked = S.ai;
    // 확장에서는 사진 확인도 이 체크를 따라가요 (새 스위치·새 동의 없이). 그래서 사진도 간다고 여기에 적어요
    const help = PHOTOS ? '켜면 내 글과 글 속 사진이 AI 서비스(Anthropic)로 전송돼요. 사진 속 협찬 표시도 함께 확인해요. 결과는 참고용이에요.'
      : '세기 어려운 항목을 AI로 확인해요. 켜면 내 글이 AI 서비스(Anthropic)로 전송돼요. 결과는 참고용이에요.';
    const ok = await modal({ id: 'ask-ai', title: '점검하기 전에 골라 주세요', opener: 'choose-check', cancelId: 'check-cancel',
      body: [h('label', { class: 'opt use-ai', for: 'use-ai' }, useAi, h('span', {},
        h('strong', { text: 'AI로 확인하기' }), h('br'), help)),
        // 글 설계는 위의 체크와 상관없이 자동으로 받아요. 무엇이 AI로 가는지 여기서 먼저 알려요 (2026-12-06 밤)
        Api.readerOn() ? h('p', { class: 'hint', id: 'reader-sends', text: READER_SENDS }) : null,
        S.aiOff ? h('p', { class: 'hint ai-off', id: 'ai-off', role: 'status', text: S.aiOff }) : null],
      ok: { label: '점검 시작', id: 'check-go' } });
    if (!ok) return;
    S.ai = useAi.checked;
    if (S.ai) S.aiOff = '';
  }
  await stackVoice();
  return start();
}

// 말투 카드 쌓기 (2026-12-05): 점검이나 초안을 고르고 확인까지 지났을 때, 내 글이 있으면 그 글로 한 장. 글은 카드만 만들고 버려요 (voice.js)
async function stackVoice() {
  if (VOICE && S.draft.trim()) await VOICE.stack(S.draft, S.extra.title, currentGuide()).catch(() => {});
}

// 초안 칸을 보여 줄 수 있는지: 보관함의 캠페인을 열었거나, 지금 가이드 칸의 가이드를 이미 읽었을 때
const draftReady = () => !!S.doc && (!!S.campaign || (!!S.readGuide && S.readGuide === currentGuide()));
// 웹: 가이드 분석이 끝났는지 (2026-12-16 시안 2). 끝까지 읽은 가이드여야 초안을 만들 수 있어요. 다시 분석하는 동안에도 아직이에요
const analyzed = () => draftReady() && !!S.guide.trim() && S.aiState === 'done' && !VAULT.reading();
const staleLine = () => h('p', { class: 'hint draft-stale', id: 'draft-stale', role: 'status', text: '가이드가 바뀌었어요. 다시 읽은 뒤 초안을 만들 수 있어요.' });
const AI_NOTICE_SEEN = { seen: () => S.aiNotice, see: async () => { S.aiNotice = true; if (typeof Store === 'object') await Store.set({ [AI_NOTICE_KEY]: true }); } };
// 만든 초안의 지문을 그 캠페인에 둬요 (2026-12-05). 이 초안을 거의 그대로 점검하면 말투 카드를 쌓지 않아요 (voice.js).
// 마지막 초안과 적은 답도 그 캠페인에 둬요 (2026-12-06. draftTools의 keep). 우리 서버에는 저장하지 않아요
async function draftAndPrint(request) {
  const id = S.campaign;                                  // 부른 때의 캠페인에 둬요 (받는 동안 다른 캠페인을 열어도 섞이지 않게)
  const d = await askAi(Api.draft, request);
  if (VAULT && id && d && typeof Style === 'object') {
    await VAULT.addPrint(id, Style.sketch([d.title || '', ...(d.blocks || []).map(b => b.text || '')].join('\n'))).catch(() => {});
  }
  return d;
}
// retry (2026-12-06): 초안을 못 만들었을 때 "다시 만들기". 확인 창은 이 캠페인에서 아직 안 본 것만 떠요 (서버가 금지로 새로 알려 준 캠페인의 경고 등)
// doc: 초안 점검을 네 묶음으로 나눌 때 조건(사진 조건인지)을 찾아요 (2026-12-08)
const draftTools = () => ({ copy: copyText, draft: draftAndPrint, product: productNow, doc: () => S.doc,
  event: name => Api.event(name),
  reader: readerForDraft, redraw: () => { if (S.view === 'draft') render(); },
  // titles: 받은 추천의 제목 셋 (2026-12-06 밤). 초안의 제목 칸에서 하나 골라요. 추천이 없거나 가이드가 제목을 정했으면 비어 있어요
  titles: () => titlesOf(S.reader && S.reader.guide === readerGuide() ? S.reader.result : null),
  // titleAsk: 질문형만 남아 추천 제목을 비웠으면 "직접 써 주세요" 한 줄. 초안 제목 칸을 비워 둬요 (2026-12-17 카티 결정)
  titleAsk: () => titleAsk(S.reader && S.reader.guide === readerGuide() ? S.reader.result : null),
  // checkTitle: 고르거나 고친 제목을 코드로만 다시 봐요 (2026-12-06 밤. AI로 가지 않아요). 걸린 것 목록을 주고, 못 받으면 null이에요
  checkTitle: title => {
    const g = readerGuide(), w = readerKeywords();
    return Api.titleCheck(S.doc, { version: '0.2', title: title.slice(0, 100), ...titleLength(), ...Draft.productPart(productNow()), ...(w.length ? { keywords: w } : {}),
      ...(g.trim() && g.length <= GUIDE_MAX ? { guide_text: g } : {}) }).then(r => (r && Array.isArray(r.items) ? r.items : null), () => null);
  },
  // prepare: 초안을 쓰기 전에 독자 엔진을 먼저 돌려요 (2026-12-06 밤. 받아 둔 것이 있으면 바로 지나가요). readerNote: 추천 없이 만든 까닭 한 줄
  prepare: () => autoReader(true), readerNote,
  // keep: 저장이 안 돼도 화면의 초안은 그대로예요. redo: "답 고쳐서 다시 만들기" (2026-12-18). 질문 창이 전에 적은 답을 채운 채로 열려요
  keep: (draft, memo) => { if (VAULT && S.campaign) VAULT.keepMade(S.campaign, draft, memo).catch(() => {}); },
  redo: makeDraft,
  retry: async () => { if (await confirmAi(AI_NOTICE_SEEN)) await Draft.make(VOICE && VOICE.get(), draftTools()); } });
// 확인 창 묶음 (Draft.confirm)
const confirmAt = { doc: () => S.doc, industry: industryNow, industryRow, product: productNow, found: () => Draft.guessProduct(S.readGuide, S.doc), setProduct, words: () => wordsNow(), setWords: text => setWords(text), answered,
  // 질문 창에 적던 답 { memo, words } (2026-12-30): 적는 대로 그 캠페인에 둬요. 초안을 만든 답(made의 memo)과 따로 두고, 그 답으로 초안이 나오면 걷어요 (vault.js의 keepMade)
  asked: () => { const a = VAULT && S.campaign && (VAULT.get(S.campaign) || {}).asked; return a && typeof a.memo === 'string' && typeof a.words === 'string' ? a : null; },
  keepAsked: ({ name = '', ...asked }) => {
    const now = { asked, ...(name.trim() ? { product: name } : {}) }, guide = S.readGuide;
    if (S.campaign) VAULT.edit(S.campaign, now); else VAULT.keep(null, { ...savedNow(), ...now }).then(id => campaignIs(id, guide));
  } };
const confirmAi = (notice = null) => Draft.confirm(S.doc, confirmAt, notice);
// "초안 만들기" (2026-12-05): 이 가이드를 아직 읽지 않았으면 보관함에 저장하는 것과 같이 가이드를 읽어 넣은 뒤에(AI를 한 번 불러요) 확인 창을 띄워요.
// 만든 초안은 초안 결과 화면에 보여요 (2026-12-05). 초안은 쌓인 말투 카드를 합친 한 장으로 써요
async function makeDraft() {
  if (typeof Draft !== 'object' || !VAULT) return;
  if (WEBUI && !analyzed()) { S.needRead = true; return show('input', 'choose-draft'); }      // 아래 막대에 "가이드 분석부터 해 주세요"가 떠요
  const from = S.view;                                // 입력 화면의 고르는 창, 또는 점검 결과의 "이 가이드로 초안 만들기"
  if (!draftReady()) {
    let read = false;
    if (from !== 'input') show('input');              // 가이드를 읽는 동안의 안내와 못 읽은 까닭은 처음 화면의 보관함 칸에 보여요
    await VAULT.save(() => { read = true; });
    if (!read) return;
    if (from !== 'input') show(from);
  }
  // 질문 넷을 먼저 하고, 같은 창에서 만드는 동안의 로딩과 끝을 보여 줘요 (2026-12-16 카티 결정). 창을 먼저 닫아도 초안 화면에서 이어서 보여요
  if (!await Draft.questions(S.doc, { ...confirmAt, guide: readerGuide }, AI_NOTICE_SEEN, async () => {
    await stackVoice();
    const old = Draft.current();
    await Draft.make(VOICE && VOICE.get(), draftTools());
    // 새 초안이 나왔으면 옛 초안에서 가져온 글은 내 글 칸에서도 비워요 (2026-12-18). 못 만들었으면 그대로예요
    if (Draft.current() !== old && S.fromDraft && S.fromDraft === S.campaign) { Object.assign(S, { draft: '', base: null, pasted: null, pasteInfo: null, fromDraft: null }); S.extra.title = ''; }
  })) return;
  show('draft', 'draft-page-title');
}
// 초안 결과 화면 (2026-12-05 카티 결정): 왼쪽은 초안, 오른쪽은 글 설계과 그 초안을 점검한 결과예요 (점검 결과 화면과 같은 짜임).
// 좁은 화면에서는 남은 일 칩 → 초안 → 고른 묶음 차례예요 (2026-12-07 카티 결정, 안 2 그림. 전에는 맨 위에 "결과로 바로 가기"가 있었어요): 칩을 누르면 초안 아래의 그 묶음으로 가요.
// 초안 점검은 초안 응답에 이미 들어 있어서 서버를 더 부르지 않아요
// ── 초안 → 점검 (2026-12-11 카티 결정. 웹만) ─────────────────────────────────────────────
// "이 초안으로 점검": 초안 글("[예시]" 표시째)과 제목을 내 글 칸에 넣고 입력 화면으로 가요. 그 캠페인에 고친 글이 있으면 그 글을 넣어요.
// 칸에서 고치다 잠깐 멈추면 서버의 코드 점검만 다시 불러 요약 한 줄(고칠 것, 글자 수, 키워드, 남은 예시)을 바꿔요.
// AI 세부 점검·사진 확인·말투 카드·결과 저장은 하지 않아요 ("점검하기"를 눌렀을 때만). 초안에서 온 글만 고칠 때마다 그 캠페인에 둬요
// 다시 세는 것도 초안에서 온 글일 때만이에요: 직접 붙여 넣은 글은 지금처럼 "점검하기"를 누를 때만 서버로 가요
const LIVE_WAIT = 800;                  // 멈춘 뒤 다시 세기까지 (ms). 치는 동안에는 부르지 않아요
let liveBox = null, liveTimer = 0, liveTurn = 0;
async function checkThisDraft() {
  const d = typeof Draft === 'object' && Draft.current();
  if (!d || (postUnsaved() && !await mayLeave())) return;
  const saved = VAULT && S.campaign ? VAULT.made(S.campaign) : null;
  Object.assign(S, { draft: saved && saved.edited ? saved.edited : Draft.textOf(d), base: null, pasted: null, pasteInfo: null, scenario: null,
    error: null, fromDraft: S.campaign || null });
  S.extra.title = Draft.titleText(d);
  show('input', 'draft');
}
function liveCount() {
  clearTimeout(liveTimer);
  const turn = ++liveTurn;
  liveTimer = setTimeout(async () => {
    if (S.fromDraft && S.fromDraft === S.campaign && VAULT) VAULT.keepEdited(S.campaign, S.draft).catch(() => {});
    const box = liveBox;
    if (!box || !box.isConnected) return;
    if (Api.mock || !S.fromDraft || S.fromDraft !== S.campaign || !S.doc || S.readGuide !== S.guide.replace(/\r\n?/g, '\n') || !S.draft.trim()) { box.replaceChildren(); return; }
    const base = draftRequest();
    if (base.error) return;
    const was = S.request;
    S.request = base.request || base;
    const req = finalRequest();
    S.request = was;
    let got;
    try { got = await Api.check(S.doc, req, null); } catch { return; }      // 못 받으면(너무 자주 등) 지난 줄을 그대로 둬요
    if (turn !== liveTurn || !box.isConnected) return;
    box.replaceChildren(...liveLine(got.result).map(([k, text]) => h('span', { 'data-k': k, text })));
  }, LIVE_WAIT);
}
// 숫자는 모두 서버 결과에서 와요. 고칠 것은 결과 화면의 "고칠 것"과 같은 셈(빠진 것 모두)이에요. 남은 예시는 p9가 찾은 곳 수예요
function liveLine(r) {
  const cond = id => S.doc.conditions.find(c => c.id === id) || {};
  const all = [...r.results, ...r.principles];
  const p9 = r.principles.find(p => p.rule_id === 'p9');
  const len = r.results.find(x => cond(x.condition_id).type === 'length' && Number.isFinite(x.actual));
  const range = (c, x, unit) => {
    const p = c.params || {};
    const said = [p.min != null && `${p.min.toLocaleString()}${unit} 이상`, p.max != null && `${p.max.toLocaleString()}${unit} 이하`].filter(Boolean);
    return !said.length ? '' : p.unsure ? ' (가이드 확인)' : ` (가이드 ${said.join(', ')})`;
  };
  return [
    ['fix', `고칠 것 ${fixSpots(all.filter(x => x.status === 'missing'))}개`],
    ['chars', len ? `글자 ${len.actual.toLocaleString()}자${range(cond(len.condition_id), len, '자')}` : `글자 ${Array.from(S.draft).length.toLocaleString()}자`],
    ...r.results.filter(x => cond(x.condition_id).type === 'keyword_count' && Number.isFinite(x.actual)).map(x => {
      const c = cond(x.condition_id);
      return ['keyword', `키워드 "${((c.params || {}).keywords || []).join('/')}" ${x.actual}회${range(c, x, '회')}`];
    }),
    ['examples', `남은 예시 ${p9 && p9.status === 'missing' ? p9.draft_spans.length : 0}곳`]];
}

function viewDraft() {
  const tools = draftTools();
  const reader = aiReader(true);
  const box = Draft.view(S.doc, VOICE && VOICE.get(), tools);
  // 오른쪽 칸 (2026-12-07 카티 결정): 남은 일 칩(고칠 것 · 바꿀 곳 · 사진 자리 · 직접 볼 것 · 추천)과 고른 묶음 하나예요. 글 설계는 화면 맨 위의 띠예요 (2026-12-15)
  const side = h('aside', { class: 'd-stack side', id: 'side', tabindex: '-1', 'aria-label': '초안 확인 결과' },
    Draft.checkView(tools, readerToCheck(reader && reader.got())));
  const made = typeof Draft === 'object' && Draft.current();
  const [copy, ...said] = made ? Draft.copier(tools, SOURCE ? 'd-btn d-pri d-main-act' : 'd-btn d-sec') : [];
  const [backTop, back] = backs('가이드 고치기', 'back-input', () => { S.error = null; show('input', 'guide'); });
  return [
    campLine(),
    h('div', { class: 'd-pad' }, h('div', { class: 'd-wrap d-stack' },
      h('h1', { class: 'offscreen', id: 'draft-page-title', tabindex: '-1', text: '초안' }),
      backTop,
      checkedNow() ? button('지난 점검 결과 보기', 'link', () => show('result', 'summary'), { id: 'last-result' }) : null,
      reader ? readerBar(reader, wordsLink()) : wordsLink(),
      h('div', { class: 'd-cols d-cols-draft' }, h('div', { class: 'draft-main' }, box || h('p', { class: 'hint', text: '만든 초안이 없어요.' })), side))),
    // 아래 막대 (2026-12-16 시안): 가이드 고치기 · 본문 복사 · 이 초안으로 점검 (2026-12-11. 확장에는 내 글 칸이 없어서 웹만). 복사한 뒤의 안내는 막대 위쪽 줄이에요
    h('div', { class: 'bar d-foot', id: 'draft-bar' }, said, h('div', { class: 'd-in' },
      back,
      h('div', { class: 'd-acts' }, copy,
        made && !SOURCE ? button('이 초안으로 점검', 'd-btn d-pri d-main-act', checkThisDraft, { id: 'draft-to-check' }) : null))),
  ];
}

// 초안에서 온 글을 점검하는 동안(입력 화면과 결과 화면) 금지 캠페인이면 초안 화면과 같은 경고를 위에 둬요 (2026-12-11 카티 결정)
// 내 글 칸의 글이 온 초안 (직접 넣은 글이면 null)
const fromDraftNow = () => (S.fromDraft && S.fromDraft === S.campaign && typeof Draft === 'object' ? Draft.current() : null);
function banTop() {
  const d = fromDraftNow();
  return d && Draft.banMarked(d, S.doc) ? Draft.aiMark(d, S.doc, 'check-ban-mark') : null;
}
// 웹: 점검하다가 가이드 넣기로 돌아왔으면 그 화면의 로딩도 끝내요
const redrawGuide = () => { if (WEBUI && S.view === 'input' && S.pane === 'guide') render(); };
// 가이드의 나머지 조건(AI가 읽는 것)을 받아 조건 목록을 바꾸고 다시 점검해요. 코드 결과는 그동안 그대로 보여요.
async function readRest(clock = null) {
  const guide = S.readGuide;
  S.aiState = 'reading';
  S.aiMsg = '';
  if (S.view === 'result') render();
  let got;
  try {
    got = await Api.extract(guide, { ai: true });
  } catch (why) {
    if (S.readGuide !== guide) return;                  // 그새 다른 가이드로 점검했으면 버려요
    S.aiState = 'failed';
    S.aiMsg = why.message;
    if (S.view === 'result') render(); else redrawGuide();
    runPhotos();                                        // 가이드의 나머지를 못 읽어도 사진 확인은 해요 (확장에서 AI 확인을 켰을 때만)
    if (clock) Api.timing({ first_ms: clock.first, full_ms: null, ai: 'failed' });
    return;
  }
  if (S.readGuide !== guide) return;
  if (got) {
    Object.assign(S, { dropped: got.dropped, original: clone(got.doc), doc: withEdits(got.doc) });
  }
  S.aiState = 'done';
  if (!S.doc.conditions.length) S.aiMsg = '가이드에서 지킬 항목을 찾지 못했어요. 체험단 가이드가 맞는지 확인해 주세요.';
  await check({ quiet: true });
  if (S.view === 'result' && S.readGuide === guide) autoReader();      // 가이드를 다 읽은 뒤에 글 설계를 자동으로 받아요 (2026-12-06 밤)
  if (clock) Api.timing({ first_ms: clock.first, full_ms: Math.round(performance.now() - clock.t0), ai: 'done' });
}

// 다시 받은 조건 목록에 블로거가 적은 직접 고른 키워드를 다시 넣어요. 가이드 숫자 고치기와 항목 빼기는 없앴어요 (2026-12-13 카티 결정.
// 기기에 남은 옛 캠페인의 고친 숫자와 뺀 항목도 쓰지 않아요. 가이드에서 읽은 그대로예요)
function withEdits(doc) {
  const out = clone(doc), mine = (S.edits || {}).industry;
  if (kindOk(mine)) out.industry = { kind: mine.kind, meet: mine.meet, by: 'blogger' };      // 블로거가 고른 업종이 먼저예요 (2026-12-30)
  for (const c of out.conditions) {
    const edit = (S.edits || {})[sig(c)];
    if (edit && edit.keywords && c.params.free === true) c.params.keywords = edit.keywords;
  }
  return out;
}
const sig = c => `${c.type}|${c.guide_quote.start}|${c.guide_quote.end}`;

// 결과 화면에서 받은 값(제목, 사진 수 등)을 원고 요청에 더해요
function finalRequest() {
  const e = S.extra, req = clone(S.request);
  // 제목은 블로거가 적은 것이 먼저예요 (처음 화면의 제목 칸 = 결과 화면의 "블로그 글 제목". 붙여 넣은 글에서 찾은 제목은 그 칸에 미리 채워요).
  // 사진 수 같은 다른 값은 받은 원고에 없을 때만 채워요
  if (e.title.trim()) req.title = e.title.trim();
  if (!req.title || !String(req.title).trim()) req.title = null;      // 제목을 모르면 null. 빈 글자("")로 보내지 않아요
  for (const [key, field] of [['photo', 'photo_count'], ['video', 'video_count'], ['map', 'has_map']]) {
    if (e[key] !== null && req[field] == null) { req[field] = e[key]; req.counts_source = 'user'; }
  }
  const tags = e.tags.split(/[,\s]+/).filter(Boolean).map(t => t.startsWith('#') ? t : '#' + t);
  req.hashtags = [...new Set([...req.hashtags, ...tags])];
  if (tags.length) req.tag_area = [...new Set([...(req.tag_area || []), ...tags])];    // 적은 태그는 태그 칸 태그예요 (태그 칸까지 세는 키워드 횟수)
  // 가이드 글도 같이 보내요 (2026-12-01): 서버의 코드가 가이드 문장을 그대로 옮긴 곳을 찾는 데만 써요. AI로 가지 않고, 서버에 남지 않아요.
  // 예시 모드에는 서버가 없어서 넣지 않아요. 너무 긴 가이드(서버 한도 20,000자)도 넣지 않아요
  const guide = S.readGuide || currentGuide();
  if (!Api.mock && guide.trim() && guide.length <= GUIDE_MAX) req.guide_text = guide;
  return req;
}

// quiet: 결과 화면을 그대로 두고 다시 점검해요 (AI가 나머지를 읽어 왔을 때, 조건을 고쳤을 때)
async function check({ quiet = false } = {}) {
  if (!quiet) {
    S.busy = 'check';
    show('busy', 'busy-title');
  }
  const own = !!S.fromDraft && S.fromDraft === S.campaign;      // "이 초안으로 점검"으로 온 글인지 (그 글만 결과와 같이 둬요)
  S.checking = true;                                    // 다시 점검하는 중 (화면을 다시 그리기 전까지)
  try {
    S.res = { ...await Api.check(S.doc, finalRequest(), S.scenario), own };
  } catch (why) {
    S.checking = false;
    if (quiet) { S.aiMsg = why.message; render(); return; }
    return fail(why.message);
  }
  S.checking = false;
  S.judging = false;
  if (!quiet && !S.photoBusy) S.photo = { state: 'idle' };   // 지난 사진 확인 안내 줄은 지우고 시작해요
  if (quiet) render(); else { S.selected = null; show('result', 'summary'); }   // 코드로 센 결과를 먼저 보여 줘요
  if (S.aiState === 'done') runJudge();                 // 셀 수 없는 조건 판단은 조건을 다 읽은 뒤에
  if (S.aiState !== 'reading') runPhotos();             // 사진 확인도 조건을 다 읽은 뒤에 한 번 (확장에서 AI 확인을 켰을 때만)
}

// 서버가 "너무 자주"라고 답했는지 (429). 세부 항목 점검을 끌 때 봐요 (2026-12-04)
const tooOften = why => !!why && why.status === 429;

// 정적 결과를 보여 준 뒤에 불러요. 셀 수 없는 조건만 AI로 판단해 결과를 이어 붙여요.
// 다시 점검할 때 조건과 원고가 그대로면 AI를 다시 부르지 않고 지난 판단을 써요.
async function runJudge() {
  const mine = S.res;
  const asked = qualitative(mine.doc);
  S.judgeMsg = '';
  if (!S.ai || Api.mock || !asked.length) { markChanged(); keepLast(mine.result); render(); return; }
  const key = JSON.stringify([mine.doc.conditions, mine.request]);      // 업종만 바꾼 것은 판단과 상관없어서 다시 묻지 않아요
  if (S.judged && S.judged.key === key) {
    mine.result = clone(S.judged.result);
    markChanged();
    keepLast(mine.result);
    render();
    return;
  }
  markChanged(new Set(asked.map(c => `condition:${c.id}`)));
  S.judging = true;
  render();
  try {
    const result = await Api.judge(mine.doc, mine.request);
    if (S.res !== mine) return;                         // 그새 다시 점검했으면 버려요
    mine.result = result;
    S.judged = { key, result: clone(result) };
    markChanged();
    keepLast(result);
  } catch (why) {
    if (S.res !== mine) return;
    // 서버가 "너무 자주"라고 답하면 세부 항목 점검을 끄고 까닭을 한 줄 보여 줘요 (2026-12-04 카티 결정). 다시 켜는 것은 블로거가 해요
    if (tooOften(why)) { S.ai = false; S.aiOff = `AI로 확인하기를 껐어요. ${why.message}`; }
    S.judgeMsg = tooOften(why) ? S.aiOff : why.message;      // 코드로 센 결과는 그대로 둬요
    keepLast(mine.result);
  } finally {
    if (S.res === mine) { S.judging = false; render(); }
  }
}

// ── 사진 확인 (크롬 확장에서만, "AI로 확인하기"를 켰을 때만. 2026-12-01) ─────────────────────
// 코드로 센 결과를 먼저 보여 준 뒤에 돌아요. 글쓰기 화면의 사진·스티커·배너 자리를 찍어(extension/capture.js) 서버로 보내고,
// 받은 조각은 그릴 때만 덧붙여요. 코드로 센 결과(S.res.result)는 바꾸지 않아요. 실패해도 코드 결과는 그대로예요.
const PHOTO_PX = { find: 256, read: 1024, show: 512 };     // 긴 쪽 크기. 1차는 작게, 다시 볼 것만 크게
const PHOTO_BYTES = { find: 45000, read: 280000, show: 45000 };   // 한 장의 바이트 (서버 한도보다 조금 작게)
const PHOTO_MAX = 40;                                       // 한 번에 보내는 사진 수 (contracts/photo-request)
const PHOTO_HINT = '사진까지 확인하려면 주소창 옆 Helpry 아이콘을 한 번 눌러 주세요.';
// 사진 내용 항목: 사진 수 조건에 대상이 있는 것, 사진을 봐야 아는 항목 (ai/photos.py의 subjects와 같아요)
const isSubject = c => !c.countable && !(c.params || {}).unverified
  && (c.type === 'photo_count' ? !!(c.params || {}).subject && !(c.params || {}).gif : aboutPhoto(c) && !!(c.params || {}).question);

// 사진을 볼 일이 있는지: 글자 협찬 문구가 제목이나 글 앞에 있으면 협찬 표시는 보지 않아요. 가이드에 사진 내용 항목이 있으면 그것만 봐요.
function photoNeeds(res) {
  const p1 = res.result.principles.find(p => p.rule_id === 'p1');
  return { find: !(p1 && p1.status === 'kept' && p1.draft_spans.length), show: res.doc.conditions.some(isSubject) };
}
// 지난 사진 결과는 세 조각으로 기억해요 (S.photoDone). 글의 사진이 그대로일 때만 쓰고, 조각마다 다시 물을 때가 달라요.
// - found: 1차(다시 볼 번호, 얼굴·차 번호 팁). 사진만 보면 되는 답이라 가이드가 바뀌어도 그대로 써요
// - read: 2차(협찬 표시 항목). 협찬 쪽 코드 결과나 가이드의 협찬 문구 항목이 달라지면 다시 물어요
// - show: 사진 내용 항목. 가이드의 사진 내용 항목이 달라지면 다시 물어요 (가이드만 바꾸면 이것만 다시 해요)
function readBasis(res) {
  const p1 = res.result.principles.find(p => p.rule_id === 'p1');
  const guide = res.doc.conditions.filter(c => c.type === 'disclosure');
  // 체험단 배너 항목도 같은 배너를 보는 것이라 협찬 조각과 함께 바뀌어요 (be/photos.py)
  const loose = new Set([...guide.filter(c => c.countable && !(c.params || {}).phrase), ...res.doc.conditions.filter(isBannerItem)].map(c => c.id));
  return JSON.stringify([p1 && [p1.status, p1.draft_spans.length], guide.map(c => [c.id, (c.params || {}).phrase, (c.params || {}).position]),
    res.result.results.filter(r => loose.has(r.condition_id)).map(r => [r.condition_id, r.status, r.draft_spans.length])]);
}
// 배너 항목을 본 결과는 따로 기억해요 (done.banner, 2026-12-23): 협찬 그림을 읽을 때(read)나, 글자 협찬 문구가 있어 그것을 건너뛴 글이면 사진 내용을 물을 때(show) 같이 봐요.
// 배너 때문에 AI를 더 부르지는 않아요. 그래서 둘 다 묻지 않는 글에서는 배너를 못 봐요 (bannerSay)
const bannerKey = res => JSON.stringify(res.doc.conditions.filter(isBannerItem).map(c => [c.id, c.guide_quote.text]));
const bannerRows = (res, rows) => ({ key: bannerKey(res), results: rows.filter(r => res.doc.conditions.some(c => c.id === r.condition_id && isBannerItem(c))) });
const showBasis = res => JSON.stringify(res.doc.conditions.filter(isSubject).map(c => [c.id, c.type, c.params.min, c.params.subject, c.params.question]));
// 지금 코드 결과에 붙여도 되는 조각만 골라요
function photoParts(res) {
  const done = S.photoDone, need = photoNeeds(res);
  if (!done || !S.ai || res.saved) return {};      // 다시 연 결과에는 그때의 사진 확인이 이미 들어 있어요
  return { found: need.find ? done.found : null, read: need.find && done.read && done.read.basis === readBasis(res) ? done.read : null,
    show: need.show && done.show && done.show.basis === showBasis(res) ? done.show : null,
    banner: done.banner && done.banner.key === bannerKey(res) ? done.banner : null };
}
// 화면에 그릴 결과: 코드로 센 결과에 사진 확인 조각을 덧붙인 것
function shownResult() {
  const { result } = S.res, { found, read, show, banner } = photoParts(S.res);
  if (!found && !read && !show && !banner) return result;
  const results = [read, show, banner].flatMap(part => (part ? part.results : []));
  const swap = (items, key, patch) => items.map(item => patch.find(p => p[key] === item[key]) || item);
  return { ...result, principles: swap(result.principles, 'rule_id', read ? read.principles : []),
    results: swap(result.results, 'condition_id', results), tips: [...(result.tips || []), ...(found ? found.tips : [])] };
}
function setPhoto(state, more = {}) {
  S.photo = { state, ...more };
  if (S.view === 'result') render();
}
// 서버에 물어 조각을 받아요 (ask에 적힌 것만). 보내는 것은 번호, 종류, 맨 위인지, 잘라 줄인 사진뿐이에요 (사진 주소는 보내지 않아요)
async function askPhotos(res, ask, pictures, done) {
  const pack = (list, stage) => Promise.all(list.slice(0, PHOTO_MAX).map(async p =>
    ({ n: p.n, kind: p.kind, top: p.top, image: await p.image(PHOTO_PX[stage], PHOTO_BYTES[stage]) })));
  const base = { version: res.request.version };
  if (ask.find) {
    const found = await Api.photos({ ...base, stage: 'find', pictures: await pack(pictures, 'find') });
    done.found = { flagged: found.flagged, tips: found.tips };
  }
  if (ask.read) {
    const again = pictures.filter(p => done.found.flagged.includes(p.n));
    const read = again.length ? await Api.photos({ ...base, stage: 'read', pictures: await pack(again, 'read'), conditions: res.doc, request: res.request })
      : { principles: [], results: [] };
    done.read = { basis: readBasis(res), principles: read.principles, results: read.results };
    done.banner = bannerRows(res, read.results);
  }
  const photos = pictures.filter(p => p.kind === 'photo');
  if (ask.show) {
    const both = !photoNeeds(res).find && res.doc.conditions.some(c => isBannerItem(c) && res.result.results.some(r => r.condition_id === c.id && r.status === 'hold'));      // 협찬 그림을 따로 읽지 않는 글: 배너와 스티커도 같이 보내 협찬 글자를 받아요
    const shown = photos.length ? await Api.photos({ ...base, stage: 'show', pictures: await pack(both ? pictures : photos, 'show'), conditions: res.doc, request: res.request })
      : { results: [] };
    const seen = bannerRows(res, shown.results);
    done.show = { basis: showBasis(res), results: shown.results.filter(r => !seen.results.includes(r)) };
    if (seen.results.length) done.banner = seen;
  }
}
// 코드 결과(와 가이드의 나머지)가 다 나온 뒤에 한 번 불러요. 같은 사진·같은 코드 결과면 다시 찍지도 묻지도 않아요.
// 사진을 넣거나 빼거나 바꿨으면 새 사진만 찍고(찍어 둔 것은 extension/capture.js가 사진 주소로 기억해요) AI에는 다시 물어요.
async function runPhotos() {
  const mine = S.res;
  if (!PHOTOS || !S.ai || Api.mock || !mine) {             // 꺼져 있으면 찍지도 묻지도 않아요
    if (S.photo.state !== 'idle') setPhoto('idle');
    return;
  }
  const need = photoNeeds(mine);
  if (!need.find && !need.show) return setPhoto('idle');
  if (S.photoBusy) { S.photoAgain = true; return; }      // 도는 중이면 끝난 뒤에 한 번 더 맞춰 봐요
  S.photoBusy = true;
  try {
    const listed = await PHOTOS.list();                  // 사진 자리만 읽어요 (찍지 않아요)
    if (S.res !== mine) return;
    if (listed.status !== 'ok') return setPhoto(listed.status === 'none' ? 'idle' : 'failed', { none: listed.status === 'none' });
    // 글의 사진이 달라졌으면(넣음, 뺌, 바꿈) 지난 사진 결과를 버려요
    if (!S.photoDone || S.photoDone.signature !== listed.signature) S.photoDone = { signature: listed.signature, found: null, read: null, show: null, skipped: [] };
    const done = S.photoDone;
    const ask = { find: need.find && !done.found, read: need.find && !(done.found && done.read && done.read.basis === readBasis(mine)),
      show: need.show && !(done.show && done.show.basis === showBasis(mine)) };
    if (!ask.find && !ask.read && !ask.show) return setPhoto('done', { skipped: done.skipped, cut: listed.cut });
    setPhoto('running');
    const shot = await PHOTOS.capture(listed);           // 새 사진만 찍어요. 권한을 먼저 보고, 움직이며 찍고, 제자리로 되돌려요
    if (shot.status === 'no-permission') return setPhoto('need-icon', { tabId: shot.tabId });
    if (shot.status !== 'ok') return setPhoto('failed');
    done.skipped = shot.skipped;
    await askPhotos(mine, ask, shot.pictures, done);
    setPhoto('done', { skipped: shot.skipped, cut: listed.cut });
  } catch {
    setPhoto('failed');                                  // 코드로 센 결과는 그대로 둬요
  } finally {
    S.photoBusy = false;
    if (S.photoAgain) { S.photoAgain = false; runPhotos(); }
  }
}
// 권한이 없어 건너뛴 탭에서 블로거가 확장 아이콘을 누르면, 사진 확인만 이어서 돌려요 (코드 결과와 글의 AI 확인은 다시 돌리지 않아요)
if (PHOTOS) PHOTOS.onIcon = tabId => { if (S.view === 'result' && S.photo.state === 'need-icon' && S.photo.tabId === tabId) runPhotos(); };

// ── 결과: 교정지 ─────────────────────────────────────────────────────────

// "결과가 이상해요" (2026-12-15 카티 결정. 전에는 항목마다 "신고"가 있었어요): 화면에 단추 하나예요.
// 가운데 창에서 이상한 항목(여러 개)과 이유를 골라요. 글 적는 칸은 없어요.
// 동의한 경우에만 항목 이름과 판정, 고른 이유만 보내요. 원고 글과 note는 넣지 않아요
const REPORT_WHY = [['verdict', '판정이 틀렸어요'], ['advice', '조언이 안 맞아요'], ['other', '기타']];
const REPORT_GROUPS = [['fix', '고칠 것'], ['photo', '사진에서 확인할 것'], ['look', '직접 확인할 것'], ['advice', '조언'], ['kept', '문제없는 항목']];
const REPORT_MAX = 40;                                   // 서버(server.py의 MAX_FEEDBACK_ITEMS)와 같아요
function reportItems() {
  const rows = allItems().inside.map(([kind, r]) => ({ group: groupOf(r), kind, id: kind === 'condition' ? r.condition_id : r.rule_id, label: r.label, status: r.status }));
  return [...rows, ...shownTips().map(t => ({ group: 'advice', kind: 'tip', id: t.tip_id, label: t.label, status: 'hold' }))];
}
async function report() {
  const boxes = reportItems().map((item, i) => ({ item, box: h('input', { type: 'checkbox', id: `report-${i}`, 'data-report': item.id }) }));
  const whys = REPORT_WHY.map(([id]) => h('input', { type: 'radio', name: 'report-why', id: `report-why-${id}`, value: id }));
  const agree = h('input', { type: 'checkbox', id: 'report-agree' });
  const err = h('p', { class: 'field-err', id: 'report-err', role: 'alert', hidden: true });
  const opt = (input, text) => h('label', { class: 'opt', for: input.id }, input, h('span', { text }));
  const chosen = () => boxes.filter(b => b.box.checked).map(b => b.item);
  const why = () => whys.find(x => x.checked);
  let saved = false;
  const sent = await modal({ id: 'report', title: '어떤 결과가 이상한가요?', opener: 'report-open',
    body: [
      h('div', { class: 'report-list', id: 'report-list', tabindex: '0', role: 'group', 'aria-label': '이상한 항목' }, REPORT_GROUPS.map(([group, name]) => {
        const mine = boxes.filter(b => b.item.group === group);
        return mine.length ? h('fieldset', { class: 'report-group' }, h('legend', { text: name }), mine.map(b => opt(b.box, b.item.label))) : null;
      })),
      h('fieldset', { class: 'report-group', id: 'report-why' }, h('legend', { text: '이유' }), whys.map((x, i) => opt(x, REPORT_WHY[i][1]))),
      opt(agree, '고른 항목의 이름과 결과, 이유만 보내는 데 동의해요. 내 글은 보내지 않아요.'), err],
    ok: { label: '보내기', id: 'report-send', on: () => agree.checked && !!why() && chosen().length > 0 && chosen().length <= REPORT_MAX, onOk: async () => {
      err.hidden = true;
      try {
        saved = (await Api.feedback({ reason: why().value, items: chosen().map(({ kind, id, label, status }) => ({ kind, id, label, status })) })).saved;
        return true;
      } catch (e) { err.textContent = e.message; err.hidden = false; return false; }
    } } });
  if (sent && $('report-said')) $('report-said').textContent = saved ? '받았어요. 고마워요.' : '체험용 예시라서 보내지 않았어요.';
}
const reportButton = () => h('div', { class: 'd-report', id: 'report-row' }, h('span', { class: 'd-meta', text: '판정이 틀린 것 같나요?' }),
  button('결과가 이상해요', 'd-btn d-sec d-sm', report, { id: 'report-open' }), h('span', { class: 'd-meta', id: 'report-said', role: 'status' }));

// 확장의 배너 항목 (2026-12-23): 그림을 보고도 없을 때만 "못 찾았어요"예요. 아직 안 봤으면 왜 못 봤는지 알려요
function bannerSay(r) {
  const { banner } = photoParts(S.res), need = photoNeeds(S.res), was = S.res.result.results.find(x => x.condition_id === r.condition_id);
  if (r.note !== was.note || (banner && !S.photoDone.skipped.length) || S.photo.none) return r.note;
  if (S.photo.state === 'running') return '사진을 확인하고 있어요. 조금만 기다려 주세요';
  return !S.ai && (need.find || need.show) ? 'AI로 확인하기를 켜면 배너도 볼 수 있어요' : '배너는 저희가 확인할 수 없어요. 글 맨 위에 있는지 직접 확인해 주세요';
}
const PHOTO_UNSEEN = '사진에 찍혔는지 확인할 수 없어요';      // 점검기(packages/checker/engine.py)의 같은 이름 문장 앞부분
function card(kind, r, opts = {}) {
  const id = kind === 'condition' ? r.condition_id : r.rule_id;
  const key = keyOf(kind, r);
  const cond = kind === 'condition' ? S.doc.conditions.find(c => c.id === r.condition_id) : null;
  // 확장에서는 이 패널이 사진을 볼 수 있어서 "확장에서 확인해 주세요"가 맞지 않아요
  const unseen = SOURCE && String(r.note || '').startsWith(PHOTO_UNSEEN);
  const banner = SOURCE && cond && isBannerItem(cond) && r.status === 'hold';
  return noteCard(kind, unseen ? { ...r, note: S.ai ? '사진을 보고 직접 확인해 주세요' : 'AI로 확인하기를 켜면 확인할 수 있어요' } : banner ? { ...r, note: bannerSay(r) } : r, {
    ...opts, quote: cond && cond.params.unverified && !cond.guide_quote.text.includes(r.label) ? cond.guide_quote.text : '', tips: cardTips(cond && cond.id), changed: !!(S.changed && S.changed.has(key)),
    onPick: S.res.request ? () => pick(key) : null,
    // 세기 어려운 항목을 직접 확인할 것으로 뒀는데 AI가 꺼져 있으면 켤 수 있다고 작게 알려요 (예시 모드는 켤 수 없어서 빼요)
    hint: cond && r.status === 'hold' && !S.ai && !Api.mock && qualitative({ conditions: [cond] }).length ? 'AI로 확인하기를 켜면 같이 볼게요' : null });
}

// 이 항목에 붙는 팁 (관련 항목 카드 바로 밑에 작게)
function cardTips(id) {
  const items = shownTips().map((t, i) => [t, i]).filter(([t]) => id && t.condition_id === id);
  return items.length ? h('ul', { class: 'card-tips' }, items.map(([t, i]) => tipItem(t, i, openTip))) : null;
}
// 조언의 "이렇게 바꿔 볼 수도 있어요": 누를 때만 바꿔 넣고 다시 점검해요 (2026-12-02 밤).
// 확장에서는 네이버 글쓰기 화면을 고치지 않아서 복사만 해요. 서식째 붙여 넣은 글은 서식을 지키려고 첫 줄도 복사만 해요
function applySuggest(t, btn) {
  const s = t.suggest;
  const plain = !S.base && S.res && S.res.request && S.draft === S.res.request.draft_text;
  if (SOURCE || !plain) return copyText(s.text, btn, '복사했어요');
  S.draft = S.draft.slice(0, s.at) + '\n' + s.text + S.draft.slice(s.at);
  start();
}
// AI 초안을 청할 때 가이드 글도 같이 보내요 (2026-12-04): 서버가 생성형 AI 금지를 가이드로 다시 판단하는 데만 써요.
// AI로 가지 않고 서버에 남지 않아요. 서버가 금지로 보면 그 까닭(ai_ban)을 조건 목록에 받아 적어서, 화면이 금지 안내로 바뀌어요.
// 금지 캠페인에서 블로거가 경고를 보고 "알겠습니다"를 눌렀으면 그것도 같이 보내요 (ban_ack. 2026-12-04 밤). 저장하지 않아요
// 금지 캠페인은 AI 요청마다 경고를 거쳐요 (2026-12-11 급한 버그: 다시 만들기는 경고를 거치지 않아서, 보관함에서 다시 연 뒤에는 확인 표시 없이 가서 막혔어요).
// 이 캠페인에서 이미 "알겠습니다"를 눌렀으면 창 없이 지나가요. 확인한 것은 지금처럼 저장하지 않아요
const BAN_CANCEL = '경고를 확인해야 AI로 만들 수 있어요.';
async function askAi(send, request) {
  if (typeof Draft === 'object' && !await Draft.warnBan(S.doc)) throw new Error(BAN_CANCEL);
  const guide = S.readGuide || currentGuide();
  const asked = typeof Draft === 'object' && Draft.banned(S.doc) && Draft.banAck() ? { ...request, ban_ack: true } : request;
  try {
    return await send(S.doc, guide.trim() && guide.length <= GUIDE_MAX ? { ...asked, guide_text: guide } : asked);
  } catch (why) {
    if (why.ai_ban) for (const doc of [S.doc, S.original]) if (doc) doc.ai_ban = why.ai_ban;
    throw why;
  }
}
// 글 설계 (독자 엔진 첫 판, #155): 서버의 스위치가 켜졌을 때만(가이드 읽기 답의 표시) 카드가 생겨요. 꺼져 있으면 null이라 화면이 지금과 같아요.
// 단추 없이 자동으로 받아요 (2026-12-06 밤 카티 결정. 아래 autoReader). 금지 캠페인에서는 먼저 경고해요. 적은 검색어("초안 만들기" 창)도 같이 보내요.
// 받은 결과는 보관함 캠페인과 같이 이 기기 안에 둬요 (#162, 2026-12-04 카티 결정). 가이드가 같으면 다시 부르지 않고, 가이드가 바뀌면 새 캠페인이라 다시 받아요
const readerGuide = () => S.readGuide || currentGuide();
// 글 설계에 보내는 키워드: "초안 만들기" 창의 검색어 칸에 적은 것 (2026-12-15 카티 결정. 전에는 결과 화면의 "더 넣고 싶은 키워드").
// 가이드에 키워드 항목이 없고 적은 것도 없으면 제품 이름이 가요. 블로거가 확인 창에서 확인한 이름일 때만이에요 (AI가 키워드를 만들지 않아요.
// 가이드에서 코드가 찾은 어림 이름은 키워드로 보내지 않아요. 점검에서는 확인 창이 없어서요)
const guideHasWords = () => S.doc.conditions.some(c => ['title_keyword', 'keyword_count'].includes(c.type)
  && ((c.params || {}).keywords || []).some(w => typeof w === 'string' && w.trim()));
function readerWords() {
  const name = !guideHasWords() && !String(S.extra.mine || '').trim() && Draft.named() ? productNow().trim() : '';
  return name ? { text: name, product: true } : { text: S.extra.mine || '', product: false };
}
const readerKeywords = () => readerWords().text.split(/[,，]/).map(s => s.trim().slice(0, 40)).filter(Boolean).slice(0, 10);
// 검색어 칸에 채워 둘 말: 이번에 적은 것, 없으면 이 캠페인의 글 설계를 받을 때 적었던 것 (제품 이름이 대신 간 것은 빼요)
const sentWords = () => (S.reader && S.reader.guide === readerGuide() ? ((S.reader.result.search || {}).words || []).filter(x => x.source === 'blogger').map(x => x.word) : []);
const wordsNow = () => String(S.extra.mine || '').trim() || sentWords().filter(w => w !== productNow().trim()).join(', ');
// 검색어가 바뀌었으면 글 설계를 그 검색어로 다시 받게 해요 (old). 다시 못 받으면 지난 것을 그대로 써요
function setWords(text) {
  if (text === wordsNow()) return;
  S.extra.mine = text;
  S.readerRun = null;
  if (S.reader) S.reader = { ...S.reader, old: true };
}
// 질문 창의 답이 바뀌었으면 글 설계를 그 답으로 다시 받게 해요 (2026-12-19 카티 결정: "안 키워요"라고 적었는데 읽을 사람이 반려동물과 사는 사람이었어요)
function answered() {
  S.readerRun = null;
  if (S.reader) S.reader = { ...S.reader, old: true };
}
// 독자 엔진 자동 실행 (2026-12-06 밤 카티 결정. 전에는 "글 설계 받기" 단추를 눌러야 받았어요):
// 점검하면 가이드를 다 읽은 뒤에, 초안은 만들기 바로 전에 한 번 불러요. 이 가이드의 추천을 받아 뒀으면(이 기기의 캠페인) 다시 부르지 않아요.
// 받는 중에 또 부르면 같은 요청을 기다려요 (두 번 부르지 않아요). 못 받으면 null이고 까닭 한 줄만 남겨요 (S.readerRun). 점검과 초안은 그대로 이어 가요.
// 못 받은 것은 두지 않아서, 다음에 점검하거나 초안을 만들 때 다시 불러요. 받는 동안 다른 가이드로 갔으면 그 결과는 버려요.
// AI 금지 캠페인 (2026-12-06 밤 카티 결정): 점검만 할 때는 경고 창 없이 받지 않고 결과 화면에 한 줄로 알려요 (서버가 금지로 새로 알려 줬을 때도).
// 경고 창은 초안을 만들 때만 떠요 (making). 초안 확인 창에서 이미 알겠다고 했으면 그대로 받아요.
// 예시 모드와 스위치가 꺼진 서버에서는 부르지 않아요
const READER_SAY = { busy: '글 설계를 만들고 있어요.', failed: '글 설계를 받지 못했어요.',
  often: '요청이 많아서 글 설계를 받지 못했어요.', declined: 'AI 사용을 막는 가이드라서 글 설계를 만들지 않았어요.' };
function autoReader(making = false) {
  if (!S.doc || typeof Draft !== 'object' || !Api.readerOn()) return Promise.resolve(null);      // 예시 모드에서는 스위치 표시가 오지 않아요
  const guide = readerGuide();
  const here = !!S.reader && S.reader.guide === guide, fits = readerFits();
  if (here && !S.reader.old && fits) return Promise.resolve(S.reader.result);
  // 업종을 모르거나 받은 뒤에 업종이 바뀌었으면 저절로 받지 않아요 (2026-12-30). 단추나 "초안 만들기"를 눌렀을 때만 받고, 옛 업종의 설계는 쓰지 않아요
  if (!making && ((here && !fits) || (!industryNow() && !Draft.banned(S.doc)))) return Promise.resolve(null);
  if (here && !fits) S.reader = null;
  const last = S.readerRun && S.readerRun.guide === guide ? S.readerRun : null;
  if (last && last.state === 'busy') return last.promise;
  if (last && last.state === 'declined' && !Draft.banAck()) return Promise.resolve(null);
  const run = { guide, state: 'busy', text: READER_SAY.busy };
  const redraw = () => { if (readerGuide() === guide && ['result', 'draft'].includes(S.view)) render(); };
  const stop = (state, text) => { Object.assign(run, { state, text }); return null; };
  const work = async () => {
    try {
      const w = readerKeywords();
      const request = { version: '0.9', ...Draft.productPart(productNow()), ...(w.length ? { keywords: w } : {}), ...titleLength(), ...Draft.memoPart(S.doc) };
      let got = null;
      for (let i = 0; i < 2 && !got; i++) {
        if (!(making ? await Draft.warnBan(S.doc) : !Draft.banned(S.doc) || Draft.banAck())) return stop('declined', READER_SAY.declined);
        try { got = await askAi(Api.reader, request); } catch (why) { if (i || !why.ai_ban || readerGuide() !== guide) throw why; }
      }
      if (readerGuide() !== guide || S.readerRun !== run) return stop('failed', READER_SAY.failed);      // 그 사이 검색어를 바꿨으면 옛 검색어의 답은 버려요
      S.reader = { guide, result: got };
      if (S.readerRun === run) S.readerRun = null;
      if (VAULT && S.readGuide === guide) VAULT.keep(S.campaign, savedNow()).then(id => campaignIs(id, guide));
      return got;
    } catch (why) {
      return stop('failed', tooOften(why) ? READER_SAY.often : why.status === 503 ? why.message : READER_SAY.failed);      // 503: 오늘 쓸 양을 다 썼거나 AI가 꺼져 있어요. 까닭은 서버가 말해요
    } finally { redraw(); }
  };
  S.readerRun = run;
  redraw();                                             // 받는 동안의 한 줄을 먼저 보여 줘요
  run.promise = work();
  return run.promise;
}
// 초안 화면의 한 줄: 추천 없이 만든 까닭 (못 받았거나 금지 가이드라 받지 않았을 때만)
const readerNote = () => { const r = S.readerRun; return r && r.guide === readerGuide() && r.state !== 'busy' ? r.text : ''; };
// 추천 카드에 넘기는 것. held: 초안 결과 화면이에요. 받아 둔 추천은 초안 요청에 실려 가니까, 스위치를 아직 모를 때도 그대로 보여 줘요 (2026-12-05 카티 결정).
// 서버 답이 꺼져 있다고 했으면 점검 결과처럼 보이지 않아요. state: 받는 중이거나 못 받았을 때의 한 줄 (없으면 카드가 없어요)
function aiReader(held = false) {
  if (!S.doc || typeof Draft !== 'object') return null;
  const guide = readerGuide();
  if (!Api.readerOn() && !(held && !Api.readerOff() && S.reader && S.reader.guide === guide)) return null;
  return { copy: copyText, got: () => (S.reader && S.reader.guide === guide ? S.reader.result : null),
    state: () => (S.readerRun && S.readerRun.guide === guide ? S.readerRun : null), ask: () => (Api.readerOn() ? readerAsk() : null),
    names: () => Api.readerNames(), open: held, postTitle: () => S.extra.title.trim(), titleNow: () => { const d = Draft.current(); return d ? Draft.titleText(d) : ''; },
    // 점검 결과의 추천 제목을 고르거나 고치면 초안의 제목 칸과 같은 길로 그 제목만 코드로 다시 봐요 (2026-12-07 카티 결정. AI로 가지 않아요)
    // 조언(길이·반복)은 초안 화면에서만 보여 줘요
    checkTitle: title => draftTools().checkTitle(title).then(left => left && left.filter(x => x.group !== 'advice')) };
}
// 초안 요청에 싣는 글 설계 (draft-request의 reader): 받은 추천이 지금 가이드의 것일 때만. 읽을 사람 한 명, 고를 이유, 글 차례 (가이드가 정했으면 빈 목록)
function readerForDraft() {
  const r = S.reader && S.reader.guide === readerGuide() ? S.reader.result : null;
  const who = r && r.readers[0];
  if (!who || !who.who) return null;
  const t = renamed(r.promreader, Api.readerNames());      // PromReader와 글 꼴 (2026-12-05). 옛 추천에는 없어서 싣지 않아요. 이름은 지금 이름표로 다시 붙여요 (2026-12-06)
  // 추천 제목과 미리보기 첫 두 줄 (2026-12-06 밤 카티 결정: 초안에 처음부터 녹여요). 가이드가 정한 자리(잠긴 것)와 코드가 넣은 협찬 줄은 싣지 않고, 표시([예시])는 떼요
  const bare = s => String(s || '').replace(/^\[예시\]\s*/, '').trim();
  const click = r.click || {};
  const title = click.title && !click.title.locked ? bare(click.title.text) : '';
  const lines = click.first_lines && !click.first_lines.locked ? click.first_lines.lines.filter(x => x.from === 'guess').map(x => bare(x.text)).filter(Boolean) : [];
  return { who: who.who, situation: who.situation, reasons: r.reasons.map(x => x.text).filter(Boolean),
    order: r.read_to_end.locked ? [] : r.read_to_end.order.map(x => x.part).filter(Boolean),
    ...(title ? { title } : {}), ...(lines.length ? { first_lines: lines } : {}),
    ...(t ? { type: { code: t.code, name: t.name }, layout: t.layout.map(b => ({ part: b.part, chars: b.chars, photos: b.photos })), ...(t.size ? { photos: t.size.photos } : {}),
      shots: t.shots.map(s => ({ scene: s.scene, count: s.count })) } : {}) };
}
// "자리 보기": 팁 자리를 내 글에 연한 색으로 켜고 그 자리로 가요
function openTip(i) {
  S.tipsOpen = true;
  redrawSheet();
  showTip(i);
}

function allItems() {
  const { doc } = S.res, result = shownResult();
  const outside = new Set(doc.conditions.filter(c => c.type === 'outside_draft').map(c => c.id));
  // 지금 조건에 있는 것만 (예시 모드의 미리 계산한 결과에는 지운 조건이 남아 있을 수 있어요)
  const now = new Set(S.doc.conditions.map(c => c.id));
  const results = result.results.filter(r => now.has(r.condition_id));
  return {
    inside: [...results.filter(r => !outside.has(r.condition_id)).map(r => ['condition', r]),
      ...result.principles.map(p => ['principle', p])],
    outside: results.filter(r => outside.has(r.condition_id)),
  };
}

// 도움이 될 팁: 늘 보여 줘요. 지금 조건에서 나온 것만 보여 주고, 판정(allItems, fixNotes)에는 넣지 않아요
// "더 많이 눌리게" 카드는 숨겨서(results.js의 ADVICE_HIDDEN, 2026-12-05) 여기서 빼요. 그래야 원고에 카드 없는 자리 표시가 남지 않아요.
function shownTips() {
  const now = new Set(S.doc.conditions.map(c => c.id));
  return (shownResult().tips || []).filter(t => (!t.condition_id || now.has(t.condition_id))
    && !ADVICE_HIDDEN.includes(t.group)).map(t => (S.res.request ? t : { ...t, draft_spans: [] }));      // 글이 없으면 갈 자리도 없어요
}
const openTips = () => (S.tipsOpen ? shownTips() : []);      // 펼쳐 둔 동안만 원고에 표시해요

// 원고 종이만 다시 그려요 (항목을 골랐을 때, 팁을 펼치거나 접었을 때)
function redrawSheet() {
  const picked = S.selected && allItems().inside.find(([kind, r]) => keyOf(kind, r) === S.selected);
  const sheet = $('manuscript');
  if (sheet) sheet.replaceWith(proofSheet(S.res.request, fixNotes(), picked && picked[1], openTips()));
}

function pick(key) {
  S.selected = key;
  redrawSheet();
  if ($('pick-bar')) $('pick-bar').replaceWith(pickBar());
  watchBar();                                          // 띠만큼 높아진 막대를 바로 재요 (고른 자리가 막대에 가리지 않게)
  markPicked(key);
}

// 고른 항목을 풀어요 (2026-12-20, #345): 좁은 화면에서 아래 띠의 "목록"을 누르면 띠를 닫아요
function unpick() {
  pick(null);
}

// 좁은 화면의 아래 띠 (2026-12-06): 글과 목록이 위아래라서, 고른 항목 한 줄과 앞·뒤, 목록으로 돌아가기를 화면 아래에 붙여 둬요.
// 아래 막대 안의 윗줄이라 "고치고 다시 점검"이 늘 같이 보여요 (2026-12-23. 전에는 띠가 막대를 가렸어요).
// 넓은 화면에서는 보이지 않아요 (style.css). 앞·뒤는 글에 자리가 있는 고칠 것만 차례로 돌아요
function pickBar() {
  const cur = S.selected && allItems().inside.find(([kind, r]) => keyOf(kind, r) === S.selected);
  const bar = h('div', { class: 'pick-bar', id: 'pick-bar', role: 'group', 'aria-label': '고른 항목', hidden: !cur || !cur[1].draft_spans.length });
  if (bar.hidden) return bar;
  const notes = fixNotes().filter(x => x.r.draft_spans.length), at = notes.findIndex(x => keyOf(x.kind, x.r) === S.selected);
  const step = (d, label, name) => (at < 0 ? null : button(label, 'quiet', () => pick(keyOf(notes[at + d].kind, notes[at + d].r)),
    { 'aria-label': name, 'data-step': String(d), disabled: !notes[at + d] }));
  bar.append(...tidy(step(-1, '‹', '앞 고칠 것'),
    h('span', { class: 'pick-bar-text' }, h('strong', { text: at < 0 ? STATUS[cur[1].status] : `고칠 것 ${at + 1} / ${notes.length}` }), ` · 글에서 ${cur[1].draft_spans.length}곳`),
    step(1, '›', '뒤 고칠 것'),
    button('목록', 'quiet', () => { const li = document.querySelector('#side [data-key].on'); unpick(); showCard(li, false); }, { id: 'pick-bar-list' })));
  return bar;
}

// 고칠 것: 글 전체에 대한 것(위치 없음)을 먼저, 그다음 글에 나오는 차례예요. 같은 종류는 처음 나온 자리에 모아요 (grouped의 카드 차례와 같아요).
// 번호(n)는 오른쪽에 보이는 차례 그대로 모두에 붙이고, 글에 자리가 있으면 글에도 같은 번호를 붙여요 (2026-12-16)
const condType = e => (e.kind === 'condition' ? (S.doc.conditions.find(c => c.id === e.r.condition_id) || {}).type : null);
// 남은 예시 문장은 자리가 많아서 번호 없이 맨 뒤에 둬요. 글에는 옅은 표시만 해요 (2026-12-16 결정)
function fixNotes() {
  const firstAt = r => {
    const s = r.draft_spans[0];
    return s ? (s.field === 'title' ? -1 : s.start) : -2;
  };
  const list = allItems().inside.filter(([, r]) => r.status === 'missing').sort((a, b) => firstAt(a[1]) - firstAt(b[1])).map(([kind, r]) => ({ kind, r }));
  const types = list.map((e, i) => condType(e) || `#${i}`), at = new Map(list.map((e, i) => [e, types.indexOf(types[i])]));
  return list.sort((a, b) => isExamples(a.r) - isExamples(b.r) || at.get(a) - at.get(b)).map((e, i) => ({ ...e, n: isExamples(e.r) ? null : i + 1 }));
}

let needsOpen = false;      // 편 채로 다시 그려도 그대로이고, 새로 점검하면 다시 접혀요
// "점검에 필요한 것": 결과를 더 정확히 하려고 꼭 필요할 때만 묻는 칸
function needs() {
  const { request, result } = S.res;
  if (!request) return null;                          // 글 없이 다시 연 결과는 다시 셀 것이 없어요
  const doc = S.doc;                                  // 지금 조건 (고친 값이 바로 보이게)
  const byId = Object.fromEntries(result.results.map(r => [r.condition_id, r]));
  const has = type => doc.conditions.some(c => c.type === type && c.countable);
  const out = [];
  const titleConds = doc.conditions.some(c => c.countable && (c.type === 'title_keyword'
    || ['title', 'title_and_body'].includes((c.params || {}).scope)));
  if (request.title == null && titleConds) {
    out.push(['need-title', '블로그 글 제목', h('input', { type: 'text', id: 'need-title', value: S.extra.title, autocomplete: 'off' }),
      '제목을 적으면 제목도 확인해요.']);
  }
  const counts = [['photo', 'photo_count', '사진 수', '장'], ['video', 'video_count', '동영상 수', '개']];
  for (const [key, field, name, unit] of counts) {
    if (request[field] == null && has(field)) {
      out.push([`need-${key}`, name, h('span', { class: 'with-unit' },
        h('input', { type: 'number', id: `need-${key}`, min: 0, inputmode: 'numeric', value: S.extra[key] ?? '' }), h('span', { text: unit })),
      `${name}를 적어 주세요.`]);
    }
  }
  if (request.has_map == null && has('map')) {
    const sel = h('select', { id: 'need-map' }, [['', '모름'], ['true', '있음'], ['false', '없음']].map(([v, t]) => h('option', { value: v, text: t })));
    sel.value = S.extra.map === null ? '' : String(S.extra.map);
    out.push(['need-map', '지도', sel, '지도를 넣었는지 골라 주세요.']);
  }
  for (const c of doc.conditions.filter(c => c.params && c.params.free === true)) {
    out.push([`need-free-${c.id}`, '직접 고른 키워드', h('input', { type: 'text', id: `need-free-${c.id}`, value: (c.params.keywords || []).join(', '),
      autocomplete: 'off' }), '직접 고른 키워드를 적어 주세요.']);
  }
  // 태그 칸까지 세는 키워드(제목 + 본문 + 태그 칸)가 모자란데 붙여 넣은 글에 태그 칸이 없을 때 (글쓰기 화면 복사에는 따라오지 않아요)
  const tagScope = doc.conditions.some(c => c.countable && c.type === 'keyword_count' && (c.params || {}).scope === 'title_body_tags'
    && byId[c.id] && byId[c.id].status !== 'kept');
  const askTagArea = tagScope && !(S.request.tag_area || []).length;
  const cut = !!(S.info && S.info.tagsCut);           // 발행된 글에서 복사하면 아래 태그가 "+10"처럼 접혀 일부만 와요
  if (cut || askTagArea || doc.conditions.some(c => c.type === 'hashtag' && byId[c.id] && byId[c.id].status !== 'kept')) {    // 태그 칸을 몰라 태그 수를 판단 보류할 때도 물어요 (#83)
    out.push(['need-tags', cut || askTagArea ? '블로그 아래 태그 칸의 태그' : '에디터 태그 칸의 태그',
      h('input', { type: 'text', id: 'need-tags', value: S.extra.tags, placeholder: '#태그1, #태그2', autocomplete: 'off' }),
      '태그 칸에 넣은 태그를 적어 주세요.']);
  }
  if (!out.length) return null;
  const err = h('p', { class: 'field-err', id: 'needs-err', role: 'alert' });
  const apply = () => {
    const num = id => { const el = $(id); if (!el || el.value.trim() === '') return null; const n = Number(el.value); return Number.isInteger(n) && n >= 0 ? n : NaN; };
    const vals = { photo: num('need-photo'), video: num('need-video') };
    if (Object.values(vals).some(Number.isNaN)) { err.textContent = '사진·동영상 수는 0 이상의 숫자로 적어 주세요.'; return; }
    if ($('need-title')) S.extra.title = $('need-title').value;
    if ($('need-photo')) S.extra.photo = vals.photo;
    if ($('need-video')) S.extra.video = vals.video;
    if ($('need-map')) S.extra.map = $('need-map').value === '' ? null : $('need-map').value === 'true';
    if ($('need-tags')) S.extra.tags = $('need-tags').value;
    for (const c of S.doc.conditions) {
      const free = $(`need-free-${c.id}`);
      if (free) {
        c.params.keywords = free.value.split(',').map(s => s.trim()).filter(Boolean);
        S.edits[sig(c)] = { keywords: c.params.keywords };
      }
    }
    check();
  };
  const box = h('details', { class: 'needs', id: 'needs', open: needsOpen }, h('summary', { text: '숫자 직접 넣기' }),
    h('div', { class: 'needs-fields' }, out.map(([id, name, input, help]) => h('div', { class: 'need' },
      h('label', { for: id, text: name }), input, h('p', { class: 'hint', text: help })))),
    err,
    button('다시 점검', 'd-btn d-sec d-sm', apply, { id: 'recheck' }));
  box.addEventListener('toggle', () => { if (box.isConnected) needsOpen = box.open; });
  return box;
}

function conditionsList() {
  // 협찬 문구는 점검 결과가 말해서 이 목록에서만 빼요 (2026-12-15 카티 결정. 점검은 그대로예요)
  const list = S.doc.conditions.filter(c => c.type !== 'disclosure');
  return h('details', { class: 'fold', id: 'conds-list' },
    h('summary', { text: `가이드 항목 ${list.length}개` }),
    h('ol', { class: 'conds' }, list.map(c => h('li', { class: 'cond', 'data-id': c.id },
      h('span', { class: 'kind', text: kindName(c) }),
      h('strong', { text: c.label }),
      c.guide_quote.text ? h('q', { class: 'quote', text: c.guide_quote.text }) : null,
      (c.extra_quotes || []).map(x => h('q', { class: 'quote quote-more', text: x.text }))))));
}

// 고칠 것: 같은 종류 카드가 2개 넘으면 한 카드로 묶어요 (예: 본문 키워드 2가지). 하나하나는 그 안에 작게.
// 나머지 묶음: 같은 말을 하는 카드끼리 묶어요. 그 말은 한 번만 쓰고, 항목 이름은 하나하나 그대로 둬요
const GROUP_NAME = { photo_count: '사진 내용', judgment: '글 내용', keyword_count: '본문 키워드', title_keyword: '제목 키워드',
  hashtag: '태그', required_phrase: '꼭 넣을 문구', banned_terms: '쓰면 안 되는 말', exact_phrase: '이름 표기', link: '링크' };
function grouped(entries, section) {           // entries: [{ kind, r, n }]
  const lists = [], byType = new Map();
  for (const e of entries) {
    const t = condType(e);
    if (t && byType.has(t)) { byType.get(t).push(e); continue; }
    const list = [e];
    if (t) byType.set(t, list);
    lists.push(list);
  }
  if (section !== 'fix') return sameNote(entries).map(list => {
    if (list.length === 1) return card(list[0].kind, list[0].r, { cls: 'note-card look' });
    return h('li', { class: 'note-card look group same-note hold' },
      h('div', { class: 'card-main' }, h('div', { class: 'card-text' },
        h('span', { class: 'label', text: `${list.length}개` }), h('strong', { class: 'say', text: noteOf(list[0].r) }))),
      h('ol', { class: 'sub-cards' }, list.map(e => card(e.kind, e.r, { cls: 'sub-card', plain: true }))));
  });
  return lists.map(list => {
    if (list.length === 1) return card(list[0].kind, list[0].r, { n: list[0].n });
    const type = condType(list[0]);
    const name = GROUP_NAME[type] || TYPE[type] || '항목';
    return h('li', { class: 'note-card group missing', 'data-group': type },
      h('div', { class: 'card-main' }, h('div', { class: 'card-text' }, h('strong', { class: 'say', text: `${name} ${list.length}개를 고쳐 주세요` }))),
      h('ol', { class: 'sub-cards' }, list.map(e => card(e.kind, e.r, { n: e.n, cls: 'sub-card' }))));
  });
}

async function startNew() {
  if (postUnsaved() && !await mayLeave()) return;
  if (VAULT) VAULT.letGo();
  Object.assign(S, { guide: '', draft: '', base: null, pasted: null, pasteInfo: null, info: null, scenario: null, doc: null, res: null,
    error: null, readGuide: null, campaign: null, draftStale: false, aiState: 'idle', aiMsg: '', edits: {},
    extra: fresh(), last: null, changed: null, judged: null, selected: null, tipsOpen: false, photo: { state: 'idle' }, photoDone: null });
  show('input', 'page-title');
}

function viewResult() {
  const { exact, request } = S.res;
  const { inside, outside } = allItems();
  const notes = fixNotes();
  // 묶음은 서버가 항목마다 준 값 그대로예요 (results.js의 groupOf). 가이드 항목이 기본 점검보다 먼저예요
  const of = name => inside.filter(([, r]) => groupOf(r) === name).map(([kind, r]) => ({ kind, r }));
  const photoHolds = of('photo'), look = of('look'), advised = of('advice');
  const pasted = pasteLine(S.info);
  const kept = of('kept');
  const none = !S.doc.conditions.some(c => c.countable) && !kept.some(e => e.kind === 'condition');      // 바로 셀 수 있는 조건이 없는 가이드
  const picked = S.selected && inside.find(([kind, r]) => keyOf(kind, r) === S.selected);
  // 관련 항목 카드가 있는 팁은 그 카드 밑에. 없는 팁과 검색 조언은 "조언"에 같이 있어요 (2026-12-13)
  const shown = new Set(inside.filter(([kind]) => kind === 'condition').map(([, r]) => r.condition_id));
  const numbered = shownTips().map((t, i) => [t, i]);
  const loose = numbered.filter(([t]) => isAdvice(t) || !t.condition_id || !shown.has(t.condition_id));
  const adviceCount = advised.length + loose.length;
  const phrase = shownResult().disclosure_example || DISCLOSURE_EXAMPLE;      // 가이드가 문구를 정했으면 그 문구 (서버가 골라요)
  const copyBtn = button('문구 복사', 'quiet', () => copyText(phrase, copyBtn, '복사했어요'), { id: 'copy-disclosure' });
  // 낚시성 제목·썸네일은 판정하지 않고 항목 하나로만 알려요 (2026-12-02 밤)
  const bait = h('li', { class: 'note-card look hold', id: 'bait-line' }, h('div', { class: 'card-main' }, h('span', { class: 'card-text' },
    h('span', { class: 'label', text: '제목과 대표 사진' }), h('strong', { class: 'say', text: '글 내용과 맞는지 직접 확인해 주세요' }))));
  const got = aiReader(), asks = readerToCheck(got && got.got());      // 글 설계가 비워 둔 것도 여기 한 장이에요 (2026-12-13)
  const lookCount = look.length + 1 + (asks ? 1 : 0) + outside.length;      // 그 묶음에 보이는 것 모두 (2026-12-19: 글 밖에서 할 일이 빠져 목록과 달랐어요)
  const fixCount = fixSpots(notes.map(e => e.r));
  // 확장에서는 글을 네이버 화면에서 고치니까, 누르면 바로 다시 읽어 확인해요
  const again = async () => {
    S.error = null;
    if (!SOURCE) return show('input', 'draft');
    const why = await readPost();                    // 누른 지금 편집 중인 글을 다시 읽어요
    return why ? fail(why, 'draft') : start();
  };
  // 통과 (2026-12-16 결정): 확인할 것까지 넣은 가이드 조건 전체 가운데 지킨 조건. 우리 기본 점검은 세지 않고 맨 아래의 "문제없는 항목"에만 보여요
  const passed = kept.filter(e => e.kind === 'condition').length, total = S.doc.conditions.length, checks = photoHolds.length + lookCount;
  const count = (n, name, cls) => h('div', {}, h('b', { class: cls, text: String(n) }), h('span', { text: name }));
  // 탭은 블로거가 할 일만이에요 (2026-12-18 카티 결정. 웹과 확장 모두. 전에는 "통과"와 "가이드" 탭도 있었어요). 누르면 그 묶음만 보이고, 처음에는 고칠 것이에요.
  // 사진에서 확인할 것과 조언은 0이면 탭이 없어요 (2026-12-08. 확장 패널이 좁아요). 할 일이 하나도 없으면 탭 자리에 "고칠 것이 없어요" 한 줄이에요
  // (제목과 대표 사진을 봐 달라는 카드는 늘 있어서 할 일로 세지 않고 그 아래에 둬요)
  const idle = !(notes.length + photoHolds.length + look.length + (asks ? 1 : 0) + adviceCount + outside.length);
  const tabs = idle ? h('p', { class: 'clean', id: 'nothing-to-do', text: '고칠 것이 없어요' }) : groupChips('result', '할 일', [{ id: 'fix', label: `고칠 것 ${fixCount}`, cls: notes.length ? 'has-fix' : '' },
    photoHolds.length ? { id: 'photo-check', label: `사진에서 확인 ${photoHolds.length}` } : null, { id: 'look', label: `직접 확인할 것 ${lookCount}` },
    adviceCount ? { id: 'advice', label: `조언 ${adviceCount}` } : null].filter(Boolean));

  const due = S.readGuide ? dueNow() : null, drafted = typeof Draft === 'object' && !!Draft.current();
  const [backTop, back] = drafted ? backs('초안으로 돌아가기', 'back-draft', () => show('draft', 'draft-page-title'))
    : backs('가이드로 돌아가기', 'back-input', () => { S.error = null; show('input', 'guide'); });
  const banners = [
    pasted && h('p', { class: 'd-meta', id: 'paste-line', text: pasted }),
    banTop(),
    !exact && h('p', { class: 'banner', id: 'mock-banner', text:
      '체험용 예시예요.' }),
    S.aiState === 'reading' && loadNode('rest', { id: 'ai-status', title: '가이드를 마저 읽고 있어요.', small: true, tag: 'p', steps: VAULT.READ_STEPS }),
    S.aiState === 'failed' && request && h('div', { class: 'banner', id: 'ai-failed', role: 'alert' },
      h('p', { text: `가이드를 끝까지 읽지 못했어요. ${S.aiMsg}` }),
      button('다시 시도', 'quiet', () => readRest(), { id: 'retry-ai' })),
    S.aiState === 'done' && S.aiMsg && h('p', { class: 'banner', id: 'ai-msg', role: 'status', text: S.aiMsg }),
    // 결과 전체에 대한 서버의 안내 (점검 결과의 notices. 예: 줄바꿈과 사진 정보가 빠진 붙여넣기). 안내가 없으면 아무것도 안 보여요
    (shownResult().notices || []).map(n => h('p', { class: 'banner notice', 'data-notice': n.kind, role: 'status', text: n.note })),
    S.judging && loadNode('judge', { id: 'judge-status', title: '세부 항목을 확인하고 있어요.', small: true, tag: 'p', steps: ['내 글 읽기', '가이드 항목과 맞춰 보기', '확인할 것 정리하기'] }),
    S.judgeMsg && h('p', { class: 'banner', id: 'judge-msg', role: 'status', text: S.judgeMsg }),
    S.photo.state === 'running' && loadNode('photo', { id: 'photo-status', title: '사진을 확인하고 있어요. 화면이 잠깐 움직여요.', small: true, tag: 'p', steps: ['사진 자리 찍기', '사진 속 글자와 장면 보기', '확인할 것 정리하기'] }),
    S.photo.state === 'need-icon' && h('p', { class: 'banner', id: 'photo-hint', role: 'status', text: PHOTO_HINT }),
    S.photo.state === 'failed' && h('p', { class: 'banner', id: 'photo-msg', role: 'status', text: '사진을 확인하지 못했어요.' }),
    S.photo.state === 'done' && (S.photo.skipped || []).length ? h('p', { class: 'banner', id: 'photo-skipped', role: 'status',
      text: `${S.photo.skipped.join('·')}번째 그림은 확인하지 못했어요.` }) : null,
    // 사진이 많으면 앞의 40장만 봐요 (extension/capture.js의 LIMITS.pictures). 빠진 사진이 있다고 알려요
    S.photo.state === 'done' && S.photo.cut ? h('p', { class: 'banner', id: 'photo-cut', role: 'status', text: `앞의 사진 ${S.photo.cut}장만 확인했어요.` }) : null,
  ];
  return [
    campLine(),
    h('div', { class: 'd-pad' }, h('div', { class: 'd-wrap d-stack' },
      backTop,
      tidy(banners).length ? h('div', { class: 'd-banners' }, banners) : null,
      h('section', { class: 'd-card d-sumc', id: 'sum-card' },
        h('div', {}, h('h1', { class: 'd-ttl', id: 'summary', tabindex: '-1', text: !notes.length ? '고칠 것이 없어요.' : `${fixCount}곳${fixCount > 3 ? '을' : '만'} 고치면 돼요` }),
          h('p', { class: 'd-lead', id: 'summary-line', text: `가이드 조건 ${total}개 중 ${passed}개는 문제없어요.${checks ? ' 사진과 직접 확인할 것은 한 번 확인해 주세요.' : ''}` })),
        h('div', { class: 'd-cnt', id: 'summary-counts' }, count(fixCount, '고칠 것', 'd-c-fix'), count(checks, '확인할 것', 'd-c-look'), count(passed, '문제없음', 'd-c-ok'))),
      got && readerBar(got),
    h('div', { class: 'd-cols d-cols-check proof' },
      proofSheet(request, notes, picked && picked[1], openTips()),
      // 오른쪽 칸: 탭 → 고른 묶음 하나 → 숫자 직접 넣기 → 접어 둔 가이드 항목·협찬 문구 → 문제없는 항목. PC에서는 긴 글을 내려도 따라와요(sticky)
      // 묶음: 고칠 것 / 사진에서 확인할 것 / 직접 확인할 것 / 조언(우리 숫자로 본 알림, 검색 조언, 팁)
      h('aside', { class: 'd-card side', id: 'side', 'aria-label': '확인 결과' },
        tabs,
        idle ? h('ol', { class: 'notes' }, bait) : [
        groupPanel('result', 'fix', h('section', { class: 'side-group', 'aria-labelledby': 'fix-title' },
          h('h2', { id: 'fix-title', text: `고칠 것 ${fixCount}개` }),
          notes.length ? h('ol', { class: 'notes', id: 'notes' }, grouped(notes, 'fix'))
            : h('p', { class: 'clean', id: 'notes-empty', text: '고칠 것이 없어요.' }))),
        photoHolds.length ? groupPanel('result', 'photo-check', h('section', { class: 'side-group', id: 'photo-check-list', 'aria-labelledby': 'photo-check-title' },
          h('h2', { id: 'photo-check-title', text: `사진에서 확인할 것 ${photoHolds.length}개` }),
          h('ol', { class: 'notes', id: 'photo-check' }, grouped(photoHolds, 'look')))) : null,
        groupPanel('result', 'look', h('section', { class: 'side-group look-fold', id: 'look-fold', 'aria-labelledby': 'look-title' },
          h('h2', { id: 'look-title', text: `직접 확인할 것 ${lookCount}개` }),
          h('ol', { class: 'notes', id: 'look' }, grouped(look, 'look'), asks ? h('li', { class: 'note-card look hold', id: 'reader-check' }, h('div', { class: 'card-main' }, h('span', { class: 'card-text' },
            sayNodes(asks.note, asks.label, true)))) : null, bait),
          // 글 밖에서 할 일 (링크 제출 등). 할 일이라 접지 않고 여기에 이어 둬요 (2026-12-18. 전에는 "가이드" 탭 안에 접혀 있었어요)
          outside.length ? h('div', { id: 'outside-list' }, h('h3', { class: 'side-h3', text: `글 밖에서 확인할 것 ${outside.length}개` }),
            h('ul', { class: 'rows', id: 'outside' }, outside.map(r => h('li', { class: 'row plain' }, h('span', { class: 'line', text: r.note }))))) : null)),
        adviceCount ? groupPanel('result', 'advice', h('section', { class: 'side-group', id: 'advice-list', 'aria-labelledby': 'advice-list-title' },
          h('h2', { id: 'advice-list-title', text: `조언 ${adviceCount}개` }),
          h('ol', { class: 'notes', id: 'advice' }, grouped(advised, 'look'), loose.map(([t, i]) => adviceItem(t, i, openTip, applySuggest))))) : null,
        ],
        needs(),
        conditionsList(),
        h('details', { class: 'fold', id: 'disclosure' },
          h('summary', { text: '협찬 문구 예시' }),
          h('p', { class: 'example-text', id: 'disclosure-example', text: phrase }),
          copyBtn),
        due && WEBUI ? h('p', { class: 'd-meta', id: 'due-line' }, `리뷰 마감 ${Calendar.say(due.day)} · `, Calendar.buttons(due.name, due.day)) : null,
        reportButton(),
        // 시안에 자리가 없던 일 (2026-12-16): 이 가이드로 초안 만들기(확인 창을 지나면 초안 화면으로 가요), 검색어 바꾸기, 새로 점검
        h('div', { class: 'd-more-acts' }, button('초안 만들기', 'd-btn d-sec d-sm', makeDraft, { id: 'draft-go-result' }), wordsLink('d-btn d-sec d-sm'),
          button('새로 점검', 'd-btn d-sec d-sm', startNew, { id: 'reset' })),
        // 문제없는 항목은 맨 아래에 접어 둬요 (2026-12-18 카티 결정). 가이드 조건과 우리 기본 점검을 나눠서 보여요
        kept.length || none ? h('details', { class: 'fold', id: 'kept-list' }, h('summary', { text: `문제없는 항목 ${kept.length}개 보기` }),
          h('ol', { class: 'rows', id: 'kept' }, keptRows(kept, e => card(e.kind, e.r, { cls: 'row' }), none))) : null)))),
    // 아래 막대: 화면 아래에 늘 붙어 있어요. 좁은 화면에서는 고른 항목의 띠(pick-bar)가 단추 위에 한 줄로 쌓여요
    h('div', { class: 'bar d-foot result-bar', id: 'result-bar' }, pickBar(), h('div', { class: 'd-in' },
      back,
      h('div', { class: 'd-acts' }, WEBUI ? button('내 캠페인으로', 'd-btn d-sec', showDashboard, { id: 'to-list' }) : null,
        button('고치고 다시 점검', 'd-btn d-pri d-main-act', again, { id: 'edit' })))),
  ];
}

document.body.append(...tidy(getExtension()));              // 크롬 확장 설치 창. 화면을 다시 그려도 그대로 있게 본문 밖에 둬요
render();
// 보관함은 저장소에서 읽어 온 뒤에 한 번 더 그려요. 새로 고친 것이면 보던 화면을 다시 열어요
const placeWas = (history.state || {}).place || (SOURCE ? { view: 'input', pane: 'guide', id: '', held: '' } : null);
if (WEBUI && placeWas) openShell();                    // 첫 화면이 잠깐 보이지 않게
if (VAULT) VAULT.load().then(() => { moving = false; return placeWas ? goTo(placeWas) : render(); });
const askSwitch = () => Api.health().then(() => { if (SOURCE && typeof Panel === 'object') Panel.newer(Api.extension()); render(); });      // 독자 엔진 스위치를 한 번 물어요. 다시 연 캠페인에도 추천 카드·받기 단추가 생겨요
askSwitch();
// 첫 사용 안내를 닫은 적이 있는지. 확장에서는 사진 확인 안내를 본 적이 없으면 한 번 다시 보여 줘요
if (VOICE) VOICE.load();                               // 말투 카드도 저장소에서 읽어요 (그 칸이 스스로 다시 그리고, 머리의 장수도 맞춰요)
// 저장이 안 되면(저장 공간이 꽉 찼거나 브라우저가 막았거나) 화면은 이어 가고 한 줄만 알려요 (2026-12-18 카티 결정). 뜬 창 위에도 보이게 popover로 띄워요
if (typeof Store === 'object') Store.onFail = (text = '이 기기에 저장하지 못했어요') => {
  const old = $('store-fail');
  if (old) old.remove();
  const say = h('p', { class: 'store-fail', id: 'store-fail', role: 'alert', popover: 'manual', text });
  document.body.append(say);
  if (say.showPopover) say.showPopover();
  setTimeout(() => say.remove(), 6000);
};
if (typeof Store === 'object') Store.set(GONE_KEYS);
if (typeof Store === 'object') Store.get([ONBOARD_KEY, PHOTO_NOTICE_KEY, AI_NOTICE_KEY, SHELF_KEY]).then(got => {
  S.aiNotice = !!got[AI_NOTICE_KEY];
  if (got[SHELF_KEY] === false && !matchMedia(NARROW).matches) shelfOpen = false;
  S.onboarded = !!got[ONBOARD_KEY] && (!PHOTOS || !!got[PHOTO_NOTICE_KEY]);
  render();
});

// 자체 시험과 화면 확인용 (평소에는 불러오지 않아요)
if (/^#(selftest|selftest-server|shot-\d)$/.test(location.hash)) document.body.append(h('script', { src: 'selftest.js' }));
