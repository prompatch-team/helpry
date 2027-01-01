"""클릭(단계 코드 click: 제목·미리보기 첫 두 줄·대표 사진)의 코드 검사와 결과 조각. 2026-12-05에 packages/reader/reader.py에서 옮겼어요 (하는 일은 그대로예요).

공통 함수와 낱말 목록은 common(packages/reader/reader.py)에 있어요. 다른 단계도 쓰는 것이라 고칠 때는 공통 담당과 먼저 얘기해요.
"""
from __future__ import annotations

import re
import zlib

from packages.draft import draft, own as own_text
from ... import reader as common

# 가이드가 정한 자리 (제목, 첫 문단, 대표 사진). 잠그는 일은 common.locks가 해요
# 제목은 점검기의 title_lock 한 곳에서 봐요 (2026-12-10: 초안·점검과 같은 답).
# ponytail: 첫 문단·대표 사진은 가이드 줄의 낱말로만 봐요 (우리 기준). 돌려 말한 가이드는 놓쳐서 잠그지 못할 수 있어요. 놓치면 낱말을 늘려요
FIRST_LOCK = re.compile(r"(?:첫|도입)\s*(?:문단|부분|줄|문장|머리)|서두|도입부|맨\s*(?:위|앞)|최?상단")
COVER_LOCK = re.compile(r"대표\s*(?:사진|이미지)|썸네일|첫\s*(?:번째\s*)?(?:사진|이미지)|메인\s*(?:사진|이미지)")
PREVIEW_LINES = 2                         # 검색 결과 미리보기에 보이는 줄 수 (우리 기준)
REPEAT_MAX = 2                           # 추천 제목에 같은 낱말은 두 번까지 (우리 기준)
TITLES_MAX = 3                           # 추천 제목은 세 개를 보여 주고 블로거가 하나 골라요 (2026-12-06 밤 카티 결정)
# 제목에 쓰지 않는 말 (2026-12-06 밤 카티 결정): 체중 감소, 몸의 기능이 바뀐다는 말, 약과 견주는 말.
# 병·치료·피부 재생 같은 말은 공통 검사(common.bad_words: 효능, 병)가 이미 봐요. 여기는 거기에 없는 것만 더해요
# ponytail: 낱말 무늬예요 (우리 기준). 돌려 말한 것("옷이 헐렁해졌어요")은 놓쳐요. 놓치는 것이 보이면 낱말을 늘려요
BODY_CHANGE = re.compile(r"몸무게|감량|뱃살|다이어트|군살|콜레스테롤|개선|키\s*성장|(?:기능|수치|시력|기억력|체력)\s*(?:이|가)?\s*(?:좋아|향상|강화|올라|내려|돌아)"
                         r"|약\s*(?:보다|대신|처럼|만큼|없이|못지)|병원\s*(?:대신|안\s*가)")
# 고칠 자리로 표시하는 기간·횟수·숫자 (가이드·키워드·제품 이름에 없는 것만). 한글로 쓴 수는 흔한 것만 봐요
COUNTED = draft.COUNTED


def ai_lines(data: dict, ctx: common.Ctx) -> list[str]:
    """AI가 쓴 미리보기 줄 가운데 쓸 것 (협찬 줄 다음 남은 줄 수만큼). 첫 문단이 잠겼으면 없어요."""
    if ctx.locked["first"]:
        return []
    # AI가 협찬 줄을 따라 쓰거나 바꿔 써도 버려요: 협찬 줄은 코드가 넣은 것 하나뿐이에요 (실제 AI가 자주 그대로 옮겼어요, 2026-12-05)
    lines = [x for x in data.get("first_lines") or [] if isinstance(x, str) and x.strip() and not draft.SPONSOR_WORDS.search(x)]
    # 줄이 남으면 고를 이유 낱말이 든 줄부터 써요 ("확인해 보세요" 줄을 먼저 쓰고 이유 줄을 버렸어요, 2026-12-06 실제 AI)
    keys = set().union(*(common.stems(r.get("text") or "", ctx) for r in data.get("reasons") or [] if isinstance(r, dict)))
    lines.sort(key=lambda x: not common.stems(x, ctx) & keys)
    return lines[: ctx.free_lines]


def preview_text(click: dict) -> str:
    """미리보기에 보이는 AI 줄 (협찬 줄은 빼요)."""
    return " ".join(x["text"] for x in (click.get("first_lines") or {}).get("lines", []) if x["from"] == "guess")   # 미리보기 칸이 없던 옛 결과도 받아요


def click_text(click: dict) -> str:
    """추천 제목들과 미리보기 AI 줄 (#180). 가설 문장이 같은 이유를 고르고, 단계가 어긋나는지 보는 데 써요. 잠긴 자리는 비어 있어요."""
    titles = [t["text"] for t in click.get("titles") or []] or [click["title"]["text"] or ""]
    return " ".join([*titles, preview_text(click)]).strip()


# 미리보기에 고를 이유 (#180, 2026-12-08 카티 결정): 협찬 줄 다음 AI 줄에 가설이 고를 고를 이유의 낱말이 없으면 까닭을 붙여 한 번 다시 불러요.
# 그래도 없으면 받은 줄을 그대로 써요 (못 넘은 기준으로 세지 않아요: common.build가 이 까닭은 빼요)
PREVIEW_REASON = "미리보기 고를 이유"


def missing_reason(data: dict, ctx: common.Ctx, reasons: list[dict]) -> str | None:
    """미리보기 AI 줄에 없는 고를 이유 (가설과 같은 이유: 결과의 맨 앞 이유). reasons는 결과에 남는 것(USP가 정한 차례)이에요.
    줄이 없거나 첫 문단이 잠기면 None.
    ponytail: 낱말 앞 두 글자가 겹치는지만 봐요 (우리 기준). 돌려 말한 이유는 없다고 볼 수 있어요"""
    lines = ai_lines(data, ctx)
    if not lines or not reasons:
        return None
    lead = common.lead_reason(reasons)
    return None if common.stems(" ".join(lines), ctx) & common.stems(lead["text"], ctx) else lead["text"]


def check_preview_reason(data: dict, ctx: common.Ctx, reasons: list[dict]) -> list[str]:
    reason = missing_reason(data, ctx, reasons)
    return [f"first_lines에 {PREVIEW_REASON} '{common.cut(reason, 40)}'{common.josa(common.cut(reason, 40), '이가')} 안 보여요: 그 이유가 보이게 다시 써 주세요"] if reason else []


def too_many(title: str) -> str | None:
    """제목에 세 번 넘게 나오는 낱말 (제품 이름·키워드 안에 든 것도 세요)."""
    flat = common.squeeze(draft.unmark(title))
    return next((w for w in dict.fromkeys(draft.title_words(title)) if flat.count(w) > REPEAT_MAX), None)


RECEIVED_MAX = 8                         # 여기까지만 봐요: 두 번 받은 답의 제목 넷씩 (pooled)


ASKS = re.compile(r"[?？]|까요(?![가-힣])|[을될할쓸볼떨올갈]까\s*$")      # AI가 물음표 없이 "…있을까요"로 끝내기도 해요 (2026-12-17)


def is_question(title: str) -> bool:
    return bool(ASKS.search(title))


TITLES_ASKED = 4                         # AI에는 넷을 받아요 (2026-12-06 밤 카티 결정): 보통 제목 셋과 질문형 하나. 화면에는 셋을 골라 보여 줘요


# 사실을 묻지 않는 물음 꼴 (2026-12-17 카티 결정): 가이드 낱말이나 숫자가 들어 있어도 두루뭉술한 질문형이에요
# ponytail: 낱말 무늬예요 (우리 기준). 다른 꼴이 보이면 늘려요
NO_FACT_ASK = re.compile(r"(?:어떨|어땠을|어떠할|어떠했을)까|어떤가요|어땠나요|어때요|괜찮(?:을까|았을까|은가요|나요)|궁금하(?:다면|신가요|세요|시죠)|느낀\s*점은\s*무엇")
GOOD_ASK = re.compile(r"(?:좋|만족스러)(?:을까|울까|은가요|운가요)|쓸\s*만(?:할까|한가요)")      # "어디에 두면 좋을까요"처럼 무엇을 묻는지 있으면 괜찮아요
ASK_WHAT = re.compile(r"어디|언제|누구|누가|무엇|뭐|뭘|몇|어느|무슨|왜|어떤|어떻게")


def vague_question(title: str, ctx: common.Ctx) -> bool:
    """두루뭉술한 질문형 (2026-12-06 밤 카티 결정): 물음인데 사실을 묻는 꼴이 아니거나, 숫자도 없고 가이드에 있는 낱말(제목에 꼭 넣을 키워드와 제품 이름 말고)도 없어요."""
    if not is_question(title):
        return False
    if NO_FACT_ASK.search(title) or (GOOD_ASK.search(title) and not ASK_WHAT.search(title)):
        return True
    # 키워드와 제품 이름은 사실이 아니에요: 메인 키워드뿐 아니라 가이드의 다른 키워드와 그 안의 낱말("아침 선식"의 "선식")도 세지 않아요
    keys = [w for c in ctx.conditions.get("conditions") or [] if c.get("type") in ("title_keyword", "keyword_count")
            for w in (c.get("params") or {}).get("keywords") or [] if isinstance(w, str)]
    names = [ctx.product, *keys, *(w for g in title_musts(ctx) for w in g)]
    rest = title
    for name in sorted(filter(None, names), key=len, reverse=True):
        rest = rest.replace(name, " ")
    skip = draft.GENERIC | {w for name in names for w in draft.title_words(name or "")}
    guide = common.squeeze(ctx.guide)
    return not (re.search(r"\d", rest) or any(w not in skip and w in guide for w in draft.title_words(rest)))


def titles_of(data: dict, most: int = TITLES_ASKED) -> list[str]:
    """AI가 쓴 추천 제목들: title이 첫째, more_titles가 그다음 (모두 네 개까지). 옛 답에는 title 하나뿐이에요."""
    more = data.get("more_titles")
    return [t for t in [data.get("title"), *(more if isinstance(more, list) else [])] if isinstance(t, str) and t.strip()][:most]


def title_musts(ctx: common.Ctx) -> list[list[str]]:
    """제목에 꼭 넣을 키워드 묶음. 초안과 같은 함수예요 (draft.title_musts. 2026-12-08: 가이드에 키워드가 없으면 블로거 키워드, 없으면 제품 이름)."""
    return draft.title_musts(ctx.conditions, [w["word"] for w in ctx.words if w.get("source") == "blogger"], ctx.product)


def title_problem(text: str, data: dict, ctx: common.Ctx) -> str | None:
    """추천 제목 하나가 걸린 규칙 (AI에 그대로 줄 까닭. 없으면 None): 메인 키워드, 가이드에 없는 서브 키워드, 몸이 바뀐다는 말."""
    flat = common.squeeze(text)
    gone = next((g for g in title_musts(ctx) if not any(common.squeeze(w) in flat for w in g)), None)
    if gone and len(gone) > 1:      # 여럿 가운데 하나: 고를 수 있는 것을 모두 알려 줘요 (제품 이름과 비슷한 키워드를 제품 이름으로 바꿔 쓰는 일이 있어요)
        return "title마다 " + ", ".join(f"'{w}'" for w in gone) + " 가운데 하나를 글자 그대로 넣어 주세요 (비슷한 말이나 제품 이름으로 바꿔 쓰지 마세요)"
    if gone:
        return (f"title마다 메인 키워드 '{gone[0]}'{common.josa(gone[0], '을를')} 글자 그대로 넣어 주세요"
                + (": 다른 키워드 바로 옆에 붙이지 말고 문장의 다른 자리에 넣어요" if len(title_musts(ctx)) > 1 else ""))
    known = common.squeeze(ctx.known)
    # 가이드·답의 낱말을 이어 만든 말("물레" + "마당")은 새 키워드가 아니에요 (2026-12-22)
    new = next((k for k in data.get("sub_keywords") or [] if isinstance(k, str) and k.strip() and common.squeeze(k) in flat and common.squeeze(k) not in known
                and not (len(k.split()) > 1 and all(w in known for w in k.split()))), None)
    if new:
        return f"title에 넣은 서브 키워드 '{common.cut(new, 30)}'{common.josa(common.cut(new, 30), '은는')} 가이드에 없어요: 가이드에 있는 말만 서브 키워드로 써 주세요"
    if BODY_CHANGE.search(ctx.without_names(text)):
        return f"{common.FACT}title에 몸이 바뀐다는 말이나 약과 견주는 말이 있어요: 빼고 다시 써 주세요"
    return None


# 제목에 새어 나온 지시문 말("30자 정리")과 낚시성 말 (2026-12-22 카티 결정: 들어가면 코드가 버려요). 가이드 키워드와 이름 안의 말은 빼고 봐요. 우리 기준 낱말이에요
TITLE_TALK = re.compile(r"\d+\s*자(?![가-힣])|글자\s*수|키워드|가이드|독자|미리보기")
TITLE_LURE = re.compile(r"꼭\s*(?:가야|가\s*봐야|알아|써야|써\s*봐야|먹어야|봐야|확인)|알아야\s*할|모르면|이것만|비밀|후회|놓치면|필독|안\s*가면|깜짝|찐\s*(?:후기|리뷰|맛집)|숨(?:은|겨진)\s*(?:맛집|명소|곳)")
# 같은 뜻이 겹친 말("후기 이야기"), 안내하는 끝("정리해요"), 가 보기 전에 찾는 사실 (2026-12-23 카티 결정). 우리 기준 낱말이에요
TITLE_TWICE = re.compile(r"(?:후기|이야기|기록|리뷰|사용기|방문기|체험기)\s*(?:후기|이야기|기록|리뷰|사용기|방문기|체험기|정리)")
TITLE_TIDY = re.compile(r"(?:정리(?:해|했)[가-힣]*(?:\s(?:드|봤|볼|둘|뒀)[가-힣]*)?|(?:정리|기록|이야기)(?:이에요|예요|입니다)?)[.!]?$")
# 읽는 사람에게 안내하는 말도 같아요 (2027-01-01 카티 결정: "알아보기", "자세히 적어요"). "먹어 봤어요", "알아봤어요"처럼 겪은 일을 말한 끝은 아니에요
TITLE_NOTICE = re.compile(rf"{TITLE_TIDY.pattern}|(?:(?:알려\s*드|적어\s*봤|확인해|소개해|전해)[가-힣]*"
                          r"|(?:(?:알아|살펴|둘러|미리|한눈에|자세히|한\s?번에|(?:정리|비교|확인)해)\s?보기|확인하기)|(?:알아|살펴)\s?(?:봐요|봅니다)|[가-힣]\s?(?:보|하)세요"
                          r"|(?:자세히|꼼꼼히|솔직하게|솔직히)\s(?:적|남[겨겼]|담|알려|풀|소개)[가-힣]*(?:\s(?:봐|봤|볼|둘|드)[가-힣]*)?|궁금(?:하|했|하시|하셨)(?:다)?면|어떠(?:셨|신|세)(?:나|가)?요|알아\s?두(?:면|시면)\s(?:좋아요|좋은\s(?:점|것|정보)|편해요|돼요))[.!?]?$")
TITLE_VISIT = re.compile(r"주차|영업\s*시간|여는\s*시간|입실|퇴실|체크인|체크아웃|휴무|브레이크")
SINCE = re.compile(r"(일주일|한 달|두 달|석 달|\d+\s*(?:일|주|달|개월))\s*(?:안에|이내|전에|전부터) (?:쓰기|듣기) 시작")


# 답을 넉넉히 적었을 때 제목에 쓰지 않는 아쉬운 장면과, 다른 제목이 있으면 뒤로 보내는 애매한 장면 (2026-12-24 카티 결정. 우리 기준 낱말)
SAD = re.compile(r"못 ?(?:샀|산|사서|사고|먹|마시|마셨|마신|앉|들어)|(?:다|전부|모두) ?팔(?:려|린|렸|리)|매진|품절|불편|별로|아쉬|아쉽|실망|(?:오래|한참|한 ?시간|두 ?시간|\d+ ?시간)[^,]{0,6}기다")
MILD = re.compile(r"낯설|어색|(?<![가-힣])못 |안 ?[돼되]|기다[린렸]|헤매|헤맨|헤맸|힘들|비좁|좁[은아]|시끄|비싸|식은|안 ?보[여이인]")


def stranger(text: str, ctx: common.Ctx) -> str | None:
    """제목에 쓰면 안 되는 나이·성별·가족 말 (2026-12-24 카티 결정): 가이드에 없어도 답에 적은 사람이면 써도 돼요. 그 사람이 한 일이 맞는지는 own.fair가 봐요."""
    if not draft.own_words(ctx.conditions, ctx.memo):
        return common.who_guess(text, ctx)
    told = "\n".join(line for line in ctx.memo.splitlines() if not own_text.advice(line))
    return next((m.group() for m in common.WHO_WORDS.finditer(text or "") if m.group() not in ctx.guide and m.group() not in told), None)


def lived(text: str, ctx: common.Ctx) -> bool:
    """제목에 적은 답에만 있는 말(가이드에 없는 말)이 들었는지."""
    return bool((draft.content_words(ctx.memo) - draft.content_words(ctx.guide)) & draft.content_words(ctx.without_names(text)))


def dull(text: str, ctx: common.Ctx) -> str | None:
    """답을 넉넉히 적었을 때 추천하지 않는 제목의 그 말: 같은 뜻이 겹친 말, 주차·영업시간 같은 사실뿐인 제목, 쓰기 시작한 때를 쓴 기간으로 바꾼 말."""
    if not draft.own_words(ctx.conditions, ctx.memo):
        return None
    rest = ctx.without_names(text)
    since = SINCE.search(ctx.memo)
    m = SAD.search(rest) or TITLE_TWICE.search(rest) or (None if lived(text, ctx) else TITLE_VISIT.search(rest)) or since and re.search(rf"{since.group(1)}\s*(?:동안|째|간|정도|쯤)?\s*(?:써|쓴|쓰고|쓰니|사용|발라|바른|바르)", rest)
    return m.group() if m else None


def off_topic(text: str, ctx: common.Ctx) -> str | None:
    """답과 다르거나 답·가이드에 없는 제목의 그 말. 답을 안 적었으면 보지 않아요 (전처럼 고칠 자리로 표시해요). 초안 제목의 [예시]와 같은 함수예요 (draft.off_topic)."""
    if not ctx.memo:
        return None
    own = draft.own_words(ctx.conditions, ctx.memo)
    return draft.off_topic(ctx.without_names(text), ctx.known, own) or (untold_keyword(text, ctx) if own else None)


SCHOOL = {"초등": r"초등|초[1-6]", "중등": r"중등|중학|중[1-3]", "고등": r"고등학|고등부|고[1-3]"}


def untold_keyword(text: str, ctx: common.Ctx) -> str | None:
    """고를 수 있는 가이드 키워드 가운데 답과 다른 것이 제목에 있으면 그 키워드 (2026-12-22 카티 결정). 꼭 넣을 키워드와 이름은 보지 않아요.
    둘 다일 때만이에요: 답에 있는 키워드가 따로 있고("자전거체인"), 그 키워드와 앞이나 뒤 두 글자가 같은데 답에는 없는 것("자전거안장")이에요. 학교급은 답과 다르면 그것만으로 걸려요.
    ponytail: 글자만 봐요. 같은 뜻의 다른 말은 답에 없는 것으로 봐요 (그래도 다른 제목이나 만든 제목이 남아요)"""
    memo, flat = common.squeeze(ctx.memo), common.squeeze(text)
    must = {common.squeeze(g[0]) for g in title_musts(ctx) if len(g) == 1} | {common.squeeze(ctx.product or "")}
    words = [w for w in dict.fromkeys(common.squeeze(w["word"]) for w in ctx.words if w.get("source") == "guide") if w and w not in must]
    levels = {k for k, rx in SCHOOL.items() if re.search(rx, memo)}
    wrong = next((w for w in words if w in flat and levels and any(k in w for k in SCHOOL.keys() - levels) and not any(k in w for k in levels)), None)
    told = {w for w in words if w in memo or any(w[:i] in memo and w[i:] in memo for i in range(2, len(w) - 1))}
    return wrong or next((w for w in words if w in flat and w not in told and any(w[:2] == t[:2] or w[-2:] == t[-2:] for t in told)), None)


def unfit(text: str, ctx: common.Ctx) -> str | None:
    """추천 제목으로 쓰지 않을 말 (안내 말, 낚시성 말, 답과 다른 내용). 없으면 None."""
    rest = ctx.without_names(text)
    m = TITLE_TALK.search(rest) or TITLE_LURE.search(rest)
    return m.group() if m else dull(text, ctx) or off_topic(text, ctx)


def made_title(ctx: common.Ctx) -> list[dict]:
    """받은 제목을 모두 버렸을 때 쓰는 제목 하나 (2026-12-22 카티 결정): 이름, 키워드, 답에서 고른 때와 같이 간 사람으로만 만들어요. 만들 수 없으면 빈 목록.
    틀은 넷이고 이름과 답으로 정해서, 같은 답이면 늘 같은 제목이에요 (2027-01-01 카티 결정: 모두 "○○ 후기, △△ 찾는 분께"라 글이 비슷했어요)."""
    memo, name = ctx.memo, ctx.product
    words = [g[0] for g in title_musts(ctx) if g and not any(common.squeeze(w) in common.squeeze(name) for w in g)]
    asked = "".join(w + (common.josa(w, "과와") + " " if i < len(words) - 1 else "") for i, w in enumerate(words))
    when = re.search(r"^(\S+ \S+(?=에 다녀왔어요$)|\S+(?=에 묵었어요$))", memo, re.M)
    who = re.search(r"^(?:(혼자) 갔어요|(\S+[과와]) 같이 갔어요)$", memo, re.M)
    if ctx.conditions.get("campaign_type") == PRESS:
        did, tail = "", " 소개"
    elif when or who:
        did, tail = " ".join(x for x in (when and when.group(1), who and (who.group(1) or who.group(2)), "다녀온") if x) + " ", " 후기"
    else:
        did, tail = "", " 써 본 후기" if re.search(r"쓰기 시작|썼어요", memo) else " 먹어 본 후기" if re.search(r"^(?:\S+(?:에|으로) 먹어 봤|\S+[이가] 먹었)어요$", memo, re.M) else " 후기"
    texts = [f"{did}{name}{tail}{f', {asked} 찾는 분께' if name and asked else ''}" if name else f"{did}{asked}{tail}"]
    if name and asked:
        texts.append(f"{asked} 찾는다면, {did}{name}{tail}")
        if len(words) == 1 and not any(w[:2] in asked for w in name.split()) and not any(w[-2:] in name for w in asked.split()):      # "국밥 국밥집 두레솥", "햇감자 감자 농장"처럼 겹치지 않을 때만
            texts += [f"{asked} {name}, {did}후기"] if did else [f"{asked} {name}{tail}", f"{asked}, {name}{tail}"]
        if len(words) == 1 and did and own_text.PLACE.search(asked):      # "다녀온 국밥"이 되지 않게 가게를 가리키는 키워드만
            texts.append(f"{name}{tail}, {did}{asked}")
    at = zlib.crc32(f"{name}\n{memo}".encode()) % len(texts)
    # AI가 적은 서브 키워드(data)로는 보지 않아요: "주말 오전 후기"처럼 AI가 고른 말이 우리가 만든 제목까지 막았어요
    ok = lambda text: (name or asked) and not (common.bad_words(text, ctx) or title_problem(text, {}, ctx) or draft.barred(text, ctx.conditions, "title"))
    return [{"text": text, "marks": []} for text in texts[at:] + texts[:at] if ok(text)][:1]


def title_marks(text: str, data: dict, ctx: common.Ctx) -> list[dict]:
    """제목에서 블로거가 고칠 자리 [{start, end}] (end는 포함하지 않아요): 가이드에 없는 기간·횟수·숫자와, AI가 지어냈다고 적은 말(guesses).
    둘 다 없는데 경험·평가 말이 있으면 제목 전체예요 (초안 제목의 [예시]와 같은 생각)."""
    masked = text
    for name in sorted([ctx.product, *(w["word"] for w in ctx.words)], key=len, reverse=True):      # 제품 이름·키워드 안의 숫자는 가이드가 정한 말이에요
        if name:
            masked = masked.replace(name, "\0" * len(name))
    known = common.squeeze(ctx.known)
    spans = [(m.start(), m.end() - (len(m.group()) - len(m.group().rstrip()))) for m in COUNTED.finditer(masked) if common.squeeze(m.group()) not in known]
    for g in data.get("guesses") or []:
        at = text.find(g.strip()) if isinstance(g, str) and g.strip() and common.squeeze(g) not in known else -1
        if at >= 0:
            spans.append((at, at + len(g.strip())))
    if not spans and common.is_example(ctx.without_names(text)):
        spans = [(0, len(text))]
    out: list[list[int]] = []
    for a, b in sorted(spans):                         # 겹치거나 맞닿은 자리는 하나로
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [{"start": a, "end": b} for a, b in out]


# 메인 키워드를 제목 끝에 덩그러니 이어 붙인 꼴 (2026-12-11): 키워드가 맨 끝이고 바로 앞이 구분 기호이거나 문장이 이미 끝났을 때만이에요 (좁게. 우리 기준).
# 그 제목은 늘 빼요 (2026-12-17 카티 결정. 전에는 셋 밑으로 줄면 뒤에 남겼어요). 셋이 안 되면 까닭을 붙여 한 번 다시 불러요 (check_tacked)
# "…어땠을까요? 키워드A와 키워드B"처럼 여럿을 이어 붙인 것과, 끝난 문장 뒤의 "키워드 후기"도 같은 꼴이에요
TACKED = "이어 붙이지"
TACK_BEFORE = re.compile(r"(?:[,·|/\-–—]|(?:요|니다|[었았했였]다|한다)[.!?~]*|[!?])$")


TACK_JOIN = re.compile(r"(?:(?:와|과|및|랑|이랑|하고)|[\s,·/|&+])\s*$")
TACK_TAIL = re.compile(r"\s*(?:(?:솔직\s*)?(?:후기|리뷰|추천))?[\s.!~?]*$")
ENDED = re.compile(r"(?:(?:요|니다|까|[었았했였]다|한다)[.!~]*|[!?？])[\s,]*$")


def keywords_of(ctx: common.Ctx) -> set[str]:
    """제목에 꼭 넣을 키워드와 가이드의 제목 키워드."""
    return {w for g in title_musts(ctx) for w in g if w} | {w for c in ctx.conditions.get("conditions") or [] if c.get("type") == "title_keyword"
                                                           for w in (c.get("params") or {}).get("keywords") or [] if isinstance(w, str) and not draft.blank_word(w)}


def tacked(text: str, ctx: common.Ctx) -> str | None:
    """제목 끝에 이어 붙인 키워드 (없으면 None). 끝에서부터 키워드를 하나씩 떼며 그 앞이 끝난 문장이나 구분 기호인지 봐요."""
    text = (text or "").rstrip()
    words = sorted(keywords_of(ctx), key=len, reverse=True)
    for rest, before in ((text, TACK_BEFORE), (TACK_TAIL.sub("", text), ENDED)):      # 뒤에 "후기"가 붙었으면 끝난 문장 뒤일 때만이에요
        while w := next((w for w in words if rest.endswith(w)), None):
            rest = rest[:-len(w)].rstrip()
            if before.search(rest):
                return w
            joined = TACK_JOIN.sub("", rest).rstrip()
            rest = joined if any(joined.endswith(x) for x in words) else ""
    return None


def stuck(text: str, ctx: common.Ctx) -> bool:
    """가이드 키워드 둘이 띄어쓰기나 쉼표만 사이에 두고 나란히 붙은 제목 (2026-12-11 카티 결정: 키워드를 이어 붙인 꼴).
    초안 점검과 같은 함수예요 (draft.stuck_keywords). 키워드 + 가게 이름은 기본 틀이라 보지 않아요."""
    return draft.stuck_keywords(text, sorted(keywords_of(ctx) - {ctx.product}))


def check_tacked(data: dict, ctx: common.Ctx) -> list[str]:
    """이어 붙인 제목을 빼서 셋이 안 되거나, 보여 줄 제목에 키워드가 나란히 붙은 것이 남았을 때만 다시 불러요. 다시 부르기만 하고 못 넘은 기준으로 세지 않아요 (reader.build)."""
    shown = [] if ctx.locked["title"] else recommended(data, ctx)
    if not any(stuck(t["text"], ctx) for t in shown) and (ctx.locked["title"] or len(shown) >= TITLES_MAX or not any(tacked(t, ctx) for t in titles_of(data))):
        return []
    return [f"title 끝에 메인 키워드를 구분 기호나 끝난 문장 뒤에 {TACKED} 마세요. 키워드 둘을 띄어쓰기나 쉼표만 두고 나란히 붙이지도 마세요: "
            "키워드마다 문장의 다른 자리에 넣어 한 문장으로 써 주세요"]


# 추천 제목의 길이 (2026-12-13 카티 결정: 추천 제목이 우리 제목 길이 조언에 걸렸어요). 범위와 셈은 초안의 조언과 같은 함수예요 (draft.title_goal, title_fits)
LENGTH = "제목 글자 수"
WORD_CHARS = 3.8                         # 제목의 낱말 하나에 드는 글자 수 (뒤의 띄어쓰기까지. 지어낸 가이드로 받은 제목에서 잰 어림값. 우리 기준)
TITLES_LEAST = 2                         # 범위에 든 제목이 둘은 있어야 벗어난 제목을 빼요. 모자라면 빼지 않고 뒤로 보내요 (우리 기준)


def length_ask(ctx: common.Ctx) -> str:
    """지시문에 넣을 제목 길이. 카드의 제목이 하나뿐이면 최소와 최대가 같아서 조언이 봐주는 만큼 넓혀요."""
    if not ctx.title_goal:
        return "제목 글자 수는 가이드가 정했어. <guide>에 적힌 글자 수를 따라."
    lo, hi = ctx.title_goal
    if hi - lo < 2 * draft.LENGTH_SLACK:
        lo, hi = max(1, lo - draft.LENGTH_SLACK), hi + draft.LENGTH_SLACK
    # AI는 글자보다 낱말 수를 잘 맞춰요 (2026-12-13 실제 AI: 글자 수만 주면 짧게 썼어요)
    return f"{lo}~{hi}자 (띄어쓰기 포함). {(lo + hi) // 2}자쯤, 띄어쓰기로 나눈 낱말로 {round((lo + hi) / 2 / WORD_CHARS)}개쯤을 겨냥해."


def check_length(data: dict, ctx: common.Ctx) -> list[str]:
    """보여 줄 추천 제목이 조언의 길이를 벗어났거나, 벗어난 것을 빼서 셋이 안 될 때만 다시 불러요. 못 넘은 기준으로 세지 않아요 (reader.build)."""
    if ctx.locked["title"] or not ctx.title_goal:
        return []
    off = [t for t in titles_of(data) if not draft.title_fits(t, ctx.title_goal)]
    shown_ = recommended(data, ctx)
    if not off or (len(shown_) >= TITLES_MAX and all(draft.title_fits(t["text"], ctx.title_goal) for t in shown_)):
        return []
    said = ", ".join(f"'{common.cut(t, 80)}' {len(t.strip())}자" for t in off)
    return [f"{LENGTH}가 벗어난 title이 있어요 ({said}). 네 제목 모두 {length_ask(ctx)} 짧은 제목은 가이드의 사실이나 고를 이유를 더 담아 늘리고, 긴 제목은 덜 중요한 말을 빼요"]


# 보여 줄 제목이 셋보다 적으면 한 번 더 불러 두 답에서 채워요 (2026-12-17 카티 결정)
SHORT = "쓸 수 있는 추천 제목"


def check_short(data: dict, ctx: common.Ctx) -> list[str]:
    """걸린 제목을 빼서 셋이 안 될 때. 다시 부르기만 하고 못 넘은 기준으로 세지 않아요 (reader.build). more_titles가 없는 옛 답은 보지 않아요."""
    if ctx.locked["title"] or "more_titles" not in data:
        return []
    got = recommended(data, ctx)
    if (n := len(got)) >= TITLES_MAX and (not draft.own_words(ctx.conditions, ctx.memo) or lived(got[0]["text"], ctx)):
        return []
    if n >= TITLES_MAX:
        return [f"{SHORT}에 블로거가 겪은 일이 없어요: <answers>에만 있는 일 하나를 적은 낱말 그대로 넣어 title과 more_titles를 다시 써 주세요. 질문형은 마지막 하나만이에요"]
    off = list(dict.fromkeys(w for t in titles_of(data) if (w := unfit(t, ctx))))
    return [f"{SHORT}이 {n}개뿐이에요: title과 more_titles를 앞 답과 다른 제목 네 개로 다시 써 주세요. "
            + (f"블로거의 답과 가이드에 있는 내용만 쓰고 {', '.join(repr(w) for w in off)} 같은 말은 빼 주세요. " if off else "") + "질문형은 마지막 하나만이고, "
            "'어떨까요', '어땠을까요', '괜찮을까요'로 묻지 말고 가이드에 있는 사실 하나를 물어요"]


def pooled(data: dict, other: dict | None, ctx: common.Ctx) -> dict:
    """다시 받은 답에도 길이가 벗어난 제목이 있거나 쓸 제목이 셋이 안 되면 다른 답의 제목을 뒤에 이어 같이 골라요."""
    if not other or not (check_length(data, ctx) or check_short(data, ctx)):
        return data
    titles = titles_of(data) + titles_of(other)
    return {**data, "title": titles[0], "more_titles": sorted(titles[1:], key=lambda t: not draft.title_fits(t, ctx.title_goal)),
            **{k: [*(data.get(k) or []), *(other.get(k) or [])] for k in ("guesses", "sub_keywords")}} if titles else data


def fitting(titles: list[dict], ctx: common.Ctx) -> list[dict]:
    """길이가 맞는 제목만. 둘이 안 되거나 질문형뿐이면 벗어난 제목도 뒤에 남겨요 (첫째에 둘 보통 제목이 있어야 해요. 2026-12-17)."""
    good = [t for t in titles if draft.title_fits(t["text"], ctx.title_goal)]
    return good if len(good) >= TITLES_LEAST and offered(good) else good + [t for t in titles if t not in good]


ALIKE = 0.8                              # 내용 낱말이 이만큼 겹치면 비슷한 제목이에요 (우리 기준)


def alike(a: str, b: str, ctx: common.Ctx) -> bool:
    """낱말의 차례나 끝말만 다른 제목인지 (2026-12-22 카티 결정: 비슷한 제목은 하나만 둬요). 이름·꼭 넣을 키워드와 어느 제목에나 쓰는 말은 빼고 봐요."""
    x, y = ({w[:2] for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", ctx.without_names(t))} - draft.TITLE_FREE for t in (a, b))
    return bool(x and y) and is_question(a) == is_question(b) and len(x & y) >= ALIKE * max(len(x), len(y))


def recommended(data: dict, ctx: common.Ctx, fair=None) -> list[dict]:
    """추천 제목 [{text, marks}] (세 개까지). fair: 보여 줄 때만 더 보는 검사 (다시 부를지 정할 때는 안 봐요). 걸린 제목은 빼요. 제품 사실의 숫자(값·용량)와 지어낸 지역 이름은 빈칸으로, 기간·횟수는 고칠 자리로 둬요.
    반복 낱말은 지우지 않아요 (2026-12-06 밤 카티 결정: 지워서 어색해지는 것보다 반복이 나아요). 두 번까지는 그대로 두고, 세 번 넘으면 그 제목을 빼요 (too_many)."""
    out: list[dict] = []
    for raw in titles_of(data, RECEIVED_MAX):
        # 끝에 괄호나 구분 기호로 덧붙인 키워드는 떼요 (2026-12-11 카티 결정. 떼도 메인 키워드가 모두 있을 때만)
        text = draft.untack(draft.blank_facts(draft.blank_regions(common.cut(raw, 180), ctx.known), ctx.known), title_musts(ctx), ctx.conditions)
        if (not text or common.bad_words(text, ctx) or stranger(text, ctx) or too_many(text) or title_problem(text, data, ctx)
                or draft.barred(text, ctx.conditions, "title")      # 가이드의 금지어, 다른 가게와 견주는 말 (고른 제목이 초안 제목이 돼서 같이 봐요)
                or unfit(text, ctx)               # 안내 말, 낚시성 말, 답과 다른 내용 (2026-12-22 카티 결정)
                or fair and not fair(text, ctx)
                or vague_question(text, ctx)      # 두루뭉술한 질문형은 보통 제목이 모자라도 쓰지 않아요: 그럴 때는 둘만 보여 줘요 (2026-12-06 밤 카티 결정)
                or any(common.squeeze(text) == common.squeeze(t["text"]) or alike(text, t["text"], ctx) for t in out)):
            continue
        out.append({"text": text, "marks": title_marks(text, data, ctx)})
    if draft.own_words(ctx.conditions, ctx.memo):        # 답을 넉넉히 적었으면 적은 경험이 든 제목이 먼저, 키워드를 두 번 쓰거나 안내하는 말로 끝난 제목은 뒤 (2026-12-23 카티 결정)
        out.sort(key=lambda t: (not lived(t["text"], ctx), bool(MILD.search(t["text"])), any(t["text"].count(w) > 1 for g in title_musts(ctx) for w in g) or bool(TITLE_NOTICE.search(t["text"]))))
    else:                                                # 짧게 적었어도 "정리", "기록", "이야기"나 안내하는 말로 끝난 제목은 뒤예요 (2027-01-01 카티 결정)
        out.sort(key=lambda t: bool(TITLE_NOTICE.search(t["text"])) + bool(TITLE_TIDY.search(t["text"])))
    # 키워드를 끝에 이어 붙인 제목은 늘 빼요 (2026-12-17). 나란히 붙인 제목은 셋 밑으로 줄면 빼지 않고 뒤로 보내요: 고르지 않았을 때의 제목(첫째)이 초안 제목이에요 (2026-12-11)
    out = [t for t in out if not tacked(t["text"], ctx)]
    clean = [t for t in out if not stuck(t["text"], ctx)]
    return shown(fitting(clean if len(clean) >= TITLES_MAX else clean + [t for t in out if t not in clean], ctx))


def shown(out: list[dict]) -> list[dict]:
    """보여 줄 제목 셋 고르기 (앞에 있는 것부터)."""
    # 질문형은 하나만 남겨 맨 뒤(셋째)에 둬요 (2026-12-06 밤 카티 결정. 실제 AI가 질문형을 둘 쓰거나 첫째에 쓰기도 해요).
    # 나머지 자리는 보통 제목으로 채우고, 보통 제목이 모자랄 때만 받은 질문형을 그대로 더 써요. 고르지 않았을 때의 제목(첫째)은 보통 제목이에요
    asks = [t for t in out if is_question(t["text"])]
    plain = [t for t in out if not is_question(t["text"])]
    picked = plain[:TITLES_MAX - 1 if asks else TITLES_MAX]
    spare = asks[1:][:TITLES_MAX - len(picked) - len(asks[:1])]
    return picked + spare + asks[:1]


NO_TITLE = "추천할 제목을 만들지 못했어요. 제목을 직접 써 주세요."


def offered(titles: list[dict]) -> list[dict]:
    """블로거에게 줄 추천 제목. 보통 제목이 하나도 없으면 비워요: 첫째가 초안 제목이라 질문형을 첫째에 두지 않아요 (2026-12-17 카티 결정)."""
    return titles if any(not is_question(t["text"]) for t in titles) else []


def first_of(titles: list[dict]) -> dict:
    """추천 제목의 첫째로 만든 click.title. 고칠 자리가 있으면 [예시]로 시작해요. 질문형뿐이라 비웠으면 직접 써 달라고 알려요."""
    if not titles:
        return {"text": None, "locked": False, "source": "guess", "note": NO_TITLE}
    return {"text": (common.EXAMPLE if titles[0]["marks"] else "") + titles[0]["text"], "locked": False, "source": "guess", "note": None}


# 블로거가 고르거나 고친 제목을 다시 볼 때의 화면 말 (이름, 상태, 설명). 상태는 고칠 것(missing) 또는 직접 볼 것(hold)이에요
RECHECK_SAY = {
    "denial": ("제목의 대가를 받지 않았다는 말", "missing", "협찬 글 제목에 쓰면 안 되는 말이 있어요. 빼 주세요."),
    "efficacy": ("제목의 효능을 단정하는 말", "missing", "제목에 효능을 단정하는 말이 있어요. 빼 주세요."),
    "disease": ("제목의 병이나 치료를 말하는 표현", "missing", "제목에 병이나 치료를 말하는 표현이 있어요. 빼 주세요."),
    "clinic": ("제목의 효과 표현", "missing", "제목에 치료 효과나 다른 병원과 견주는 말이 있어요. 빼 주세요."),
    "body": ("제목의 몸이 바뀐다는 말", "missing", "제목에 몸이 바뀐다는 말이나 약과 견주는 말이 있어요. 빼 주세요."),
    "bait": ("제목의 과장해 보이는 말", "hold", "제목에 과장해 보일 수 있는 말이 있어요."),
    "benefit": ("제목의 가이드에 없는 혜택", "hold", "제목에 가이드에 없는 혜택 말이 있어요. 맞는지 봐 주세요."),
}


def recheck_advice(title: str, ctx: common.Ctx) -> list[dict]:
    """고르거나 고친 제목의 조언 (2026-12-13 카티 결정): 길이, 반복 낱말, 나란히 붙은 키워드. 초안을 만들 때의 조언과 같은 함수예요."""
    return [{"code": "shape", "label": n["label"], "status": "hold", "note": n["note"], "group": n["group"]}
            for n in draft.title_shape_notes(title, ctx.conditions, ctx.product, ctx.guide)] + [
            {"code": "length", "label": n["label"], "status": "hold", "note": n["note"], "group": n["group"]}
            for n in draft.title_length_notes(title, ctx.title_goal)]


def recheck(title: str, ctx: common.Ctx) -> list[dict]:
    """고르거나 고친 제목 하나를 코드로 다시 봐요 (2026-12-06 밤 카티 결정. AI를 부르지 않아요): 메인 키워드, 막는 말, 가이드의 금지어.
    돌려주는 것은 [{code, label, status, note}]이고 걸린 것이 없으면 빈 목록이에요."""
    out, flat = [], common.squeeze(title)
    # 가이드가 제목에 넣으라고 한 키워드인지 (title_musts와 같은 눈으로 봐요). 아니면 메인 키워드는 우리 기준이라 직접 볼 것이에요
    by_guide = any((c.get("params") or {}).get("keywords") and (c.get("type") == "title_keyword" or (c.get("type") == "keyword_count"
                   and (c.get("params") or {}).get("scope") in draft.TITLE_SCOPES)) for c in ctx.conditions.get("conditions") or [])
    for group in title_musts(ctx):
        if not any(common.squeeze(w) in flat for w in group):
            out.append({"code": "keyword", "label": "제목 키워드", "status": "missing" if by_guide else "hold",
                        "note": f"제목에 '{group[0]}'{common.josa(group[0], '이가')} 없어요. 넣어 주세요."})
    for code in (common.bad_words(title, ctx), "body" if BODY_CHANGE.search(ctx.without_names(title)) else None):
        if code in RECHECK_SAY:
            label, status, note = RECHECK_SAY[code]
            out.append({"code": code, "label": label, "status": status, "note": note})
    out += [{"code": "banned", "label": common.cut("제목의 " + r["label"], 80), "status": "missing", "note": common.cut(r["note"], 300)}
            for r in draft.title_banned_rows(title, ctx.conditions)]
    return out


def preview(data: dict, ctx: common.Ctx) -> dict:
    """미리보기 첫 두 줄: 협찬 줄(코드, 가이드 문구 그대로 또는 고정 문구) + AI가 쓴 나머지 줄. 검사에 걸리거나 해요체가 아닌 줄은 빼요."""
    if ctx.locked["first"]:
        return {"lines": [], "locked": True, "note": ctx.locked["first"]}
    lines = [{"text": s[:300], "from": "guide" if s not in draft.rules.phrases.FIXED_DISCLOSURES else "fixed"} for s in ctx.sponsor]
    for raw in ai_lines(data, ctx):
        text = ctx.blank(common.cut(raw, 80))
        if text and common.haeyo(text) and not common.bad_words(text, ctx) and not common.who_guess(text, ctx):
            lines.append({"text": (common.EXAMPLE if common.is_example(ctx.without_names(text)) else "") + text, "from": "guess"})
    return {"lines": lines, "locked": False, "note": None}


# 아래 check_* 는 common.problems가 정해진 차례로 불러요 (맨 앞 까닭이 화면 말이 돼서 차례가 곧 결과예요)
def check_who(data: dict, ctx: common.Ctx) -> list[str]:
    """제목과 미리보기 줄에 든 가이드에 없는 나이·성별 말."""
    out = []
    for where, text in [*(("title", t) for t in ([] if ctx.locked["title"] else titles_of(data))), *(("first_lines", x) for x in ai_lines(data, ctx))]:
        if common.who_guess(text, ctx):
            out.append(f"{common.FACT}{where}에 가이드에 없는 나이·성별 말이 있어요: 빼 주세요")
    return out


def check_title_and_cover(data: dict, ctx: common.Ctx) -> list[str]:
    """제목의 낱말 반복, 대표 사진의 얼굴·피부·전후 장면."""
    out = []
    word = None if ctx.locked["title"] else next((w for w in map(too_many, titles_of(data)) if w), None)
    if word:
        out.append(f"title에 '{word}'{common.josa(word, '이가')} 세 번 넘게 나와요: 두 번까지만 써 주세요")
    scene = None if ctx.locked["cover"] else draft.PRIVATE_SCENE.search(data.get("cover_photo") or "")
    if scene:
        out.append(f"{common.FACT}cover_photo에 얼굴·피부·전후 장면이 있어요 ({scene.group()}): 다른 장면으로 써 주세요")
    return out


def check_keyword(data: dict, ctx: common.Ctx) -> list[str]:
    """추천 제목마다: 메인 키워드가 없을 때, 가이드에 없는 서브 키워드를 넣었을 때, 몸이 바뀐다는 말이 있을 때 (2026-12-06 밤 카티 결정)."""
    if ctx.locked["title"]:
        return []
    if len(recommended(data, ctx)) >= TITLES_MAX:      # 넷을 받아 셋을 채웠으면 걸린 하나 때문에 다시 부르지 않아요 (걸린 제목은 빠져요)
        return []
    return list(dict.fromkeys(p for p in (title_problem(t, data, ctx) for t in titles_of(data)) if p))


# 질문·의문형 (2026-12-06 밤 카티 결정): 추천 제목 셋 가운데 하나는 가이드에 있는 사실을 물음으로 바꾼 제목이에요.
# 없으면 까닭을 붙여 한 번 다시 불러요. 그래도 없으면 받은 제목을 그대로 써요 (못 넘은 기준으로 세지 않아요: common.build가 이 까닭은 빼요).
# 메인 키워드, 막는 말, 고칠 자리 표시는 다른 추천 제목과 같은 검사를 그대로 지나요
ASK_QUESTION = "질문형"


PRESS = "기자단"


def check_press(data: dict, ctx: common.Ctx) -> list[str]:
    """기자단인데 제목·미리보기·대표 사진이 다녀온 글·써 본 글처럼 읽힐 때 (2026-12-10 감사). 다시 부르기만 해요 (reader.build가 failed에서 빼요).
    초안은 그런 고른 제목을 쓰지 않아요 (draft.make)."""
    if ctx.conditions.get("campaign_type") != PRESS:
        return []
    titles = [] if ctx.locked["title"] else titles_of(data)
    rest = [*ai_lines(data, ctx), data.get("cover_photo") if isinstance(data.get("cover_photo"), str) else ""]
    if any(draft.PRESS_TITLE.search(t) for t in titles) or any(draft.PRESS_EXPERIENCE.search(t) for t in rest if t):
        return [f"{PRESS} 캠페인이에요: 제목·first_lines·cover_photo를 다녀오거나 써 본 글처럼 쓰지 말고(방문기, 후기, 직접, 써 본 같은 말 없이) 받은 자료로 소개하는 말로 다시 써 주세요"]
    return []


def check_question(data: dict, ctx: common.Ctx) -> list[str]:
    """제목을 여럿 받았는데 물음표가 든 제목이 하나도 없을 때. 가이드가 제목을 정했거나 제목이 하나뿐인 답(옛 답)은 보지 않아요."""
    titles = titles_of(data)
    if ctx.locked["title"] or len(titles) < 2 or any(is_question(t) for t in titles):
        return []
    return [f"more_titles의 마지막 title은 {ASK_QUESTION}으로 써 주세요: 가이드에 있는 사실 하나를 물음으로 바꾸고 물음표로 끝내요"]


def passes(text: str, data: dict, ctx: common.Ctx) -> bool:
    """코드가 차례를 바꾼 제목도 추천 제목의 검사를 지나는지."""
    return not (common.bad_words(text, ctx) or stranger(text, ctx) or too_many(text) or title_problem(text, data, ctx) or draft.barred(text, ctx.conditions, "title")
                or unfit(text, ctx) or tacked(text, ctx) or stuck(text, ctx))


def build(data: dict, ctx: common.Ctx) -> dict:
    """AI 답 → 결과의 click. 제목과 대표 사진은 common.slot이, 미리보기는 preview가 만들어요."""
    # 추천 제목 셋 (2026-12-06 밤): title은 그 가운데 첫째예요 (옛 화면과 초안 요청이 읽는 칸). 고칠 자리가 있으면 [예시]로 시작해요
    from . import own                              # own이 이 파일을 불러서 여기서 불러요
    found = [] if ctx.locked["title"] else recommended(data, ctx, own.fair if draft.own_words(ctx.conditions, ctx.memo) else None)
    ctx.no_titles = not found and not ctx.locked["title"]      # 아래에서 코드가 제목을 만들어 채워도 AI의 제목은 모두 버려진 것이에요 (서버 기록)
    if found and draft.own_words(ctx.conditions, ctx.memo):
        found = own.turned(found, data, ctx)
    titles = offered(found) or ([*made_title(ctx), *found] if titles_of(data) and not ctx.locked["title"] else [])      # 보통 제목이 하나도 안 남으면 코드가 하나 만들어요
    first = first_of(titles) if found or titles else common.slot("", ctx, ctx.locked["title"], title=True)      # 하나도 못 받았으면 안내 없이 비어 있고, 초안 AI가 제목을 써요
    click = {"title": first, "titles": titles,
             "first_lines": preview(data, ctx),
             "cover_photo": common.slot("" if draft.PRIVATE_SCENE.search(data.get("cover_photo") or "") else data.get("cover_photo") or "",
                                        ctx, ctx.locked["cover"], mark=False)}
    return click
