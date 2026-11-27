"""计划层的纯逻辑测试，不需要装剪映，也不写真实草稿目录。

真实构建属于集成测试，另见 tests/test_build_integration.py。
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import absorb_draft  # noqa: E402
import plan_builder  # noqa: E402
import plan_diff  # noqa: E402
import preflight  # noqa: E402


def _touch(path):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x00")
    return str(path)


def _plan(**kw):
    base = {
        "plan_version": "0.1",
        "project": {"name": "t", "width": 1920, "height": 1080},
        "tracks": [],
    }
    base.update(kw)
    return base


class TestParseTime:
    def test_seconds_suffix(self):
        assert plan_builder.parse_time("3s") == 3.0
        assert plan_builder.parse_time("0.5s") == 0.5

    def test_colon_form(self):
        assert plan_builder.parse_time("00:00:03") == 3.0
        assert plan_builder.parse_time("00:01:30") == 90.0

    def test_number_passthrough(self):
        assert plan_builder.parse_time(2) == 2.0

    def test_bad_value_raises(self):
        with pytest.raises(ValueError):
            plan_builder.parse_time("三秒")

    def test_fmt_time_roundtrip(self):
        assert plan_builder.fmt_time(3.5) == "3.5s"
        assert plan_builder.parse_time(plan_builder.fmt_time(3.5)) == 3.5


class TestValidate:
    def test_overlap_on_same_track_warns(self, tmp_path):
        src = _touch(tmp_path / "a.mp4")
        plan = _plan(tracks=[{
            "type": "video",
            "clips": [
                {"src": src, "at": "0s", "duration": "3s"},
                {"src": src, "at": "2s", "duration": "2s"},
            ],
        }])
        errors, warnings = plan_builder.validate(plan)
        assert not errors
        assert any("重叠" in w for w in warnings)

    def test_missing_source_is_error(self, tmp_path):
        plan = _plan(tracks=[{
            "type": "video",
            "clips": [{"src": str(tmp_path / "nope.mp4"), "at": "0s", "duration": "2s"}],
        }])
        errors, _ = plan_builder.validate(plan)
        assert any("不存在" in e for e in errors)

    def test_empty_text_is_error(self):
        plan = _plan(tracks=[{
            "type": "text",
            "clips": [{"text": "  ", "at": "0s", "duration": "1s"}],
        }])
        errors, _ = plan_builder.validate(plan)
        assert any("text 为空" in e for e in errors)

    def test_zero_duration_is_error(self):
        plan = _plan(tracks=[{
            "type": "text",
            "clips": [{"text": "x", "at": "0s", "duration": "0s"}],
        }])
        errors, _ = plan_builder.validate(plan)
        assert any("大于 0" in e for e in errors)


class TestDiff:
    def test_counts_change_add_remove(self):
        old = _plan(tracks=[{
            "type": "text",
            "clips": [
                {"text": "第一句", "at": "0s", "duration": "2s"},
                {"text": "要删的", "at": "2s", "duration": "2s"},
            ],
        }])
        new = _plan(tracks=[{
            "type": "text",
            "clips": [
                {"text": "第一句改了", "at": "0s", "duration": "2s"},
                {"text": "新增的", "at": "4s", "duration": "2s"},
            ],
        }])
        md, info = plan_diff.diff(old, new)
        assert info["changed"] == 1
        assert info["added"] == 1
        assert info["removed"] == 1
        assert "第一句改了" in md

    def test_identical_plans_report_no_change(self):
        plan = _plan(tracks=[{
            "type": "text",
            "clips": [{"text": "一样的", "at": "0s", "duration": "1s"}],
        }])
        md, info = plan_diff.diff(plan, plan)
        assert info["changed"] == 0
        assert info["added"] == 0
        assert info["removed"] == 0
        assert "无需重复审片" in md


class TestPreflight:
    def test_flags_short_subtitle_and_missing_media(self, tmp_path):
        plan = _plan(tracks=[
            {"type": "video", "clips": [
                {"src": str(tmp_path / "gone.mp4"), "at": "0s", "duration": "5s"}]},
            {"type": "text", "clips": [
                {"text": "一闪而过", "at": "1s", "duration": "0.4s"}]},
        ])
        md, info = preflight.build_review(plan)
        joined = " ".join(info["risks"])
        assert "停留" in joined
        assert "不存在" in joined or "找不到" in joined
        assert "## 人工核对清单" in md


class TestAbsorb:
    def _draft(self, tmp_path):
        d = tmp_path / "com.lveditor.draft" / "demo"
        (d / "materials").mkdir(parents=True)
        video = _touch(d / "materials" / "v1.mp4")
        audio = _touch(d / "materials" / "a1.mp3")
        info = {
            "canvas_config": {"width": 1080, "height": 1920},
            "materials": {
                "videos": [{"id": "V", "path": video}],
                "audios": [{"id": "A", "path": audio}],
                "texts": [{"id": "T", "content": json.dumps({"text": "你好"})}],
                "material_animations": [{
                    "id": "AN",
                    "animations": [{"type": "in", "name": "冲屏位移"}],
                }],
            },
            "tracks": [
                {"type": "video", "name": "VideoTrack", "segments": [{
                    "material_id": "V",
                    "target_timerange": {"start": 0, "duration": 5_000_000},
                    "source_timerange": {"start": 1_000_000, "duration": 5_000_000},
                }]},
                {"type": "audio", "name": "AudioTrack", "segments": [{
                    "material_id": "A",
                    "target_timerange": {"start": 0, "duration": 5_000_000},
                    "source_timerange": {"start": 0, "duration": 5_000_000},
                }]},
                {"type": "text", "name": "Subtitles", "segments": [{
                    "material_id": "T",
                    "target_timerange": {"start": 500_000, "duration": 2_000_000},
                    "extra_material_refs": ["AN"],
                }]},
            ],
        }
        (d / "draft_info.json").write_text(json.dumps(info), encoding="utf-8")
        return str(d)

    def test_absorb_reads_tracks(self, tmp_path):
        draft = self._draft(tmp_path)
        plan, warnings = absorb_draft.absorb(draft)
        assert plan["project"]["width"] == 1080
        assert [t["type"] for t in plan["tracks"]] == ["video", "audio", "text"]
        v = plan["tracks"][0]["clips"][0]
        assert v["at"] == "0s" and v["duration"] == "5s" and v["source_in"] == "1s"
        text = plan["tracks"][2]["clips"][0]
        assert text["text"] == "你好"
        assert text["anim_in"] == "冲屏位移"
        assert not warnings

    def test_absorb_flags_speed_change(self, tmp_path):
        draft = self._draft(tmp_path)
        info_path = os.path.join(draft, "draft_info.json")
        info = json.loads(open(info_path, encoding="utf-8").read())
        info["tracks"][0]["segments"][0]["speed"] = 1.5
        open(info_path, "w", encoding="utf-8").write(json.dumps(info))
        _, warnings = absorb_draft.absorb(draft)
        assert any("变速" in w for w in warnings)


class TestPrestage:
    def test_moves_sources_inside_draft_root(self, tmp_path):
        draft_root = tmp_path / "com.lveditor.draft" / "old"
        draft_root.mkdir(parents=True)
        src = _touch(draft_root / "materials" / "v.mp4")
        plan = _plan(tracks=[{"type": "video", "clips": [
            {"src": src, "at": "0s", "duration": "2s"}]}])
        plan2, moved, missing = plan_builder._prestage_sources(plan)
        assert not missing
        assert moved and plan2["tracks"][0]["clips"][0]["src"] != src
        assert os.path.isfile(os.path.expanduser(plan2["tracks"][0]["clips"][0]["src"]))
        # 原计划对象不应被就地修改
        assert plan["tracks"][0]["clips"][0]["src"] == src
