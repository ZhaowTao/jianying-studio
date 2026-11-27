# jianying-studio

把剪辑意图写成一份计划，再让确定性的执行器写进剪映草稿。给任何能跑 shell 的 AI 用，
不绑定豆包、Codex、Hermes 或任何宿主。

版本 0.3.0，仅验证于 macOS 剪映专业版 11.5.0，MIT。

## 它是什么

一句话说：模型负责理解，执行器负责落地，两者只通过 `plan.json` 通信。

拿到一份计划之后，这套脚本能做四件事：

1. 编译成草稿，视频、音频、字幕、花字四类轨道都能落
2. 出审片卡，把素材不够长、字幕太短、音画越界这类硬问题先筛一遍
3. 对比两版计划，只报改动，复审时跳过没动的片段
4. 把你在剪映里手调过的草稿读回成计划，下次重建不再丢手调成果

## 它不是什么

- 不是剪映替代品。渲染、预览、导出还是剪映自己干
- 不做自动导出。成片必须人工过一遍画面与声音，脚本导出等于跳过复核
- 不做配音合成。本地有配音模型的话，配音单独做，成品音频再进计划
- 不支持 CapCut 国际版，也不支持手机端剪映

## 为什么不用官方剪映 MCP

官方的剪映 Agent 能力确实更强，语义理解、云素材库、智能包装都有，但它是宿主绑定的：
连接器由宿主进程拉起，按父进程链区分渠道，工具清单不对外暴露。也就是说它只服务豆包和飞书，
Codex、Hermes、WorkBuddy 这类第三方 AI 拿不到。插件自己也禁止读取它的配置与凭据。

所以这里走另一条路：把能力沉淀成文件协议加 CLI，任何能执行命令的 AI 都能用。
代价是没有语义理解，换来的是确定性、可批量、可回溯。

## 安装

```bash
git clone <你的仓库地址> jianying-studio
cd jianying-studio

# 计划层只依赖标准库，装测试工具就够跑
pip install pytest ruff

# 需要用到上游的音视频工具时再装全量依赖
# requirements.txt 是上游原样，含 Windows 专用包，macOS 上装不上可以跳过对应行
pip install -r requirements.txt
```

剪映本身需要装好，并且确认版本与 `config/pinned.json` 一致：

```bash
python3 scripts/version_guard.py    # 版本漂移会返回 1
```

## 五分钟上手

```bash
# 1. 校验计划，不碰剪映
python3 scripts/plan_builder.py validate --plan examples/plan_demo.json

# 2. 只展开时间轴看看落点
python3 scripts/plan_builder.py build --plan examples/plan_demo.json --dry-run

# 3. 真正写草稿，同时自动出审片卡
python3 scripts/plan_builder.py build --plan examples/plan_demo.json
#    产出：草稿 + work/jianying_studio_demo/review.md

# 4. 打开剪映看一遍，顺手手调：挪字幕、调音量、加转场

# 5. 把手调结果读回成计划
python3 scripts/absorb_draft.py \
  --draft "$HOME/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/jianying_studio_demo" \
  --out work/absorbed.json

# 6. 改文案后只对比差异，不用从头审
python3 scripts/plan_diff.py --old work/absorbed.json --new work/absorbed_v2.json
```

## 核心概念：plan.json

一份计划就是一个 JSON 对象，四类轨道，时间可以用 `3s`、`00:00:03` 或数字秒三种写法。
完整格式见 `docs/PLAN_SPEC.md`。最小例子：

```json
{
  "plan_version": "0.1",
  "project": { "name": "demo", "width": 1920, "height": 1080 },
  "tracks": [
    { "type": "video", "name": "VideoTrack", "clips": [
      { "src": "assets/video.mp4", "at": "0s", "duration": "5s" }
    ]},
    { "type": "text", "name": "Subtitles", "clips": [
      { "text": "计划驱动的剪辑", "at": "0.5s", "duration": "2s", "anim_in": "冲屏位移" }
    ]}
  ]
}
```

设计上只允许这一份真相源。剪映里手调过的东西通过回读写回来，避免出现两份互相覆盖的版本。

## 能力和边界

已验证：

| 能力 | 命令 | 状态 |
|---|---|---|
| 计划校验与编译 | `scripts/plan_builder.py` | 在本机 11.5.0 上跑通，三轨道真实草稿已人工验收 |
| 审片卡 | `scripts/preflight.py` | 构建后自动生成，能抓素材不足、字幕过短、未落盘 |
| 版本对比 | `scripts/plan_diff.py` | 按轨道与落点对齐，输出修改、新增、删除 |
| 草稿回读 | `scripts/absorb_draft.py` | 回读素材、落点、入点、文本、入场动效 |
| 素材自包含 | `plan_builder` 内部 | 音频与视频都拷进草稿 `materials/`，源文件挪位置不影响 |
| 重点句包装 | `scripts/smart_pack.py` | 规则打分挑句，生成花字计划片段 |
| 版本守卫 | `scripts/version_guard.py` | 对比 `config/pinned.json`，漂移即报警 |

未验证或明确不做：

- 自动导出、AI 配音、云端素材库、录屏、网页动效、影视解说、智能粗剪，代码在仓库里但未在 11.5.0 上回归
- 变速、转场、滤镜、蒙版、关键帧，回读时会记进 warnings，不会静默丢
- 剪映 6.0 之后草稿加密风险未评估

## 两条铁律

1. 不要直接改 `scripts/vendor/pyJianYingDraft`。定制写在上层，vendor 保持可整块替换
2. 剪映版本锁在 `config/pinned.json`。升级前先跑 `version_guard.py` 和测试，再改锁定值

## 版本锁定

- 剪映专业版 11.5.0，bundle id `com.lemon.lvpro`，实际路径 `/Applications/VideoFusion-macOS.app`
- 自动更新已关闭：`SUEnableAutomaticChecks` 与 `SUAutomaticallyUpdate` 置 false，
  写入全局与沙盒容器两份偏好，改前备份在 `/tmp/jianying_lock_backup`
- 升级剪映会改草稿协议，本项目不保证跨版本可用，这也是锁版本的原因

## 风险与合规

- 剪映用户协议对脚本自动化交互有限制，自用与分发前请自行确认合规边界
- 本项目只写本地草稿文件，不注入进程、不改签名、不模拟界面点击
- 素材版权归原权利人，`data/` 下的素材索引不含媒体文件本身
- 单人维护，跨机验证有限，不要用在不可回滚的生产流程上

## 测试

```bash
pytest tests/test_plan_layer.py -q                    # 计划层，纯逻辑，不需要剪映
pytest tests -q                                       # 全量，含上游用例，需要本机环境
```

上游的云素材用例依赖可写的 `/Users/cloud_cache` 与网络，本项目未验证，已标记跳过。
真实构建属于人工验收范围，测试不会创建或删除你的草稿。

## 目录

```
config/pinned.json          版本锁定
docs/PLAN_SPEC.md           计划格式
docs/CAPABILITY_MATRIX.md   与官方的能力对照，也是路线图
docs/UPSTREAM_NOTES.md      上游能力留档，含没搬过来的功能
scripts/plan_builder.py     计划校验与执行
scripts/preflight.py        审片卡
scripts/plan_diff.py        版本对比
scripts/absorb_draft.py     草稿回读
scripts/smart_pack.py       重点句包装
scripts/version_guard.py    版本守卫
scripts/vendor/             第三方依赖，保持原样
tests/                      测试
examples/                   示例计划与字幕
```

## 路线图

- 变速、音量、转场的计划表达与回读（当前只报警，不还原）
- 审片卡定位到具体画面，生成关键帧缩略图
- 多版本批量：一次生成多份计划，逐个执行并汇总差异
- 跨后端适配：同一份计划尝试输出到其他剪辑工具

## 许可与致谢

- 本项目新增部分：MIT
- 上游 jianying-editor-skill 1.7.0：MIT，Copyright (c) 2026 luoluoluo22
- 内置 pyJianYingDraft：Apache-2.0，Copyright 2024 GuanYixuan

完整声明见 `THIRD_PARTY_NOTICES.md`。两份原始许可文件分别位于仓库根目录与
`scripts/vendor/pyJianYingDraft/LICENSE`，按协议要求保留。
