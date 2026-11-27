# jianying-studio

剪映草稿自动化的计划式工具链。给任意能跑 shell 的 AI 使用，不绑定特定宿主。

## 它解决什么问题

把剪辑意图变成一份可审阅、可回滚、可复现的计划文件，再由确定性的执行器写进剪映草稿。
模型负责理解，执行器负责落地，两者之间只通过 `plan.json` 通信。

## 快速开始

```bash
# 1. 确认剪映版本与锁定配置一致
python3 scripts/version_guard.py

# 2. 校验一份计划
python3 scripts/plan_builder.py validate --plan examples/plan_demo.json

# 3. 只展开时间轴，不碰剪映
python3 scripts/plan_builder.py build --plan examples/plan_demo.json --dry-run

# 4. 真正写入草稿
python3 scripts/plan_builder.py build --plan examples/plan_demo.json

# 5. 从字幕里挑重点句，生成花字计划片段
python3 scripts/smart_pack.py --srt examples/demo.srt --top 5 --keywords 星布谷地,公测

# 6. 出审片卡，构建时会自动生成在 work/<项目名>/review.md
python3 scripts/preflight.py --plan examples/plan_demo.json --out work/review.md

# 7. 第二版只对比差异，不用从头审一遍
python3 scripts/plan_diff.py --old examples/plan_demo.json --new examples/plan_demo_v2.json
```

## 目录

```
config/pinned.json          版本锁定，剪映版本一变就会报警
docs/PLAN_SPEC.md           计划格式说明书
docs/CAPABILITY_MATRIX.md   与官方能力的差距表，这是路线图
scripts/version_guard.py    版本守卫
scripts/plan_builder.py     计划校验与执行
scripts/smart_pack.py       本地版智能包装
scripts/                    上游原有工具，见 SKILL.md 的路由
scripts/vendor/             第三方依赖，保持原样，不要直接改
data/                       剪映云端素材的 ID 索引
```

## 两条铁律

1. 不要直接改 `scripts/vendor/pyJianYingDraft`。所有定制写在上层，vendor 保持可整块替换，
   这样上游修兼容性时你能直接合进来。
2. 剪映版本锁在 `config/pinned.json`。升级前先跑 `version_guard.py` 和回归用例，
   通过后再改锁定值，否则你的脚本会在某次自动更新后集体失效。

## 版本锁定现状

- 剪映专业版：11.5.0（`com.lemon.lvpro`，实际路径 `/Applications/VideoFusion-macOS.app`）
- 已关闭自动更新检查：`SUEnableAutomaticChecks` 与 `SUAutomaticallyUpdate` 均置为 false，
  写入位置为全局与沙盒容器两份偏好。改动前的备份在 `/tmp/jianying_lock_backup`。
- 剪映自己的更新提示开关 `need_show_automatic_updates_popup` 当前为 false，未再改动。

## 许可

- 本项目新增部分：MIT
- 上游 jianying-editor-skill 1.7.0：MIT，Copyright (c) 2026 luoluoluo22
- 内置 pyJianYingDraft：Apache-2.0，Copyright 2024 GuanYixuan

完整声明见 `THIRD_PARTY_NOTICES.md`。两份原始许可文件分别位于仓库根目录与
`scripts/vendor/pyJianYingDraft/LICENSE`，按协议要求保留。
