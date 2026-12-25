import re
from typing import List

HEADING_RE = re.compile(r'^(={1,6})\s*(.*?)\s*\1\s*$')


def clean_common(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r'\{\{[^{}]*\}\}', '', text)
    text = re.sub(r'\[\[([^\]|]+)\|([^\]]+)\]\]', r'\2', text)
    text = re.sub(r'\[\[([^\]]+)\]\]', r'\1', text)
    text = re.sub(r'\[https?://[^\s\]]+\s+([^\]]+)\]', r'\1', text)
    text = re.sub(r'\[https?://[^\]]+\]', '', text)
    text = re.sub(r"'{2,5}", '', text)
    text = re.sub(r'<ref[^>]*>.*?</ref>', '', text, flags=re.S)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\(\s*\)', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'^[\s,;:.!?—\-]+', '', text)
    text = re.sub(r'[\s,;:.!?—\-]+$', '', text)
    text = re.sub(r'(?:\s*[,;]\s*)+', ', ', text)
    text = re.sub(r'^[\s,;:.!?—\-]+', '', text)
    text = re.sub(r'[\s,;:.!?—\-]+$', '', text)
    return text.strip()


def split_lines(text: str) -> List[str]:
    return text.splitlines()


def find_headings(lines: List[str]) -> List[tuple[int, int, str]]:
    """Возвращает [(index, level, title), ...]."""
    return [
        (i, len(m.group(1)), m.group(2).strip())
        for i, line in enumerate(lines)
        if (m := HEADING_RE.match(line))
    ]


def numbered_until(lines: List[str], start: int, level: int) -> List[str]:
    """Строки '# ...' до следующего заголовка уровня <= level."""
    out = []
    i = start + 1
    while i < len(lines):
        m = HEADING_RE.match(lines[i])
        if m and len(m.group(1)) <= level:
            break
        if lines[i].startswith('# '):
            parts = [lines[i][1:].strip()]
            depth = parts[0].count('{{') - parts[0].count('}}')
            while depth > 0 and i + 1 < len(lines):
                line = lines[i + 1]
                if line.startswith('#') or HEADING_RE.match(line):
                    break
                i += 1
                parts.append(line.strip())
                depth += line.count('{{') - line.count('}}')
            out.append(' '.join(parts))
        i += 1
    return out


def split_synonyms(text: str) -> List[str]:
    text = text.lstrip(':').strip()
    result, seen = [], set()
    for p in re.split(r'[,;]', text):
        p = re.sub(r'\(\s*\)', '', p).strip().strip(':,;.').strip()
        p = re.sub(r'\s+', ' ', p)
        if p and p not in {'?', '—', '-'} and p not in seen:
            seen.add(p)
            result.append(p)
    return result

def split_template_args(body: str) -> list[str]:
    """Разделяет параметры по | вне вложенных шаблонов и вики-ссылок."""
    parts = []
    start = 0
    closing = []
    for match in re.finditer(r'\{\{|\}\}|\[\[|\]\]|\|', body):
        token = match.group()
        if token == '{{':
            closing.append('}}')
        elif token == '[[':
            closing.append(']]')
        elif closing and token == closing[-1]:
            closing.pop()
        elif token == '|' and not closing:
            parts.append(body[start:match.start()])
            start = match.end()
    parts.append(body[start:])
    return parts
