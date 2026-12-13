# -*- coding: utf-8 -*-
"""
題庫來源分層與排序規則（新訓、EMT-1 共用）。

排序原則：
  1. 第一區：網路確認的歷屆替代役考古題（含明確梯次標註）
  2. 第二區：完整單次試卷文件來源（新訓為 205T A 卷 Word 檔；EMT-1 為 2022 年筆試試卷文件）
  3. 第三區：其他網路題庫或無梯次標註補充來源（新訓為彙編無梯次＋線上考試系統題庫；EMT-1 為講師舊考點）
  4. 站方自編練習題（無考古題來源）獨立成冊，不混入來源題
"""
import re

RECRUIT_GROUPS = [
    ("tier1_exam", "一、歷屆替代役考古題（203T–279T）"),
    ("tier2_205t", "二、205T A 卷來源題（Word 檔）"),
    ("tier3_other", "三、其他網路題庫來源"),
]

EMT_GROUPS = [
    ("emt_tier1_exam", "一、歷屆替代役 EMT-1 考古題（255T–279T）"),
    ("emt_tier2_2022", "二、2022 年 EMT-1 筆試考古題"),
    ("emt_tier3_other", "三、其他網路考點補充"),
]

DP_GROUPS = [
    ("dp_tier1_exam", "一、歷屆一般替代役防災士考點（277T–279T）"),
]


def _first_int(text):
    nums = re.findall(r"\d+", str(text or ""))
    return int(nums[-1]) if nums else 9999


def _recruit_id_rank(qid):
    if qid.startswith(("TF-279-", "MC-279-")):
        return (4, _first_int(qid))
    if qid.startswith(("TF-278-", "MC-278-")):
        return (3, _first_int(qid))
    if qid.startswith(("TF-257-", "MC-257-", "MC-255-", "MC-219-")):
        return (2, _first_int(qid))
    if "-DOC2-" in qid:
        return (1, _first_int(qid))
    return (0, _first_int(qid))


def has_p10(q):
    prov = q.get("provenance") or {}
    if prov.get("source_id") == "P10":
        return True
    return any(e.get("source_id") == "P10" for e in q.get("exam_evidence", []))


def _p10_item_order(q):
    items = [e.get("source_item", "") for e in q.get("exam_evidence", []) if e.get("source_id") == "P10"]
    if not items:
        items = [(q.get("provenance") or {}).get("source_item", "")]
    first = items[0] if items else ""
    kind_rank = 0 if "是非" in first else 1
    return (kind_rank, _first_int(first))


def recruit_group(q):
    cls = (q.get("provenance") or {}).get("class", "")
    if cls == "site_authored":
        return "tier4_authored"
    if has_p10(q):
        return "tier2_205t"
    if cls != "online_bank" and q.get("exam_tag"):
        return "tier1_exam"
    return "tier3_other"


def recruit_sort_key(q):
    grp = recruit_group(q)
    is_authored = 1 if grp == "tier4_authored" else 0
    type_rank = 0 if q.get("type") == "true_false" else 1
    grp_rank = {"tier1_exam": 1, "tier2_205t": 2, "tier3_other": 3, "tier4_authored": 4}[grp]
    cls = (q.get("provenance") or {}).get("class", "")
    if grp == "tier2_205t":
        sub = _p10_item_order(q)
    elif grp == "tier3_other":
        # 彙編無梯次在前，線上考試系統題庫在後
        sub = (1 if cls == "online_bank" else 0, _first_int(q.get("id")))
    elif grp == "tier1_exam":
        sub = _recruit_id_rank(q.get("id", ""))
    else:
        sub = _recruit_id_rank(q.get("id", ""))
    return (is_authored, type_rank, grp_rank, sub, q.get("id", ""))


def emt_group(q):
    prov = q.get("provenance") or {}
    if q.get("exam_tag"):
        return "emt_tier1_exam"
    if prov.get("source_id") == "E01" or prov.get("class") == "uploaded":
        return "emt_tier2_2022"
    return "emt_tier3_other"


def emt_sort_key(q):
    grp = emt_group(q)
    grp_rank = {"emt_tier1_exam": 1, "emt_tier2_2022": 2, "emt_tier3_other": 3}[grp]
    prov = q.get("provenance") or {}
    sid = prov.get("source_id", "")
    if grp == "emt_tier1_exam":
        # E02 (270T/274T 雙認證或270T/274T回憶) 在前，E05 (274T 補遺) 在後
        sub = (0 if sid == "E02" else 1, _first_int(prov.get("source_item") or q.get("id")))
    elif grp == "emt_tier2_2022":
        sub = (0, _first_int(prov.get("source_item") or q.get("id")))
    else:
        sub = (0, _first_int(prov.get("source_item") or q.get("id")))
    return (grp_rank, sub, q.get("id", ""))


def group_questions(questions, bank):
    """回傳 [(group_title, [questions...])]，略過空分組。"""
    if bank == "recruit":
        buckets = {k: [] for k, _ in RECRUIT_GROUPS}
        for q in sorted(questions, key=recruit_sort_key):
            g = recruit_group(q)
            if g in buckets:
                buckets[g].append(q)
        return [(title, buckets[k]) for k, title in RECRUIT_GROUPS if buckets[k]]
    if bank == "emt":
        buckets = {k: [] for k, _ in EMT_GROUPS}
        for q in sorted(questions, key=emt_sort_key):
            g = emt_group(q)
            if g in buckets:
                buckets[g].append(q)
        return [(title, buckets[k]) for k, title in EMT_GROUPS if buckets[k]]
    if bank == "dp":
        return [(DP_GROUPS[0][1], list(questions))] if questions else []
    return [("", list(questions))]
