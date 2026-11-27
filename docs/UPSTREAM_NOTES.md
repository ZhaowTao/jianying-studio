# 上游能力留档

本项目基线是 isYangs/jianying-editor-skill 1.7.0。README 与 SKILL.md 已重写为本项目口径，
上游文档里相当一部分说明没有搬过来。那份说明不是废纸，这里留一份索引，避免以后想用时
还得回去翻上游仓库。

上游代码本身没有被删。scripts 下 66 个 py 文件原样保留，这里说的只是文档层面没搬的内容。

## 平台支持，上游原话

草稿生成支持 Windows 和 macOS 桌面版剪映专业版。自动导出属于额外 UI 自动化能力，仍以 Windows 老版本剪映为主。

| 平台 | 上游状态 | 说明 |
| --- | --- | --- |
| Windows | 推荐 | 草稿生成、素材导入、字幕、配音、云端素材下载、录屏、自动导出都支持。自动导出靠 Windows UI Automation，剪映 5.9 或更低版本最稳 |
| macOS | 仅草稿 | 支持新版草稿目录探测、草稿生成、FFmpeg 媒体解析兜底；自动导出不支持，需在剪映里手动导出 |
| CapCut 国际版 | 不支持 | 只适配国内版剪映专业版 |
| 手机端剪映 | 不支持 | 只面向桌面版草稿工程 |

本项目当前只跑 macOS 11.5.0，所以这张表里只有 macOS 那一行是我们实际验证过的。

## 上游有、本项目没搬的功能

| 功能 | 上游模块 | 本项目态度 |
| --- | --- | --- |
| 自动导出 MP4 | `scripts/auto_exporter.py`（Windows UI Automation） | macOS 不可用，判定无价值。成片必须人工复核，导出交给剪映界面 |
| AI 配音 | `scripts/universal_tts.py`、`scripts/core/text_ops.py` 的 add_ai_voiceover | 不接。本地已有配音模型，配音环节单独做 |
| 云端素材库 | `scripts/build_cloud_music_library.py`、`build_cloud_text_styles_library.py`、`cloud_manager.py` | 未验证。剪映账号态与云端接口变动频繁 |
| 网页动效转视频 | `scripts/web_recorder.py` | 未验证。需要额外录屏环境 |
| 录屏加智能变焦 | `scripts/smart_zoomer.py` | 未验证 |
| 影视解说整套 | `scripts/movie_commentary_builder.py` | 未验证。属于另一条产品线 |
| 智能粗剪 | `scripts/smart_rough_cut.py` | 未验证 |
| 云端素材同步 | `scripts/sync_jy_assets.py` | 未验证 |
| 草稿体检 | `scripts/draft_inspector.py` | 部分被 `scripts/preflight.py` 覆盖，但上游能查的字段更多 |

这里的未验证是指本项目没有跑过、也没有做回归，不是指上游写得不对。

## 上游 1.7 的关键修复，本项目依赖它

上游 1.7 修了剪映 Pro 5.9+ 的媒体丢失问题，做法是给 VideoMaterial 与 AudioMaterial 生成稳定的
`local_material_id`，并把外部素材自动暂存进草稿目录。本项目直接复用这套逻辑，
所以草稿是自包含的。代价是素材在 `materials/` 里会被改成 hash 名，
原文见 `scripts/core/media_ops.py` 里的 `_stage_local_asset`。

这也是本项目的一条经验：音频必须走 `add_media_safe`，不能直接调 `add_audio_safe`，
后者不暂存，草稿里会留下外部绝对路径，音频一挪位置就哑。

## 版本与许可

- 上游版本 1.7.0，MIT，Copyright (c) 2026 luoluoluo22
- 内嵌 pyJianYingDraft，Apache-2.0，GuanYixuan
- 完整声明见 `THIRD_PARTY_NOTICES.md`

上游 VERSION 文件停在 1.5.0 没跟着改，判断版本要看 README 的更新日志，不要看 VERSION。
