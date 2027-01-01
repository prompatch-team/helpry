// 말투 카드. 블로거의 본인 글 몇 개에서 말투 특징만 코드로 세요 (AI를 부르지 않아요).
//
// - 상태(S)와 서버(Api)와 화면(DOM)을 몰라요. 받은 글자만 봐요. 그래서 원문은 이 기기 밖으로 나가지 않아요.
// - 카드에는 숫자와 짧은 조각만 남아요: 어미 버릇, 문장 길이, 이모지·ㅋㅋ·느낌표, 자주 쓰는 짧은 표현, 문단 방식,
//   사진 사이 글 길이, 인사·마무리(여러 글에 똑같이 나온 첫 줄·끝 줄만). 길이 한도(PHRASE, LINE)로 긴 문장은 못 들어가요.
// - 받는 글은 analyze.js가 만든 본문 글자예요. 사진·동영상·지도 자리는 "[사진]" 같은 한 줄로 와요.
// - 제목 습관 (2026-12-02 카티 결정): 붙여 넣은 글에 제목이 있으면 제목에서 습관만 모아요. 대괄호를 쓴 비율, 이모지를 쓴 비율,
//   정해 둔 구분 기호(TITLE_SEPARATORS)와 정해 둔 끝맺음(TITLE_TAILS) 가운데 쓴 것만 남겨요. 제목 글자는 카드에 남지 않아요.
//   2026-12-02 밤: 길이 범위, 대괄호 안의 종류, 조각 차례, 이어 붙인 키워드 수와 자리, 끝 괄호, 느낌표·물음표도 세요.
//   모두 숫자와 정해 둔 종류 이름(TITLE_PIECES, BRACKET_KINDS)이에요. 본문은 키워드(본문에 3번 이상 나온 낱말)를 가려낼 때만 봐요.
'use strict';

const Style = (() => {
  const VERSION = '0.6';             // 0.6 (2026-12-30): 물결표는 문장 끝에 붙은 것만 세고, 태그 습관은 뺐어요
  const PHRASE = 12, PHRASES = 10;     // 자주 쓰는 표현: 한 개 12자까지, 10개까지
  const LINE = 30;                     // 인사·마무리: 30자까지
  const ENDINGS = 5, TAILS = 3;        // 어미 버릇: 끝 두 글자는 5개까지, 끝 한 글자는 3개까지
  const PLACE = new Set(['[사진]', '[동영상]', '[지도]']);
  // 제목 습관으로 모으는 것 (정해 둔 목록 안에서만). "내돈내산" 같은 말도 습관으로는 모으지만, 협찬 글 초안에는 쓰지 않아요 (ai/draft.py가 막아요)
  const TITLE_SEPARATORS = ['|', '·', ':', '/', '~', '-'];
  const TITLE_TAILS = ['솔직 후기', '솔직 리뷰', '내돈내산', '후기', '리뷰', '방문기', '사용기', '체험기', '다녀왔어요', '추천', '활용법', '사용법', '총정리', '정리', '꿀팁'];
  // 제목 조각의 종류와 대괄호 안의 종류 (이 이름만 카드에 남아요)
  const TITLE_PIECES = ['대괄호', '지역', '키워드', '누구', '어떻게', '좋은 점', '숫자', '이름', '글 종류', '괄호'];
  const BRACKET_KINDS = ['지역', '분야', '키워드', '이름', '기타'];
  // 낱말 무늬 (우리 기준). ponytail: 목록 밖의 말은 못 알아봐요. 본문에 한두 번 나온 낱말은 이름(제품·가게)으로 봐요
  const T_REGION = /^[가-힣]{2,5}(동|구|역|시|군|읍|면|리)$/;      // 앞이 두 글자 이상 ("자리", "요리"는 지역이 아니에요)
  const T_FIELD = /^(맛집|카페|뷰티|육아|여행|교육|리빙|살림|운동|헬스|패션|반려|캠핑|제품|체험|일상|요리|디저트|화장품|영어|공부)$/;
  const T_KIND = /^(솔직|후기|리뷰|추천|방문기|사용기|체험기|활용법|사용법|정리|총정리|꿀팁|내돈내산|다녀왔어요|방문|사용)$/;
  const T_WHO = /(분께|분들|초보|입문|직장인|자취생|엄마|아빠|아이와|혼자|커플|부모님|건성|지성|민감|노베이스|학생|주부)/;
  const T_HOW = /(법$|방법|팁|코스|비교|루틴|순서|쓰는|고르는|하는|만드는|먹는|가는)/;
  const T_GOOD = /(좋았|좋은|만족|맛있|예쁜|편한|촉촉|깔끔|딱|반한|최고|추천템|좋아)/;
  const T_JOSA = /(으로|에서|이랑|에게|까지|부터|은|는|이|가|을|를|의|에|도|와|과|로|랑)$/;
  const EMOJI = /\p{Extended_Pictographic}/gu;
  // 끝의 부호가 시작되는 자리. 뒤에서부터 한 번만 훑어요 (정규식 하나로 찾으면 "~"가 길게 이어진 글에서 멈춰요)
  const tailAt = (s, letter) => { let i = s.length; while (i && !letter.test(s[i - 1])) i--; return i; };
  // 문장 끝에 붙은 물결표 ("좋았어요~"). 숫자가 붙은 말("10~21시", "10시~")은 범위이고("2층이에요~"는 아니에요), 인사("안녕하세요~")는 본문의 버릇이 아니라 빼요
  const waved = s => {
    const i = tailAt(s, /[가-힣A-Za-z0-9\s]/);
    const word = /[~∼〜～]/.test(s.slice(i)) ? s.slice(0, i).split(/\s+/).pop() : '';
    return /[가-힣]$/.test(word) && (!/\d/.test(word) || /[요다죠음임함]$/.test(word)) && !/안녕|반가|반갑|감사|고마|고맙/.test(word);
  };
  const median = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2); };
  const per100 = (n, total) => (total ? Math.round(n * 100 / total) : 0);
  const count = (s, re) => (s.match(re) || []).length;
  const cut = (s, n) => Array.from(String(s || '').trim()).slice(0, n).join('');
  // 초안 지문의 조각 (sketch·overlap): 띄어쓰기와 [예시]를 빼고 SHINGLE글자씩 겹쳐 자른 조각의 해시(FNV-1a 32비트) 모음
  const SHINGLE = 4, SKETCH = 64;
  const grams = text => {
    const s = Array.from(String(text || '').replace(/\[예시\]/g, '').replace(/\s+/g, '')), out = new Set();
    for (let i = 0; i + SHINGLE <= s.length; i++) {
      let x = 0x811c9dc5;
      for (const ch of s.slice(i, i + SHINGLE).join('')) { x ^= ch.codePointAt(0); x = Math.imul(x, 0x01000193) >>> 0; }
      out.add(x);
    }
    return out;
  };
  const top = (map, n) => Object.entries(map).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, n);
  const shares = (map, total, n, min) => top(map, n).map(([form, c]) => ({ form, share: Math.round(c * 100 / total) / 100 })).filter(e => e.share >= min);
  const hangul = w => (w.match(/[가-힣]+/) || [''])[0];

  // ── 한 문장을 여러 줄로 나눠 쓴 글 (2026-12-30 카티 결정): 줄이 바뀌어도 문장이 안 끝났으면 이어서 세요 ──
  const TAGS_OR_LINK = /^(?:#[^\s#]+\s*)+$|^https?:\/\/\S+$/, NUMBERED = /^\d{1,2}[.)]\s/, BULLET = /^[✔✓☑※•·▶▷■□◆◇★☆●]/u;
  const LETTERS = /[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9]/;
  // 문장이 끝난 말 / 분명히 안 끝난 말 / 안 끝난 것 같은 말 (우리 기준. ponytail: 낱말 끝만 봐서 "아이"도 안 끝난 것으로 봐요. 틀리면 표에 더해요)
  const SAID = /(?:요|니다|죠|[있없좋같싶않많]음|됨|쁨|픔|짐|움|잖아|거든|더라|구나|[이거]야|[있없좋하]네)$/, CASUAL = /[아어여해워려져줘돼봐뻐퍼파]$/, SAID_NOT = /(?:도움|필요|주요|중요|수요|소요|담요|개요|포함|보관함|명함|모임|게임|책임|타임|프레임|쓰임|움직임)$/;
  const GOES_ON = /(?:[는은인한]데|면서|지만|니까|거나|려고|도록|[하되있없좋많았었했]고|[해어아여워라]서|까지|부터|에서|에게|으로|처럼|위해|통해|대한|[있없하되주]는|좋은|같은|덕분에|때문에|때|[을를])$/, GOES_ON_NOT = /(?:가을|마을|노을)$/;
  const MAY_GO_ON = /(?:[은는이가도만의에와과로랑나고며면서니게라데지어아여해든자듯할될볼쓸갈올줄한된던운른린킨낸큰단긴준]|만큼|정도|필요|주요|훨씬|정말|아주|매우|너무|조금|바로|모두|함께|다시|항상|직접)$/;
  // 줄의 끝: said(끝남), on(안 끝남), may(안 끝난 것 같음), mark("추천 .ᐟ", "끝 -", "추천💛"처럼 표시로 끝남), noun(그 밖)
  const coda = word => (word.charCodeAt(word.length - 2) - 0xAC00) % 28;               // 끝에서 둘째 글자의 받침 번호 (4는 ㄴ, 20은 ㅆ)
  function lineEnd(line, casual) {
    const i = tailAt(line, /[가-힣A-Za-z0-9]/), tail = line.slice(i), word = (/[가-힣]+$/.exec(line.slice(Math.max(0, i - 12), i)) || [''])[0];
    const over = !SAID_NOT.test(word) && (SAID.test(word) || /함$|임$/.test(word) || (/.다$/.test(word) && (/[있없좋같싶않많이]다$/.test(word) || coda(word) === 4))
      || (/.[어음지네다]$/.test(word) && coda(word) === 20 && !/있[어지]$/.test(word)) || (casual && CASUAL.test(word)));
    if (!tail.includes('ᐟ') && /[.!?…~]|[ㅋㅎ]{2}|[ㅠㅜ]/.test(tail) || over) return 'said';
    if (tail.includes(',')) return 'on';
    if (/ᐟ|(?:^|\s)[-–—]/.test(tail) || tail.search(EMOJI) >= 0) return /(?:추천|끝|굿|최고|강추|만족)$/.test(word) ? 'said' : 'mark';      // "쭉 -"은 같은 문단의 다음 줄로 이어지기도 해요
    return GOES_ON.test(word) && !GOES_ON_NOT.test(word) ? 'on' : MAY_GO_ON.test(word) ? 'may' : 'noun';
  }
  // 글 → 문장이 안 끝난 줄을 이은 글. 제목·소제목·번호 줄·태그·이모지 줄은 붙이지 않고, 줄을 나눠 쓴 글의 제목·소제목은 문장이 아니라서 빼요
  function unwrap(text) {
    const lines = String(text || '').replace(/\r\n?/g, '\n').split('\n').map(l => l.trim());
    const plain = l => l && !PLACE.has(l) && !TAGS_OR_LINK.test(l) && LETTERS.test(l);
    // 반말로 쓴 글이면 "좋아", "바삭해"도 문장의 끝이에요 (해요체 글에서는 "좋아 자주 가요"처럼 이어지는 말이고요)
    const tally = re => lines.filter(l => plain(l) && re.test(l.slice(0, tailAt(l, /[가-힣]/)))).length;
    const casual = tally(/(?:[았었했였겠갔왔봤됐졌랬]어|잖아|거든|더라|[이거]야)$/) > tally(/(?:요|니다)$/);
    const said = lines.map(l => (plain(l) ? lineEnd(l, casual) : ''));
    const sizes = lines.filter(plain).map(l => Array.from(l).length), width = median(sizes) || 0;
    // 줄을 나눠 쓰는 글인지 (우리 기준): 보통 줄이 30자 안쪽이고, 넷에 하나 넘게 문장이 안 끝난 채 다음 줄로 이어져요
    const wraps = width <= 30 && lines.filter((l, i) => ['on', 'may'].includes(said[i]) && plain(lines[i + 1] || '')).length >= sizes.length / 4;
    const out = [];
    let open = null, gap = false;                          // open: 잇고 있는 줄, gap: 바로 앞이 빈 줄인지
    const close = blank => {                               // blank: 뒤에 빈 줄이 와서 문단이 여기서 끝나는지
      if (!open) return;
      const heading = wraps && open.whole && blank && (open.end === 'noun' || (open.end === 'may' && (open.long || open.numbered)));
      if (!heading) out.push(open.text);
      open = null;
    };
    lines.forEach((line, i) => {
      if (!line) { gap = true; return; }
      if (!plain(line)) { close(gap || TAGS_OR_LINK.test(line)); if (gap && out.length) out.push(''); out.push(line); gap = PLACE.has(line); return; }
      const alone = wraps && Array.from(line).length > width * 1.3 && !lines[i - 1] && !lines[i + 1];      // 혼자 있는 긴 줄은 제목이나 소제목이에요
      const joins = open && !NUMBERED.test(line) && !BULLET.test(line) && !(alone && said[i] === 'noun' && open.end !== 'on') && open.end !== 'said' && !(open.numbered && gap)
        && (open.end === 'on' || (wraps && (gap ? open.end === 'may' && !open.long : true)));
      if (joins) open = { ...open, text: `${open.text} ${line}`, end: said[i], long: false };
      else {
        close(gap);
        if (gap && out.length) out.push('');
        open = { text: line, end: said[i], whole: gap || !out.length, long: alone, numbered: NUMBERED.test(line) };
      }
      gap = false;
    });
    close(true);
    return out.join('\n');
  }

  // 글 → 문단(빈 줄, 사진 자리로 나뉜 덩어리)마다의 문장들. 태그만 있는 줄과 주소 줄은 말투가 아니라서 빼요
  function blocks(text) {
    const out = [[]];
    for (const raw of String(text || '').replace(/\r\n?/g, '\n').split('\n')) {
      const line = raw.trim();
      if (!line || PLACE.has(line)) { if (out[out.length - 1].length) out.push([]); continue; }
      if (TAGS_OR_LINK.test(line) || !LETTERS.test(line)) continue;             // 이모지만 있는 줄도 문장이 아니에요
      out[out.length - 1].push(...line.split(/(?<=[.!?…~]|ㅋ{2,}|ㅎ{2,})(?<!^\d{1,2}\.)\s+/).map(s => s.trim()).filter(s => Array.from(s).length >= 2));
    }
    return out.filter(b => b.length);
  }
  // 문장 끝 두 글자 (끝의 문장 부호, 이모지, ㅋㅋ는 떼고). 한글로 끝나지 않으면 null
  function ending(sentence) {
    const word = sentence.slice(0, tailAt(sentence, /[가-힣]/)).split(/\s+/).pop() || '';
    const tail = (word.match(/[가-힣]+$/) || [''])[0];
    return tail ? tail.slice(-2) : null;
  }
  // 사진과 사진 사이의 글자 수 (띄어쓰기 빼고)
  function betweenPhotos(text) {
    const parts = String(text || '').split('\n').reduce((acc, l) => { if (l.trim() === '[사진]') acc.push(''); else acc[acc.length - 1] += l; return acc; }, ['']);
    return parts.slice(1, -1).map(p => Array.from(p.replace(/\s/g, '')).length);
  }

  // 글 하나에서 센 것 (숫자와 낱말 표. 카드를 만들 때와, 초안이 카드와 얼마나 다른지 볼 때 써요)
  function measure(text) {
    const bs = blocks(text), all = bs.flat();
    const ends = {}, tails = {}, emojis = {}, words = {};
    for (const s of all) {
      const e = ending(s);
      if (e) { ends[e] = (ends[e] || 0) + 1; tails[e.slice(-1)] = (tails[e.slice(-1)] || 0) + 1; }
      for (const m of s.match(EMOJI) || []) emojis[m] = (emojis[m] || 0) + 1;
      for (const w of s.split(/\s+/).map(hangul).filter(w => w.length >= 2 && w.length <= 6)) words[w] = (words[w] || 0) + 1;
    }
    const every = String(text || '').split('\n').map(l => l.trim()).filter(l => l && !PLACE.has(l)), lines = every.filter(l => LETTERS.test(l) && !TAGS_OR_LINK.test(l));
    const own = lines.filter(l => !GIVEN.test(l));                              // 인사와 마무리는 협찬을 밝히는 줄을 건너뛰고 봐요
    const loose = every.filter(l => !LETTERS.test(l));                          // 이모지만 있는 줄: 문장으로는 안 세고 이모지는 세요
    for (const m of loose.join('').match(EMOJI) || []) emojis[m] = (emojis[m] || 0) + 1;
    const joined = [...all, ...loose].join('\n');
    return { sentences: all.length, ends, tails, emojis, words, lengths: all.map(s => Array.from(s).length), blocks: bs.map(b => b.length),
      between: betweenPhotos(text), firstLine: own[0] || '', lastLine: own[own.length - 1] || '',
      marks: { emoji: count(joined, EMOJI), laugh: count(joined, /ㅋ{2,}|ㅎ{2,}/g), exclaim: count(joined, /!/g), tilde: all.filter(waved).length, cry: count(joined, /[ㅠㅜ]+/g),
        period: all.filter(s => /\.$/.test(s.replace(EMOJI, '').trim())).length } };      // 마침표로 끝난 문장 수 (끝의 이모지는 떼고 봐요)
  }

  // 인사·마무리: 글 두 개 이상에서 똑같이 나온 첫(끝) 줄만 남겨요. 한 번만 쓴 줄은 그 글의 내용이라 남기지 않아요
  function repeated(lines) {
    const seen = {};
    for (const l of lines.filter(Boolean)) seen[l] = (seen[l] || 0) + 1;
    const hit = top(seen, 1)[0];
    return hit && hit[1] >= 2 ? hit[0] : '';
  }

  // 제목 하나 → 조각 차례와 대괄호 종류, 키워드 수 (본문은 키워드·이름을 가려내는 데만)
  function titleShape(title, body) {
    const inBody = w => (w.length >= 2 ? String(body || '').split(w).length - 1 : 0);
    const kindOf = w => (/\d/.test(w) ? '숫자' : T_KIND.test(w) ? '글 종류' : T_WHO.test(w) ? '누구' : T_HOW.test(w) ? '어떻게'
      : T_GOOD.test(w) ? '좋은 점' : T_REGION.test(w) ? '지역' : inBody(w) >= 3 ? '키워드' : inBody(w) ? '이름' : '');
    let rest = title.replace(EMOJI, ' ');
    const out = [], brackets = [];
    const lead = rest.match(/^\s*[\[【]([^\]】]+)[\]】]/);
    if (lead) {
      out.push('대괄호');
      const words = lead[1].split(/\s+/).filter(Boolean);
      brackets.push(...new Set(words.map(w => (T_REGION.test(w) ? '지역' : T_FIELD.test(w) ? '분야' : inBody(w) >= 3 ? '키워드' : inBody(w) ? '이름' : '기타'))));
      rest = rest.slice(lead[0].length);
    }
    const paren = /[(（][^)）]*[)）]\s*[.!?~]*\s*$/.test(rest);
    if (paren) rest = rest.replace(/[(（][^)）]*[)）]\s*[.!?~]*\s*$/, ' ');
    const kinds = rest.split(/[\s|·:/~,\-!?]+/).map(w => w.replace(/[^가-힣A-Za-z0-9]/g, '')).filter(w => w.length >= 2)
      .map(w => (w.length > 2 && !T_KIND.test(w) ? w.replace(T_JOSA, '') : w)).map(kindOf).filter(Boolean);
    for (const k of kinds) if (out[out.length - 1] !== k) out.push(k);
    if (paren) out.push('괄호');
    const head = kinds.find(k => k !== '지역') || '';
    return { order: out, brackets, keywords: kinds.filter(k => k === '키워드').length, front: head === '키워드', paren };
  }

  // 제목들 → 제목 습관 (없으면 null). 글 절반 이상(1개면 그 1개)에 나온 구분 기호·끝맺음만 남겨요.
  // bodies: 제목과 같은 차례의 본문 (없으면 키워드·이름을 가려내지 못해요)
  // 이보다 긴 것은 제목이 아니라 문단으로 봐요 (2026-12-08. 우리 기준: 제목 칸에 문단이 들어가 "내 제목 113~113자"가 나왔어요)
  const TITLE_LONG = 70;
  function titleHabits(titles, bodies = []) {
    const pairs = (Array.isArray(titles) ? titles : []).map((s, i) => [String(s || '').replace(/\s+/g, ' ').trim(), bodies[i] || ''])
      .filter(([s]) => s && Array.from(s).length <= TITLE_LONG);
    const ts = pairs.map(([s]) => s);
    if (!ts.length) return null;
    const need = Math.max(1, Math.ceil(ts.length / 2)), share = n => Math.round(n * 100 / ts.length) / 100;
    const bare = s => s.replace(EMOJI, '').replace(/[\s.!~]+$/u, '');
    const shapes = pairs.map(([s, b]) => titleShape(s, b));
    const sizes = ts.map(s => Array.from(s).length).sort((a, b) => a - b);
    // 조각 차례: 제목 절반 이상에 나온 조각만, 제목 안에서의 평균 자리(앞 0 ~ 끝 1) 차례로
    const at = {};
    for (const sh of shapes) sh.order.forEach((k, i) => { if (sh.order.indexOf(k) !== i) return; const v = at[k] = at[k] || { n: 0, sum: 0 }; v.sum += sh.order.length > 1 ? i / (sh.order.length - 1) : 0; v.n += 1; });
    const order = Object.entries(at).filter(([, v]) => v.n >= need).sort((a, b) => a[1].sum / a[1].n - b[1].sum / b[1].n).map(([k]) => k);
    const kindCount = {};
    for (const sh of shapes) for (const k of sh.brackets) kindCount[k] = (kindCount[k] || 0) + 1;
    return cleanTitle({
      made_from: ts.length,
      length: { min: sizes[0], median: median(sizes), max: sizes[sizes.length - 1] },
      bracket_kinds: top(kindCount, 2).map(([k]) => k),
      order,
      keywords: median(shapes.map(sh => sh.keywords)),
      keyword_front: share(shapes.filter(sh => sh.front).length),
      paren_end: share(shapes.filter(sh => sh.paren).length),
      exclaim: share(ts.filter(s => s.includes('!')).length),
      question: share(ts.filter(s => s.includes('?')).length),
      bracket: share(ts.filter(s => /[\[【]/.test(s)).length),
      emoji: share(ts.filter(s => count(s, EMOJI) > 0).length),
      separators: TITLE_SEPARATORS.filter(sep => ts.filter(s => s.includes(` ${sep} `) || (sep === '|' && s.includes('|'))).length >= need),
      tails: TITLE_TAILS.filter(w => ts.filter(s => bare(s).endsWith(w)).length >= need).filter((w, i, all) => !all.some(o => o !== w && o.endsWith(w) && o.length > w.length)),
    });
  }
  function cleanTitle(h) {
    if (!h || typeof h !== 'object') return null;
    const ratio = v => Math.min(1, Math.max(0, Math.round((Number(v) || 0) * 100) / 100));
    const n = Number.isFinite(Number(h.made_from)) && Number(h.made_from) > 0 ? Math.round(Number(h.made_from)) : 0;
    if (!n) return null;
    const int = v => (Number.isFinite(Number(v)) && Number(v) > 0 ? Math.min(200, Math.round(Number(v))) : 0);
    const size = h.length && typeof h.length === 'object' ? { min: int(h.length.min), median: int(h.length.median), max: int(h.length.max) } : null;
    const out = { made_from: n, bracket: ratio(h.bracket), emoji: ratio(h.emoji),
      separators: (Array.isArray(h.separators) ? h.separators : []).filter(s => TITLE_SEPARATORS.includes(s)).slice(0, 3),
      tails: (Array.isArray(h.tails) ? h.tails : []).filter(s => TITLE_TAILS.includes(s)).slice(0, 3) };
    // 2026-12-02 밤에 더한 칸: 예전 카드에는 없어서, 있을 때만 남겨요
    if (size && size.min && size.max >= size.min) out.length = { min: size.min, median: Math.min(size.max, Math.max(size.min, size.median || size.min)), max: size.max };
    if (Array.isArray(h.bracket_kinds)) out.bracket_kinds = [...new Set(h.bracket_kinds.filter(k => BRACKET_KINDS.includes(k)))].slice(0, 2);
    if (Array.isArray(h.order)) out.order = h.order.filter(k => TITLE_PIECES.includes(k)).slice(0, 10);
    if (h.keywords != null) out.keywords = Math.min(10, Math.max(0, Math.round(Number(h.keywords) || 0)));
    for (const k of ['keyword_front', 'paren_end', 'exclaim', 'question']) if (h[k] != null) out[k] = ratio(h[k]);
    return out;
  }

  // 대가를 받았다고 밝히는 줄 (2027-01-01 카티 결정: 글마다 첫 줄에 있어도 인사나 마무리가 아니에요. 초안의 협찬 줄은 코드가 따로 넣어요)
  const GIVEN = /(?:제공|지원|협찬|대여|원고료|수수료)\s*(?:을|를)?\s*받|(?:유료\s*)?광고(?:를|가)?\s*(?:포함|입니다|이에요|예요)|(?:협찬|체험단|서포터즈)(?:으로|로|을 통해|를 통해)?\s*(?:작성|선정|입니다|이에요|예요|글이|포스팅)/;
  const greeting = line => (GIVEN.test(line || '') ? '' : cut(line, LINE));

  // 한도를 넘는 값은 잘라요. 블로거가 카드를 고친 뒤와, 초안 요청에 싣기 전에 한 번 더 거쳐요
  function clean(card) {
    const num = v => (Number.isFinite(Number(v)) && Number(v) >= 0 ? Math.round(Number(v)) : 0);
    const list = (v, n, len) => [...new Set((Array.isArray(v) ? v : []).map(s => cut(s, len)).filter(Boolean))].slice(0, n);
    const forms = (v, n) => (Array.isArray(v) ? v : []).map(e => ({ form: cut(e.form, 4), share: Math.min(1, Math.max(0, Number(e.share) || 0)) }))
      .filter(e => e.form).slice(0, n);
    const m = card.marks || {};
    return {
      version: VERSION, made_from: num(card.made_from), sentences: num(card.sentences),
      endings: forms(card.endings, ENDINGS), tails: forms(card.tails, TAILS),
      sentence_length: { median: num((card.sentence_length || {}).median) },
      paragraph: { sentences_median: num((card.paragraph || {}).sentences_median) },
      between_photos: { chars_median: (card.between_photos || {}).chars_median == null ? null : num(card.between_photos.chars_median) },
      marks: { emoji_per_100: num(m.emoji_per_100), laugh_per_100: num(m.laugh_per_100), exclaim_per_100: num(m.exclaim_per_100),
        tilde_per_100: card.version !== VERSION || m.tilde_per_100 == null ? null : num(m.tilde_per_100), cry_per_100: num(m.cry_per_100), favorite_emoji: list(m.favorite_emoji, 3, 2),
        // 0.5까지의 카드는 물결표에 "10~21시" 같은 범위까지 세어서, 그 숫자는 모르는 것(null)으로 둬요
        // 2026-12-02 저녁: 마침표 습관과 본문(인사·마무리 줄 빼고) 이모지. 예전 카드에는 없어서 null로 둬요 (초안이 맞추지 않아요)
        period_per_100: m.period_per_100 == null ? null : num(m.period_per_100), emoji_body_per_100: m.emoji_body_per_100 == null ? null : num(m.emoji_body_per_100) },
      phrases: list(card.phrases, PHRASES, PHRASE), opening: greeting(card.opening), closing: greeting(card.closing),
      ...(cleanTitle(card.title) ? { title: cleanTitle(card.title) } : {}),
    };
  }

  return {
    TITLE_LONG, clean,

    // 글이 카드와 얼마나 다른지 (0이면 같고 1이면 아주 달라요). 초안의 말투를 숫자로 볼 때 써요. 빈칸(○○) 문장은 빼고 봐요.
    // 네 가지의 평균이에요: 어미(문장 끝 글자의 비율 차이), 문장 길이, 이모지, ㅋㅋ (뒤의 셋은 카드 숫자와의 차이)
    gap(card, text) {
      const m = measure(String(text || '').split('\n').filter(l => !l.includes('○○')).join('\n'));
      if (!m.sentences) return null;
      // 어미: 문장 끝 글자의 비율이 카드와 얼마나 다른지 (두 비율표의 차이를 반으로)
      const want = Object.fromEntries((card.tails || []).map(t => [t.form, t.share]));
      const forms = new Set([...Object.keys(want), ...Object.keys(m.tails)]);
      const apart = [...forms].reduce((n, t) => n + Math.abs((m.tails[t] || 0) / m.sentences - (want[t] || 0)), 0) / 2;
      const off = (now, target, scale) => Math.min(1, Math.abs(now - target) / scale);
      const parts = {
        ending: Object.keys(want).length ? Math.min(1, apart) : 0,
        length: off(median(m.lengths), card.sentence_length.median, Math.max(1, card.sentence_length.median)),
        emoji: off(per100(m.marks.emoji, m.sentences), card.marks.emoji_per_100, 100),
        laugh: off(per100(m.marks.laugh, m.sentences), card.marks.laugh_per_100, 100),
      };
      const round = v => Math.round(v * 100) / 100;
      return { total: round((parts.ending + parts.length + parts.emoji + parts.laugh) / 4), ending: round(parts.ending), length: round(parts.length),
        emoji: round(parts.emoji), laugh: round(parts.laugh) };
    },

    // 본인 글들(글자) → 말투 카드. 글이 없거나 문장이 없으면 null. titles: 그 글들의 제목(글과 같은 차례, 없으면 빈 글자). 제목 습관만 모아요
    card(posts, titles = []) {
      const texts = posts.map(unwrap);
      const ms = texts.map((t, i) => ({ ...measure(t), between: betweenPhotos(posts[i]) })).filter(m => m.sentences);
      if (!ms.length) return null;
      const total = ms.reduce((n, m) => n + m.sentences, 0);
      const sum = key => { const out = {}; for (const m of ms) for (const [k, v] of Object.entries(m[key])) out[k] = (out[k] || 0) + v; return out; };
      const marks = sum('marks');
      const opening = repeated(ms.map(m => m.firstLine)), closing = repeated(ms.map(m => m.lastLine));
      // 끝맺음·마침표·본문 이모지는 인사·마무리 줄을 빼고 본문 문장만 세요 (2026-12-02 저녁: 마무리 "오늘 기록 끝"의 "끝"을 어미로 셌어요)
      // 글 두 개 이상에 똑같이 나온 줄(인사·마무리 같은 틀)도 빼요. 첫 줄이 제목이라 인사가 둘째 줄일 때도 빠져요
      const seenIn = {};
      for (const t of texts) for (const l of new Set(String(t || '').split('\n').map(x => x.trim()).filter(x => x && !PLACE.has(x)))) seenIn[l] = (seenIn[l] || 0) + 1;
      const bodyMs = texts.map(t => String(t || '').split('\n').filter(l => !l.trim() || PLACE.has(l.trim()) || (l.trim() !== opening && l.trim() !== closing && !(seenIn[l.trim()] >= 2))).join('\n'))
        .map(measure).filter(m => m.sentences);
      const body = bodyMs.length ? bodyMs : ms, bodyTotal = body.reduce((n, m) => n + m.sentences, 0);
      const bodySum = key => { const out = {}; for (const m of body) for (const [k, v] of Object.entries(m[key])) out[k] = (out[k] || 0) + v; return out; };
      const bodyMarks = bodySum('marks');
      const tails = shares(bodySum('tails'), bodyTotal, TAILS, 0.1);
      // 자주 쓰는 표현: 글 두 개 이상(글의 절반 이상)에 나온 짧은 낱말만. 한 글에만 나온 낱말은 그 글의 주제라서 빼요.
      // 인사·마무리에 든 낱말과, 문장을 끝내는 낱말("좋았어요", "많음")은 다른 칸에 이미 있어서 빼요
      const need = Math.max(2, Math.ceil(ms.length / 2)), words = sum('words');
      const skip = new Set(`${opening} ${closing}`.split(/\s+/).map(hangul));
      const phrases = top(Object.fromEntries(Object.entries(words).filter(([w]) => ms.filter(m => m.words[w]).length >= need
        && !skip.has(w) && !tails.some(t => w.endsWith(t.form)))), PHRASES).map(([w]) => w);
      return clean({
        version: VERSION, made_from: ms.length, sentences: total,
        endings: shares(bodySum('ends'), bodyTotal, ENDINGS, 0.05), tails,
        sentence_length: { median: median(ms.flatMap(m => m.lengths)) },
        paragraph: { sentences_median: median(ms.flatMap(m => m.blocks)) },
        between_photos: { chars_median: median(ms.flatMap(m => m.between)) },
        marks: { emoji_per_100: per100(marks.emoji, total), laugh_per_100: per100(marks.laugh, total), exclaim_per_100: per100(marks.exclaim, total),
          tilde_per_100: per100(bodyMarks.tilde, bodyTotal), cry_per_100: per100(marks.cry, total), favorite_emoji: top(sum('emojis'), 3).map(([e]) => e),
          period_per_100: per100(bodyMarks.period, bodyTotal), emoji_body_per_100: per100(bodyMarks.emoji, bodyTotal) },
        phrases, opening, closing, title: titleHabits(titles, posts),
      });
    },

    // 쌓인 카드 여러 장 → 초안에 쓸 카드 하나 (2026-12-05). 카드는 글 하나에 한 장씩이라, 숫자는 문장 수로 가중 평균하고 어미 비율은 합쳐요.
    // cards: 쌓인 차례 (맨 앞이 가장 최근). 글자를 보지 않고 카드만 봐요.
    // ponytail: 문장 길이·문단·사진 사이는 카드마다의 가운데 값을 평균해서 진짜 가운데 값과 조금 달라요. 자주 쓰는 표현·인사·마무리는
    //   두 글 이상에 나와야 잡혀서 글 하나짜리 카드에는 없어요. 카드 절반 이상에 같은 것이 있을 때만 남아요. 제목 습관은 가장 최근 카드의 것이에요
    merge(cards) {
      const list = (cards || []).filter(Boolean);
      if (list.length < 2) return list.length ? clean(list[0]) : null;
      const w = list.map(c => Math.max(1, Number(c.sentences) || 0)), total = w.reduce((a, b) => a + b, 0);
      const avg = get => {
        let s = 0, n = 0;
        list.forEach((c, i) => { const v = get(c); if (v != null && Number.isFinite(Number(v))) { s += Number(v) * w[i]; n += w[i]; } });
        return n ? Math.round(s / n) : null;
      };
      const forms = (key, max) => {
        const out = {};
        list.forEach((c, i) => (c[key] || []).forEach(e => { out[e.form] = (out[e.form] || 0) + (Number(e.share) || 0) * w[i]; }));
        return Object.entries(out).map(([form, s]) => ({ form, share: Math.round((s / total) * 100) / 100 })).sort((a, b) => b.share - a.share).slice(0, max);
      };
      const counted = values => { const n = {}; for (const v of values.filter(Boolean)) n[v] = (n[v] || 0) + 1; return n; };
      const rank = values => { const n = counted(values); return Object.keys(n).sort((a, b) => n[b] - n[a]); };
      const often = values => { const n = counted(values); return rank(values).filter(v => n[v] >= Math.ceil(list.length / 2)); };
      const mark = key => avg(c => (c.marks || {})[key]);
      return clean({
        version: VERSION, made_from: list.reduce((n, c) => n + (Number(c.made_from) || 0), 0), sentences: list.reduce((n, c) => n + (Number(c.sentences) || 0), 0),
        endings: forms('endings', ENDINGS), tails: forms('tails', TAILS),
        sentence_length: { median: avg(c => (c.sentence_length || {}).median) },
        paragraph: { sentences_median: avg(c => (c.paragraph || {}).sentences_median) },
        between_photos: { chars_median: avg(c => (c.between_photos || {}).chars_median) },
        marks: { emoji_per_100: mark('emoji_per_100'), laugh_per_100: mark('laugh_per_100'), exclaim_per_100: mark('exclaim_per_100'),
          tilde_per_100: avg(c => (c.version === VERSION ? (c.marks || {}).tilde_per_100 : null)), cry_per_100: mark('cry_per_100'), favorite_emoji: rank(list.flatMap(c => (c.marks || {}).favorite_emoji || [])),
          period_per_100: mark('period_per_100'), emoji_body_per_100: mark('emoji_body_per_100') },
        phrases: often(list.flatMap(c => c.phrases || [])), opening: often(list.map(c => c.opening))[0] || '', closing: often(list.map(c => c.closing))[0] || '',
        title: (list.find(c => c.title) || {}).title,
      });
    },

    // 초안 지문 (2026-12-05 카티 결정): 우리가 만든 초안을 거의 그대로 점검하면 말투 카드를 쌓지 않으려고, 초안은 글로 되돌릴 수 없는 지문으로만 둬요.
    // 조각 해시 가운데 가장 작은 SKETCH개만 남겨요 (차례도 글자도 남지 않아요).
    sketch(text) {
      return [...grams(text)].sort((a, b) => a - b).slice(0, SKETCH);
    },
    // 지문의 조각 가운데 이 글에도 있는 몫 (0~1). NEAR 이상이면 초안을 거의 그대로 쓴 글로 봐요.
    // ponytail: 조각 64개 표본이라 몫이 ±0.1쯤 흔들려요. 초안을 절반 넘게 고쳐 쓰면 내 글로 봐요. 더 가려야 하면 표본을 늘리거나 문장 단위로 비교해요
    overlap(print, text) {
      if (!Array.isArray(print) || !print.length) return 0;
      const have = grams(text);
      return print.filter(x => have.has(x)).length / print.length;
    },
    NEAR: 0.5,                         // 우리 기준
  };
})();
