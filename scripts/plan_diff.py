#!/usr/bin/env python3
"""版本对比：同一个片子的第二版，只告诉你哪几段动了。

批量做多版本时最耗时的不是改，是每次从头看一遍。这个脚本把两份计划对齐，
按轨道与落点配对，输出变更清单：新增、删除、修改，其余归为未变。

用法：
    python scripts/plan_diff.py --old examples/plan_demo.json --new examples/plan_demo_v2.json
    python scripts/plan_diff.py --old a.json --new b.json --out work/diff.md
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from preflight import flatten, tc  # noqa: E402


def key_of(row):
    return (row["track"], round(row["start"], 2))


def describe(row):
    if row["type"] == "text":
        body = str(row["text"] or "")
        if row.get("anim_in"):
            body += f"（花字：{row['anim_in']}）"
        return body
    if row["type"] == "effect":
        return str(row["effect"])
    base = os.path.basename(os.path.expanduser(row["src"] or ""))
    if row["source_in"]:
        base += f" 入点 {tc(row['source_in'])}"
    return base


def diff(old_plan, new_plan):
    old_rows = flatten(old_plan)
    new_rows = flatten(new_plan)

    old_map = {key_of(r): r for r in old_rows}
    new_map = {key_of(r): r for r in new_rows}

    added = [new_map[k] for k in new_map if k not in old_map]
    removed = [old_map[k] for k in old_map if k not in new_map]
    changed = []
    for k in new_map:
        if k not in old_map:
            continue
        a, b = old_map[k], new_map[k]
        fields = []
        if abs(a["duration"] - b["duration"]) > 0.01:
            fields.append(("时长", f"{a['duration']:.2f}s", f"{b['duration']:.2f}s"))
        if (a.get("src") or "") != (b.get("src") or ""):
            fields.append(("素材", describe(a), describe(b)))
        if (a.get("text") or "") != (b.get("text") or ""):
            fields.append(("文本", str(a.get("text")), str(b.get("text"))))
        if (a.get("anim_in") or "") != (b.get("anim_in") or ""):
            fields.append(("花字", str(a.get("anim_in")), str(b.get("anim_in"))))
        if (a.get("effect") or "") != (b.get("effect") or ""):
            fields.append(("特效", str(a.get("effect")), str(b.get("effect"))))
        if fields:
            changed.append((b, fields))

    unchanged = len(new_map) - len(added) - len(changed)

    old_total = max((r["end"] for r in old_rows), default=0)
    new_total = max((r["end"] for r in new_rows), default=0)

    lines = []
    lines.append("# 版本对比")
    lines.append("")
    lines.append(f"旧版 {old_plan.get('project', {}).get('name', '未命名')}"
                 f"  →  新版 {new_plan.get('project', {}).get('name', '未命名')}")
    lines.append("")
    lines.append(f"- 总时长 {tc(old_total)} → {tc(new_total)}"
                 f"（{new_total - old_total:+.2f}s）")
    lines.append(f"- 轨道 {len({r['track'] for r in old_rows})} → "
                 f"{len({r['track'] for r in new_rows})}")
    lines.append(f"- 片段 {len(old_rows)} → {len(new_rows)}")
    lines.append(f"- 变化 {len(added) + len(removed) + len(changed)} 处，"
                 f"未变 {unchanged} 段")
    lines.append("")

    if changed:
        lines.append("## 修改")
        lines.append("")
        lines.append("| 轨道 | 位置 | 字段 | 旧 | 新 |")
        lines.append("|---|---|---|---|---|")
        for row, fields in sorted(changed, key=lambda x: (x[0]["track"], x[0]["start"])):
            for fname, before, after in fields:
                lines.append(f"| {row['track']} | {tc(row['start'])} | {fname} | "
                             f"{before} | {after} |")
        lines.append("")

    if added:
        lines.append("## 新增")
        lines.append("")
        for row in sorted(added, key=lambda x: (x["track"], x["start"])):
            lines.append(f"- {row['track']} {tc(row['start'])} 起 "
                         f"{row['duration']:.2f}s：{describe(row)}")
        lines.append("")

    if removed:
        lines.append("## 删除")
        lines.append("")
        for row in sorted(removed, key=lambda x: (x["track"], x["start"])):
            lines.append(f"- {row['track']} {tc(row['start'])} 起 "
                         f"{row['duration']:.2f}s：{describe(row)}")
        lines.append("")

    if not (changed or added or removed):
        lines.append("## 结论")
        lines.append("")
        lines.append("两份计划在结构与内容上一致，可以直接复用上一版审片结论。")
        lines.append("")

    lines.append("## 审片建议")
    lines.append("")
    if changed or added or removed:
        lines.append("- 优先看上面列出的位置，未列出的片段可以跳过")
        lines.append("- 改动涉及字幕文本时，重新核对配音或口播的发音")
    else:
        lines.append("- 无需重复审片")

    info = {
        "old_total": round(old_total, 3),
        "new_total": round(new_total, 3),
        "added": len(added),
        "removed": len(removed),
        "changed": len(changed),
        "unchanged": unchanged,
    }
    return "\n".join(lines), info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    with open(os.path.expanduser(args.old), encoding="utf-8") as f:
        old_plan = json.load(f)
    with open(os.path.expanduser(args.new), encoding="utf-8") as f:
        new_plan = json.load(f)

    md, info = diff(old_plan, new_plan)
    if args.out:
        path = os.path.expanduser(args.out)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(md)
        print(json.dumps({"status": "ok", "diff": path, **info}, ensure_ascii=False, indent=2))
    else:
        print(md)
        print(json.dumps(info, ensure_ascii=False, indent=2), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
