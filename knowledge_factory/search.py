"""Match research queries against records, documents, and pending evidence."""

import re
import unicodedata


_HANGUL_WORD = re.compile(r"[가-힣]+")


def _one_edit_apart(first, second):
    if len(first) == len(second):
        return sum(left != right for left, right in zip(first, second)) == 1
    if len(first) > len(second):
        first, second = second, first
    if len(second) - len(first) != 1:
        return False
    offset = next((i for i, pair in enumerate(zip(first, second)) if pair[0] != pair[1]),
                  len(first))
    return first[offset:] == second[offset + 1:]


def _display_offset(display, folded, position):
    if len(display) == len(folded):
        return position
    for offset, char in enumerate(display):
        position -= len(char.casefold())
        if position < 0:
            return offset
    return len(display)


class SearchQuery:
    def __init__(self, query):
        self.terms = unicodedata.normalize("NFKC", str(query)).casefold().split()

    def match(self, text):
        """Return ranking cost and an excerpt when every query term matches."""
        if not self.terms:
            return None
        display = " ".join(unicodedata.normalize("NFKC", text).split())
        folded = display.casefold()
        matches = []
        for term in self.terms:
            cost, position = self._find(term, folded)
            if position < 0:
                return None
            matches.append((cost, position))
        highest_cost, anchor = max(matches, key=lambda match: match[0])
        start = max(0, _display_offset(display, folded, anchor) - 100)
        return (highest_cost, sum(cost for cost, _ in matches)), display[start:start + 300]

    @staticmethod
    def _find(term, text):
        if len(term) <= 3 and term.isascii() and term.isalnum():
            if match := re.search(rf"(?<![a-z0-9_]){term}(?![a-z0-9_])", text):
                return 0, match.start()
        else:
            position = text.find(term)
            if position >= 0:
                return 0, position

        if len(term) >= 3 and _HANGUL_WORD.fullmatch(term):
            for word in _HANGUL_WORD.finditer(text):
                if len(word[0]) >= 3 and _one_edit_apart(term, word[0]):
                    return 1, word.start()
        return 0, -1


def ranked_results(matches):
    return [result for _, result in sorted(matches, key=lambda match: match[0])]
