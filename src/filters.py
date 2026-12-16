"""内容过滤：剔除期刊前置内容（封面、编委会、目录、出版信息）等非研究条目。

这些条目在 Crossref 里同样是 type:journal-article，只能用标题特征 + 结构特征识别。
结构特征很好用：真正的论文一定有作者，前置内容通常既无作者也无摘要。
"""

from __future__ import annotations

import re
import unicodedata

# 兜底清单：config 里没写也能挡住最常见的几类（ACS/RSC/Wiley 的老套路）
DEFAULT_PATTERNS = [
    r"^(issue\s+)?(editorial\s+)?masthead$",
    r"issue\s+publication\s+information",
    r"^issue\s+information$",
    r"^(inside|outside)?\s*(front|back)\s*cover\b",
    r"^frontispiece\b",
    r"^contents\s+list$",
    r"^table\s+of\s+contents$",
    r"^in\s+this\s+issue$",
    r"^front\s+matter$",
    r"^tribute\s+to\b",
]


def _norm_name(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", text)


def compile_patterns(cfg: dict) -> list[re.Pattern]:
    raw = ((cfg.get("filter") or {}).get("drop_titles") or [])
    patterns = list(raw) if raw else list(DEFAULT_PATTERNS)
    out = []
    for p in patterns:
        try:
            out.append(re.compile(p, re.I))
        except re.error:
            continue
    return out


def is_front_matter(paper: dict, patterns: list[re.Pattern], drop_anonymous: bool) -> bool:
    title = (paper.get("title") or "").strip()
    if any(p.search(title) for p in patterns):
        return True
    authors = paper.get("authors") or []
    has_abs = bool(paper.get("abs"))
    if drop_anonymous and not authors and not has_abs:
        return True
    # Wiley 的作者简介 / 编委介绍页：标题就是唯一作者的姓名，且没有摘要
    # （Crossref 里它们是 journal-article，标题如 "Ji-Min Yang"）
    if not has_abs and len(authors) == 1 and _norm_name(title) == _norm_name(authors[0]):
        return True
    return False


def apply(papers: list[dict], cfg: dict) -> tuple[list[dict], list[dict]]:
    """返回 (保留的条目, 被剔除的条目)。"""
    patterns = compile_patterns(cfg)
    drop_anonymous = bool((cfg.get("filter") or {}).get("drop_anonymous", True))
    keep, dropped = [], []
    for p in papers:
        (dropped if is_front_matter(p, patterns, drop_anonymous) else keep).append(p)
    return keep, dropped
