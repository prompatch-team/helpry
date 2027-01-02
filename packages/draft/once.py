"""한 요청 안에서 같은 글을 다시 나누지 않게, 나눈 결과를 그 요청이 끝날 때까지만 기억해요 (2027-01-02).

적은 답을 여러 단계가 서로 견줘서 같은 문장을 수없이 다시 나눴어요. 요청이 끝나면 버려서 적은 답이 서버에 남지 않아요.
functools.lru_cache는 요청이 끝나도 글을 들고 있어서 문장에는 쓰지 않아요."""
from __future__ import annotations

import contextlib
import functools
import threading

_kept = threading.local()


@contextlib.contextmanager
def remembering():
    """이 안에서 부른 once 함수만 기억해요. 겹쳐 쓰면 바깥 것을 같이 써요."""
    if getattr(_kept, "by", None) is not None:
        yield
        return
    _kept.by = {}
    try:
        yield
    finally:
        _kept.by = None


def once(fn):
    """같은 인자면 다시 계산하지 않아요. 목록은 부른 쪽이 고쳐도 괜찮게 새로 복사해서 줘요. 목록 인자는 글자만 든 것이어야 해요."""
    @functools.wraps(fn)
    def wrapper(*args, **kw):
        by = getattr(_kept, "by", None)
        if by is None:
            return fn(*args, **kw)
        key = (fn, *[tuple(a) if type(a) is list else a for a in args], *kw.items())
        if key not in by:
            by[key] = fn(*args, **kw)
        got = by[key]
        return got.copy() if isinstance(got, (list, set, dict)) else got
    return wrapper
