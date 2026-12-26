"""Build a self-contained, offline review form from the recorded HTTP run."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    raw = (ROOT / "evidence/http-eval.json").read_bytes().replace(b"\r\n", b"\n")
    cases = json.loads((ROOT / "eval/golden.json").read_text(encoding="utf-8-sig"))
    rows = json.loads(raw)
    if (len(rows) != 10 or len({c["id"] for c in cases}) != 10
            or [c["id"] for c in cases] != [r["case_id"] for r in rows]):
        raise ValueError("Check the IDs and order of all ten tasks")
    cards = []
    for case, row in zip(cases, rows):
        code = row.get("pytest")
        options = ('<option value="accepted">Принят без правок</option>'
                   '<option value="edited">Потребовались правки</option>') if code else ""
        key = escape(case["id"])
        cards.append(f"""<article data-key="{key}">
        <small>{key} · HTTP {int(row['http'])}</small>
        <h2>{escape(case['requirement'])}</h2>
        <pre><code>{escape(code or 'Тест отсутствует')}</code></pre>
        <div><label>Решение<select required><option value="">Выберите…</option>{options}
        <option value="rejected">Отклонён</option></select></label>
        <label>Обоснование<input required placeholder="Какую границу проверяет тест?"></label></div>
        </article>""")
    template = (ROOT / "eval/review.html").read_text(encoding="utf8")
    page = template.replace("{{RUN}}", sha256(raw).hexdigest()).replace("{{CARDS}}", "\n".join(cards))
    (ROOT / "docs/review.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    build()
