#!/usr/bin/env python3
"""版本守卫：把剪映锁在已知可用的版本上，版本漂移时直接报警。

用法：
    python scripts/version_guard.py
    python scripts/version_guard.py --quiet

返回码：0 版本一致，1 版本漂移，2 环境缺失。
"""
import argparse
import json
import os
import plistlib
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINNED = os.path.join(ROOT, "config", "pinned.json")


def read_bundle_version(app_path):
    plist = os.path.join(app_path, "Contents", "Info.plist")
    if not os.path.exists(plist):
        return None
    try:
        with open(plist, "rb") as f:
            info = plistlib.load(f)
    except Exception:
        return None
    return info.get("CFBundleShortVersionString")


def read_bundle_id(app_path):
    plist = os.path.join(app_path, "Contents", "Info.plist")
    if not os.path.exists(plist):
        return None
    try:
        with open(plist, "rb") as f:
            info = plistlib.load(f)
    except Exception:
        return None
    return info.get("CFBundleIdentifier")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="只在异常时输出")
    args = ap.parse_args()

    if not os.path.exists(PINNED):
        print(f"缺少锁定文件：{PINNED}", file=sys.stderr)
        return 2

    with open(PINNED, encoding="utf-8") as f:
        pin = json.load(f)

    app_path = pin.get("app_path", "/Applications/VideoFusion-macOS.app")
    actual_version = read_bundle_version(app_path)
    actual_bundle = read_bundle_id(app_path)

    problems = []
    if actual_version is None:
        problems.append("找不到剪映客户端，或 Info.plist 不可读")
    elif actual_version != pin["jianying_version"]:
        problems.append(
            f"版本漂移：锁定 {pin['jianying_version']}，当前 {actual_version}"
        )
    if actual_bundle and actual_bundle != pin.get("bundle_id"):
        problems.append(f"应用身份异常：期望 {pin.get('bundle_id')}，实际 {actual_bundle}")

    draft_root = os.path.expanduser(pin.get("draft_root", ""))
    if not os.path.isdir(draft_root):
        problems.append(f"草稿目录不可用：{draft_root}")

    report = {
        "status": "ok" if not problems else "blocked",
        "pinned_version": pin["jianying_version"],
        "actual_version": actual_version,
        "bundle_id": actual_bundle,
        "draft_root": draft_root,
        "problems": problems,
    }

    if problems or not args.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=2))

    if problems:
        print("\n剪映环境与锁定配置不一致。先跑回归用例，确认通过后再改 config/pinned.json。", file=sys.stderr)
        return 1 if actual_version else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
