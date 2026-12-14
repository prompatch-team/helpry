"""제목·미리보기 첫 두 줄·대표 사진 (단계 코드 click). 하는 일은 docs/architecture.md의 "독자 엔진"에, 담당은 .github/CODEOWNERS에 있어요."""
from ... import reader  # noqa: F401  공통 엔진을 먼저 불러요. checks.py와 reader가 서로를 불러서, 이 줄이 있어야 어느 쪽을 먼저 불러도 돼요
