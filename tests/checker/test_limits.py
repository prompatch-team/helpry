"""가이드의 최소·최대 읽기와 판정 (2026-12-29). 가이드 문장과 키워드는 모두 지어낸 것이에요."""
import copy
import time
import unittest

from packages.checker import engine, limits, phrases

KW = "솔길동 카페"


def said(text, kind=None):
    got = limits.read(text, kind)
    return {k: (v.lo, v.hi) for k, v in got.items() if v.sure and not v.soft}


def cond(kind, params, label="조건", quote="지어낸 줄"):
    return {"id": "c1", "type": kind, "label": label, "countable": True, "params": params, "guide_quote": {"text": quote, "start": 0, "end": len(quote)}}


def check(c, body="글이에요.", version="0.5", **more):
    req = {"version": "0.4", "input_mode": "html", "counts_source": "parsed", "title": "지어낸 제목", "draft_text": body, "photo_count": None, "video_count": None,
           "has_map": None, "links": [], "hashtags": [], "tag_area": [], "media": [], **more}
    conds = c if isinstance(c, list) else [c]
    return engine.check({"version": version, "conditions": conds}, req)["results"][0]


class Read(unittest.TestCase):
    def test_top_bottom_and_both(self):
        for text, want in (
                ("글자수는 1500자 이내로 써 주세요", {"length": (None, 1500)}), ("본문은 최대 2,000자로 작성", {"length": (None, 2000)}),
                ("2천자 이내", {"length": (None, 2000)}), ("글은 800자에서 1,200자 사이로", {"length": (800, 1200)}),
                ("사진은 20장 이하", {"photo_count": (None, 20)}), ("사진 20장 미만", {"photo_count": (None, 19)}), ("사진은 많아야 열 장", {"photo_count": (None, 10)}),
                ("사진 15장 이상 (최대 50장)", {"photo_count": (15, 50)}), ("사진 최소 5장~7장", {"photo_count": (5, 7)}), ("사진·영상 합쳐 15~20장", {"photo_count": (15, 20)}),
                ("동영상 1~2개 첨부", {"video_count": (1, 2)}), ("5개 이하의 해시태그", {"hashtag": (None, 5)}), ("해시태그 최소 3개, 최대 10개", {"hashtag": (3, 10)}),
                (f"'{KW}' 키워드 3~5회", {"keyword_count": (3, 5)}), (f"'{KW}' 본문 3회 이상 5회 이하", {"keyword_count": (3, 5)}),
                ("1번. 사진 10장에서 20장 사이", {"photo_count": (10, 20)}), ("라. 글자: 띄어쓰기 포함 2,400자 이하", {"length": (None, 2400)}),
                ("사진은 정면, 측면을 포함해 7~12장", {"photo_count": (7, 12)}), (f"'{KW}' 하나당 2~4회", {"keyword_count": (2, 4)}),
                ("키워드는 다섯 번까지만 써 주세요", {"keyword_count": (None, 5)}), ("사진 15장 이상", {"photo_count": (15, None)})):
            self.assertEqual(said(text), want, text)

    def test_words_that_turn_the_meaning_around(self):
        for text, want in (
                (f"'{KW}' 키워드 5회 이상 반복 금지", {"keyword_count": (None, 4)}), (f"'{KW}' 키워드를 본문에 7회 이상 넣으면 반려됩니다", {"keyword_count": (None, 6)}),
                (f"'{KW}'는 본문에 5번 넘게 쓰지 말아 주세요", {"keyword_count": (None, 5)}), ("해시태그는 12개를 초과할 수 없어요", {"hashtag": (None, 12)}),
                ("본문 1,000자 이하로 쓰신 글은 반려돼요", {"length": (1001, None)}),
                ("해시태그 10개 초과 금지", {"hashtag": (None, 10)}), ("태그는 10개를 넘기지 말아 주세요", {"hashtag": (None, 10)}), ("사진을 30장 이상 올리지 말아 주세요", {"photo_count": (None, 29)}),
                ("1,000자 미만 작성 시 수정 요청을 드려요", {"length": (1000, None)}), ("사진 10장 미만일 경우 재작성", {"photo_count": (10, None)}),
                ("사진 15장 이상 넣지 않으면 반려", {"photo_count": (15, None)}), ("1,000자 이상 작성, 미달 시 반려", {"length": (1000, None)}),
                ("사진 15장 이상, 타인 사진 사용 금지", {"photo_count": (15, None)}), ("1,500자 이내로 쓰고 과장 표현은 금지", {"length": (None, 1500)})):
            self.assertEqual(said(text), want, text)

    def test_numbers_that_are_not_ours(self):
        for text in ("영업시간: 10시~21시", "배송은 2~3일 안에 도착해요", "제공: 2~3인 세트", "15~20초 영상 1개", "동영상은 30초 이내로 1개", "가격 10,000~12,000원", "만 20~39세",
                     "리뷰 마감: 받은 날부터 7일 이내", "제목은 30자 이내", "소제목은 3개 이하", "이미지 2~3장 간격으로 설명 80자 이상", "도입 120자 이내에 이름 쓰기", "인스타 해시태그 5개 이하", "사진 3장당 글 한 문단"):
            self.assertFalse(any(hi for _, hi in said(text).values()), text)
        for text in ("글자 수 제한은 2,200자예요", "음식 사진 5장 이하", "메뉴판 사진 2~3장", "사진 20장 이하 권장"):      # 무엇의 수인지, 꼭 지킬 것인지 애매해요
            self.assertEqual(said(text), {}, text)
        self.assertEqual(said("제목 30자 이내, 본문 1,500자 이내"), {"length": (None, 1500)})

    def test_about_so_many_is_never_sure(self):
        for text in (f"'{KW}' 키워드 5회 정도", "1,500자 내외", "약 1,500자", "사진 15장 정도", "해시태그 5개 정도", "동영상 1~2개 정도", "키워드를 2~3회 정도"):
            self.assertTrue(all(v.soft for v in limits.read(text).values()) and limits.read(text), text)

    def test_long_lines_stay_fast(self):
        t = time.perf_counter()
        for text in ("1" * 50_000, "사진 " * 20_000, "20장 이하 " * 5_000, " " * 50_000 + "이상", "사진 5장 이상" + "반복" * 20_000, "3~" * 20_000, "5개 중 " * 10_000):
            limits.read(text)
            limits.choose(text)
        for text in ("사진 5장 " + " " * 50_000, "사진 5장 이상 " + "시면" * 5_000, "사진 5장 이하 " + "에는 " * 5_000, "사진 5장 " + "가 포함해 " * 5_000, "키워드 5번 넘" + "게 쓰" * 5_000):      # 저장해 둔 조건은 화면이 보낸 글이에요
            for kind, params in (("photo_count", {"min": 3}), ("judgment", {"question": "x"})):
                limits.settle({"version": "0.4", "conditions": [{**cond(kind, params, quote=text), "countable": kind != "judgment"}]})
        self.assertLess(time.perf_counter() - t, 5)


class Judge(unittest.TestCase):
    """모자람 · 딱 맞음 · 넘침을 최소만 · 최대만 · 둘 다로."""

    def table(self, kind, params, draft_of, rows):
        for n, status in rows:
            got = check(cond(kind, params), **draft_of(n))
            self.assertEqual(got["status"], status, (kind, params, n, got["note"]))
            self.assertIsInstance(got["expected"], int)      # 옛 화면은 이 숫자를 바로 글자로 바꿔요

    def test_every_kind(self):
        words = lambda n: {"body": "나" * n}
        kws = lambda n: {"body": " 그리고 ".join([KW] * n) or "글"}
        tags = lambda n: {"hashtags": [f"#가{i}" for i in range(n)], "tag_area": [f"#가{i}" for i in range(n)] or ["#가"]}
        for kind, base, make in (("length", {"count_spaces": True}, words), ("photo_count", {}, lambda n: {"photo_count": n}), ("video_count", {}, lambda n: {"video_count": n}),
                                 ("keyword_count", {"keywords": [KW], "pick": "any", "scope": "body"}, kws), ("hashtag", {"tags": [], "pick": "each"}, tags)):
            self.table(kind, {**base, "min": 5}, make, ((4, "missing"), (5, "kept"), (9, "kept")))
            self.table(kind, {**base, "max": 8}, make, ((4, "kept"), (8, "kept"), (9, "missing")))
            self.table(kind, {**base, "min": 5, "max": 8}, make, ((4, "missing"), (5, "kept"), (8, "kept"), (9, "missing")))

    def test_says_how_many_to_cut(self):
        self.assertEqual(check(cond("photo_count", {"max": 20}), photo_count=25)["note"], "사진이 5장 많아요 (지금 25장 · 가이드 20장 이하)")
        self.assertEqual(check(cond("keyword_count", {"keywords": [KW], "pick": "any", "max": 2}), " ".join([KW] * 5))["note"], f'"{KW}"를 3번 줄여 주세요 (지금 5번 · 가이드 2번 이하)')
        self.assertIn("300자 많아요", check(cond("length", {"max": 1500, "count_spaces": True}), "나" * 1800)["note"])

    def test_nothing_there_is_not_a_failure_of_a_top(self):
        for kind, p, more in (("photo_count", {}, {"photo_count": 0}), ("video_count", {}, {"video_count": 0}), ("keyword_count", {"keywords": [KW], "pick": "any"}, {})):
            self.assertEqual(check(cond(kind, {**p, "max": 5}), **more)["status"], "hold", kind)

    def test_spaces_the_guide_did_not_mention(self):
        c = cond("length", {"max": 100, "count_spaces": None})
        self.assertEqual(check(c, "나나 " * 40)["status"], "hold")              # 넣으면 119자, 빼면 80자
        self.assertEqual(check(c, "나나 " * 80)["status"], "missing")
        self.assertEqual(check(c, "나나 " * 30)["status"], "kept")

    def test_only_sure_places_count_as_too_many(self):
        c = cond("keyword_count", {"keywords": ["수분크림"], "pick": "any", "max": 2})
        self.assertEqual(check(c, "수분크림 좋아요. 수분크림 써요. #수분크림 #수분크림추천")["status"], "hold")
        longer = {**cond("keyword_count", {"keywords": ["건성 수분크림"], "pick": "any", "min": 1}), "id": "c2"}
        self.assertEqual(check([c, longer], "수분크림 좋아요. 수분크림 써요. 건성 수분크림이에요.")["status"], "hold")
        self.assertEqual(check(c, "수분크림 좋아요. 수분크림 써요. 수분크림이에요.")["status"], "missing")

    def test_several_keywords(self):
        words = ["가나다", "라마바", "사아자"]
        body = lambda *n: ". ".join(w for w, k in zip(words, n) for _ in range(k)) or "글"
        def got(pick, *n, lo=3, hi=5):
            return check(cond("keyword_count", {"keywords": words, "pick": pick, "scope": "body", "min": lo, "max": hi}), body(*n))["status"]
        self.assertEqual([got("both", 1, 1, 0), got("both", 1, 1, 1), got("both", 9, 9, 9)], ["missing", "hold", "hold"])      # 어느 쪽으로도 모자랄 때만
        self.assertEqual([got("each", 3, 3, 2), got("each", 3, 4, 5), got("each", 3, 3, 6)], ["missing", "kept", "missing"])
        self.assertEqual([got("sum", 1, 1, 0), got("sum", 2, 2, 1), got("sum", 3, 3, 0)], ["missing", "kept", "missing"])
        self.assertEqual([got("any", 2, 0, 0), got("any", 0, 4, 0), got("any", 6, 0, 0), got("any", 6, 4, 0), got("any", 6, 2, 0)], ["missing", "kept", "missing", "kept", "hold"])
        self.assertEqual([got(2, 3, 0, 0), got(2, 2, 2, 0), got(2, 3, 3, 0), got(2, 1, 1, 0), got(2, 6, 6, 0)], ["missing", "hold", "kept", "missing", "missing"])

    def test_words_that_were_not_chosen_may_be_many(self):
        """7개 중 4개를 골라 2~3번씩. 안 고른 흔한 낱말이 많아도 고칠 것이 아니에요."""
        words = ["솔길동 카페", "달보드레 라떼", "호두 파이", "창가 자리", "디저트", "브런치", "원두"]
        def got(pick=4, **n):
            body = ". ".join(w for w, k in zip(words, (n.get(x, 0) for x in "abcdefg")) for _ in range(k)) or "글"
            return check(cond("keyword_count", {"keywords": words, "pick": pick, "scope": "body", "min": 2, "max": 3}), body)
        out = got(a=3, b=3, c=3, d=3, e=10)
        self.assertEqual((out["status"], out["actual"]), ("kept", 3))
        self.assertIn('"디저트" 10번', out["note"])
        for n, status in (({"a": 3, "b": 3, "c": 3, "e": 10}, "hold"), ({"a": 3, "b": 3, "c": 3, "d": 1, "e": 10}, "hold"),      # 넘친 것을 골랐는지 몰라요
                          ({"a": 5, "b": 5, "c": 5, "d": 5}, "missing"), ({"a": 3, "b": 3, "c": 3}, "missing"), ({"e": 10}, "missing"), ({}, "missing")):
            self.assertEqual(got(**n)["status"], status, n)
        self.assertNotIn("줄여", got(e=10)["note"])

    def test_a_short_word_inside_a_longer_one_is_not_counted_again(self):
        words = ["건성 수분크림", "수분크림", "세안제", "선크림"]
        def got(*n, pick=3):
            return check(cond("keyword_count", {"keywords": words, "pick": pick, "scope": "body", "min": 2, "max": 3}), ". ".join(w for w, k in zip(words, n) for _ in range(k)))
        out = got(2, 2, 2, 0)                    # 글자로만 세면 "수분크림"이 4번이에요
        self.assertEqual(out["status"], "kept")
        self.assertIn('"수분크림" 2번', out["note"])
        self.assertIn("빼고 셌어요", out["note"])
        self.assertEqual([got(3, 0, 3, 0)["status"], got(3, 0, 3, 3)["status"], got(3, 0, 0, 0)["status"]], ["hold", "kept", "missing"])      # 긴 것 하나를 둘로 치지 않아요
        title = cond("title_keyword", {"keywords": words, "pick": 2})
        self.assertEqual([check(title, title=t)["status"] for t in ("건성 수분크림 후기", "건성 수분크림 세안제 후기")], ["hold", "kept"])

    def test_zero_is_short_even_when_the_guide_says_about(self):
        three = {"keywords": ["가나다", "라마바", "사아자"], "pick": "both", "scope": "body", "min": 2, "max": 3}
        self.assertEqual([check(cond("keyword_count", {**three, "unsure": "soft"}), b)["status"] for b in ("글", "가나다")], ["missing", "hold"])
        self.assertEqual(check(cond("keyword_count", {**three, "unsure": "soft"}, quote="키워드 2~3회 정도 권장"), "글")["status"], "hold")
        self.assertEqual(check(cond("keyword_count", {**three, "unsure": "unclear"}), "글")["status"], "hold")
        self.assertEqual(check(cond("keyword_count", three), "글")["status"], "missing")
        note = check(cond("keyword_count", {**three, "min": 4, "max": 5}), "가나다. 가나다. 가나다. 라마바")["note"]
        for part in ('"가나다" 3번', '"라마바" 1번', '"사아자" 0번'):
            self.assertIn(part, note)

    def test_gifs_we_cannot_see(self):
        c = cond("photo_count", {"gif": True, "min": 1, "max": 2})
        self.assertEqual([check(c, gif_count=n)["status"] for n in (None, 0, 1, 2, 3)], ["hold", "missing", "kept", "kept", "missing"])
        self.assertEqual(check(c, gif_count=None, input_mode="text")["status"], "hold")
        self.assertEqual(check(c, input_mode="text")["status"], "hold")

    def test_two_of_three(self):
        words = ["가나다", "라마바", "사아자"]
        title = cond("title_keyword", {"keywords": words, "pick": 2})
        self.assertEqual([check(title, title=t)["status"] for t in ("가나다 후기", "가나다 라마바 후기")], ["missing", "kept"])
        self.assertIn("1개 더", check(title, title="가나다 후기")["note"])
        tags = cond("hashtag", {"tags": ["#가", "#나", "#다"], "pick": 2})
        self.assertEqual([check(tags, hashtags=h)["status"] for h in (["#가"], ["#가", "#다"])], ["missing", "kept"])

    def test_unsure_is_hold(self):
        for kind, p, more in (("keyword_count", {"keywords": [KW], "pick": "any", "min": 5}, {"body": KW}), ("photo_count", {"min": 15}, {"photo_count": 40}), ("length", {"min": 9}, {}), ("hashtag", {"tags": [], "min": 5}, {})):
            for unsure in ("soft", "unclear"):
                self.assertEqual(check(cond(kind, {**p, "unsure": unsure}), **more)["status"], "hold", kind)


class Settle(unittest.TestCase):
    """기기에 저장해 둔 0.4 조건 목록."""

    def fix(self, *conds):
        doc = {"version": "0.4", "conditions": [{**c, "id": f"c{i}"} for i, c in enumerate(conds, 1)]}
        before = copy.deepcopy(doc)
        out = limits.settle(doc)
        self.assertEqual(doc, before)                       # 받은 것은 바꾸지 않아요
        self.assertEqual([c["id"] for c in out["conditions"]], [c["id"] for c in doc["conditions"]])
        self.assertEqual((out["version"], limits.settle(out)), ("0.5", out))
        return out["conditions"]

    def test_range_top_and_choice(self):
        kw = lambda q, **p: cond("keyword_count", {"keywords": [KW], "pick": "any", "scope": "body", **p}, "본문 키워드 5번 이상", q)
        (c,) = self.fix(kw(f"'{KW}' 키워드 3~5회", min=3))
        self.assertEqual((c["params"]["min"], c["params"]["max"], c["label"]), (3, 5, "본문 키워드 3~5번"))
        (c,) = self.fix(kw(f"'{KW}' 키워드 5회 이하로 넣어 주세요", min=5))
        self.assertEqual((c["params"].get("min"), c["params"]["max"], c["label"]), (None, 5, "본문 키워드 5번 이하"))
        words = {"keywords": ["가나다", "라마바", "사아자"], "pick": "any"}
        self.assertEqual(self.fix(cond("title_keyword", words, "제목 키워드", "키워드 3개 중 2개 이상을 제목에"))[0]["params"]["pick"], 2)

    def test_title_and_body_is_named_so(self):
        c = cond("keyword_count", {"keywords": ["가나다", "라마바", "사아자"], "pick": "any", "scope": "title_and_body", "min": 5}, "키워드", "키워드 3개 중 2개 이상을 골라 5회 이상")
        self.assertEqual(self.fix(c)[0]["label"], "제목·본문 키워드 2개 이상, 5번 이상")

    def test_or_more_stays_in_the_name(self):
        c = lambda q: cond("keyword_count", {"keywords": ["가나다", "라마바", "사아자", "차카타"], "pick": "any", "scope": "body", "min": 2}, "키워드", q)
        for q, want in (("키워드를 3개이상 선택하여 2~3회", "본문 키워드 3개 이상, 2~3번"), ("키워드 4개 중 3개 이상 각 2~3회", "본문 키워드 3개 이상, 2~3번"), ("키워드 3개를 골라 2~3회", "본문 키워드 3개를 2~3번")):
            self.assertEqual(self.fix(c(q))[0]["label"], want, q)

    def test_a_bare_under_line_stays_open_without_its_heading(self):
        """"사진 8장 미만"은 반려 기준 아래면 최소 8장, 아니면 최대 7장이에요. 저장해 둔 조건에는 제목이 없어서 직접 확인이에요."""
        (c,) = self.fix(cond("photo_count", {"min": 8}, "사진 8장", "- 사진 8장 미만"))
        self.assertEqual((c["params"]["min"], c["params"]["unsure"]), (8, "unclear"))

    def test_a_judgment_line_becomes_a_count_only_when_that_is_all_it_says(self):
        line = lambda q: {**cond("judgment", {"question": q}, "사진 장수", q), "countable": False}
        (c,) = self.fix(line("사진은 20장 이하로 넣어 주세요"))
        self.assertEqual((c["type"], c["countable"], c["params"]), ("photo_count", True, {"max": 20}))
        for q in ("사진 20장 이하, 메뉴판 꼭 포함", "음식 사진 5장 이하로 넣어 주세요", "제목은 30자 이내로 써 주세요"):
            self.assertEqual(self.fix(line(q))[0]["type"], "judgment", q)

    def test_at_least_stays_exactly_the_same(self):
        rows = [cond("photo_count", {"min": 15}, "사진 15장", "사진 15장 이상"), cond("length", {"min": 1000, "count_spaces": None}, "천 자", "1,000자 이상 작성"),
                cond("video_count", {"min": 1}, "영상", "15초 이상 동영상 1개"), cond("keyword_count", {"keywords": [KW], "min": 5, "pick": "any"}, "키워드", "키워드 5회 이상 권장")]
        self.assertEqual([(c["label"], c["params"]) for c in self.fix(*rows)], [(c["label"], c["params"]) for c in rows])


class Links(unittest.TestCase):
    def test_tracking_values_do_not_make_another_page(self):
        same = lambda a, b: phrases.norm_url(a) == phrases.norm_url(b)
        base = "https://example.com/shop"
        for more in ("?utm_source=blog&utm_medium=post", "/?fbclid=abc", "?gclid=1#top", "?UTM_CAMPAIGN=x"):
            self.assertTrue(same(base + ("#top" if "#" in more else ""), base + more), more)
        self.assertTrue(same(base + "?no=7", base + "?utm_source=blog&no=7"))
        for a, b in (("?no=7", "?no=8"), ("?no=7", ""), ("?no=7&utm_source=a", "?no=8&utm_source=a"), ("?option=red", "?option=blue")):
            self.assertFalse(same(base + a, base + b), (a, b))

    def test_the_guide_link_must_be_pasted_as_it_is(self):
        base, tag = "https://example.com/shop?no=7", "&utm_source=blog&utm_medium=post"
        def got(guide, *mine, **more):
            return check(cond("link", {"min": 1, "url": guide}), links=[{"url": u, "kind": "link"} for u in mine], **more)["status"]
        self.assertEqual([got(base + tag, base + tag), got(base + tag, base + tag + "&fbclid=x"), got(base, base + tag)], ["kept"] * 3)
        self.assertEqual([got(base + tag, base), got(base + tag, base + "&utm_source=blog"), got(base + tag, base + "&utm_source=cafe&utm_medium=post")], ["hold"] * 3)
        self.assertEqual([got(base + tag, base, base + tag), got(base + tag, "https://example.com/shop?no=8" + tag), got(base + tag, "https://example.org/shop?no=7"), got(base + tag)], ["kept", "missing", "missing", "missing"])
        self.assertIn("그대로 복사해", check(cond("link", {"min": 1, "url": base + tag}), links=[{"url": base, "kind": "link"}])["note"])

    def test_the_number_of_links_is_counted_as_before(self):
        links = [{"url": f"https://example.com/shop?utm_source={x}", "kind": "link"} for x in "ab"]
        self.assertEqual(check(cond("link", {"min": 2}), links=links)["status"], "kept")


if __name__ == "__main__":
    unittest.main()
