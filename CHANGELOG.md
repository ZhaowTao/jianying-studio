# Changelog

## v0.3.0 - 2026-11-27

补齐闭环，并整理到可以对外发布的形态。

- **草稿回读**：新增 `scripts/absorb_draft.py`，把剪映里手调过的草稿读回成 plan。
  回读素材、落点、时长、入点、文本与入场动效；变速、音量、关键帧、转场这类 plan 表达不了的
  东西会进 warnings，不会静默丢。
- **修一个会静默毁片的问题**：回读出的 plan 指向旧草稿内的素材，同名覆盖重建时草稿目录先被清空，
  素材跟着消失，但状态仍返回 SUCCESS。现在构建前先把草稿内素材挪到 `work/<项目>/_instage`，
  构建后再核对素材是否真的落进草稿，缺一个就把状态改成 FAILED 并给出 errors。
- **测试**：新增 `tests/test_plan_layer.py`，15 个用例覆盖时间解析、校验、差异、审片卡、回读、
  预挪素材，纯逻辑不依赖剪映。`tests/conftest.py` 把上游云素材用例标记为跳过并注明原因。
- **发布形态**：README 重写为开源可用版本（安装、上手、能力边界、风险合规、测试）；
  LICENSE 补上本项目的版权行，上游署名保留；pyproject 补项目元数据与 pytest 配置；
  `.gitignore` 补缓存目录；CI 换成 ubuntu 跑计划层测试，macOS 全量用例设为允许失败。

## v0.2.1 - 2026-11-27

修掉上一版审片卡报出来的那个真问题，并给砍掉的文档留档。

- **音频改为自包含**：`plan_builder` 的音频分支从 `add_audio_safe` 改为 `add_media_safe`，
  走上游的素材暂存逻辑，音频会被拷进草稿 `materials/` 并改写引用。
  此前音频写的是外部绝对路径，源文件一挪草稿就哑，而且剪映不报错。
- **素材暂存兜底**：新增 `stage_materials`，构建后扫一遍草稿，仍指向外部的素材补拷进来，
  并在 `work/<项目名>/materials_map.json` 记录原路径与草稿内文件名的对应。
- **上游留档**：新增 `docs/UPSTREAM_NOTES.md`，补回被重写的 README 里砍掉的上游平台支持表、
  未搬过来的功能清单与对应模块路径，以及 1.7 素材暂存修复的来龙去脉。

## v0.2.0 - 2026-11-27

把人工复核的成本压下来。不做导出，也不补配音，AI 出片后人必须看一遍，
所以这一版只管让那一眼看得更快。

- **审片卡**：新增 `scripts/preflight.py`，把计划展开成时间轴表、字幕全文表和人工核对清单，
  附机器能查的硬风险（素材不够长、字幕过短、同轨重叠、音画超出主轨、素材未落盘）。
  `plan_builder.py` 的 build 成功后自动写 `work/<项目名>/review.md`，并回传风险条数。
- **版本对比**：新增 `scripts/plan_diff.py`，按轨道与落点对齐两份计划，
  只输出新增、删除、修改，未变片段计入一行统计，复审时可直接跳过。
- **发现的真实行为差异**：视频素材会被拷进草稿 `materials/`，音频仍引用外部绝对路径。
  因此音频文件一旦挪位置或改名，草稿就哑了。审片卡会报这一条。

## v0.1.0 - 2026-11-27

本项目从此版本起独立演进，基线为上游 jianying-editor-skill 1.7.0。

- **计划式执行层**：新增 `scripts/plan_builder.py`，把 plan.json 校验后编译成草稿。
  支持 video、audio、text、effect 四类轨道，支持 `3s`、`00:00:03`、数字秒三种时间写法，
  同轨重叠给出告警。新增 `docs/PLAN_SPEC.md` 说明格式。
- **版本锁定**：新增 `config/pinned.json` 与 `scripts/version_guard.py`，锁定剪映 11.5.0。
  版本漂移时直接阻断，避免脚本静默失效。
- **本地版智能包装**：新增 `scripts/smart_pack.py`，从 SRT 按可解释规则挑重点句，
  生成花字计划片段，并给出音效建议（建议与执行分开，不假装已加）。
- **合规重构**：新增 `THIRD_PARTY_NOTICES.md`，按 MIT 与 Apache-2.0 要求保留上游声明，
  并记录本项目改动。
- **能力对照**：新增 `docs/CAPABILITY_MATRIX.md`，逐项标注与官方剪映 MCP 的差距。
- **身份独立**：SKILL.md 更名为 jianying-studio，README 重写为本项目说明。

修复：
- `plan_builder.py` 中项目对象与计划字典变量混淆，导致写入草稿时报 AttributeError。
- `smart_pack.py` 误把音效索引表的表头当作素材 ID，且输出片段未按时间排序。

## v1.7.0 - 2026-09-11
- **Draft Self-containment & Media Missing Fix** (Contributed by @shaozheliu, #23):
  - Fixed JianYing Pro 5.9+ "media missing" error caused by empty `local_material_id` and external transient file cleanup.
  - Generates stable, non-empty `local_material_id` based on filename stem for `VideoMaterial` and `AudioMaterial`.
  - Automatically stages imported assets into the draft's internal directory to ensure self-contained project bundles.
  - Removed dummy cloud music fallbacks (`cloud_music_xxx.mp3`); aborts cleanly on download failure to prevent corrupted drafts.
- **macOS Compatibility & Resilient Media Probing** (Contributed by @twodogegg, #20):
  - Added primary detection for modern macOS JianYing draft root and `.agents` skill installations.
  - Added `ffprobe` fallback probing when `pymediainfo` or `libmediainfo` is unavailable.
  - Added video geometry and codec normalization for odd dimensions or incompatible streams.
  - Added safe platform detection for auto exporter with clear unsupported notices on non-Windows environments.
  - Expanded unit test coverage with 19 test cases.

## v1.6.0 - 2026-04-19
- **Core Enhancements**:
  - **Intelligent TTS (Narrated Subtitles)**: Unified `add_narrated_subtitles` API for one-click script-to-video workflow.
  - **Auto-healing System**: Modernized draft generator to support `draft_info.json` (v5.9+) and automatic repair of corrupted projects.
- **MacOS Compatibility**:
  - Full path resolution for Apple Silicon and Intel Macs.
  - Integrated `avfoundation` for high-performance screen recording on macOS.
- **Ecosystem Tools**:
  - `build_cloud_music_library.py`: Automated scanning of local drafts to index used cloud assets.
  - `web_recorder.py`: Pro-grade recording engine for web-based VFX assets.
- **Bug Fixes & API Polish**:
  - Fixed `pyJianYingDraft` export issues for `Transition`, `Filter`, and `Mask`.
  - Refactored `VfxOpsMixin` to use correct segment-level API calls.
  - Improved error handling for cloud music fallbacks.

## v1.5.0 - 2026-03-04
- Security hardening:
  - sanitized draft project names and blocked path traversal/out-of-root delete.
  - restored TLS verification for SAMI TTS by default.
  - added cloud download URL/header/size guards.
- API/CLI standardization:
  - unified machine-readable `--json` output for key scripts.
  - added strict mode for validator (`--strict`).
  - centralized runtime config (`scripts/utils/config.py`).
- Quality engineering:
  - expanded unit tests for security guards.
  - added repo hygiene and data schema checks.
  - added CI lint/format/test/schema pipeline.
- Repo organization:
  - removed tracked runtime artifacts and cache binaries.
  - added compatibility wrappers and common logger utility.
