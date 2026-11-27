---
name: jianying-studio
description: 剪映草稿自动化的计划式工具链。把剪辑意图编译成 plan.json，再由确定性执行器写入剪映专业版草稿，支持多轨、字幕、花字、特效、云素材与重点句包装。适合批量生产与可复现剪辑，跨任意能跑 shell 的 AI 复用，不绑定单一宿主。
---

# jianying-studio

给 AI 用的剪映操作层。原则是：能写成文件的都写文件，写不进去的才去动界面。

## 先看这两件事

1. 动手前先跑 `python3 scripts/version_guard.py`。版本和 `config/pinned.json` 不一致就先停下，
   因为剪映草稿协议会随版本变，脚本会静默失效。
2. 不要直接改 `scripts/vendor/pyJianYingDraft`。所有定制写在上层，vendor 保持可整块替换。

## 首选工作流：计划驱动

默认走 `scripts/plan_builder.py`。格式说明见 `docs/PLAN_SPEC.md`。

```
自然语言需求  →  plan.json  →  validate  →  build  →  打开剪映确认
                                              ↓
                                    剪映里手调  →  absorb_draft  →  计划更新
```

- `validate`：只做结构、路径、时间与时序校验，不碰剪映，失败会逐条指出位置
- `build --dry-run`：只把相对时间展开成绝对时间轴，方便先审
- `build`：真正写草稿，完成后输出 `work/<项目名>/export_hint.json`，并自动生成审片卡 `review.md`
- `absorb_draft`：把在剪映里手调过的草稿读回成 plan，手调成果不会在下次重建时丢掉

同一份计划重放结果一致。这是本项目相对会话式 Agent 的核心优势，不要绕过它去临时写脚本。

## 能力路由

| 要做的事 | 走哪里 |
|---|---|
| 多轨编排、剪裁、拼接 | `scripts/plan_builder.py` + `docs/PLAN_SPEC.md` |
| 字幕、花字、文字样式 | `rules/text.md` |
| 特效、滤镜、转场 | `rules/effects.md` |
| 关键帧与变速 | `rules/keyframes.md` |
| 配音与配乐 | `rules/audio-voice.md` |
| 云素材按中文名检索 | `scripts/asset_search.py` + `data/*.csv` |
| 重点句包装 | `scripts/smart_pack.py` |
| 审片卡与风险体检 | `scripts/preflight.py` |
| 版本差异对比 | `scripts/plan_diff.py` |
| 草稿回读成计划 | `scripts/absorb_draft.py` |
| 口播粗剪 | `scripts/smart_rough_cut.py` |
| 影视解说成片 | `scripts/movie_commentary_builder.py` |
| 录屏与智能变焦 | `rules/recording.md` + `tools/recording/recorder.py` |
| 网页动画转片段 | `rules/web-vfx.md` + `scripts/web_recorder.py` |
| 草稿体检 | `scripts/draft_inspector.py` |
| 导出与产物 | 见下方导出须知 |

详细规则文件在 `rules/`，初始化代码规范在 `rules/setup.md`，必须遵守。

## 导出须知

macOS 下不支持自动导出 MP4，这是底层依赖的硬限制，不要尝试用界面自动化硬绕。
正确做法是：

1. `plan_builder.py` 的 `export` 段写清目标路径、分辨率、帧率
2. 生成后拿到 `export_hint.json`
3. 让用户在剪映界面按这些参数导出，或交给外部导出器消费这份 hint

字幕可以用 `scripts/jy_wrapper.py export-srt --name <草稿名>` 单独导出。

## 智能包装的边界

`scripts/smart_pack.py` 是官方智能包装的本地近似。它用可解释规则打分：
数字、疑问、否定、长度、关键词命中加分，语气词与口水话减分。产出两部分：

- 花字片段，可以直接并入 plan 执行
- 音效建议，只是建议，必须在剪映素材库确认后再加，不要假装已经加上了

对用户说明结果时要区分这两者，不要把建议说成已完成。

## 脚本存放规范

不要在技能目录里写业务脚本。业务脚本放用户项目根目录，技能目录只留工具源码，
这样升级时不会把你的代码冲掉。

## 版本与许可

- 锁定剪映 11.5.0，见 `config/pinned.json`
- 上游 jianying-editor-skill 1.7.0，MIT，Copyright (c) 2026 luoluoluo22
- 内置 pyJianYingDraft，Apache-2.0，Copyright 2024 GuanYixuan

完整声明见 `THIRD_PARTY_NOTICES.md`。这两份声明必须保留，它们不是水印。

## 验收清单

交付前逐条确认：

1. `version_guard.py` 返回 ok
2. 计划 `validate` 无 error
3. 草稿在剪映里能打开且时间线正确
4. 素材没有丢，字幕没有错行
5. 导出交给用户时，参数和 `export_hint.json` 一致
