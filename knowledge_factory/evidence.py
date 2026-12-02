"""Keep verifiable source references and excerpts from sanitized research."""

import re
from textwrap import wrap
from urllib.parse import parse_qsl, urlsplit, urlunsplit

from knowledge_factory.summarize import SummaryError

_URL = re.compile(r"https?://[^\s<>\"'`()\[\]\\]+", re.IGNORECASE)
_USERINFO = re.compile(r"(https?://)[a-z0-9%._~!$&'()*+,;=:-]+@", re.IGNORECASE)
_SENSITIVE_PARAMETER = re.compile(r"token|secret|password|key|auth|signature|credential|^(?:sig|code)$", re.I)


def redact_url_credentials(text):
    text = _USERINFO.sub(r"\1", text)

    def redact(match):
        original = match.group()
        url = original.rstrip(".,;:")
        try:
            parts = urlsplit(url)
            if parts.username is not None or any(
                _SENSITIVE_PARAMETER.search(name) for name, _ in parse_qsl(parts.query)
            ):
                cleaned = urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1],
                                     parts.path, "", ""))
                return cleaned + original[len(url):]
        except ValueError:
            return "[REDACTED INVALID URL]"
        return original

    return _URL.sub(redact, text)


def source_urls(blocks):
    return sorted({match.group().rstrip(".,;:") for block in blocks for match in _URL.finditer(block)})


def labeled_excerpts(blocks):
    snippets = (snippet for block in blocks for line in block.splitlines()
                for snippet in wrap(line, width=550))
    return {f"E{index}": snippet for index, snippet in enumerate(snippets, start=1)}


def validate_evidence(summary, blocks, observed, required):
    cited = set(source_urls(summary["sources"]))
    if cited.difference(observed):
        raise SummaryError("Summary cited a URL absent from captured evidence")
    if set(required).difference(cited) or (observed and not cited):
        raise SummaryError("Summary omitted captured sources")

    excerpts = summary["finding_evidence"]
    if not summary["findings"] or len(excerpts) != len(summary["findings"]):
        raise SummaryError("Each finding needs a captured excerpt")
    captured = [" ".join(block.split()) for block in blocks]
    for excerpt in excerpts:
        normalized = " ".join(excerpt.split())
        if not normalized or len(excerpt) > 600 or not any(normalized in block for block in captured):
            raise SummaryError("A finding excerpt could not be verified against the captured evidence")
