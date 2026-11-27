# 剪辑计划格式 PLAN_SPEC v0.1

计划是模型与执行器之间唯一的契约。模型只产出计划，执行器只认计划，
所以同一份计划重放出来的草稿是一致的。

## 顶层结构

```json
{
  "plan_version": "0.1",
  "project": { "name": "项目名", "width": 1080, "height": 1920, "overwrite": true },
  "tracks": [ ... ],
  "export": { "path": "/绝对路径/out.mp4", "resolution": "1080p", "fps": 30 }
}
```

`export` 是可选段。macOS 下它不会真的导出，只会在 `work/<项目名>/export_hint.json`
里记下参数，提示你去剪映界面按这些值导出。

## 轨道

`type` 取 `video`、`audio`、`text`、`effect`。`name` 省略时按类型给默认名。

### video

```json
{ "type": "video", "name": "VideoTrack", "clips": [
  { "src": "/abs/a.mp4", "source_in": "2s", "at": "0s", "duration": "5s" }
]}
```

`source_in` 是素材内的入点，省略为 0。`at` 是时间线上的落点。

### audio

```json
{ "type": "audio", "name": "AudioTrack", "clips": [
  { "src": "/abs/bgm.mp3", "at": "0s", "duration": "30s" }
]}
```

### text

```json
{ "type": "text", "name": "Subtitles", "clips": [
  { "text": "这一句是花字", "at": "3s", "duration": "2s", "anim_in": "冲屏位移" }
]}
```

`anim_in` 取自 `data/text_animations.csv` 的 identifier 列，写不进去会解析失败但不阻断。

### effect

```json
{ "type": "effect", "name": "EffectTrack", "clips": [
  { "effect": "xxx", "at": "0s", "duration": "3s" }
]}
```

`effect` 取自 `data/video_scene_effects.csv` 的 identifier 列。

## 时间写法

三种都收：`3s`、`3.5s`、`00:00:03`、`00:00:03.500`，也可以直接给数字秒。

## 校验规则

`plan_builder.py validate` 会检查：

1. `plan_version` 必须是 0.1
2. `project.name` 不能为空
3. 每条轨道类型合法、片段非空
4. 视频与音频的 `src` 必须真实存在
5. 文字与特效的必填字段不能为空
6. `duration` 必须大于 0
7. 同轨片段重叠只告警，因为剪映的行为是后者覆盖前者

## 与官方 Agent 的对应关系

官方的自然语言理解产物，本质上也是一份计划，只是藏在对话里。
本项目把它显式化了，好处是：可审阅、可回滚、可批量、可复用。
