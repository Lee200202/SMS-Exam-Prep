import os
import sys
import json
import re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_order

# 1. Load questions
with open('data/questions.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

authored = '--authored' in sys.argv
questions = [q for q in data['questions'] if (q.get('provenance', {}).get('class') == 'site_authored') == authored]

# Separate questions into True/False and Multiple Choice
tf_questions = [q for q in questions if q['type'] == 'true_false']
mc_questions = [q for q in questions if q['type'] == 'multiple_choice']

labels = ['(A)', '(B)', '(C)', '(D)']
option_prefix = re.compile(r'^\s*[（(][A-Ea-e][）)]\s*')

def table_header_html(is_tf_section=False):
    mid_label = "法規解析" if is_tf_section else "選項與法規解析"
    return f"""
    <thead>
      <tr>
        <th class="col-q">題目</th>
        <th class="col-opt">{mid_label}</th>
        <th class="col-ans">答案</th>
      </tr>
    </thead>
"""


def build_rows(q_list, start_num, is_tf_section=False):
    rows = []
    for idx, q in enumerate(q_list):
        q_num = start_num + idx

        # Only display official law/article link when applicable (source provenance is declared in the group banner box above)
        source_name = q.get('source', '')
        source_url = q.get('source_url', '')
        source_sub_html = ''
        if source_url and 'law.moj.gov.tw' in source_url:
            source_sub_html = f'<div class="source-sub"><a href="{source_url}" target="_blank" class="source-link">法條：{source_name}</a></div>'

        # Options & Explanation (neutral text colors; TF omits 正確/錯誤 line to reduce page count)
        if is_tf_section:
            opt_ans_html = ''
            ans_str = 'O' if q['answer'] == 'O' else 'X'
        else:
            opts = []
            for o_idx, opt in enumerate(q.get('options', [])):
                lbl = labels[o_idx] if o_idx < len(labels) else f'({o_idx+1})'
                opts.append(f'<div class="opt-item">{lbl} {option_prefix.sub("", opt).strip()}</div>')
            opt_ans_html = '<div class="opt-list">' + ''.join(opts) + '</div>'
            ans_str = labels[q['answer']] if q['answer'] < len(labels) else f'({q["answer"]+1})'

        expl_cls = 'expl-box expl-only' if is_tf_section else 'expl-box'
        if q.get('explanation'):
            revised = f'<br><strong>【修訂】</strong>{q["revised"]}' if q.get('revised') else ''
            opt_ans_html += f'<div class="{expl_cls}"><strong>【解析】</strong>{q["explanation"]}{revised}{source_sub_html}</div>'
        elif source_sub_html:
            opt_ans_html += source_sub_html

        ans_html = f'<div class="ans-cell"><strong>{ans_str}</strong></div>'

        row = f"""
        <tr data-qid="{q['id']}">
          <td class="col-q"><div class="qprompt"><span class="qnum">{q_num:03d}.</span><span class="qtext">{q['question']}</span></div></td>
          <td class="col-opt">{opt_ans_html}</td>
          <td class="col-ans text-center">{ans_html}</td>
        </tr>
        """
        rows.append(row)
    return ''.join(rows)


def build_section_blocks(q_list, start_num, is_tf_section):
    bank = 'recruit_authored' if authored else 'recruit'
    groups = source_order.group_questions(q_list, bank)
    blocks = []
    cur = start_num
    for grp_title, items in groups:
        if not items:
            continue
        end_no = cur + len(items) - 1
        rows_html = build_rows(items, cur, is_tf_section=is_tf_section)
        group_box = ''
        if grp_title:
            group_box = (
                f'<div class="group-box">'
                f'<span class="group-title">{grp_title}</span>'
                f'<span class="group-range">第 {cur:03d}–{end_no:03d} 題 · 共 {len(items)} 題</span>'
                f'</div>'
            )
        blocks.append(f"""
  {group_box}
  <table>
    {table_header_html(is_tf_section)}
    <tbody>
      {rows_html}
    </tbody>
  </table>
""")
        cur = end_no + 1
    return ''.join(blocks), cur


tf_blocks_html, next_num = build_section_blocks(tf_questions, 1, is_tf_section=True)
mc_blocks_html, _ = build_section_blocks(mc_questions, next_num, is_tf_section=False)

# Complete HTML document
html_content = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="utf-8">
<title>{'新訓自編概念練習（非考古題）' if authored else '新訓歷屆來源題（非官方原卷）'}</title>
<style>
  /* 標楷體沒有粗體字重，合成粗體會被輸出成 Type3 字型而讓 PDF 膨脹 */
  strong, b, th {{ font-weight: normal; }}
  @page {{
    size: A4 portrait;
    margin: 8mm 8mm 10mm 8mm;
    @bottom-right {{
      content: "第 " counter(page) " 頁，共 " counter(pages) " 頁";
      font-family: "DFKai-SB", "標楷體", "BiauKai", "KaiTi", serif;
      font-size: 8pt;
      color: #555;
    }}
    @bottom-left {{
      content: "{'新訓自編概念練習 ｜ 非考古題' if authored else '新訓歷屆來源題 ｜ 依考古題來源分區排列'}";
      font-family: "DFKai-SB", "標楷體", "BiauKai", "KaiTi", serif;
      font-size: 8pt;
      color: #555;
    }}
  }}

  body {{
    font-family: "DFKai-SB", "標楷體", "BiauKai", "KaiTi", "Times New Roman", serif;
    font-size: 12pt;
    line-height: 1.36;
    color: #111;
    margin: 0;
    padding: 0;
  }}

  /* Document Header */
  .doc-header {{
    text-align: center;
    border-bottom: 2px solid #222;
    padding-bottom: 4px;
    margin-bottom: 6px;
  }}
  .doc-title {{
    font-size: 15pt;
    font-weight: normal;
    letter-spacing: 1px;
    margin: 0 0 2px 0;
  }}
  .doc-subtitle {{
    font-size: 9.5pt;
    font-weight: normal;
    color: #2b4c7e;
    margin: 0 0 2px 0;
  }}

  /* Section Banners */
  .section-banner {{
    font-size: 10pt;
    font-weight: normal;
    padding: 4px 8px;
    margin-top: 8px;
    margin-bottom: 4px;
    border-radius: 3px;
    page-break-after: avoid;
    break-after: avoid;
  }}
  .tf-banner {{
    background-color: #1e40af;
    color: #ffffff;
  }}
  .mc-banner {{
    background-color: #581c87;
    color: #ffffff;
  }}

  /* Source Group Box Header */
  .group-box {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    border: 1.5px solid #284869;
    background-color: #edf3f8;
    color: #16324f;
    border-radius: 3px;
    padding: 4px 8px;
    margin: 6px 0 3px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  .group-title {{ font-size: 11pt; }}
  .group-range {{ font-size: 9.5pt; color: #365876; white-space: nowrap; }}

  /* Table Style */
  table {{
    width: 100%;
    border-collapse: collapse;
    table-layout: fixed;
    page-break-inside: auto;
    margin-bottom: 6px;
  }}
  thead {{
    display: table-header-group;
  }}
  tr {{
    page-break-inside: avoid;
    page-break-after: auto;
  }}
  th {{
    background-color: #e6edf5;
    color: #1a2a3a;
    border: 1px solid #4a6b82;
    padding: 4px 5px;
    font-size: 10.5pt;
    font-weight: normal;
    text-align: center;
  }}
  td {{
    border: 1px solid #888;
    padding: 4px 5px;
    vertical-align: top;
    font-size: 12pt;
    word-break: break-word;
  }}
  tr:nth-child(even) {{
    background-color: #fbfcfd;
  }}

  /* 題號與題幹共用一欄；解析獲得較多橫向空間，減少換行。 */
  .col-q {{ width: 41%; }}
  .col-opt {{ width: 50%; }}
  .col-ans {{ width: 9%; }}
  .qprompt {{ display: grid; grid-template-columns: max-content minmax(0,1fr); column-gap: 3px; }}
  .qnum {{ color: #17466b; white-space: nowrap; }}
  .qtext {{ min-width: 0; overflow-wrap: anywhere; }}

  .text-center {{ text-align: center; }}

  /* Options list (clean neutral text color, NO green spoilers) */
  .opt-list {{ font-size: 12pt; line-height: 1.36; margin-bottom: 2px; }}
  .opt-item {{ margin-bottom: 1.5px; color: #1e293b; }}
  .tf-line {{
    font-size: 12pt;
    margin-bottom: 1px;
    color: #1e293b;
  }}

  /* Legal explanation & compact law citation */
  .expl-box {{
    font-size: 10.5pt;
    color: #334155;
    line-height: 1.36;
    border-top: 1px dashed #cbd5e1;
    padding-top: 2px;
    margin-top: 2px;
  }}
  .expl-box.expl-only {{
    border-top: none;
    padding-top: 0;
    margin-top: 0;
  }}
  .source-sub {{
    font-size: 9pt;
    margin-top: 2px;
    color: #2563eb;
  }}
  .source-link {{
    font-size: 9pt;
    color: #1d4ed8;
    text-decoration: underline;
    line-height: 1.25;
    word-break: break-all;
  }}

  /* Rightmost Answer Column (easy to cover with a bookmark/ruler) */
  .ans-cell {{
    font-size: 11.5pt;
    font-weight: normal;
    color: #0f172a;
    padding-top: 2px;
  }}
</style>
</head>
<body>

  <!-- Header -->
  <div class="doc-header">
    <div class="doc-title">{'新訓自編概念練習' if authored else '新訓歷屆來源題'}</div>
    <div class="doc-subtitle">有解析版 ｜ 共 {len(questions)} 題（是非 {len(tf_questions)} · 選擇 {len(mc_questions)}）</div>
  </div>

  <!-- Part 1: True / False -->
  <div class="section-banner tf-banner">第一部分：是非題（共 {len(tf_questions)} 題 ｜ 題號：1 ～ {len(tf_questions)}）</div>
  {tf_blocks_html}

  <!-- Part 2: Multiple Choice -->
  <div class="section-banner mc-banner">第二部分：單選選擇題（共 {len(mc_questions)} 題 ｜ 題號：{len(tf_questions) + 1} ～ {len(questions)}）</div>
  {mc_blocks_html}

</body>
</html>
"""

# Save HTML file
os.makedirs('pdf', exist_ok=True)
html_file_path = 'pdf/questions_authored_biaukai.html' if authored else 'pdf/questions_biaukai.html'
pdf_file_path = 'pdf/新訓_自編概念練習_非考古題.pdf' if authored else 'pdf/新訓_民間彙編來源題_非官方原卷.pdf'

with open(html_file_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(line.rstrip() for line in html_content.splitlines()) + '\n')

print(f"Saved HTML template to {html_file_path}, size: {len(html_content)} bytes")

# Generate PDF with Playwright
print("Generating PDF via Playwright Chromium...")
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto('file:///' + os.path.abspath(html_file_path).replace('\\', '/'))
    page.wait_for_timeout(1500)
    page.pdf(
        path=pdf_file_path,
        format='A4',
        print_background=True,
        margin={
            'top': '8mm',
            'bottom': '10mm',
            'left': '8mm',
            'right': '8mm'
        }
    )
    browser.close()

# Optimize with PyMuPDF
try:
    import fitz
    doc = fitz.open(pdf_file_path)
    pages = len(doc)
    tmp_opt = pdf_file_path + '.opt'
    doc.save(tmp_opt, garbage=4, deflate=True, clean=True)
    doc.close()
    os.replace(tmp_opt, pdf_file_path)
    print(f"Optimized with PyMuPDF to {os.path.getsize(pdf_file_path)/1024:.1f} KB ({pages} pages)")
except Exception as e:
    print("PyMuPDF optimization skipped:", e)

pdf_size = os.path.getsize(pdf_file_path)
print(f"Successfully generated PDF: {pdf_file_path} (Size: {pdf_size/1024:.1f} KB)")
