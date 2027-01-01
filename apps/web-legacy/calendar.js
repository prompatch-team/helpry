// 리뷰 마감일. 가이드의 등록기간 줄에서 날짜를 읽어요 (코드로만 읽어요. AI를 부르지 않아요).
//
// 마감일이 있으면 캘린더로 보낼 수 있어요: .ics 파일 내려받기, 구글 캘린더 추가 링크.
//
// - 상태(S)와 서버(Api)를 몰라요. 받은 글자만 봐요. 내 글은 받지 않아요.
// - 날짜는 'YYYY-MM-DD' 글자로 주고받아요 (블로거 컴퓨터의 날짜 기준).
'use strict';

const Calendar = (() => {
  const pad = n => String(n).padStart(2, '0');
  const day = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const parts = s => s.split('-').map(Number);
  const addDays = (s, n) => { const [y, m, d] = parts(s); return day(new Date(y, m - 1, d + n)); };
  const real = (y, m, d) => { const t = new Date(y, m - 1, d); return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d; };

  // 등록기간·마감을 말하는 줄만 봐요. "체험 기간", "유지기간"의 날짜는 마감일이 아니에요
  const LINE = /(등록|작성|제출|업로드)\s*(기간|마감|기한|일정)|(리뷰|후기|포스팅|원고)\s*:?\s*(등록|작성|제출|업로드|마감|기간|기한|일정)|마감일/;
  // 날짜 앞의 칸 이름 (2027-01-01): 한 줄에 날짜가 여럿이면 날짜마다 바로 앞의 이름이 리뷰 쪽인지 봐요. 리뷰 쪽 말과 같이 있으면 리뷰 쪽이에요
  const OTHER = /체험|방문|이용|사용|모집|신청|응모|선정|발표|배송|발송|수령|유지|진행/g;
  const MINE = new RegExp(LINE.source, 'g');
  // 2026.12.05 / 26-12-05 / 12.05 / 12/5 / 12월 5일. 앞뒤가 숫자면 날짜가 아니에요 (전화번호, 금액)
  const DATE = /(?<![\d.])(?:(\d{4}|\d{2})\s*[.\-\/년]\s*)?(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})(?!\d)/g;
  const gap = (a, b) => Math.abs(new Date(...parts(a).map((n, i) => (i === 1 ? n - 1 : n))) - new Date(...parts(b).map((n, i) => (i === 1 ? n - 1 : n))));

  function datesIn(line, today) {
    const out = [];
    let from = null;                // "12/28 ~ 1/3"의 앞 날짜와 그 끝 자리
    for (const m of line.matchAll(DATE)) {
      const mo = Number(m[2]), d = Number(m[3]);
      let y = m[1] ? Number(m[1].length === 2 ? '20' + m[1] : m[1]) : null;
      if (y === null && from && /^[\s(（)）가-힣일.]{0,8}?(?:~|∼|～|-|–|부터)\s*$/.test(line.slice(from.end, m.index))) {
        y = from.y + (mo < from.mo || (mo === from.mo && d < from.d) ? 1 : 0);      // 기간의 뒤 날짜는 앞 날짜 다음이에요 (해가 바뀌는 기간)
      }
      if (y === null) {             // 연도가 없으면 작년·올해·내년 가운데 오늘과 가장 가까운 날로 봐요 (우리 기준)
        const t = parts(today)[0];
        y = [t - 1, t, t + 1].filter(c => real(c, mo, d)).sort((a, b) => gap(`${a}-${pad(mo)}-${pad(d)}`, today) - gap(`${b}-${pad(mo)}-${pad(d)}`, today))[0];
        if (!y) continue;
      }
      if (!real(y, mo, d)) continue;
      out.push({ at: m.index, day: `${y}-${pad(mo)}-${pad(d)}` });
      from = { y, mo, d, end: m.index + m[0].length };
    }
    return out;
  }

  // 한 줄의 날짜 가운데 리뷰 쪽 날짜들. 다른 일정의 날짜만 있으면 빈 목록이에요
  function mineIn(line, dates) {
    const names = [...line.matchAll(MINE)].map(m => ({ at: m.index, end: m.index + m[0].length, mine: !/(모집|신청|응모)\s*$/.test(line.slice(0, m.index)) }));
    const others = [...line.matchAll(OTHER)].filter(m => !names.some(n => n.at <= m.index && m.index < n.end)).map(m => ({ at: m.index, mine: false }));
    const labels = [...names, ...others].sort((a, b) => a.at - b.at);
    return dates.filter(x => { const own = labels.filter(l => l.at < x.at).pop(); return own ? own.mine : !others.length && labels.every(l => l.mine); });
  }

  // ── 캘린더로 보내기 ──
  // 일정 제목은 "캠페인 이름 · 리뷰 마감"뿐이에요. 내 글, 가이드 글, 개인정보는 넣지 않아요.
  const title = name => `${name} · 리뷰 마감`;
  const compact = s => s.replace(/-/g, '');
  const hash = s => { let n = 5381; for (const ch of s) n = (n * 33 + ch.codePointAt(0)) >>> 0; return n.toString(36); };
  // .ics 파일 글자 (종일 일정 하루). 같은 캠페인·같은 날은 UID가 같아서, 다시 넣어도 캘린더가 같은 일정으로 알아봐요
  // ponytail: 긴 줄 접기(75바이트)는 하지 않아요. 이름이 30자까지라 한 줄로 두고, 캘린더 앱이 못 읽는다는 보고가 오면 접어요
  function ics(name, due, now = new Date()) {
    const text = title(name).replace(/[\\;,]/g, m => '\\' + m).replace(/\s+/g, ' ');
    const stamp = now.toISOString().replace(/[-:]|\.\d+/g, '');
    return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//PromPatch//KO', 'BEGIN:VEVENT', `UID:pp-${due}-${hash(name)}@prompatch`,
      `DTSTAMP:${stamp}`, `DTSTART;VALUE=DATE:${compact(due)}`, `DTEND;VALUE=DATE:${compact(addDays(due, 1))}`, `SUMMARY:${text}`,
      'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n');
  }
  // 구글 캘린더의 "일정 만들기" 화면을 새 탭으로 여는 주소. 우리가 요청을 보내지 않아요 (블로거가 누르면 브라우저가 열어요)
  const GOOGLE = 'https://calendar.google.com/calendar/render?action=TEMPLATE';
  const google = (name, due) => `${GOOGLE}&text=${encodeURIComponent(title(name))}&dates=${compact(due)}/${compact(addDays(due, 1))}`;

  return {
    addDays, ics, google,

    // "캘린더에 추가"(.ics 내려받기)와 "구글 캘린더에 추가"(새 탭). 마감일을 모르면 부르지 않아요 (버튼이 없어요)
    buttons(name, due, cls = 'link', between = ' · ') {
      return h('span', { class: 'cal-links' },
        h('a', { class: cls, 'data-cal': 'ics', download: `review-deadline-${due}.ics`,
          href: 'data:text/calendar;charset=utf-8,' + encodeURIComponent(ics(name, due)), text: '캘린더에 추가' }), between,
        h('a', { class: cls, 'data-cal': 'google', href: google(name, due), target: '_blank', rel: 'noopener noreferrer', text: '구글 캘린더에 추가' }));
    },

    today: () => day(new Date()),

    // 가이드 글 → 리뷰 마감일('YYYY-MM-DD'), 못 찾으면 null. 등록기간이 "12.05 ~ 12.12"면 뒤의 날짜예요.
    // 어느 날짜가 리뷰 쪽인지 헷갈리면 null이에요. 그때는 화면이 마감일을 골라 달라고 해요 (2027-01-01 카티 결정)
    // ponytail: "선정 후 14일 이내"처럼 날짜가 없는 줄, "12.05~12"처럼 달을 줄인 줄은 못 읽어요. 그때는 블로거가 날짜를 골라요
    deadline(guide, today = day(new Date())) {
      const lines = String(guide || '').split('\n'), days = new Set();
      for (let i = 0; i < lines.length; i++) {
        if (!LINE.test(lines[i])) continue;
        const found = datesIn(lines[i], today);
        const next = lines[i + 1] || '';                 // 칸 이름 다음 줄에 날짜가 오기도 해요. 다음 줄이 다른 일정이면 아니에요
        const dates = found.length ? mineIn(lines[i], found) : mineIn('마감일 ' + next, datesIn('마감일 ' + next, today));
        if (dates.length) days.add(dates.map(x => x.day).sort().pop());
      }
      return days.size === 1 ? [...days][0] : null;      // 리뷰 쪽 줄끼리 날짜가 다르면 헷갈리는 것이에요
    },

    // 캠페인 이름을 안 적었을 때: 가이드의 첫 줄 (30자까지)
    nameOf(guide) {
      const first = String(guide || '').split('\n').map(s => s.replace(/^[\s#*\-]+/, '').trim()).find(Boolean) || '';
      return Array.from(first).slice(0, 30).join('') || '이름 없는 캠페인';
    },

    // 마감까지 남은 날 { n, kids }: "마감까지 3일", 오늘이면 "오늘 마감", 지났으면 "마감 2일 지남". 마감일을 모르면 null.
    // 웹과 확장 패널이 같이 써요 (2026-12-16)
    left(due, today = day(new Date())) {
      if (!due) return null;
      const n = Math.round((Date.parse(due) - Date.parse(today)) / 86400000);
      return { n, kids: n > 0 ? ['마감까지 ', h('b', { text: `${n}일` })] : [n === 0 ? h('b', { text: '오늘 마감' }) : `마감 ${-n}일 지남`] };
    },

    // '2026-12-05' → '12월 5일'
    say(s) { const [, m, d] = parts(s); return `${m}월 ${d}일`; },
  };
})();
