"""Print four compact question books with a rightmost coverable answer column."""
import html
import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_order

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "pdf"
CONFIGS = [
    ("recruit", "data/questions.json", "新訓歷屆來源題", "新訓_歷屆來源題_無解析版.pdf", "questions_plain.html"),
    ("recruit_authored", "data/questions.json", "新訓自編概念練習", "新訓_自編概念練習_無解析版.pdf", "questions_authored_plain.html"),
    ("emt", "data/emt_questions.json", "EMT-1 來源題", "EMT1_來源題_無解析版.pdf", "emt_questions_plain.html"),
    ("emt_authored", "data/emt_practice_questions.json", "EMT-1 自編教材概念練習", "EMT1_自編概念練習_無解析版.pdf", "emt_practice_plain.html"),
    ("dp", "data/dp_questions.json", "防災士歷屆來源題", "防災士_歷屆來源題_無解析版.pdf", "dp_questions_plain.html"),
]
ABC = "ABCDE"
OPTION_PREFIX = re.compile(r"^\s*[（(][A-Ea-e][）)]\s*")


def e(value):
    return html.escape(str(value), quote=True)


def option_text(value):
    return OPTION_PREFIX.sub("", str(value)).strip()


def booklet(bank, title, questions):
    tf = [q for q in questions if q["type"] == "true_false"]
    mc = [q for q in questions if q["type"] != "true_false"]
    sections = []
    number = 1
    total_tf, total_mc = 0, 0
    has_uncertain = False

    for heading, group in (("是非題", tf), ("選擇題", mc)):
        if not group:
            continue
        subgroups = source_order.group_questions(group, bank)
        blocks = []
        section_count = 0
        is_tf = heading == "是非題"
        col_title = "是非題目" if is_tf else "選擇題目與選項"

        for grp_title, items in subgroups:
            if not items:
                continue
            start_no = number
            rows = []
            for q in items:
                if q["type"] == "true_false":
                    # 是非題不印「正確／錯誤」行，大幅縮減版面頁數
                    opts = ""
                    answer = q["answer"]
                else:
                    short = all(len(option_text(o)) <= 16 for o in q["options"])
                    opts = '<div class="choices ' + ('short' if short else '') + '">' + "".join(
                        f'<div>（{ABC[i] if i < len(ABC) else i + 1}）{e(option_text(opt))}</div>'
                        for i, opt in enumerate(q["options"])
                    ) + '</div>'
                    answer = f"({ABC[q['answer']]})"
                uncertain = (q.get("review") not in ("law", "textbook114")) and not q.get("verified", False)
                if uncertain:
                    has_uncertain = True
                key = answer + ("†" if uncertain else "")
                rows.append(
                    f'<tr data-qid="{e(q["id"])}">'
                    f'<td class="q-col">'
                    f'<div class="stem"><b>{number:03d}.</b><span>{e(q["question"])}</span></div>'
                    f'{opts}'
                    f'</td>'
                    f'<td class="ans-col">{e(key)}</td>'
                    f'</tr>'
                )
                number += 1
            end_no = number - 1
            section_count += len(items)
            group_box = ""
            if grp_title:
                group_box = (
                    f'<div class="group-box">'
                    f'<span class="group-title">{e(grp_title)}</span>'
                    f'<span class="group-range">第 {start_no:03d}–{end_no:03d} 題 · 共 {len(items)} 題</span>'
                    f'</div>'
                )
            blocks.append(
                f'{group_box}'
                f'<table class="q-table {"tf-table" if is_tf else "mc-table"}">'
                f'<thead><tr><th class="q-col">{col_title}</th><th class="ans-col">答案</th></tr></thead>'
                f'<tbody>{"".join(rows)}</tbody>'
                f'</table>'
            )

        if is_tf:
            total_tf = section_count
        else:
            total_mc = section_count
        sections.append(f'<section><h2>{heading} <small>{section_count} 題</small></h2>{"".join(blocks)}</section>')

    total_all = total_tf + total_mc
    accent = "#065f46" if bank.startswith("emt") else ("#9a3412" if bank == "dp" else "#203f60")
    accent_bg = "#ecfdf5" if bank.startswith("emt") else ("#fff7ed" if bank == "dp" else "#edf3f8")
    accent_th = "#e4f5ee" if bank.startswith("emt") else ("#ffedd5" if bank == "dp" else "#e6edf5")
    accent_muted = "#0f766e" if bank.startswith("emt") else ("#9a3412" if bank == "dp" else "#365876")

    css = f"""
@page {{ size: A4 portrait; margin: 8mm 8mm 10mm 8mm;
  @bottom-center {{ content: "第 " counter(page) " 頁，共 " counter(pages) " 頁"; font: 9.5pt "DFKai-SB","標楷體",serif; color:#59606b; }} }}
* {{ box-sizing: border-box; }}
body {{ margin:0; color:#171c26; font:12pt/1.38 "DFKai-SB","標楷體","BiauKai","KaiTi",serif; }}
strong, b, th {{ font-weight: normal; }}
h1,h2,p {{ margin:0; }}
h1 {{ font-size:18pt; letter-spacing:1px; line-height:1.3; font-weight:normal; color:{accent}; }}
h2 {{ font-size:13pt; color:{accent}; border-bottom:1.5px solid {accent}; padding-bottom:1mm; margin:3.5mm 0 2mm; break-after:avoid; page-break-after:avoid; font-weight:normal; }}
h2 small {{ font-size:10pt; font-weight:normal; color:#64748b; }}
.cover {{ border-bottom:1.8px solid {accent}; padding-bottom:2mm; margin-bottom:2.5mm; }}
.meta {{ color:#59606b; font-size:9.5pt; margin-top:1mm; }}
.group-box {{ display:flex; justify-content:space-between; align-items:baseline; gap:3mm;
  border:1.2px solid {accent}; background:{accent_bg}; color:{accent}; border-radius:1.2mm;
  padding:1.4mm 2.5mm; margin:2.5mm 0 1.2mm; break-after:avoid; page-break-after:avoid; }}
.group-title {{ font-size:11pt; }}
.group-range {{ font-size:9.5pt; color:{accent_muted}; white-space:nowrap; }}
.q-table {{ width:100%; border-collapse:collapse; table-layout:fixed; margin-bottom:2.5mm; page-break-inside:auto; }}
.q-table thead {{ display:table-header-group; }}
.q-table tr {{ break-inside:avoid; page-break-inside:avoid; }}
.q-table th {{ background:{accent_th}; color:{accent}; border:1px solid #8a9bb0; padding:1.3mm 2mm; font-size:10.5pt; text-align:center; }}
.q-table th.q-col {{ text-align:left; }}
.q-table td {{ border:1px solid #b8c4d0; vertical-align:top; word-break:break-word; }}
.q-table tr:nth-child(even) {{ background:#fafcfe; }}
.q-col {{ width:90%; padding:1.4mm 2.2mm; }}
.tf-table .q-col {{ padding:1.2mm 2.2mm; }}
.ans-col {{ width:10%; text-align:center; vertical-align:middle !important; color:#0f172a; font-size:11.5pt;
  border-left:1.3px solid #64748b !important; padding:1mm 1mm; white-space:nowrap; }}
.stem {{ display:grid; grid-template-columns:max-content minmax(0,1fr); column-gap:1.4mm; font-size:12pt; }}
.mc-table .stem {{ margin-bottom:.6mm; }}
.stem b {{ color:{accent}; }}
.stem span {{ min-width:0; overflow-wrap:anywhere; }}
.choices {{ margin-left:6.5mm; font-size:12pt; color:#1e293b; }}
.choices.short {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); column-gap:2.5mm; }}
.choices div {{ min-width:0; overflow-wrap:anywhere; }}
"""
    dagger_note = " · † 待核實" if has_uncertain else ""
    type_summary = f"是非 {total_tf} · 選擇 {total_mc}" if total_tf else f"選擇 {total_mc}"
    return (
        '<!doctype html><html lang="zh-TW"><head><meta charset="utf-8">'
        f'<title>{e(title)}｜無解析版</title><style>{css}</style></head><body>'
        '<header class="cover">'
        f'<h1>{e(title)}（無解析版）</h1>'
        f'<p class="meta">共 {total_all} 題（{type_summary}）{dagger_note}</p>'
        '</header>'
        f'<main id="questions">{"".join(sections)}</main>'
        '</body></html>'
    )


def main():
    PDF.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        for bank, data_file, title, pdf_name, html_name in CONFIGS:
            data = json.loads((ROOT / data_file).read_text(encoding="utf-8"))
            questions = data["questions"]
            if bank.startswith("recruit"):
                authored = bank.endswith("authored")
                questions = [q for q in questions if
                             (q.get("provenance", {}).get("class") == "site_authored") == authored]
            else:
                questions = [q for q in questions if q.get("status") != "outdated"]
            markup = booklet(bank, title, questions)
            html_path, pdf_path = PDF / html_name, PDF / pdf_name
            html_path.write_text(markup, encoding="utf-8", newline="\n")
            page = browser.new_page()
            page.goto(html_path.as_uri())
            page.pdf(path=str(pdf_path), format="A4", print_background=True, prefer_css_page_size=True)
            page.close()
            try:
                import fitz
                doc = fitz.open(pdf_path)
                pages = len(doc)
                optimized = pdf_path.with_suffix(".pdf.opt")
                doc.save(optimized, garbage=4, deflate=True, clean=True)
                doc.close()
                os.replace(optimized, pdf_path)
            except ImportError:
                pages = 0
            print(f"{pdf_path.name}: {len(questions)} 題，{pages} 頁，{pdf_path.stat().st_size // 1024} KB")
        browser.close()


if __name__ == "__main__":
    main()
