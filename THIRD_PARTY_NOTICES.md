# 第三方来源与许可声明

本项目 jianying-studio 是在既有开源工作的基础上二次开发的衍生项目。
下面两份声明按 MIT 与 Apache-2.0 的要求保留，它们不是水印，是本项目的合规底账。

## 1. 上游工程

- 名称：jianying-editor-skill
- 版本：1.7.0
- 许可：MIT License, Copyright (c) 2026 luoluoluo22
- 位置：本仓库的基线提交 `baseline: import jianying-editor 1.7.0 as upstream starting point`
- 许可原文：见仓库根目录 `LICENSE`

MIT 许可要求在任何副本或实质部分中保留版权声明与许可声明。因此根目录 `LICENSE`
同时保留上游版权行与本项目版权行，许可正文未做删改；第三方与素材说明集中在本文件。

## 2. 内置依赖

- 名称：pyJianYingDraft
- 作者：GuanYixuan（管奕轩）
- 许可：Apache License 2.0, Copyright 2024 GuanYixuan
- 位置：`scripts/vendor/pyJianYingDraft/`
- 许可原文：见 `scripts/vendor/pyJianYingDraft/LICENSE`

Apache-2.0 第 4 条要求保留版权与许可声明，并对修改过的文件作出说明。
上游已在该副本中做过下列修改，本项目沿用：

- 适配剪映专业版 5.9+ 与 6.x+ 的 `draft_info.json` 草稿结构
- 增强 `local_materials.py`，用素材文件名生成稳定的 local_material_id
- 增加 ffprobe 回退探测与媒体几何归一化

本项目在此之上的改动，逐版本记录在 `CHANGELOG.md`。

## 3. 素材索引数据

`data/` 下的 12 份 CSV 是从剪映云端素材库整理出的名称与 ID 索引，仅用于按中文名
查找素材，不包含任何素材文件本体。素材版权归原权利人所有。

## 4. 本项目自身

除上述第三方部分外，本项目的代码、文档、计划格式与工具链由本项目作者维护。
新增部分沿用 MIT 许可分发，版权归本项目作者。
