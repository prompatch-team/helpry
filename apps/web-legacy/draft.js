// 초안. 가이드 항목 + (있으면) 말투 카드로 블로거가 고쳐 쓸 초안을 만들어요.
//
// - AI 말투 초안: 서버(ai/draft.py)가 만들어요. 경험·느낌·평가 문장은 블로거가 고쳐 쓸 예시예요. "[예시] "로 시작하고 노란색으로 보여요.
//   [예시] 표시는 서버의 코드가 붙여요 (가이드 안내 문장과 말투 카드의 인사·마무리만 빼고 모두). 복사한 글에도 남아요.
// - 가이드에 생성형 AI 금지 항목이 있는 캠페인도 AI 말투 초안을 만들어요. 고르면 금지로 본 가이드 문장과 함께 먼저 경고하고,
//   "알겠습니다"를 눌러야 만들어요 (2026-12-04 밤 카티 결정. 전에는 이런 캠페인에서 AI 없이 만드는 가이드 뼈대를 줬어요).
// - 2026-12-05 카티 결정: 초안 탭은 없어요. "점검하기"를 누르고 "초안 만들기"를 고르면 확인 창(confirm)이 하나씩 뜬 뒤 만들어요.
//   이 파일의 view는 만든 초안만 보여 줘요.
// - 메모가 없거나 모자라면 고쳐 쓸 예시를 [예시]로 표시해 제안하고, 블로거가 자기 경험으로 바꿔 쓰게 해요.
//   남은 예시 문장은 초안 점검에서 "고칠 것"으로 보여 주고(서버의 p9), 복사할 때도 한 줄 알려요.
// - 바꿀 곳 (2026-12-06 카티 결정): 초안 결과에서는 남은 [예시]를 "고칠 것"이 아니라 "바꿀 곳"으로 따로 보여 주고 문단으로 세요.
//   번호표와 왼쪽 띠는 문단마다 하나, 연한 노랑은 예시 문장에만 칠해요. 서버의 상태 값(p9는 빠짐)과 내 글 점검 결과의 "고칠 것"은 그대로예요.
// - 할 일 (2026-12-06 카티 결정): 초안 위에는 진행 줄 대신 남은 일을 칸으로 보여 줘요 (고칠 것, 예시 문장, 사진 자리, 직접 볼 것. 0인 것은 빼요).
//   복사 단추는 초안 위에 하나예요. 초안을 못 만들었으면 "다시 만들기"로 확인 창을 다시 지나지 않고 한 번 더 해요.
// - 경험은 "초안 만들기"의 질문 창에서만 받아요 (2026-12-18 카티 결정. 전에는 초안 화면의 메모 칸과 "메모로 다듬기"도 있었어요).
//   "답 고쳐서 다시 만들기"를 누르면 질문 창이 전에 적은 답을 채운 채로 열리고, 초안을 새로 만들어요. 지금 초안이 있으면 만들기 전에 한 번 더 물어요.
//   답과 맞는 문장은 [예시] 없이 나와요 (맞는지는 서버의 코드가 답과 대조해서 정해요). 못 채운 자리는 [예시]로 남아요.
// - 마지막 초안과 적은 답은 그 캠페인에 같이 둬요 (2026-12-06 카티 결정. 전에는 저장하지 않았어요). 기기 안에만 있고 캠페인과 같이 지워져요.
//   저장은 받은 도구(tools.keep)가 해요. 이 파일은 저장소를 몰라요. 캠페인을 다시 열면 app.js가 restore로 돌려줘요.
// - 네이버 화면에 자동으로 넣지 않아요. 블로거가 복사해서 직접 붙여 넣어요.
// - AI 기본법 제31조(투명성): 초안을 처음 만들 때 생성형 AI로 만든다고 먼저 알려요(한 번 보면 기억).
//   AI가 만든 초안에는 화면에 늘 "AI로 만든 초안이에요"를 붙여요. 복사한 글에는 그 줄을 넣지 않고(2026-12-01 카티 결정: 그대로 올리면
//   발행 글에 남아요), 복사 단추를 누를 때 "AI로 만든 초안을 복사했어요. 내 경험으로 고쳐 쓴 뒤 올려 주세요."라고 알려요.
// 상태(S)와 서버를 몰라요. 서버에 보내는 일과 복사, 생성형 AI 안내를 봤는지 기억하는 일은 받은 도구(tools)로만 해요.
// 로그인·유료 틀은 없어요 (2026-12-01에 되살리면서 뺐어요. 사용량은 서버가 IP 한도로 막아요).
'use strict';

const Draft = (() => {
  // 가이드가 생성형 AI를 막는지는 조건 목록의 ai_ban 칸으로만 알아요 (2026-12-03). 판단은 가이드를 읽는 서버 코드 한 곳(ai/extract.py)에서 해요.
  // 칸이 없는 옛 저장 캠페인은 화면이 채우지 않아요 (2026-12-04): AI 초안·제목을 청할 때 서버가 가이드 글로 판단하고, 금지면 그 칸을 돌려줘요
  const BAN_NO_QUOTE = '가이드에서 AI 사용을 막는 문장을 직접 확인해 주세요.';     // 걸린 문장 없이 금지로 온 캠페인
  const EXAMPLE_MARK = '[예시] ';      // 예시 문장의 맨 앞 (ai/draft.py의 EXAMPLE_MARK)
  const EXAMPLE_NOTE = '본인 경험으로 바꿔 써 주세요';
  const AI_NOTICE = '이 기능은 생성형 AI(Claude)로 초안을 만들어요.';
  const AI_MARK = 'AI로 만든 초안이에요.';
  // AI 금지 캠페인의 초안 (2026-12-11 카티 결정): 위 줄 대신 이 경고를 보여 줘요. 서버의 금지 판단(초안 결과의 ai_banned)을 써요.
  // 그 칸이 없는 옛 저장 초안은 조건 목록의 ai_ban으로 봐요. "경고" 표시(data-level="warn")만 달고 색은 리릭님이 정해요
  const AI_BAN_MARK = '이 캠페인은 AI 사용을 막고 있어요. 초안은 참고만 하고 내 글로 다시 써 주세요.';
  const banMarked = (d, doc) => (typeof (d && d.ai_banned) === 'boolean' ? d.ai_banned : banned(doc));
  const aiMark = (d, doc, id = 'draft-ai-mark') => (banMarked(d, doc)
    ? h('p', { class: 'ai-mark', id, 'data-level': 'warn', role: 'note', text: AI_BAN_MARK }) : h('p', { class: 'ai-mark', id, text: AI_MARK }));
  const AI_COPIED = 'AI로 만든 초안을 복사했어요. 본인 경험으로 바꿔 쓴 뒤 올려 주세요.';       // AI 초안을 복사할 때 띄우는 안내
  let press = false;                   // 기자단 가이드인지. 겪은 일을 쓰지 않는 글이라 "경험" 대신 "말"로 바꾸라고 해요 (2026-12-19)
  const own = () => (press ? '내 말로' : '내 경험으로');
  const examplesLeft = n => `예시 문장이 ${n}곳 남아 있어요. ${press ? '내 말로' : '본인 경험으로'} 바꿔 써 주세요.`;      // 복사할 때 (be/engine.py의 p9와 같은 말)
  // 만든 초안, 진행 글자, 실패 까닭. 초안과 적은 답은 캠페인에도 둬요 (tools.keep)
  let made = null, busy = '', error = '';
  let memo = '';                       // 질문 창에 적은 답 (한 줄에 하나. 고른 것은 문장, 적은 것은 "[메뉴] 답")
  let turn = 0;                        // forget()마다 하나씩 올라요. AI를 부른 뒤 달라져 있으면 그새 다른 가이드·캠페인으로 간 것이라 받은 초안을 버려요
  const MAKING = '초안을 만들고 있어요';
  let load = null;                     // 만드는 동안의 로딩 (results.js의 loading). 질문 창과 초안 화면이 같은 것을 보여 줘요
  const MAKE_STEPS = ['답을 글 재료로 정리하기', '글 설계 만들기', '초안 쓰기', '가이드와 맞춰 보기'];
  // 앞의 두 단계는 글 설계 답이 올 때까지, 뒤의 두 단계는 초안 답이 올 때까지예요. "가이드와 맞춰 보기"는 초안과 한 번에 와서 시간으로 넘겨요
  const startLoad = (title, steps) => { load = loading({ id: 'draft-busy', title, steps, every: 2000 }); load.to(0, 1); };
  const loadDraft = () => load.to(2, 3);
  const endLoad = () => { if (load) load.stop(); load = null; busy = ''; };
  // 가이드 확인 칸 (2026-12-04 카티 결정): AI 금지로 잡히지 않은 캠페인에서도, AI 초안·추천 제목을 만들기 전에 블로거가 가이드를 봤다고 눌러요.
  // 우리 판단이 금지를 놓칠 수 있어서예요. 이 캠페인을 보는 동안만 기억하고 저장하지 않아요 (다른 가이드·캠페인으로 가면 다시 눌러요)
  let banOk = false;
  const BAN_CHECK = '가이드에 AI 사용 금지가 없는지 확인해 주세요.', BAN_OK = '확인했어요';
  // AI 금지 캠페인의 경고 (2026-12-04 밤 카티 결정): 금지로 잡힌 캠페인도 AI 초안·추천 제목을 막지 않아요. 단추를 누르면 금지로 본 가이드 문장과 함께
  // 먼저 경고하고, "알겠습니다"를 눌러야 만들어요. 누른 것은 이 캠페인을 보는 동안만 기억하고 저장하지 않아요 (다른 가이드·캠페인으로 가면 다시 물어요)
  let banAck = false;
  let clinicAck = false;               // 이 캠페인에서 병원 안내를 봤는지 (캠페인에 같이 둬서 다시 묻지 않아요. 2026-12-30 카티 결정)
  let nameOk = false;                  // 이 캠페인에서 제품 이름을 확인했는지
  let wordsOk = false;                 // 이 캠페인에서 검색어 칸이 있는 창을 지났는지 (캠페인에 검색어와 같이 둬요)
  const BAN_WARN = '이 캠페인은 AI 사용을 막고 있어요.';
  const BAN_WARN_MORE = 'AI로 만든 글은 가이드에 어긋날 수 있어요. 그래도 만들려면 눌러 주세요.';
  const MEMO_MAX = 3000;               // contracts/draft-request의 memo 한도
  const MEMO_PIECES = 150;             // 답의 문장 수 한도. 서버(packages/draft/own.py의 PIECES_MAX)와 같아요
  const manyPieces = text => text.split(/[\n.!?~]+/).filter(x => /[\p{L}\p{N}]/u.test(x)).length > MEMO_PIECES;
  const hasMemo = () => !!memo.trim();
  // 보낼 메모: 질문 창의 이름표("[메뉴] ")는 빼고, 첫 문단에 쓸 경험을 맨 앞에 둬요. 이름표가 같이 가면 서버가 메모의 말로 세어서
  // 지어낸 "메뉴가 다양했어요"에서 [예시] 표시가 빠져요 (2026-12-16)
  const MOMENT = '첫 문단';
  // 직접 적은 때와 사람은 이름표로 바꿔 보내요 (2026-12-19: "이때부터 써 봤어요: 지난달 초"를 AI가 그대로 베껴 말이 어색했어요)
  const SENT_AS = { '이때 다녀왔어요': '다녀온 때', '이때부터 써 봤어요': '쓰기 시작한 때', '같이 갔어요': '같이 간 사람', '이 사람이 썼어요': '쓴 사람',
    '이때 묵었어요': '묵은 때', '이때 먹어 봤어요': '먹어 본 때', '이 사람이 먹었어요': '먹은 사람', '이때부터 들었어요': '듣기 시작한 때', '이 사람이 들었어요': '들은 사람', '이 아이에게 줬어요': '준 대상' };
  const MOMENT_LEAD = '첫 문단에 쓸 경험: ';       // 서버(packages/draft/draft.py의 MOMENT_LEAD)가 이 말로 첫 문단에 둘 답을 알아봐요 (2026-12-19)
  // 병원 글 (2026-12-30 카티 결정): 다른 업종에서 고른 추천할 사람은 AI로 보내지 않아요. 적은 답에는 남아서 업종을 되돌리면 다시 보여요
  const isClinic = doc => ((doc && doc.industry) || {}).kind === '병원';
  const forFans = line => line.startsWith('이런 사람에게 추천해요: ') || Object.values(TRIP).some(t => (t.fans || []).some(x => line === `${x}에게 추천해요`));
  const sentMemo = (text, doc) => {
    const lines = text.split('\n').filter(l => !(isClinic(doc) && forFans(l))), first = line => line.startsWith(`[${MOMENT}] `);
    return [...lines.filter(first).map(l => MOMENT_LEAD + l.slice(MOMENT.length + 3)), ...lines.filter(l => !first(l))].map(l => l.replace(/^\[[^\]]*\] /, '').replace(/^([^:]+)(?=: )/, (all, lead) => SENT_AS[lead] || all)).join('\n').trim();
  };
  const memoPart = doc => (hasMemo() ? { memo: Array.from(sentMemo(memo, doc)).slice(0, MEMO_MAX).join('') } : {});
  // 대가를 받지 않았다는 말 (2026-12-11 카티 결정): 적은 답에 있으면 질문 창에 알려요. 서버는 그 줄을 AI로 보내지 않고 초안에도 넣지 않아요.
  // 무늬는 서버(packages/draft/draft.py의 DENIAL)와 글자 그대로 같아요 (시험이 대조해요)
  const DENIAL = /내\s*돈\s*내\s*산|[내제]\s*돈\s*(?:을\s*)?(?:주고|내고|들여)\s*(?:직접\s*)?(?:산|샀|사|구매|구입|결제)|[내제]\s*돈\s*으로|(?:광고|협찬|체험단)\s*(?:이|가|은|는|도|글이|글은|글도)?\s*(?:절대\s*|전혀\s*)?(?:아님|아니|아닙|아닌)|(?:광고|협찬)\s*(?:은|는|도)?\s*(?:없|X|x|ㄴㄴ)|(?:광고|협찬|제공|대가)\s*(?:을|를|은|는|도)?\s*(?:전혀\s*)?(?:안\s*받|받지\s*(?:않|못)|받은\s*(?:게|것이|건)\s*아니)|대가\s*(?:가|는|도)?\s*없|사비로|자비로|직접\s*(?:구매|샀|사서)|구[매입]\s*(?:후기|리뷰|기)/;
  const DENIED = '협찬 글에는 이 말을 쓸 수 없어요. 초안에는 넣지 않아요.';
  const denialOf = (text, where) => { const m = DENIAL.exec(text || ''); return m ? `${where}"${m[0].trim()}" · ${DENIED}` : ''; };

  const params = c => c.params || {};
  const of = (doc, type) => doc.conditions.filter(c => c.type === type && c.countable !== false);

  // 제품 이름 칸 (#142, 2026-12-04): 초안과 추천 제목을 만들기 전에 제품·가게 이름을 확인받아요. 가이드에서 이름을 못 뽑으면 AI가 엉뚱한 이름을 지어낼 수 있어서예요.
  // 가이드의 "제품명:", "상품명:", "업체명:" 같은 줄 → 정한 이름 표기(이름 표기 항목) 차례로 찾아 채워 두고(AI는 부르지 않아요), 못 찾으면 적어야 만들어요.
  // 빈자리(○○)가 든 이름은 채우지 않아요. 적은 이름은 보관함 캠페인에 같이 두고(app.js), 초안·제목 요청에 실어요
  const PRODUCT_MAX = 60;              // contracts/draft-request의 product_name 한도
  const NAME_LINE = /^[\s\-*•·▶■□◆◇>#]*(?:[[(【]\s*(?:제품|상품|업체|매장|가게|브랜드|캠페인)\s*(?:명|이름)\s*[\])】]\s*[:：\-]?|(?:제품|상품|업체|매장|가게|브랜드|캠페인)\s*(?:명|이름)\s*[:：\-])[ \t]*(.+)$/m;
  const GUIDE_BLANK = /[○◯△□]{2,}|ㅇㅇ|(?<![A-Za-z])(?:OO|XX)(?![A-Za-z])/;     // ai/draft.py의 GUIDE_BLANK와 같아요
  const PRODUCT_HELP = '가이드에서 찾은 이름이에요. 다르면 고쳐 주세요.';
  const PRODUCT_MINE = '이 이름으로 초안을 써요.';
  const PRODUCT_NEED = '가이드에서 이름을 못 찾았어요. 적어야 초안을 만들 수 있어요.';
  function guessProduct(guide, doc) {
    const line = String(guide || '').match(NAME_LINE), read = doc && doc.product_name;      // read: 가이드를 읽으면서 AI가 찾은 이름 (2026-12-19). 옛 결과에는 없어요
    const named = ((doc && doc.conditions) || []).filter(c => c.type === 'exact_phrase').map(c => params(c).allowed);
    const pick = [read, line && line[1], ...named].map(s => (typeof s === 'string' ? s.trim().replace(/[\s.,·]+$/, '') : '')).find(s => s && !GUIDE_BLANK.test(s));
    return pick ? Array.from(pick).slice(0, PRODUCT_MAX).join('') : '';
  }
  const productPart = name => { const s = String(name || '').trim(); return s ? { product_name: Array.from(s).slice(0, PRODUCT_MAX).join('') } : {}; };
  // 이름 칸 하나 (확인 창 안에 들어가요). at: { product() 지금 이름, setProduct(이름, 저장할지) }. 비우면 창의 확인 단추가 꺼져요
  function productBox(id, at, title = '제품·가게 이름') {
    const found = at.found ? at.found() : at.product(), say = v => (!v.trim() ? PRODUCT_NEED : v.trim() === found ? PRODUCT_HELP : PRODUCT_MINE);
    const help = h('p', { class: 'd-name-help', id: `${id}-help`, text: say(at.product()) });
    const input = h('input', { type: 'text', id, class: 'd-inp', autocomplete: 'off', maxlength: String(PRODUCT_MAX),
      placeholder: '가게 이름이나 제품 이름', 'aria-describedby': `${id}-help` });
    input.value = at.product();
    input.addEventListener('input', () => { at.setProduct(input.value, false); help.textContent = say(input.value); });
    input.addEventListener('change', () => at.setProduct(input.value, true));
    return [h('h3', {}, h('label', { for: id, text: title })), input, help];
  }

  // 가이드가 생성형 AI를 막는지: 조건 목록의 ai_ban 칸만 읽어요. 여기서 판단하지 않아요
  const banned = doc => !!(doc && doc.ai_ban && doc.ai_ban.banned === true);
  // 금지로 본 까닭 (결정 21): 걸린 가이드 문장
  function banReason(doc) {
    const q = banned(doc) ? (doc.ai_ban.quotes || []).find(x => x && typeof x.text === 'string' && x.text.trim()) : null;
    return !banned(doc) ? '' : q ? `가이드 문장: "${q.text.trim()}"` : BAN_NO_QUOTE;
  }
  const textOf = draft => draft.blocks.map(b => b.text).join('\n\n');
  // "본문 복사"의 서식 (2027-01-01 카티 결정): 글자와 빈 줄은 textOf와 같고, 소제목은 굵고 크게, 사진·동영상·지도·링크 자리는 다른 색, [예시] 문장은 굵게.
  // 적은 글의 <, >, &는 글자로만 들어가요. 문단 모양(ROW)은 reader.js의 COPIED와 같아요: 이 글을 내 글 칸에 다시 붙이면 글자만 읽어요
  const ROW = '<p style="margin:0;padding:0">';
  const plainHtml = text => text.replace(/[&<>]/g, c => `&#${c.charCodeAt(0)};`).replace(/^ | (?= )| $/gm, '&#160;').replace(/\n/g, '<br>');
  const htmlOf = draft => draft.blocks.map(b => {
    if (b.kind !== 'text') return `${ROW}<span style="color:#1D5FBF">${plainHtml(b.text)}</span></p>`;
    if (isHead(b)) return `${ROW}<b style="font-size:19px">${plainHtml(b.text)}</b></p>`;
    const split = b.parts.map(p => p.text).join(' ') === b.text;
    return ROW + (split ? b.parts.map(p => (p.example ? `<b>${plainHtml(p.text)}</b>` : plainHtml(p.text))).join(' ') : plainHtml(b.text)) + '</p>';
  }).join(`${ROW}<br></p>`);

  // 알림이 말한 문장이 글의 어디인지 (2026-12-22 카티 결정). places: 서버가 알림마다 준 문장. → [[start, end]] 글에 나오는 차례.
  // 자리 번호가 아니라 글자로 찾아서 글을 고친 뒤에도 맞아요. 빈칸과 "[예시]"는 빼고 견주고, 더 긴 문장이나 태그의 일부는 아니에요
  function spotsIn(text, places) {
    const at = [], out = new Map(), skip = /\[예시\]|\s+/g;
    let flat = '';
    for (const m of text.matchAll(/\[예시\]|\s+|[\s\S]/g)) if (m[0].replace(skip, '')) { at.push(m.index); flat += m[0]; }
    for (const p of places.filter(x => x.field !== 'title')) {
      const want = p.text.replace(skip, ''), tag = want.startsWith('#');
      for (let i = want ? flat.indexOf(want) : -1; i >= 0; i = flat.indexOf(want, i + 1)) {
        const last = i + want.length, end = at[last - 1] + 1, before = i ? text.slice(at[i - 1] + 1, at[i]) : '\n', after = last < at.length ? text.slice(end, at[last]) : '\n';
        const cut = (gap, c) => gap.includes('\n') || (gap && (tag || /[.!?~ㅋㅎㅠㅜ]/.test(c)));
        if (cut(before, flat[i - 1]) && cut(after, flat[last - 1])) out.set(at[i], [at[i], end]);
      }
    }
    return [...out.values()].sort((a, b) => a[0] - b[0]);
  }
  // 글자는 그대로 두고 그 자리만 칠해요. 색은 결과 화면의 고른 자리(mark.on) 그대로예요. 처음 칠한 표시를 돌려줘요
  const letters = root => { const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), out = []; while (walk.nextNode()) if (!walk.currentNode.parentElement.closest('.keep')) out.push(walk.currentNode); return out; };
  function paint(root, [start, end]) {
    let at = 0, first = null;
    for (const node of letters(root)) {
      const from = Math.max(start - at, 0), to = Math.min(end - at, node.length);
      at += node.length;
      if (from >= to || node.parentElement.closest('.example-prefix')) continue;
      const range = document.createRange(), mark = h('mark', { class: 'on m-hold at-spot' });
      range.setStart(node, from);
      range.setEnd(node, to);
      range.surroundContents(mark);
      first = first || mark;
    }
    return first;
  }
  const wipe = root => { for (const m of root.querySelectorAll('mark.at-spot')) { const up = m.parentNode; m.replaceWith(...m.childNodes); up.normalize(); } };
  // 초안 화면에서 자리를 찾아 보여 주는 법: 모두 칠하고 i번째로 가요. 글 고치는 화면의 것은 web.js에 있어요
  const inDraft = {
    find: places => [...(places.some(p => p.field === 'title') ? [{ title: true }] : []),
      ...[...document.querySelectorAll('#draft-text > .text')].flatMap(box => spotsIn(letters(box).map(n => n.data).join(''), places).map(range => ({ box, range })))].map((x, i) => ({ ...x, start: i })),
    clear() { const text = document.getElementById('draft-text'), title = document.getElementById('draft-title-text'); if (text) wipe(text); if (title) title.classList.remove('at-spot'); },
    show(hits, i, { focus }) {
      const title = document.getElementById('draft-title-text');
      flashAt(hits.map(x => { if (x.title) title.classList.add('at-spot'); return x.title ? title : paint(x.box, x.range); })[i], focus);
    } };

  // 초안을 점검한 결과와, 고르거나 고친 제목을 다시 본 결과(title_left)를 한 목록으로 봐요.
  // 고칠 것은 이 화면에 두지 않아요. "이 초안으로 점검"에서 보여 줘요 (2026-12-13 카티 결정). 방금 고친 제목에서 걸린 것은 여기서만 알 수 있어서 직접 확인할 것에 둬요
  // 제목을 바꿨으면(title_left가 있으면) 처음 제목을 본 줄(about: title)은 빼고 다시 본 것을 보여 줘요 (2026-12-13 카티 결정: 글자 수가 처음 제목의 것으로 남았어요).
  // 본문에 없는 낱말(words)이 바꾼 제목에도 남아 있으면 그 줄은 그대로 둬요. 표시가 없던 옛 초안은 이름으로 알아봐요
  function leftOf(d) {
    const left = (d && d.left) || [], now = d && d.title_left;
    if (!now) return left;
    const flat = s => s.replace(/\s/g, ''), title = flat(titleNow(d).text);
    const old = x => (x.about === 'title' || x.label === '제목 길이') && !(x.words || []).some(w => title.includes(flat(w)));
    return [...left.filter(x => !old(x)), ...now.map(x => ({ places: [{ text: titleNow(d).text, field: 'title' }], ...x, group: x.group || 'look' }))];
  }
  // 서버에 보낼 초안 요청 (contracts/draft-request 0.9: 말투 카드와, 적은 답이 있으면 memo)
  const requestOf = (card, more = {}) => ({ version: '0.10', style_card: card || null, ...more });

  // 가이드 키워드 (키워드 횟수 항목의 낱말. 긴 것부터 찾아요)
  const keywordsOf = doc => [...new Set(of(doc, 'keyword_count').flatMap(c => params(c).keywords || []).filter(w => typeof w === 'string' && w.trim()))]
    .sort((a, b) => b.length - a.length);
  // 가이드에 없어서 비워 둔 자리(○○)는 회색 칸으로 보여요 (2026-12-16 시안)
  const BLANK = /(○{2,}(?:원|분|시간|개|잔|장|층|번|명|일)?)/;
  const blanks = text => text.split(BLANK).map((s, i) => (i % 2 ? h('span', { class: 'd-blank', text: s }) : s)).filter(s => s !== '');
  // 내 경험으로 바꿀 곳 (2026-12-16 시안): 예시 문장은 차례대로 번호를, 예시가 아닌데 ○○이 든 문장도 세요. [{ part, n, block, head }]. block: 몇 번째 문단, head: 그 위의 소제목
  // 소제목이 하나도 없는 초안은 문단 몇 개씩 묶어요 (2026-12-19: 모두 "글 첫머리" 한 줄로 뭉쳤어요)
  const PART_SIZE = 5;
  function todos(draft) {
    const texts = draft.blocks.filter(b => b.kind === 'text'), bare = !texts.some(isHead);
    let n = 0, head = '글 첫머리';
    return draft.blocks.flatMap((b, block) => {
      if (isHead(b)) head = b.text.trim();
      else if (bare && b.kind === 'text') {
        const from = Math.floor(texts.indexOf(b) / PART_SIZE) * PART_SIZE, to = Math.min(from + PART_SIZE, texts.length);
        head = to - from > 1 ? `${from + 1}~${to}번째 문단` : `${to}번째 문단`;
      }
      return (b.parts.length ? b.parts : [{ text: b.text, example: false }]).filter(p => p.example || BLANK.test(p.text)).map(p => ({ part: p, n: p.example ? ++n : 0, block, head }));
    });
  }
  // 내 글 칸에서 고치는 초안 글을 초안과 같은 모양({ blocks })으로 다시 읽어요 (2026-12-22 카티 결정). 바꿀 곳 카드와 글의 [예시] 표시가 같이 써요.
  // 개수는 점검(p9)처럼 "[예시]" 글자마다 하나예요. 문장의 끝은 초안의 문장이 그대로 있으면 그 문장의 끝이고 (초안 화면과 같아요),
  // 고친 문장이면 다음 "[예시]", 뒤에 이어지는 초안 문장, 문장이 끝나는 자리(packages/extractor/judge.py의 SENTENCE_STOP), 줄 끝 가운데 먼저 오는 곳이에요
  const TAG = EXAMPLE_MARK.trimEnd(), STOP = /[.!?~…](?=\s)/g;
  const HEADLIKE = /^(?![#[]).{1,30}$/, SENTENCE_LIKE = /[.!?…~요다죠음함임됨듯네ㅋㅎㅠㅜ]$/;      // 고친 소제목 (packages/draft/draft.py의 HEAD_MAX·SENTENCE_END와 같은 생각)
  function reread(text) {
    const old = made ? made.draft.blocks : [], lines = text.split('\n'), was = new Map(old.map(b => [b.text.trim(), b]));
    const known = [...new Set(old.flatMap(b => b.parts.map(p => p.text.trim())))].filter(t => t && t.lastIndexOf(TAG) <= 0).sort((a, b) => b.length - a.length);
    const whole = (line, t, i) => line.startsWith(t, i) && !/\S/.test(line[i + t.length] || '');      // 초안의 문장이 그 자리에 그대로 있는지
    const cut = (line, base) => {
      const out = [];
      for (let i = line.search(/\S/); i >= 0 && i < line.length;) {
        const same = known.find(t => whole(line, t, i));
        let end = same ? i + same.length : line.trimEnd().length;
        if (!same) {
          STOP.lastIndex = i;
          const stop = STOP.exec(line), tag = line.indexOf(TAG, i + 1);
          const next = known.map(t => line.indexOf(` ${t}`, i)).filter((k, j) => k > i && whole(line, known[j], k + 1));
          end = Math.min(end, ...next, ...(stop ? [stop.index + 1] : []), ...(tag > i ? [tag] : []));
        }
        out.push({ text: line.slice(i, end), example: line.startsWith(TAG, i), start: base + i, end: base + end });
        const more = line.slice(end).search(/\S/);
        i = more < 0 ? -1 : end + more;
      }
      return out;
    };
    // 초안의 소제목이 글에 없으면(고쳤으면) 소제목처럼 생긴 줄도 소제목으로 봐요. 다 있으면 보지 않아요: 새 줄을 치는 동안 묶음 이름이 바뀌지 않게요
    const there = new Set(lines.map(l => l.trim())), lost = old.some(b => isHead(b) && !there.has(b.text.trim()));
    let at = 0;
    return { blocks: lines.map(line => {
      const start = at, name = line.trim(), b = was.get(name);
      at += line.length + 1;
      if (!name) return null;
      if (!name.includes(TAG)) {
        if (b ? b.kind !== 'text' : /^\[[^\]]*\]$/.test(name)) return { kind: b ? b.kind : 'photo', text: name, parts: [], start };
        if (b ? isHead(b) : lost && HEADLIKE.test(name) && !SENTENCE_LIKE.test(name)) return { kind: 'text', text: name, parts: [{ text: name, from: ['head'], example: false, start, end: start + line.length }], start };
      }
      return { kind: 'text', text: name, parts: cut(line, start), start };
    }).filter(Boolean) };
  }
  // 내 글 칸 뒤에 깔 글: 글자는 칸이 그리고, 여기서는 [예시] 문장의 밑줄과 번호만 보여요 (design.css의 .d-ghost). 바꿀 곳마다 data-todo-at이 있어서 카드에서 그 자리로 가요
  function ghost(text, now) {
    const out = [];
    let at = 0;
    for (const { part, n, block } of todos(now)) {
      const start = part.start ?? now.blocks[block].start, end = part.end ?? start + part.text.length;
      out.push(text.slice(at, start), n
        ? h('mark', { class: 'example d-ex', 'data-todo-at': String(start) }, h('span', { class: 'example-prefix' }, h('b', { 'data-n': String(n) }), TAG), text.slice(start + TAG.length, end))
        : h('span', { 'data-todo-at': String(start) }, text.slice(start, end)));
      at = end;
    }
    return [...out, text.slice(at), '\u200b'];         // 끝의 빈 줄도 칸과 같은 높이가 되게요
  }
  const examplesOf = draft => todos(draft).filter(t => t.n).length;      // 남은 [예시] 문장 수. 질문 창·초안·복사 안내가 같이 쓰고, 점검(p9)과 같은 수예요
  // 예시 문장 하나: 파란 밑줄과 번호(2026-12-16 시안. 전에는 노란색), 그 안의 가이드 키워드는 굵게 (2026-12-02 저녁: 바꿔 쓰다 키워드를 지우지 않게)
  function exampleMark(text, words, n) {
    const marked = text.startsWith(EXAMPLE_MARK), body = marked ? text.slice(EXAMPLE_MARK.length) : text;      // "[예시]"는 따로 떼어 보여요
    const at = words.length ? body.split(new RegExp(`(${words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`)) : [body];
    return h('mark', { class: 'example d-ex', title: EXAMPLE_NOTE, 'data-todo-at': String(n) }, h('b', { 'aria-hidden': 'true', 'data-n': String(n) }),
      marked ? [h('span', { class: 'example-prefix', text: EXAMPLE_MARK.trimEnd() }), ' '] : null, at.map(s => words.includes(s) ? h('strong', { class: 'keyword', text: s }) : blanks(s)));
  }

  // 서버는 "○○를 소개해 드릴게요." 같은 여는 문장도 head로 줘요. 문장은 소제목이 아니에요 (2026-12-19)
  const isHead = b => b.kind === 'text' && b.parts.length > 0 && b.parts.every(p => (p.from || []).includes('head')) && !/[.!]$/.test(b.text.trim());
  // 제목과 그 안의 고칠 자리 (2026-12-06 밤 카티 결정): 고른 추천 제목의 고칠 자리(글귀)는 초안의 title_marks에 둬요.
  // 없는데 제목이 "[예시]"로 시작하면(서버가 경험·평가 말을 본 제목, 옛 초안) 제목 전체가 고칠 자리예요. 제목 칸에는 표시 글자 없이 보여 줘요
  function titleNow(draft) {
    const text = String(draft.title || '').replace(/^\[예시\]\s*/, '');
    const marks = (draft.title_marks || []).filter(p => p && text.includes(p));
    return { text, marks: marks.length ? marks : String(draft.title).startsWith(EXAMPLE_MARK) ? [text] : [] };
  }
  // 본인 경험으로 적을 곳: 예시 문장이 든 문단마다 하나, 제목에 고칠 자리가 있으면 제목도 하나예요. 개수만 보여 줘요 (2026-12-13 카티 결정)
  const places = draft => draft.blocks.filter(b => b.parts.some(p => p.example)).length + (titleNow(draft).marks.length ? 1 : 0);
  // 사진 자리: "[사진 1: 설명]" 블록마다 하나 (번호는 차례대로 코드가 세요)
  const PHOTO_AT = /^\[사진(?: \d+)?(?:: (.*))?\]$/;
  const photos = draft => draft.blocks.filter(b => b.kind === 'photo').map((b, i) => ({ n: i + 1, what: (PHOTO_AT.exec(b.text.trim()) || [])[1] || '', block: b }));
  // 초안 글: 문장을 글자로만 넣어요. 예시 문장은 노란색(mark)으로 ("[예시] " 글자도 그대로 보여요).
  // 예시가 든 문단에는 왼쪽 띠(번호표는 2026-12-13에 뺐어요), 소제목은 굵게, 사진·지도·동영상·링크 자리는 칩, 코드가 넣은 줄(협찬 문구·태그)은 회색 "그대로 둬요".
  // 인사나 메모와 맞는 문장은 예시와 한 문단에 있어도 칠하지 않아요. 복사하는 글(textOf)은 그대로예요
  function body(draft, words = []) {
    const shot = new Map(photos(draft).map(p => [p.block, p])), at = new Map(todos(draft).map(t => [t.part, t]));
    return h('div', { class: 'd-doc draft-text', id: 'draft-text' }, draft.blocks.map((b, at_) => {
      if (b.kind === 'photo') return h('p', { class: 'draft-block photo spot', title: b.text },
        `[사진]${shot.get(b).what ? ` ${shot.get(b).what}` : ''}`);
      if (b.kind !== 'text') return h('p', { class: `draft-block ${b.kind} spot`, text: b.text });
      const n = b.parts.some(p => p.example), keep = b.fixed && !n;
      return h(isHead(b) ? 'h3' : 'p', { 'data-block': String(at_), class: `draft-block text${n ? ' place' : ''}${isHead(b) ? ' head' : ''}${keep ? ' fixed' : ''}` },
        b.parts.length ? b.parts.map((p, i) => [i ? ' ' : null, p.example ? exampleMark(p.text, words, at.get(p).n) : blanks(p.text)]) : blanks(b.text),
        keep ? h('small', { class: 'keep', text: '그대로 둬요' }) : null);
    }));
  }

  // 확인 창 (가운데 뜨는 창 하나. 2026-12-16부터 아래 셋을 한 창에서 물어요)
  // 1) 제품·가게 이름: 가이드에서 찾은 이름을 채워 두고, 이 캠페인을 보는 동안 한 번만 물어요 (적어야 다음으로 가요)
  // 2) AI 금지 캠페인이면 금지로 본 가이드 문장과 경고("알겠습니다"), 아니면 "가이드에 AI 사용 금지가 없는지 확인했어요"
  // 3) notice가 있으면(초안만) 생성형 AI 안내를 처음 한 번. 누른 것은 저장하지 않고 다른 캠페인으로 가면 다시 물어요 (안내를 본 것만 기기에 기억해요)
  // at: { product() 지금 이름, setProduct(이름, 저장할지), words() 적은 검색어, setWords(글) }. 모두 지나면 true, 하나라도 취소하면 false
  // 금지 캠페인의 경고만 (2026-12-06 밤): 초안을 쓰기 전 독자 엔진을 돌릴 때도 써요 (서버가 금지로 새로 알려 줬을 때). 금지가 아니거나 이 캠페인에서 이미 알겠다고 했으면 바로 true
  async function warnBan(doc) {
    if (!banned(doc) || banAck) return true;
    const opener = document.activeElement && document.activeElement.id;
    if (!await modal({ id: 'ban-warn', title: BAN_WARN, lines: [banReason(doc), BAN_WARN_MORE], opener, ok: { label: '알겠습니다', id: 'ban-warn-ok' } })) return false;
    banAck = true;
    return true;
  }
  // 병원이면 질문보다 먼저 한 번 알려요. 막지는 않아요. 본 것은 그 캠페인에 같이 둬요 (app.js의 savedNow)
  async function warnClinic(doc, at, over = false) {
    if (!isClinic(doc) || clinicAck) return true;
    const opener = document.activeElement && document.activeElement.id;
    if (!await modal({ id: 'clinic-warn', title: '병원 체험 후기는 의료법에 걸릴 수 있어요.', opener, over,
      lines: ['치료 효과나 전후 비교는 초안에 넣지 않아요.', '올리기 전에 병원에 광고 심의를 받았는지 확인해 주세요.'], ok: { label: '알겠습니다', id: 'clinic-warn-ok' } })) return false;
    clinicAck = true;
    at.setProduct(at.product(), true);
    return true;
  }
  const SENDS = '가이드와 제품 이름, 적은 검색어, 말투 카드, 적은 답이 AI 서비스(Anthropic)로 가요.';
  // 네이버 데이터랩 검색어 트렌드의 첫 화면이에요. 새 탭으로 열기만 하고, 적은 검색어를 주소에 싣지 않아요
  const WORDS_TREND = 'https://datalab.naver.com/keyword/trendSearch.naver';
  // 확인 창 하나 (2026-12-16 시안 04. 전에는 이름, AI 금지, AI 안내가 하나씩 떴어요): 이 캠페인에서 아직 안 지난 것만 번호를 매겨 보여 줘요.
  // 이름과 검색어(캠페인마다 처음 한 번, 또는 "검색어 바꾸기"), AI 사용 안내(금지 캠페인이면 금지로 본 가이드 문장과 경고, 아니면 가이드를 봤다는 확인, 처음이면 무엇이 AI로 가는지)
  const step = (...kids) => h('div', { class: 'd-dstep' }, h('span', { class: 'd-n', 'aria-hidden': 'true' }), h('div', {}, kids));
  function wordsRow(at) {
    const box = h('input', { type: 'text', id: 'draft-words', class: 'd-inp', autocomplete: 'off', maxlength: '200', 'aria-describedby': 'draft-words-help', placeholder: '예: 해변 카페 추천', value: at.words() });
    return [box, [h('div', { class: 'd-step-top' }, h('h3', {}, h('label', { for: 'draft-words' }, '노리는 검색어 ', h('span', { text: '선택' }))),
      h('a', { class: 'd-trend', id: 'words-trend', href: WORDS_TREND, target: '_blank', rel: 'noopener noreferrer', text: '검색어 찾아보기' })), box,
    h('p', { class: 'd-meta', id: 'draft-words-help', text: '비워 두면 가이드 키워드로 글을 설계해요.' })]];
  }
  async function ask(doc, at, { name = false, words = false, ai = false, send = '', go = '초안 만들기', title = '초안을 만들기 전에 확인해 주세요', line = '한 번만 확인하면 바로 만들어요.', opener = null }) {
    const ban = banned(doc), check = ai && !(ban ? banAck : banOk);
    const [box, wordsKids] = words ? wordsRow(at) : [];
    const agree = check ? h('input', { type: 'checkbox', id: ban ? 'ban-warn-ok' : 'draft-ban-ok' }) : null;
    const note = check ? aiNote(doc) : null;
    const ok = await modal({ id: 'draft-ask', title, lines: [line], opener,
      body: [h('div', { class: 'd-dsteps' }, name ? step(productBox('draft-product', at)) : null, wordsKids ? step(wordsKids) : null,
        check || send ? step(h('h3', { text: 'AI 사용 안내' }), note, send ? h('p', { class: 'd-meta', id: 'ai-notice', text: `${AI_NOTICE} ${send}` }) : null,
          check ? h('label', { class: 'd-agree', for: agree.id }, agree, h('span', { text: ban ? '알겠습니다' : BAN_OK })) : null) : null)],
      ok: { label: go, id: 'draft-ask-ok', on: () => (!name || !!at.product().trim()) && (!agree || agree.checked) } });
    if (!ok) return false;
    if (name) nameOk = true;
    if (box) {
      wordsOk = true;
      at.setWords(box.value.trim());
      const asked = at.asked();
      if (asked) at.keepAsked({ ...asked, words: box.value.trim() });      // 질문 창에 적다 만 검색어도 같이 바꿔요
    }
    if (name || box) at.setProduct(at.product(), true);                // 적은 검색어도 이때 캠페인에 같이 둬요 (app.js의 savedNow)
    if (check) { if (ban) banAck = true; else banOk = true; }
    return true;
  }
  // AI 확인 글: 금지 캠페인이면 금지로 본 가이드 문장과 경고, 아니면 가이드를 확인해 달라는 말
  const aiNote = doc => (banned(doc)
    ? h('div', { class: 'd-note d-note-warn', id: 'ban-warn', role: 'note' }, h('b', { text: BAN_WARN }), h('p', { text: banReason(doc) }), h('p', { text: BAN_WARN_MORE }))
    : h('p', { class: 'd-note' }, `${BAN_CHECK} `, h('br'), '초안의 ', h('span', { class: 'd-ex-word', text: '[예시]' }), ' 문장은 꼭 내 경험으로 바꿔 주세요.'));
  // "검색어 바꾸기": 이름과 검색어만
  const askName = (at, opener) => ask(null, at, { name: true, words: true, go: '이대로 쓰기', title: '이름과 검색어를 바꿔요', line: '다음 초안부터 이 이름과 검색어로 써요.', opener });
  async function confirm(doc, at, notice = null) {
    if (!await warnClinic(doc, at)) return false;
    const name = !nameOk, first = !!notice && !notice.seen();
    if (!name && !first && (banned(doc) ? banAck : banOk)) return true;
    const send = first ? SENDS : '';
    if (!await ask(doc, at, { name, ai: true, send, opener: document.activeElement && document.activeElement.id })) return false;
    if (first) await notice.see();
    return true;
  }

  // ── "초안 만들기"의 질문 창 (2026-12-16 시안 2, 카티 결정) ──
  // 이름·언제·누구와 → 가이드가 꼭 넣으라는 것 → 기억에 남는 순간과 추천할 사람 → 검색어와 AI 확인. 미리 골라 두는 답은 없고, 이름과 마지막 확인만 꼭 있어야 해요.
  // 적은 답은 새 저장 칸 없이 경험 메모 한 줄씩이 돼요 (고른 것은 문장으로, 적은 것은 "[메뉴] 답"). 그래서 다시 열면 메모에서 답을 되찾아요.
  // 질문은 모두 코드로 만들어요 (AI를 부르지 않아요)
  // 방문인지 제품인지는 업종 값(doc.industry)의 만나는 방법으로 정해요 (2026-12-30 카티 결정. 전에는 가이드의 낱말을 세서 짐작했어요). 모르면 방문이에요
  // 기자단(직접 해 보지 않고 자료로 쓰는 글)은 경험을 묻지 않아요
  function tripOf(doc) {
    if (doc && doc.campaign_type === '기자단') return 'press';
    return { ship: 'product', online: 'online' }[((doc && doc.industry) || {}).meet] || 'visit';
  }
  // 네 번째 값은 "직접 적기"에 적은 말 앞에 붙여요 ("이때 다녀왔어요: 지난주 토요일"). 조사를 붙이지 않아 어떤 말도 되고, 다시 열 때 이 말로 되찾아요
  // 업종과 방문·배송마다 말을 바꿔요 (2026-12-30 카티 결정): 숙소는 "언제 묵었나요?", 먹는 것은 "언제 먹어 봤나요?". 서버(own.py의 PICK)가 이 문장들을 고른 답으로 알아봐요
  const ENDS = (s, yes, no) => s + ((s.charCodeAt(s.length - 1) - 0xAC00) % 28 ? yes : no);
  const WENT = x => (x === '혼자' ? '혼자 갔어요' : `${ENDS(x.replace(/와$/, ''), '과', '와')} 같이 갔어요`), DID = verb => x => (x === '나' ? `제가 ${verb}` : `${ENDS(x, '이', '가')} ${verb}`);
  const SINCE = ['오늘 처음', '일주일 안', '한 달 안', '한 달 넘게'], PEOPLE = ['나', '가족', '아이', '친구'];
  const TRIP = {
    visit: { when: ['언제 다녀왔나요?', ['평일 오전', '평일 오후', '주말 오전', '주말 오후'], x => `${x}에 다녀왔어요`, '이때 다녀왔어요'],
      who: ['누구와 갔나요?', ['혼자', '친구', '가족', '연인', '아이와'], WENT, '같이 갔어요'],
      fans: ['혼자 쉬고 싶은 사람', '사진 찍기 좋아하는 사람', '데이트 장소 찾는 사람', '아이와 갈 곳 찾는 사람'] },
    product: { when: ['언제부터 써 봤나요?', SINCE, x => (/안$/.test(x) ? `${x}에 쓰기 시작했어요` : `${x} 써 봤어요`), '이때부터 써 봤어요'],
      who: ['누가 썼나요?', PEOPLE, DID('썼어요'), '이 사람이 썼어요'],
      fans: ['처음 써 보는 사람', '선물을 고르는 사람', '간편한 것을 찾는 사람', '가족과 같이 쓸 사람'] } };
  Object.assign(TRIP, {
    online: { when: ['언제부터 들었나요?', SINCE, x => (/안$/.test(x) ? `${x}에 듣기 시작했어요` : `${x} 들었어요`), '이때부터 들었어요'],
      who: ['누가 들었나요?', PEOPLE, DID('들었어요'), '이 사람이 들었어요'],
      fans: ['처음 배우는 사람', '혼자 공부하는 사람', '퇴근 뒤에 배우는 사람', '짧게 듣고 싶은 사람'] },
    stay: { ...TRIP.visit, when: ['언제 묵었나요?', ['평일', '주말', '연휴'], x => `${x}에 묵었어요`, '이때 묵었어요'],
      fans: ['조용히 쉬고 싶은 사람', '사진 찍기 좋아하는 사람', '연인과 갈 곳 찾는 사람', '아이와 갈 곳 찾는 사람'] },
    food: { when: ['언제 먹어 봤나요?', ['아침', '점심', '저녁', '간식'], x => (x === '간식' ? '간식으로 먹어 봤어요' : `${x}에 먹어 봤어요`), '이때 먹어 봤어요'],
      who: ['누가 먹었나요?', PEOPLE, DID('먹었어요'), '이 사람이 먹었어요'],
      fans: ['혼자 먹는 사람', '간식을 찾는 사람', '선물을 고르는 사람', '가족과 같이 먹을 사람'] },
    lesson: { ...TRIP.visit, fans: ['처음 배우는 사람', '혼자 배우고 싶은 사람', '친구와 같이 배울 사람', '아이와 배울 곳 찾는 사람'] },
    clinic: { ...TRIP.visit, fans: null },          // 병원은 누구에게 추천할지 묻지 않아요 (2026-12-30 카티 결정)
    pet: { ...TRIP.product, who: ['누구에게 줬나요?', ['강아지', '고양이'], x => `${x}에게 줬어요`, '이 아이에게 줬어요'], fans: ['처음 키우는 사람', '선물을 고르는 사람', '간편한 것을 찾는 사람', '여럿을 키우는 사람'] },
    walk: { ...TRIP.visit, who: ['누구와 갔나요?', ['강아지와', '고양이와', '친구', '가족'], WENT, '같이 갔어요'], fans: ['처음 키우는 사람', '뛰어놀 곳을 찾는 사람', '같이 쉬고 싶은 사람', '여럿을 키우는 사람'] } });
  const PET_WAS = ['', ['강아지', '고양이'], DID('써 봤어요'), '이 사람이 썼어요'];      // 12/30 전에 저장한 답 ("강아지가 써 봤어요")도 알아봐요
  const TRIP_AS = { '숙박·여행|visit': 'stay', '교육·도서|visit': 'lesson', '병원|visit': 'clinic', '음식점|product': 'food', '카페·디저트|product': 'food', '식품|product': 'food', '반려동물|product': 'pet', '반려동물|visit': 'walk' };
  const asksFor = doc => { const trip = tripOf(doc); return TRIP[TRIP_AS[`${((doc && doc.industry) || {}).kind}|${trip}`] || trip]; };
  const HINT_MOMENT = '예: 처음 봤을 때 생각보다 커서 놀랐어요';      // 어떤 가게나 제품에도 맞는 말 (2026-12-19 카티 결정)
  const ASK_MAX = 4, ANSWER_MAX = 400, OWN = '직접 적기', OWN_MAX = 30;
  // 가이드 조건에서 물어볼 것: 글로 적으라는 조건만. 사진 조건은 묻지 않고 초안의 사진 자리로만 둬요 (2026-12-19 카티 결정. 전에는 "'착용샷', 어땠나요?"처럼 물었어요). 하지 말라는 것과 사실·형식(가격, 링크, 글자 수 등)은 빼요 (우리 기준 낱말)
  const NOT_ASKED = /(?<![A-Za-z])NG(?![A-Za-z])|않|없|말(?:기|아|것)|금지|하지|빼|링크|태그|지도|주소|문구|기간|등록|제목|글자|키워드|가격|예약|원료|성분|효능|효과|표기|이름|명칭|리뷰|공지|직접 확인|반영|소개|정보|메뉴판|작성|솔직|배너|자연스|말투|구매|결제|[하되][고여는]|해서?\s/;
  const PHOTO_ASK = /사진|촬영|캡[처쳐]|이미지|[가-힣]{2}샷/;      // 글 조건으로 읽힌 사진 줄 ("제품으로 단독 촬영")도 묻지 않아요
  // "메뉴와 창가 자리"를 둘로: 받침에 맞는 와·과만 조사로 봐요 ("사과 케이크"는 나누지 않아요). 뒤가 두 글자뿐이면("꽃 장식과 모양") 혼자서는 무엇인지 몰라서 그대로 둬요
  // 글 조건의 가운뎃점은 나누지 않아요 ("짧은형·긴형 매듭 순서"는 한 가지예요. 2026-12-19)
  const splitTopic = s => s.replace(/([가-힣])([와과])\s+(?!함께|같이|\S{1,2}(?:\s+(?:언급|강조|소개))?\s*$)/g, (all, ch, j) => ((ch.charCodeAt(0) - 0xAC00) % 28 ? '과' : '와') === j ? `${ch},` : all).split(/[,/]|\s및\s/);
  const cleanTopic = s => s.replace(/^[^:：]*[:：]/, '').replace(/에서\s*(?:직접\s*)?찍은\s/, '의 ').replace(/\([^)]*\)/g, ' ').replace(/\d+\s*장(?:\s*이상)?/g, ' ').replace(/(?:에 대한|에 관한)\s*\S*\s*$/, '').replace(/\s*(?:등 \d+가지|언급|강조|중심)\s*$/, '')
    .replace(/(?:사진|모습|장면|컷|필수|포함|이상|\s|:)+$/, '').replace(/\s+/g, ' ').trim().replace(/(?:[는은던]|바른)$/, '$& 장면');      // "손등에 바른" 사진 → "손등에 바른 장면"
  // 묶은 미션에서 겪은 일을 묻는 줄 (2026-12-19: 묶음은 이름만 읽어서 "활용해 본 경험", "전에 쓰던 것과 비교" 같은 줄을 못 물었어요). 먼저 물어요
  const MISSION = /^가이드의 이 내용을 글에 적었는가: /, LIVED = /경험(?:담)?$|(?:써|먹어|입어|만들어|사용해|해)\s*본|[활이사]용한|[활이사]용했|비교해|견줘|직접\s*만든|유용했|좋았던|편했던|느낀/;
  const EMPTY = /^(?:글|본문|제목|필수|대표|순서|구성|형식|문장|문구|내용|미션|지정|조건|포함|넣기|작성|방법|안내|언급|강조|지키기|맞추기|따르기|맞게|대로|쓰기|적기|[\s·,/()])+$/;      // 내용 없는 이름은 무엇을 묻는지 몰라요
  const NOT_LIVED = /않|없|말(?:기|아|것)|금지|하지|빼|링크|태그|가격|원료|성분|효능|효과|부정|[할될] 수 있/;
  // 그런 사정이 있는 사람에게만 하는 줄 ("고양이가 있는 분들은 …"): 블로거가 그런지 몰라서 묻지 않아요 (2026-12-19. 서버의 draft.py IF_HAVE와 같은 무늬)
  const IF_HAVE = /(?:있는|있으신|계신|키우는|키우시는|기르는|기르시는|해당하시는)\s*(?:분|경우|리뷰어|블로거)(?:들|님)*\s*(?:은|는|께서는|이라면|만|에는|엔|에만|,|:)|있(?:으시)?(?:다면|으면|으시면)|있을\s*(?:경우|때|시)|계시(?:다)?면/;
  const onlyIf = c => IF_HAVE.test((c.guide_quote || {}).text || '');
  // 같은 것을 두 번 묻지 않게: 내용 낱말(앞 두 글자)이 절반 넘게 겹치면 같은 질문이에요 (2026-12-19: 말만 조금 다른 두 줄을 둘 다 물었어요)
  const COMMON = new Set(['경험', '활용', '이용', '사용', '방법', '실제', '직접', '자신', '나만', '관련', '내용', '함께']);
  const gist = s => new Set((s.match(/[가-힣A-Za-z0-9]{2,}/g) || []).map(w => w.slice(0, 2)).filter(w => !COMMON.has(w)));
  const alike = (a, b) => { const x = gist(a), y = gist(b), n = [...x].filter(w => y.has(w)).length; return n * 2 > Math.min(x.size, y.size); };
  function livedOf(doc) {
    const lines = doc.conditions.filter(c => c.type === 'judgment' && params(c).about !== 'photo' && !params(c).unverified && MISSION.test(params(c).question) && params(c).question.includes(' / '))
      .flatMap(c => params(c).question.replace(MISSION, '').split(' / ')).map(s => s.replace(/[[\]]/g, '').replace(/\s*(?:을|를)?\s*(?:소개|작성|설명|언급|강조|안내)(?:하기|해\s*주세요)?[.!]?\s*$/, '').trim());
    return lines.filter(s => s.length >= 4 && s.length <= 60 && LIVED.test(s) && !NOT_LIVED.test(s) && !IF_HAVE.test(s) && !PHOTO_ASK.test(s))
      .reduce((out, s) => (out.some(x => alike(x, s)) ? out : [...out, s]), []);
  }
  // 글 순서를 정한 가이드 줄 ("글 순서: 외관 → 메뉴판 → 빵", "외관, 메뉴, 후기 순으로"): 겪어야 쓸 수 있는 장면만 하나씩 물어요 (2026-12-22).
  // 이름이 아니라 가이드 줄에서 읽어요. 이름은 AI가 "글 순서"라고만 붙이기도 해요
  const ORDER_WORD = /(?:글|포스팅|본문|원고|리뷰|작성|콘텐츠)\s*(?:순서|구성|흐름|차례)|순서|순으로/, ORDER_PART = /\s*(?:→|⇒|➡️?|▶|>|->|,|\/)\s*/;
  const NO_SCENE = /지도|위치|오시는|주소|영업|시간|정보|가격|인사|도입|서론|본론|결론|요약|총평|마무리|맺음|후기|협찬|문구|배너|링크|태그|소개|예약|이벤트|제목|키워드|영상|않|금지/;
  const FOOD = /메뉴(?!판)|음식|디저트|음료|커피|라떼|빵|케이크|식사|요리|반찬/;
  function orderOf(c) {
    if (c.type !== 'judgment' || params(c).about === 'photo' || params(c).unverified) return null;
    const mission = MISSION.test(params(c).question);      // 묶은 미션은 "글 순서: …"처럼 분명한 줄만 봐요 ("이용 과정을 순서대로"는 글 순서가 아니에요)
    for (const text of [(c.guide_quote || {}).text || '', mission ? params(c).question.replace(MISSION, '').split(' / ').join('\n') : c.label]) for (const line of text.split('\n')) {
      if (!ORDER_WORD.test(line)) continue;
      const m = /(?:순서|구성|흐름|차례)\s*(?:는|은)?\s*[:：]\s*(.+)/.exec(line) || !mission && /^(.+?)\s*(?:의\s*)?(?:순서|순|차례)(?:대로|로|으로)/.exec(line) || !mission && /(?:순서|구성|흐름|차례)(?:는|은)?\s+(.+)/.exec(line);
      const parts = m ? m[1].split(ORDER_PART).filter(Boolean) : [];
      if (parts.length > 1) return parts;
    }
    return null;
  }
  function scenesOf(parts, room) {
    const list = [...new Set(parts.map(cleanTopic))].filter(t => t && t.length <= 20 && !NO_SCENE.test(t));
    let out = [];
    for (let i = 0; i < list.length; i++) {
      const board = list[i] === '메뉴판' && FOOD.test(list[i + 1] || '');      // 메뉴판은 고른 것을 묻는 칸에 같이 물어요
      out.push(board ? [list[i], list[++i]] : [list[i]]);
    }
    const size = Math.ceil(out.length / room);                 // 칸보다 장면이 많으면 이웃한 장면끼리 한 칸에 물어요 (버리지 않아요)
    if (size > 1) out = Array.from({ length: Math.ceil(out.length / size) }, (_, i) => out.slice(i * size, (i + 1) * size).flat());
    return out.map(g => {
      const last = g[g.length - 1], topic = g.join(', ');
      if (g.length === 2 && g[0] === '메뉴판' && FOOD.test(last)) return { topic, q: `메뉴판에서 무엇을 골랐고, ${last} 맛은 어땠나요?`, hint: ASK_AS.find(([re]) => re.test(last))[2] };
      if (g.length > 1) return { topic, q: `${topic}에서 무엇이 기억에 남았나요?`, hint: HINT_ANY };
      if (FOOD.test(last)) return { topic, q: `${ENDS(last, '은', '는')} 무엇을 골랐고, 맛은 어땠나요?`, hint: ASK_AS.find(([re]) => re.test(last))[2] };
      return { topic, ...askOf(last) };
    });
  }
  function topicsOf(doc) {
    const lived = livedOf(doc), selling = doc.conditions.find(c => c.type === 'judgment' && params(c).about !== 'photo' && !params(c).unverified && !onlyIf(c)
      && SELLING.test(c.label) && !SELLING_NO.test(c.label));
    const first = [...(selling ? [(SELLING.exec(selling.label) || [''])[0].replace(/^(?:제품|상품|업체|매장|가게)[의 ]*/, '')] : []), ...lived], rest = [];
    for (const c of doc.conditions) {
      if (c === selling || onlyIf(c) || orderOf(c) || EMPTY.test(c.label)) continue;
      const p = params(c), raw = c.type === 'judgment' && p.about !== 'photo' && !p.unverified && !PHOTO_ASK.test(c.label) ? c.label : '';
      if (!raw || NOT_ASKED.test(raw.replace('메뉴판', ''))) continue;
      for (const t of splitTopic(raw).map(cleanTopic)) if (t && t.length <= 20 && !NOT_ASKED.test(t) && !first.includes(t) && !rest.includes(t) && !lived.some(x => alike(x, t))) rest.push(t);
    }
    return { first, rest };
  }
  // 칸마다의 질문. 겪은 장면을 적게 물어요 (2026-12-16 카티 결정). 조건 말 뒤에는 받침과 상관없는 "에서"만 붙여요.
  // 맞는 질문이 없는 조건은 어느 조건에나 맞는 말로 물어요 (2026-12-19. 전에는 "○○에서 무엇을 보고"라 글 쓰는 방식 같은 조건에서 어색했어요)
  const ASK_ANY = t => (t.length <= 20 ? `'${t}', 어땠나요?` : thing(t) ? `${thing(t)}, 해 보니 어땠나요?` : '해 보니 어땠나요?'), HINT_ANY = '눈에 띈 점이나 좋았던 점을 한두 문장으로 적어 주세요';
  // 제품의 특장점을 쓰라는 조건 (2026-12-19 카티 결정): "소개" 때문에 안 물었어요. 꼭 쓸 것이라 맨 앞에서 물어요
  const SELLING = /특장점|장점|강점|(?:제품|상품|업체|매장|가게)[의 ]*특징/, SELLING_NO = /단점|않|금지|말(?:기|아|것)|반영/;
  // 묶은 미션의 긴 줄은 무엇을 겪었는지만 짧게 물어요. 자세한 것은 아래 "가이드:" 줄에 있어요 (2026-12-19 카티 결정)
  const thing = t => { const m = /([가-힣A-Za-z0-9]{2,12}?)(?:[을를]|\s중)\s/.exec(`${t} `); return m && !/^(?:내용|경험|방법|과정|자신|실제)$/.test(m[1]) ? m[1] : ''; };
  const ASK_AS = [
    [/^(?=.*(?:특장점|장점|강점|특징)).{1,20}$/, () => '어떤 점이 가장 좋았나요?', '예: 한 손으로 열려서 아침에 편했어요'],
    [/비교해|견줘|비교한/, () => '비교해 보니 무엇이 달랐나요?', '예: 전에 쓰던 것보다 가벼워서 손이 덜 아팠어요'],
    [/^.{9,}[활이사]용/, t => (thing(t) ? `${thing(t)}, 어떻게 써 봤나요?` : '어떻게 써 봤나요?'), '예: 자기 전에 10분씩 따라 해 봤어요'],
    [/^.{9,}만[들든]/, t => (thing(t) ? `${thing(t)}, 만들어 보니 어땠나요?` : '만들어 보니 어땠나요?'), '예: 두 번 만에 모양이 잡혔어요'],
    [FOOD, () => '무엇을 먹었고, 맛은 어땠나요?', '예: 시그니처 라떼. 우유 맛이 진하고 달지 않았어요'],
    [/창가|창밖|전망|테라스|루프탑/, t => `${t}에서 무엇이 보였나요?`, '예: 바다가 바로 보이고 오전에 햇빛이 잘 들었어요'],
    [/외관|입구|간판/, t => `${t}에서 무엇이 먼저 눈에 들어왔나요?`, '예: 하얀 벽에 파란 간판이 멀리서도 보였어요'],
    [/포장|패키지|구성품|상자|박스/, t => `${t}에서 무엇이 먼저 눈에 들어왔나요?`, '예: 상자를 열자 하나씩 따로 싸여 있었어요'],
    [/손등|바른|발림|제형|질감/, null, '예: 손등에 얇게 펴지고 끈적이지 않았어요']];
  const askOf = t => { const hit = ASK_AS.find(([re]) => re.test(t)); return { q: (hit && hit[1] ? hit[1] : ASK_ANY)(t), hint: hit ? hit[2] : HINT_ANY }; };
  const CLINIC_NOT = /전후|변화|달라|개선|호전|통증|아프|비교|추천|효과|만족/;
  function asksOf(doc) {
    const out = [], order = doc.conditions.map(orderOf).find(Boolean), { first, rest } = topicsOf(doc);
    const add = list => { for (const t of list) {
      if (isClinic(doc) && CLINIC_NOT.test(t)) continue;      // 초안에 넣지 않을 것을 적어 달라고 하지 않아요
      const { q, hint } = askOf(t), same = out.find(x => x.q === q);
      if (same) { if (`${same.topic}, ${t}`.length <= 60) same.topic += `, ${t}`; } else if (out.length < ASK_MAX) out.push({ topic: t, q, hint });
    } };
    add(first);                       // 특장점과 묶은 미션 → 글 순서의 장면 → 나머지 조건
    if (order && out.length < ASK_MAX) out.push(...scenesOf(order, ASK_MAX - out.length));
    add(rest.filter(t => !out.some(x => x.topic.split(', ').some(s => s.includes(t) || t.includes(s)))));
    return out;
  }
  // 더 떠올리게 묻는 질문 (2026-12-30 카티 결정): 그 업종의 칸(packages/reader/slots.py)에서 골라요. 첫째가 중심 칸이에요. 이미 답한 것은 빼고 물어요 (우리 기준 낱말)
  // ponytail: 낱말로만 봐요. 돌려 말한 답은 한 번 더 물을 수 있어요
  const FEW_ANSWER_CHARS = 200;        // 서버(packages/draft/draft.py)와 같은 수예요. 이보다 적으면 지어낸 예시로 채워요
  const EAT = /먹(?!색|물)|마[시셨]|맛|한\s?입/, SEAT = /자리|앉|창가|의자|테이블/, SEEN = /처음\s*[봤본보]|첫인상|눈에\s*[띄띈들]|구경|둘러/, KEEP = /냉장|냉동|보관|넣어\s?[두둬뒀]|닦|씻|빨[아았]|세탁/, SIZE = /크기|무게|무거|가벼|커서|작아|넓|좁/, USE = /[써쓰]\s?[보봤]|썼|쓰[는니면]|사용|아침|저녁|매일|마다/, PICKED = /골랐|고르|샀|사\s?왔/;
  const SLOT_ASKS = {
    '대표 메뉴': ['무엇을 먹었고, 맛은 어땠나요?', EAT], '자리': ['앉은 자리에서 무엇이 보였나요?', SEAT], '양과 가격': ['양은 어느 정도였나요?', /양[이은도을]|배불|배가|남겼|인분/], '차리기': ['어떻게 데우거나 차렸나요?', /데[우웠]|끓|구웠|접시|그릇/], '남은 것 보관': ['남은 것은 어떻게 했나요?', /남[은겼긴]|냉장|냉동/],
    '대표 음료와 디저트': ['무엇을 골랐고, 맛은 어땠나요?', EAT], '머문 시간': ['얼마나 머물며 무엇을 했나요?', /시간|책|노트북|오래/], '맛': ['한 입 먹고 무슨 맛이 났나요?', EAT], '보관과 해동': ['어디에 보관하고 어떻게 꺼내 먹었나요?', KEEP], '양': ['한 번에 얼마나 먹었나요?', /개|조각|양[이은도을]|배불|나눠/],
    '사 온 것': ['무엇을 사 왔고, 어떻게 먹었나요?', PICKED], '고르기': ['무엇을 보고 골랐나요?', PICKED], '맛보기': ['맛본 것은 어땠나요?', EAT], '먹는 법': ['어떻게 조리해서 먹었나요?', /끓|데[우웠]|구웠|부[어었]|냄비|물에/],
    '관리 순서': ['어떤 순서로 받았나요?', /먼저|순서|다음|발랐|발라|받았/], '상담': ['무엇을 물어보고 어떻게 골랐나요?', /상담|물어|골랐|설명/], '받고 난 뒤': ['끝나고 무엇을 안내받았나요?', /끝나|나와서|집에|안내/],
    '쓴 느낌': ['써 보니 느낌이 어땠나요?', /느낌|촉촉|끈적|가벼|편[했하]/], '제형과 향': ['손등에 발라 보니 어땠나요?', /제형|향[이은도]|발[라랐]|질감/], '쓰는 순서와 양': ['언제 얼마나 발랐나요?', /아침|저녁|자기\s*전|세수|펌프|방울/],
    '상담과 안내': ['무엇을 물어보고 어떤 안내를 받았나요?', /상담|물어|설명|안내/], '예약과 접수': ['예약과 접수는 어떻게 했나요?', /예약|접수/], '대기': ['얼마나 기다렸나요?', /기다|대기/],
    '객실': ['방에 들어가서 처음 본 것은요?', /방[이은에]|객실|침대|창문/], '욕실': ['욕실에는 무엇이 있었나요?', /욕실|샤워|수건|욕조/], '부대시설': ['방 밖에서는 무엇을 했나요?', /마당|수영|산책|불멍|바비큐/],
    '수업 방식': ['수업은 어떻게 진행됐나요?', /가르쳐|선생|강사|순서|따라|화면/], '만들거나 배운 것': ['무엇을 만들거나 배웠나요?', /만들|만든|배웠|완성/], '난이도와 시간': ['난이도는 어땠나요?', /어려|쉬[웠운워]|힘들/], '과제와 피드백': ['과제를 내고 어떤 답을 받았나요?', /과제|숙제|피드백/],
    '내용 구성': ['가장 많이 본 쪽은 어떤 내용이었나요?', /목차|단원|쪽|내용|장씩/], '공부하는 법': ['언제 얼마나 공부했나요?', /매일|하루|아침|저녁|시간|분씩/], '난이도': ['난이도는 어땠나요?', /어려|쉬[웠운워]|힘들/],
    '써 보기': ['직접 만져 보니 어땠나요?', /만져|앉아|열어|펴\s?[보봤]|써\s?[보봤]/], '둘러보기': ['무엇이 먼저 눈에 띄었나요?', SEEN], '고른 것': ['무엇을 골랐고, 왜 골랐나요?', PICKED],
    '쓰는 장면': ['주로 언제 어디서 쓰나요?', USE], '조립과 놓기': ['어디에 놓고 어떻게 맞췄나요?', /조립|나사|놓[았고아]|설치/], '크기와 무게': ['들거나 놓아 보니 크기가 어땠나요?', SIZE], '손질과 보관': ['어떻게 닦고 어디에 두나요?', KEEP],
    '눌러 보기': ['직접 눌러 보니 어땠나요?', /눌러|눌렀|켜|틀[어었]|화면/], '설치와 첫 설정': ['처음 켤 때 무엇을 했나요?', /연결|설치|설정|충전|꽂/], '크기와 소리': ['소리나 크기는 어땠나요?', /소리|소음|시끄|조용|크기|커서|작아/],
    '입거나 들어 보기': ['입거나 들어 보니 어땠나요?', /입[어었]|들어|신[어었]|맞[았는]/], '입거나 든 모습': ['입거나 들어 보니 어땠나요?', /입[어었]|들[어었]|신[어었]|[메멨맸]/], '소재와 마감': ['만져 보니 어땠나요?', /만[져지졌]|재질|소재|바느질|부드/], '크기와 수납': ['무엇을 넣어 봤나요?', /넣[어었]|들어가|크기|주머니/],
    '놀이 공간': ['아이가 무엇을 하며 놀았나요?', /놀[았고이]|뛰[어었]|미끄럼|볼풀/], '보호자 자리': ['그동안 어디에서 기다렸나요?', SEAT], '이용 안내': ['들어갈 때 무엇을 챙겼나요?', /입장|양말|접수|챙/], '세척과 보관': ['어떻게 닦고 어디에 두나요?', KEEP],
    '우리 아이 반응': ['우리 아이는 처음에 어떻게 했나요?', /꼬리|달려|뛰어|냄새|숨[었어]|좋아|핥/], '노는 공간': ['어디에서 무엇을 하며 놀았나요?', /마당|잔디|놀[았고이]|뛰/], '주거나 쓰는 장면': ['언제 얼마나 줬나요?', /줬|주[었니면고]/], '보관과 손질': ['뜯은 뒤에는 어디에 두나요?', KEEP],
    '해 본 것': ['직접 해 본 것은 무엇인가요?', /해\s?[보봤]|만들|찍[었어]/], '받은 것': ['무엇을 받거나 골랐나요?', /받[았은]|골랐|샀/], '첫인상': ['처음 봤을 때 무엇이 눈에 띄었나요?', SEEN], '크기와 보관': ['어디에 두고 쓰나요?', KEEP] };
  const NUDGE = {
    '음식점|visit': '대표 메뉴,자리,양과 가격', '음식점|ship': '대표 메뉴,차리기,남은 것 보관', '카페·디저트|visit': '대표 음료와 디저트,자리,머문 시간', '카페·디저트|ship': '맛,보관과 해동,양',
    '식품|visit': '고르기,맛보기,사 온 것', '식품|ship': '맛,먹는 법,양', '뷰티·관리|visit': '관리 순서,상담,받고 난 뒤', '뷰티·관리|ship': '쓴 느낌,제형과 향,쓰는 순서와 양', '병원|visit': '상담과 안내,예약과 접수,대기',
    '숙박·여행|visit': '객실,욕실,부대시설', '교육·도서|visit': '수업 방식,만들거나 배운 것,난이도와 시간', '교육·도서|ship': '내용 구성,공부하는 법,난이도', '교육·도서|online': '수업 방식,과제와 피드백,난이도와 시간',
    '생활·리빙|visit': '써 보기,둘러보기,고른 것', '생활·리빙|ship': '쓰는 장면,조립과 놓기,손질과 보관', '가전·디지털|visit': '눌러 보기,둘러보기,고른 것', '가전·디지털|ship': '쓰는 장면,설치와 첫 설정,크기와 소리',
    '패션·잡화|visit': '입거나 들어 보기,둘러보기,고른 것', '패션·잡화|ship': '입거나 든 모습,소재와 마감,크기와 수납', '육아·키즈|visit': '놀이 공간,보호자 자리,이용 안내', '육아·키즈|ship': '쓰는 장면,소재와 마감,세척과 보관',
    '반려동물|visit': '우리 아이 반응,노는 공간,보호자 자리', '반려동물|ship': '우리 아이 반응,주거나 쓰는 장면,보관과 손질', '기타|visit': '해 본 것,둘러보기,받은 것', '기타|ship': '쓰는 장면,첫인상,크기와 보관' };
  function nudgeOf(doc, said) {
    const at = (doc && doc.industry) || {};
    return tripOf(doc) === 'press' ? [] : (NUDGE[`${at.kind}|${at.meet}`] || NUDGE['기타|visit']).split(',').map(x => SLOT_ASKS[x]).filter(([, told]) => !told.test(said)).map(([q]) => q);
  }
  // 겪은 일을 몇 개 적었는지 (2026-12-30 카티 결정. 전에는 글자 수였어요). "콩고물 쏟음, 창가 못 앉음"처럼 끊어 적어도 하나씩 세고, "밤, 대추, 잣이 들어 있었어요"처럼 늘어놓은 것은 하나예요.
  // ponytail: 끝말로만 봐요. 쉼표도 마침표도 없이 이어 적은 "커피 마심 책 읽음"은 하나로 세요
  const NOUN_M = /(?:기름|여드름|처음|다음|마음|요즘|지금|조금|사람|이름|크림|그림|구름|여름|주름|얼음|아침|점심|가슴|모임|게임|타임|양념|기념|느낌|바람|보람|책임|필름|가끔|무침|튀김|조림|볶음|비빔|싸움|웃음|걸음|믿음|졸음|울음|포함|명함|[관납]함|우편함|[품템럼램폼컴범륨])$|^(?:찜|김|햄|잼|룸|폼|솜|틈|홈|밤|힘|꿈|몸|참|잠|땀|담|님|점|짐|섬|금|쌈|껌|팀)$/;
  const closed = s => {
    const words = s.trim().split(/\s+/), w = words[words.length - 1] || '', m = (w.charCodeAt(w.length - 1) - 0xAC00) % 28 === 16 && !NOUN_M.test(w);
    return /(?:[가-힣]요|니다|[했었았였있없같좋많]다)$/.test(w) || m && (words.length > 1 || /[음함됨]$/.test(w)) || words.length > 1 && /(?:고|매콤|달콤|새콤|고소|시원|친절|깔끔|깨끗|조용|불편|편안|촉촉|바삭|쫄깃|푸짐|만족|넉넉|별로|굿|최고|도착|퇴실|주문|구매|완료|출발|입장|성공|실패)$/.test(w);
  };
  function deedsOf(text) {
    let n = 0;
    for (const line of String(text || '').split(/\n|(?<=[가-힣)])[.!?~]+|[.!?]+(?=\s|$)|[ㅋㅎㅠㅜ]{2,}|(?<=[가-힣](?:[어아여해예에네]요|습니다)|[가-힣][었았였했있없됐갔왔봤줬]음|\s[있없]음)\s+/)) {
      let left = '';
      for (const part of line.split(/(?<!\d),|,(?!\d)|\s\/\s/)) {
        left = `${left} ${part}`.trim();
        if (closed(part)) { n += 1; left = ''; }
      }
      if (/[가-힣]{2}|[가-힣]\s*[가-힣]/.test(left)) n += 1;
    }
    return n;
  }
  const oneLine = s => s.replace(/\s+/g, ' ').trim();
  const MORE = '더 적고 싶은 이야기';
  // [예시] 없이 가이드 글자 수를 채우려면 얼마나 적어야 하는지 어림해요 (2026-12-22 카티 결정): 가이드 글자 수에서, 가이드에 적힌 내용으로 채워지는 만큼을 빼요.
  // ponytail: 가이드의 글 조건 글자 수로만 어림해요 (우리 기준 숫자). 실제와 크게 다르면 초안을 만든 기록으로 다시 맞춰요
  function answerNeed(doc) {
    const p = of(doc, 'length').map(params).filter(x => Number.isInteger(x.min)).sort((a, b) => b.min - a.min)[0], most = Math.min(...of(doc, 'length').map(x => params(x).max).filter(Number.isInteger)),
      goal = p ? p.min : Number.isFinite(most) ? Math.min(doc.suggested_chars || 1000, Math.floor(most * 0.8)) : doc.suggested_chars;      // 최대만 있으면 초안의 목표와 같은 수 (draft.py want_chars)
    if (!goal) return 0;
    const lines = doc.conditions.filter(c => c.type === 'judgment' && !params(c).about && !params(c).unverified)
      .flatMap(c => (MISSION.test(params(c).question) ? params(c).question.replace(MISSION, '').split(' / ') : [(c.guide_quote || {}).text || ''])).filter(s => !/않|금지|마세요|말아|주의|삭제|유지|불가|제한|포스팅|본문|작성|첨부|기재|삽입/.test(s));
    const told = Math.min(goal * 0.4, 100 + 1.1 * [...new Set(lines)].join('').length);
    // 어림만큼 적고도 글이 조금 모자란 일이 있어서 100자를 더 불러요 (2026-12-22 카티 결정)
    return Math.max(300, Math.round((goal - told) / 50) * 50) + 100;
  }
  // 글자 수가 모자랄 때 (2026-12-22 카티 결정): 몇 자 모자란지와, 비었거나 짧게 적은 질문을 알려요. 지어낸 말로 채우지 않아서 짧은 글이 그대로 나와요
  function shortNote(doc, d) {
    const n = (d.progress || {}).chars_short || 0;
    if (!n || !doc) return '';
    if (press) return `${n.toLocaleString()}자 모자라요. 가게나 제품을 소개하는 문장을 글에 직접 더 적어 주세요.`;      // 겪은 장면을 묻지 않는 글이에요 (2026-12-29)
    const said = t => { const line = memo.split('\n').find(x => x.startsWith(`[${t}] `)); return line ? line.length - t.length - 3 : 0; };
    const thin = [...asksOf(doc).map(a => [a.topic, a.topic]), [MOMENT, '기억에 남는 순간']].filter(([t]) => said(t) < 100).sort((a, b) => said(a[0]) - said(b[0])).slice(0, 2).map(x => `'${x[1]}'`);
    return `${n.toLocaleString()}자 모자라요. ${thin.length ? `${thin.join(', ')} 장면을` : '그때 본 것이나 한 일을'} 더 적으면 채워져요.`;
  }
  // 고르는 단추들. many가 아니면 하나만. 고른 것을 다시 누르면 풀려요. values()는 고른 글자들이에요
  // 끝의 "직접 적기"를 누르면 짧은 칸이 열려요 (2026-12-19 카티 결정). typed()는 그 칸의 말이고, 안 골랐으면 비어요. wrote: 전에 적은 말
  function picks(list, was, many, title, id, wrote) {
    const on = new Set(), box = h('input', { type: 'text', id, class: 'd-inp d-own', autocomplete: 'off', maxlength: String(OWN_MAX), placeholder: `${OWN_MAX}자까지 적을 수 있어요`, 'aria-label': `${title} ${OWN}` });
    const draw = () => { buttons.forEach(b => b.setAttribute('aria-pressed', String(on.has(b.textContent)))); box.hidden = !on.has(OWN); };
    const buttons = [...list, OWN].map(x => button(x, 'd-choice', () => { const had = on.has(x); if (!many) on.clear(); if (had) on.delete(x); else on.add(x); draw(); if (x === OWN && !had) box.focus(); }));
    const reset = () => { on.clear(); for (const x of list) if (was.includes(x)) on.add(x); if (wrote) on.add(OWN); box.value = wrote; draw(); };
    reset();
    return { node: [h('div', { class: 'd-choices', role: 'group', 'aria-label': title }, buttons), box], values: () => list.filter(x => on.has(x)), typed: () => (on.has(OWN) ? oneLine(box.value) : ''), reset };
  }
  // notice: 생성형 AI 안내를 봤는지 기억하는 도구. create(): 확인한 뒤 초안을 만드는 일 (app.js).
  // 돌려주는 값: 만들기를 시작했으면 true (창을 먼저 닫아도), 그 전에 닫으면 false예요. 닫으면 아무것도 바꾸지 않아요
  // was: 창에서 업종을 바꿨을 때 이어 갈 답과 검색어예요. 적은 답은 그대로 두고 질문만 새 업종에 맞춰 다시 열어요 (2026-12-30)
  async function questions(doc, at, notice, create, was = null) {
    // 창에서 병원으로 바꾼 것이면 안내를 닫아도 적은 답을 잃지 않게 이어 가고, "초안 만들기"를 누를 때 다시 알려요
    if (!await warnClinic(doc, at) && !was) return false;
    was = was || at.asked() || { memo, words: at.words() };      // 적다 만 답이 있으면 그것부터 (2026-12-30)
    press = !!doc && doc.campaign_type === '기자단';
    const lived = tripOf(doc) !== 'press', t = asksFor(doc), asks = lived ? asksOf(doc) : [];
    const rest = was.memo.split('\n');                 // 적어 둔 답에서 이 질문들의 줄을 꺼내요. 남은 줄(없앤 메모 칸에 적었던 것)은 아래 "더 적을 것" 칸에 채워요
    const take = ok => { const i = rest.findIndex(ok); return i < 0 ? '' : rest.splice(i, 1)[0]; };
    const held = isClinic(doc) ? rest.filter(forFans) : [];      // 화면에도 AI에도 안 가지만 적은 답에는 남겨요
    for (const l of held) take(line => line === l);
    const answers = [];                                // 메모 줄을 만드는 것들 (줄 목록을 돌려줘요)
    // kin: 업종을 바꿔서 질문의 말이 달라져도 고르거나 적은 때와 사람은 새 질문으로 이어 가요 ("주말 오전에 다녀왔어요" → 숙소의 "직접 적기"에 "주말 오전").
    // 가서 쓰는 글과 받아서 쓰는 글끼리는 뜻이 달라서("친구와 갔어요"와 "친구가 썼어요") 잇지 않고 "더 적고 싶은 이야기"에 남겨요
    const chips = ([title, list, say, lead], id, many = false, kin = []) => {
      const chosen = list.filter(x => take(line => line === say(x)));
      let wrote = take(line => [lead, ...kin.map(k => k[3])].some(x => line.startsWith(`${x}: `))).replace(/^[^:]+: /, '');
      for (const [, others, say2] of kin) {
        const x = !chosen.length && !wrote && others.find(y => (list.includes(y) || !/^(?:나|혼자)$/.test(y)) && take(line => line === say2(y)));
        if (x && list.includes(x)) chosen.push(x); else if (x) wrote = x;
      }
      const head = `${lead}: `, p = picks(list, chosen, many, title, id, wrote);
      answers.push(() => [...p.values().map(say), ...(p.typed() ? [head + p.typed()] : [])]);
      return p;
    };
    const area = (label, id, hint, max, cls = '') => {
      const el = h('textarea', { id, class: `d-ta${cls}`, maxlength: String(max), placeholder: hint, spellcheck: 'false' }), mark = `[${label}] `, old = take(line => line.startsWith(mark)).slice(mark.length);
      el.value = old;
      answers.push(() => (oneLine(el.value) ? [mark + oneLine(el.value)] : []));
      return { el, reset: () => { el.value = old; } };
    };
    const sub = (kids, cls = 'd-qsub') => h('p', { class: cls }, kids);
    const page = (title, line, kids, fields = null) => ({ fields, node: h('section', { class: 'd-qpage' }, title ? h('h3', { class: 'd-qt', tabindex: '-1' }, title) : null, line ? h('p', { class: 'd-qs', text: line }) : null, kids) });
    const pages = [];
    {
      const goes = x => x.who[3] === TRIP.visit.who[3], kin = part => (part === 'who' && t === TRIP.pet ? [PET_WAS]
        : Object.values(TRIP).filter(x => goes(x) === goes(t) && !(part === 'who' && x === TRIP.pet)).map(x => x[part]));
      const when = lived && chips(t.when, 'draft-own-when', false, kin('when')), who = lived && chips(t.who, 'draft-own-who', false, kin('who'));
      pages.push(page(null, null, [at.industryRow('draft-industry', () => { again = { memo: whole(), words: box.value }; finish('again'); }), h('div', { class: 'd-qname' }, productBox('draft-product', at, '어느 가게(제품) 글인가요?')),
        lived ? [sub(t.when[0]), when.node, sub(t.who[0]), who.node] : null]));
    }
    if (asks.length) {
      const boxes = asks.map((a, i) => area(a.topic, `draft-ask-${i}`, a.hint, ANSWER_MAX));
      pages.push(page('가이드가 꼭 넣으라는 것, 겪은 대로 적어 주세요', '본 것과 한 일을 차례대로 적으면 그대로 글이 돼요.',
        asks.map((a, i) => [sub([h('label', { for: `draft-ask-${i}`, text: a.q }), h('span', { class: 'd-from', text: `가이드: ${a.topic}` })]), boxes[i].el]), boxes));
    }
    if (lived) {
      const moment = area(MOMENT, 'draft-ask-moment', HINT_MOMENT, ANSWER_MAX, ' d-ta-l'), fans = t.fans && chips(['누구에게 추천하고 싶나요?', t.fans, x => `${x}에게 추천해요`, '이런 사람에게 추천해요'], 'draft-own-fans', true);
      pages.push(page(h('label', { for: 'draft-ask-moment', text: '가장 기억에 남는 순간 하나를 알려 주세요' }), '글에서 그 장면에 맞는 자리에 들어가요.',
        [moment.el, fans ? [sub(['누구에게 추천하고 싶나요? ', h('span', { class: 'd-opt-word', text: '여러 개 골라도 돼요' })]), fans.node] : null], [moment, fans].filter(Boolean)));
    }
    const left = rest.join('\n').trim();              // 질문에 없는 줄. 보이지 않는 채로 AI로 보내지 않게 칸으로 보여 줘요
    // 맨 끝에 "더 적고 싶은 이야기" 칸 하나 (2026-12-22 카티 결정). 전에 적어 둔 줄이 있으면 여기에 채워요. 겪은 일을 안 묻는 기자단은 그 줄이 있을 때만 보여요
    // 물을 것이 적은 가이드는 칸을 다 채워도 필요한 만큼 못 적어서, 그때만 이 칸을 넓혀요
    const enough = h('p', { class: 'd-meta', id: 'draft-ask-enough', role: 'status' }), needs = answerNeed(doc);
    const roomy = Math.max(ANSWER_MAX, needs - (asks.length + 1) * ANSWER_MAX + 200);
    const more = left || lived ? h('textarea', { id: 'draft-ask-more', class: 'd-ta d-ta-l', maxlength: String(roomy), placeholder: '질문에 없던 장면이나 아쉬웠던 점도 좋아요', spellcheck: 'false' }) : null;
    if (more) more.value = left;
    const hints = h('p', { class: 'd-meta', id: 'draft-more-asks', hidden: true });      // 답이 적을 때 더 떠올리게 묻는 질문. 마지막 쪽을 열 때 정해요
    const ban = banned(doc), [box, words] = wordsRow(at);
    box.value = was.words;
    const agree = h('input', { type: 'checkbox', id: ban ? 'ban-warn-ok' : 'draft-ban-ok' });
    pages.push(page('마지막으로 확인해 주세요', null, [more ? [sub(h('label', { for: 'draft-ask-more', text: MORE })), hints, more, lived ? enough : null] : null, h('div', { class: 'd-qwords' }, words), aiNote(doc),
      h('label', { class: 'd-agree', for: agree.id }, agree, h('span', { text: ban ? '알겠습니다' : BAN_OK })),
      h('p', { class: 'd-meta', id: 'ai-notice', text: `${AI_NOTICE} ${SENDS}` })]));

    let at_ = 0, finish = null, began = false, closed = false, again = null;
    const bars = pages.map(() => h('i')), count = h('p', { class: 'd-qn', role: 'status' });
    const denial = h('p', { class: 'field-err', id: 'draft-ask-denial', role: 'alert' });
    const skip = button('이 질문 건너뛰기', 'd-skip', () => { for (const f of pages[at_].fields) f.reset(); go(at_ + 1); }, { id: 'draft-ask-skip' });
    const no = button('취소', 'quiet', () => finish(false), { id: 'draft-ask-cancel' }), back = button('이전', 'quiet', () => go(at_ - 1), { id: 'draft-ask-back' });
    const next = button('다음', 'primary', () => go(at_ + 1), { id: 'draft-ask-next' }), make_ = button('초안 만들기', 'primary', () => start(), { id: 'draft-ask-ok' });
    const foot = (...kids) => h('div', { class: 'modal-row' }, kids);
    const root = h('div', { class: 'd-q' }, h('div', { class: 'd-qbar', 'aria-hidden': 'true' }, bars), count, pages.map(p => p.node), denial,
      h('div', { class: 'd-qfoot' }, h('div', {}, skip), foot(no, back, next, make_)));
    const lines = () => answers.flatMap(a => a());
    const whole = () => [...lines(), more ? more.value.trim() : '', ...held].filter(Boolean).join('\n');
    const few = () => lived && sentMemo(whole(), doc).replace(/\s/g, '').length < FEW_ANSWER_CHARS;      // 서버의 few_answers와 같은 셈이에요
    function sync() {
      const nameless = !at.product().trim() || !at.industry(), long = Array.from(sentMemo(whole(), doc)).length > MEMO_MAX, many = manyPieces(sentMemo(whole(), doc));
      next.disabled = nameless;
      make_.disabled = nameless || !agree.checked || long || many;
      const say = denialOf(whole(), '적은 답의 ') || (long ? `적은 답을 모두 합쳐 ${MEMO_MAX.toLocaleString()}자까지 보낼 수 있어요. 조금 줄여 주세요.` : many ? `적은 답이 너무 잘게 나뉘어 있어요. 짧은 문장을 이어서 ${MEMO_PIECES}문장 안으로 줄여 주세요.` : '');
      if (denial.textContent !== say) denial.textContent = say;
      // 글자 수 대신 겪은 일의 수를 알려요. 적으면 막지 않고 이 줄에서 한 번만 말해요 (2026-12-30 카티 결정)
      const n = [...root.querySelectorAll('textarea')].reduce((sum, el) => sum + deedsOf(el.value), 0);      // 고른 단추는 세지 않아요
      const told = n ? `겪은 일 ${n}개 적었어요.${few() ? ' 더 적으면 [예시]가 줄어요.' : ''}` : '겪은 일을 적으면 [예시]가 줄어요.';
      if (enough.textContent !== told) enough.textContent = told;
      clearTimeout(keeping);
      keeping = setTimeout(keepAnswers, 300);
    }
    // 적은 답은 적는 대로 그 캠페인에 둬요. 창을 닫거나 새로 고쳐도 다시 열면 그대로예요 (2026-12-30). 바뀐 것이 없으면 두지 않아요
    const typed = () => ({ memo: whole(), words: box.value.trim(), name: at.product() });
    let keeping = 0, kept = JSON.stringify(typed());
    function keepAnswers() {
      clearTimeout(keeping);
      const now = typed();
      if (JSON.stringify(now) === kept) return;
      kept = JSON.stringify(now);
      at.keepAsked(now);
    }
    function go(i) {
      at_ = i;
      const last = i === pages.length - 1;
      pages.forEach((p, n) => { p.node.hidden = n !== i; });
      bars.forEach((b, n) => { b.className = n <= i ? 'on' : ''; });
      count.textContent = `질문 ${i + 1} / ${pages.length}`;
      Object.assign(no, { hidden: i > 0 });
      back.hidden = i === 0;
      next.hidden = last;
      make_.hidden = !last;
      skip.hidden = !pages[i].fields;
      const ideas = last && more && few() ? nudgeOf(doc, [...lines().filter(l => l.startsWith('[')), more.value, ...asks.map(a => a.q)].join('\n')) : [];      // 앞에서 물은 것은 다시 묻지 않아요
      hints.hidden = !ideas.length;
      hints.textContent = ideas.length ? `이런 것도 떠올려 보세요. ${ideas.join(' ')}` : '';
      sync();
      const first = pages[i].node.querySelector('textarea, input[type="text"]');
      if (first && root.isConnected) first.focus();
    }
    // 만드는 동안, 끝, 실패를 같은 창에서 보여 줘요. 창의 이름(제목)도 같이 바꿔요
    const turnTo = (title, kids, focus) => {
      const dlg = root.closest('dialog');
      if (!dlg) return;
      dlg.classList.add('d-run');
      dlg.querySelector(`#${dlg.id}-title`).textContent = title;
      root.replaceChildren(...tidy(kids));
      if (focus) focus.focus();
    };
    const top = (mark, id, title, line, role) => h('div', { class: 'd-load-top' }, h('span', { class: mark, 'aria-hidden': 'true' }), h('div', {}, h('h2', { class: 'd-load-t', id, text: title }), line ? h('p', { class: 'd-meta', id: `${id}-line`, role, text: line }) : null));
    async function run() {
      startLoad(MAKING, MAKE_STEPS);                   // make가 이 로딩을 이어서 써요
      const working = create();
      turnTo(MAKING, [load && load.node], load && load.node.querySelector('.d-load-t'));
      await working;
      if (closed) return;
      if (error) {
        const again = button('다시 만들기', 'primary', run, { id: 'draft-ask-retry' });
        return turnTo('초안을 만들지 못했어요', [top('d-bad', 'draft-ask-fail', '초안을 만들지 못했어요', error, 'alert'), foot(button('닫기', 'quiet', () => finish(true), { id: 'draft-ask-close' }), again)], again);
      }
      const n = made ? examplesOf(made.draft) : 0, see = button('초안 보기', 'primary', () => finish(true), { id: 'draft-ask-see' });
      turnTo('초안이 준비됐어요', [top('d-good', 'draft-ask-ready', '초안이 준비됐어요', n ? `[예시] 문장 ${n}곳을 ${own()} 바꿔 주세요.` : '한 번 읽어 보고 올려 주세요.', 'status'),
        h('ol', { class: 'd-lsteps' }, MAKE_STEPS.map(name => h('li', { class: 'done' }, h('span', { class: 'd-m', 'aria-hidden': 'true' }), name))), foot(see)], see);
    }
    async function start() {
      if (began || make_.disabled) return;
      // 초안이 이미 있으면 새로 만들기 전에 한 번 더 물어요 (2026-12-18 카티 결정). 취소하면 질문 창으로 돌아와요
      if (made && !await modal({ id: 'draft-redo', title: '지금 초안에서 고친 내용은 사라져요', lines: ['고른 제목과 고친 글도 새 초안으로 바뀌어요.'], opener: 'draft-ask-ok', over: true,
        ok: { label: '새로 만들기', id: 'draft-redo-ok' } })) return;
      if (!await warnClinic(doc, at, true)) return;
      if (began || closed) return;
      began = true;
      keepAnswers();
      nameOk = wordsOk = true;
      const before = memo;
      memo = whole();
      if (memo !== before && at.answered) at.answered();      // 답이 바뀌면 글 설계도 그 답으로 다시 받아요 (2026-12-19)
      at.setWords(box.value.trim());
      at.setProduct(at.product(), true);                // 적은 이름과 검색어는 이때 캠페인에 같이 둬요 (app.js의 savedNow)
      if (ban) banAck = true; else banOk = true;
      if (!notice.seen()) await notice.see();
      await run();
    }
    root.addEventListener('input', sync);
    root.addEventListener('change', sync);
    root.addEventListener('click', sync);
    root.addEventListener('keydown', e => {            // 한 줄 칸에서 Enter는 다음이에요
      if (e.key !== 'Enter' || e.isComposing || e.target.tagName !== 'INPUT') return;
      e.preventDefault();
      const b = next.hidden ? make_ : next;
      if (!b.disabled) b.click();
    });
    go(0);
    const opener = document.activeElement && document.activeElement.id;
    await modal({ id: 'draft-ask', title: '초안을 만들기 전에 몇 가지만 물어볼게요', body: [root], foot: false, opener, onOpen: f => { finish = f; } });
    closed = true;
    clearTimeout(keeping);
    if (!began) keepAnswers();
    return again ? questions(at.doc(), at, notice, create, again) : began;
  }

  // AI 말투 초안: AI를 한 번 불러요. 확인 창(confirm)을 다 지난 뒤에 app.js가 불러요. 가이드 항목 가운데 셀 수 있는 것은 서버의 코드가 채워요
  // tools: { draft(request) → 초안 결과, event(name), product(), reader() 받은 글 설계, redraw(), keep(초안, 메모) 캠페인에 두기 }
  const readerPart = tools => { const r = tools.reader && tools.reader(); return r ? { reader: r } : {}; };
  async function make(card, tools) {
    error = '';
    busy = MAKING;
    if (!load) startLoad(MAKING, MAKE_STEPS);
    tools.redraw();
    const mine = turn;
    try {
      // 독자 엔진을 먼저 돌리고 그 결과를 실어 만들어요 (2026-12-06 밤 카티 결정). 못 받으면 추천 없이 그대로 만들어요 (prepare는 실패를 던지지 않아요)
      if (tools.prepare) {
        await tools.prepare();
        if (mine !== turn) return;
      }
      loadDraft();
      const reader = readerPart(tools);                // 받은 글 설계를 같이 보냈는지는 만들 때 적어 둬요 (나중에 받아도 바뀌지 않게)
      // 추천 제목 셋도 보낼 때의 것을 초안에 둬요 (2026-12-11 감자님: 받는 동안이나 뒤에 카드를 다시 만들면 제목 칸과 번호표가 바뀌었어요)
      const picks = tools.titles ? tools.titles() : [], ask = tools.titleAsk ? tools.titleAsk() : '';      // ask: 추천 제목이 없으면 제목 칸을 비우고 직접 써 달라고 알려요 (2026-12-17)
      const got = await tools.draft(requestOf(card, { ...memoPart(tools.doc && tools.doc()), ...productPart(tools.product()), ...reader }));
      if (mine !== turn) return;
      // 추천 제목의 첫째가 초안 제목이에요 (서버가 요청의 reader.title을 제목으로 써요). 그 제목의 고칠 자리를 같이 둬요
      made = { kind: 'ai', draft: { ...got, ...(picks.length ? { title_marks: picks[0].marks, title_picks: picks }
        : ask ? { title: '', title_left: [], title_ask: ask } : {}) } };
      tools.event('draft_make');
      tools.keep(made.draft, memo);
    } catch (why) {
      if (mine !== turn) return;
      error = why.message;
    }
    endLoad();
    tools.redraw();
  }

  // 초안 칸 (2026-12-05): 만든 초안, 만드는 중, 실패만 보여 줘요. 아무것도 없으면 null이에요.
  // 초안 결과 화면의 왼쪽이에요. 초안을 점검한 결과와 조언은 오른쪽 칸(checkView)에 따로 그려요
  // tools: make와 같고 + copy(text, button, done), redo() 답 고쳐서 다시 만들기
  function view(doc, card, tools) {
    if (!made && !busy && !error) return null;
    const redraw = tools.redraw;
    const d = made && made.draft;
    press = !!doc && doc.campaign_type === '기자단';
    const out = d && h('div', { class: 'draft-out', id: 'draft-out', 'data-kind': made.kind },
      // 제목 (2026-12-06 밤 카티 결정): 추천 제목 셋 가운데 하나를 고르고 제목 칸에서 바로 고쳐요. 고른 제목이 초안 제목이고 복사할 제목이에요.
      // 고르면 다시 그려요. 칸에서 고칠 때는 초점을 잃지 않게 다시 그리지 않고 그 캠페인에 두기만 해요
      h('div', { class: 'draft-title', id: 'draft-title' },
        h('label', { class: 'offscreen', for: 'draft-title-text', text: '제목' }),
        typeof titlePicker !== 'function' ? titleNow(d).text
          : titlePicker('draft-title', d.title_picks || (tools.titles ? tools.titles() : []), titleNow(d), { copy: tools.copy, change: (text, marks, picked) => {
            if (!text) return;
            made = { ...made, draft: { ...made.draft, title: text, title_marks: marks, title_mine: true } };
            const told = document.getElementById('draft-title-ask');
            if (told) told.remove();
            tools.keep(made.draft, memo);
            if (typeof titleInBar === 'function') titleInBar(text);
            if (picked) redraw();
            recheckTitle(tools, text);
          } }),
        d.title_ask && !titleNow(d).text ? h('p', { class: 'hint', id: 'draft-title-ask', text: d.title_ask }) : null),
      body(d, keywordsOf(doc)));
    // 못 만들었을 때 (2026-12-06): "다시 만들기"로 입력 화면에 돌아가지 않고 한 번 더 해요. 이미 본 확인 창은 다시 뜨지 않아요 (app.js의 retry)
    const retry = error && !made && !busy && tools.retry ? button('다시 만들기', 'd-btn d-sec', tools.retry, { id: 'draft-retry' }) : null;
    return h('article', { class: 'd-card draft-box', id: 'draft-box', 'aria-labelledby': 'draft-box-title', tabindex: '-1' },
      h('h2', { class: 'offscreen', id: 'draft-box-title', text: '초안' }),
      d ? aiMark(d, doc) : null,
      // 만드는 동안의 로딩
      busy === MAKING && load ? load.node : null,
      error && h('p', { class: 'field-err', id: 'draft-fail', role: 'alert', text: error }),
      retry,
      out,
      !made && tools.readerNote && tools.readerNote() ? h('p', { class: 'hint', id: 'draft-reader-off', role: 'status', text: tools.readerNote() }) : null);
  }
  // 아래 막대의 "본문 복사"와 복사한 뒤의 안내 두 줄 (2026-12-16 시안: 아래 막대). 초안이 없으면 빈 목록이에요.
  // 복사하는 글은 초안 그대로예요 ("[예시]" 표시도 남아서 올리기 전에 눈에 띄어요. AI 표시 줄은 넣지 않아요)
  function copier(tools, cls = 'd-btn d-sec') {
    if (!made) return [];
    const copied = h('p', { class: 'd-meta copied', id: 'draft-copied', role: 'status' });
    const still = h('p', { class: 'd-meta copied', id: 'draft-copied-examples', role: 'status' });
    const btn = button('본문 복사', cls, () => {
      const d = made.draft;
      tools.event('draft_copy');
      tools.copy(textOf(d), btn, '복사했어요', htmlOf(d));
      copied.textContent = AI_COPIED;
      const left = examplesOf(d);
      if (left) still.textContent = examplesLeft(left);
    }, { id: 'draft-copy' });
    return [btn, copied, still];
  }
  // 오른쪽 칸의 첫 카드 (2026-12-16 시안): 내 경험으로 바꿀 곳을 소제목마다 세요. 누르면 그 소제목의 첫 문단으로 가요.
  // 다듬기가 없어져서 "바꾼 곳" 수와 막대는 뺐어요 (2026-12-18)
  // draft·go: 내 글 칸에서 고치는 글(reread)로 세고 그 글의 자리로 가요 (2026-12-22). 안 주면 초안 화면이에요
  function todoCard(draft = made.draft, go = t => {
    const at = document.querySelector(`#draft-text [data-block="${t.block}"]`);
    if (at) { at.setAttribute('tabindex', '-1'); flashAt(at); }
  }) {
    const all = todos(draft), list = all.filter(t => t.n), blank = all.filter(t => !t.n);      // blank: 예시가 아닌데 ○○이 남은 문장
    if (!all.length) return null;
    const groups = [];                                 // [소제목, 첫 곳, 곳 수]
    for (const t of list) { const g = groups[groups.length - 1]; if (g && g[0] === t.head) g[2] += 1; else groups.push([t.head, t, 1]); }
    if (blank.length) groups.push(['비어 있는 ○○', blank[0], blank.length]);
    return h('section', { class: 'd-card', id: 'draft-todos', 'aria-labelledby': 'draft-todos-title' },
      h('div', { class: 'd-todo-top' }, h('h2', { class: 'd-h2', id: 'draft-todos-title', text: `${own()} 바꿀 곳` }), h('span', { id: 'draft-todos-count' }, h('b', { text: String(list.length) }), '곳')),
      h('div', { class: 'd-todos', role: 'group', 'aria-labelledby': 'draft-todos-title' }, groups.map(([head, first, count], i) => h('button', { type: 'button', class: 'd-todo', 'data-todo': String(i), onclick: () => go(first) }, h('span', { text: head }), ' ', h('b', { class: 'd-c-ex', text: `${count}곳` })))));
  }
  // 답을 고쳐서 다시 만들기 (2026-12-18 카티 결정. 전에는 이 자리에 메모 칸과 "메모로 다듬기"가 있었어요)
  const redoCard = tools => h('section', { class: 'd-card', id: 'draft-redo-card', 'aria-labelledby': 'draft-redo-head' },
    h('h2', { class: 'd-h2', id: 'draft-redo-head', text: '내 경험 더 넣기' }),
    h('p', { class: 'd-lead', id: 'draft-short', text: shortNote(tools.doc && tools.doc(), made.draft) || '적은 답을 고치면 그 답으로 초안을 새로 써요.' }),
    button('답 고쳐서 다시 만들기', 'd-btn d-dark d-redo', tools.redo, { id: 'draft-redo-go', disabled: !!busy }));

  // 제목 다시 점검 (2026-12-06 밤 카티 결정): 추천 제목의 둘째·셋째를 고르거나 제목을 직접 고치면 제목 쪽만 다시 봐요
  // (메인 키워드, 막는 말, 가이드의 금지어, 길이·반복 조언). 서버의 코드가 보고 AI는 부르지 않아요. 걸린 것은 초안의 title_left에 두고 "직접 확인할 것"과 "조언"에 같이 보여 줘요.
  // 못 받았으면 빈 목록으로 둬요: 처음 제목의 글자 수를 바꾼 제목의 것처럼 보여 주지 않아요 (2026-12-13)
  // 달라졌을 때만 다시 그려요 (쓰던 칸의 초점은 되돌려요). 못 받았거나 그 사이 제목이 또 바뀌었으면 그대로 둬요
  async function recheckTitle(tools, text) {
    if (!tools.checkTitle) return;
    const items = (await tools.checkTitle(text)) || [];
    if (!made || !made.draft || titleNow(made.draft).text !== text) return;
    if (JSON.stringify(items) === JSON.stringify(made.draft.title_left)) return;
    made = { ...made, draft: { ...made.draft, title_left: items } };
    tools.keep(made.draft, memo);
    const at = document.activeElement, id = at && at.id;
    tools.redraw();
    const again = id && document.getElementById(id);
    if (again && again !== at) again.focus();
  }

  // 초안 결과 화면의 오른쪽 (2026-12-16 시안): 바꿀 곳 카드 → 답 고쳐서 다시 만들기 → 초안을 점검한 결과(시안에 없어서 점검 결과와 같은 칩 모양으로 둬요).
  // 묶음 (2026-12-13 결정): 사진 / 직접 확인할 것 / 조언. 항목의 묶음은 서버가 준 값(left의 group)이에요. 글 설계는 화면 맨 위의 띠에 있어요 (2026-12-15)
  const checkView = (tools, asks = null) => (made ? [todoCard(), redoCard(tools), checkCard(tools, asks)] : []);
  // when: 언제 나온 결과인지 한 줄. 내 글 칸 옆에서는 그 사이 글을 고쳐서 적어 줘요 (2026-12-22. 다시 점검하지 않아요)
  // spots: 누르면 글의 그 자리로 가는 법 (초안 화면과 글 고치는 화면이 달라요. 2026-12-22 카티 결정). 글에 자리가 있는 항목만 단추예요.
  // 다시 누르면 다음 자리로 가고 "2 / 5"를 보여 줘요. 좁은 화면에서는 목록과 글이 위아래라서 아래 띠로 이어 가요 (점검 결과 화면의 pick-bar와 같아요)
  function checkCard(tools, asks = null, when = '', spots = inDraft) {
    const d = made.draft, picks = [], bar = h('div', { class: 'pick-bar', id: 'at-bar', role: 'group', 'aria-label': '고른 항목', hidden: true }), said = h('p', { class: 'offscreen', id: 'at-said', role: 'status' });
    const off = () => { bar.hidden = true; said.textContent = ''; for (const x of picks) { x.box.setAttribute('aria-pressed', 'false'); x.n.textContent = ''; } };
    const go = (x, byHand, focus = x.box) => {
      const hits = spots.find(x.places);
      if (!hits.length) return;
      for (const y of picks) if (y !== x) y.last = -1;
      const i = Math.max(hits.findIndex(s => s.start > x.last), 0), count = hits.length > 1 ? `${i + 1} / ${hits.length}` : '';
      off();
      spots.clear();
      x.last = hits[i].start;
      x.box.setAttribute('aria-pressed', 'true');
      x.n.textContent = count;
      said.textContent = count || '글의 그 자리를 표시했어요';
      const next = hits.length > 1 ? button('다음', 'quiet', () => go(x, false, document.getElementById('at-next')), { id: 'at-next' }) : null;
      bar.replaceChildren(...tidy(h('span', { class: 'pick-bar-text' }, count ? [h('strong', { text: count }), ' · '] : null, x.name), next,
        button('목록', 'quiet', () => { off(); spots.clear(); flashAt(x.box); }, { id: 'at-list' })));
      bar.hidden = false;
      spots.show(hits, i, { byHand, focus: document.getElementById(focus.id) || focus });
    };
    const spotted = (r, kids) => {
      if (!(r.places || []).length) return kids;
      const n = h('span', { class: 'at-n' }), box = h('button', { type: 'button', class: 'at-pick', 'aria-pressed': 'false', onclick: e => go(x, e.detail > 0) }, h('span', { class: 'at-say' }, kids), n);
      const x = { box, n, name: r.label, last: -1, places: r.places.map(p => (p.field === 'title' ? { ...p, text: titleNow(d).text } : p)) };
      picks.push(x);
      return box;
    };
    const of = name => leftOf(d).filter(x => groupOf(x) === name && x.rule_id !== 'p9').map(r => ({ r }));
    // 같은 말을 하는 항목은 묶어서 그 말을 한 번만 써요 (results.js의 sameNote). 항목 이름은 하나하나 그대로예요
    const rows = (list, more = null) => h('ul', { class: 'draft-left' }, sameNote(list).map(same => (same.length === 1
      ? h('li', { 'data-status': same[0].r.status, 'data-rule': same[0].r.rule_id || null }, spotted(same[0].r, [h('strong', { text: same[0].r.label }), h('br'), same[0].r.note]))
      : h('li', { class: 'same-note', 'data-status': 'hold' }, same[0].r.note,
        h('ul', { class: 'same-labels' }, same.map(e => h('li', { 'data-rule': e.r.rule_id || null }, spotted(e.r, [e.r.label]))))))), more);
    const shots = photos(d).length, photo = of('photo'), look = [...of('look'), ...(asks ? [{ r: { status: 'hold', ...asks } }] : [])], notes = of('advice');
    // 모자란 키워드 한 줄 (2026-12-29 카티 결정): 고칠 것은 여기 두지 않지만, 키워드 횟수는 글을 옮기기 전에 알아야 해요. 초안 화면에만 보여 줘요
    const counts = when || !tools.doc || !tools.doc() ? [] : of('fix').map(e => e.r).filter(r => tools.doc().conditions.some(c => c.type === 'keyword_count' && c.label === r.label));      // asks: 글 설계가 비워 둔 것 (results.js의 readerToCheck)
    // 검색 조언 카드. "더 많이 눌리게" 카드는 숨겨요 (2026-12-05 카티 결정, 결과 화면과 같아요). 서버 카드는 그대로예요
    const cards = (d.advice || []).filter(a => a.group === 'search');
    const tips = cards.map(a => h('li', { 'data-status': 'hold', 'data-advice': a.kind }, spotted(a, [h('strong', { text: a.label }), h('br'), a.note]),
      suggestBox(a, (t, btn) => {
        tools.copy(t.suggest.text, btn, '복사했어요');
      })));
    const part = (id, label, ...kids) => [id, label, h('section', { id: `draft-${id}`, 'aria-labelledby': `draft-${id}-title` }, h('h3', { id: `draft-${id}-title`, text: label }), kids)];
    const groups = [
      shots || photo.length ? part('photos', photo.length ? `사진에서 확인 ${photo.length}개` : `사진 ${shots}장`, shots ? h('p', { class: 'line', text: `초안에 표시한 자리 ${shots}곳에 사진을 넣어 주세요.` }) : null, photo.length ? rows(photo) : null) : null,
      look.length ? part('look', `직접 확인할 것 ${look.length}개`, rows(look)) : null,
      notes.length + cards.length ? part('advice-list', `조언 ${notes.length + cards.length}개`, rows(notes, tips)) : null].filter(Boolean);
    const card = !groups.length && !counts.length ? null : h('section', { class: 'd-card side-group draft-check', id: 'draft-check', 'aria-labelledby': 'draft-check-title' },
      h('h2', { id: 'draft-check-title', class: 'd-h2', text: '초안 점검 결과' }),
      when ? h('p', { class: 'd-meta', id: 'draft-check-when', text: when }) : null,
      counts.length ? h('p', { class: 'd-lead', id: 'draft-words-short' }, h('strong', { text: '모자란 키워드' }), ` ${counts.map(r => r.note).join(' / ')}`) : null,
      groups.length ? groupChips('draft', '남은 일', groups.map(([id, label]) => ({ id, label }))) : null,
      groups.map(([id, , ...kids]) => groupPanel('draft', id, kids)), said, bar);
    // 글을 고쳤으면 다시 찾아요. 그 문장이 모두 없어졌으면 "고쳤어요"고, 되돌리면 다시 눌려요
    if (card) card.recount = () => { off(); for (const x of picks) { x.box.disabled = !spots.find(x.places).length; if (x.box.disabled) x.n.textContent = '고쳤어요'; } };
    return card;
  }

  return { AI_MARK, AI_BAN_MARK, banMarked, aiMark, AI_COPIED, guessProduct, productPart, memoPart, tripOf, asksOf, questions, banned, banReason, banOk: () => banOk,
    banAck: () => banAck, clinicAck: () => clinicAck, answerNeed, textOf, htmlOf, todos, places, requestOf, confirm, warnBan, named: () => nameOk, askName, worded: () => wordsOk, nudgeOf, deedsOf, asksFor, make, view, checkView, checkCard, todoCard, reread, ghost, spotsIn, paint, wipe, copier, has: () => !!(made || busy || error), examplesLeft,
    current: () => (made ? made.draft : null),      // 지금 보이는 초안. 글 설계의 미리보기 줄이 따라가요 (2026-12-10)
    titleText: d => titleNow(d).text,                 // 초안 제목 ("[예시]" 표시 없이). "이 초안으로 점검"이 제목 칸에 넣어요 (2026-12-11)
    // forget(): 다른 가이드·캠페인으로 가면 화면의 초안과 적은 답, 확인한 것을 잊어요. 캠페인에 둔 것은 그대로예요
    forget() { turn += 1; endLoad(); made = null; error = ''; memo = ''; banOk = false; banAck = false; clinicAck = false; nameOk = false; wordsOk = false; },
    // restore(): 캠페인에 둔 마지막 초안과 적은 답을 다시 보여 줘요 (app.js가 캠페인을 열 때 불러요. 모양은 vault.js가 봐요)
    // seen: 이 캠페인에서 이름·검색어 창을 이미 지났는지
    // told: 답을 더 적어 달라는 안내를 이미 봤는지 (2026-12-29)
    restore(saved, seen = false, clinic = false) { clinicAck = clinic; if (seen) nameOk = wordsOk = true; if (saved && saved.result) { made = { kind: 'ai', draft: saved.result }; memo = saved.memo || ''; } } };
})();
