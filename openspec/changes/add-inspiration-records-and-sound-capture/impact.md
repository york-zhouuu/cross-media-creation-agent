# 同一份声音、两段选区、两次表达

[提案](proposal.md) · [详细设计](detailed-design.md) · [任务](tasks.md) · [审阅](review.md)

## 从哪里发现问题

孩子在鼓点甲的 3.42–9.00 秒先说“像下雨”，又说“像有人在跑”。下次取第二段，再回到第一段，两句话都应仍在。`5916138` 中，旧实验的最近选择与 [SoundSession](../../../tonggan/sound.py) 的请求分开。[P1.1 结果](p1-1-result.md)能支持本地存取，现场自录与个人设备回听仍需另验。本次只更新活动文档，不执行个人库转换。

## 追到第一次使用

| 用途与条款 | 入口及提供方 | 消费、前置与故障 |
| --- | --- | --- |
| R1 [统一记录](specs/inspiration-records/spec.md)的保存与边界 | [Library._save](../../../tonggan/records.py)在宿主选定目录提交原件、版本、操作回执和开启时的 T1 任务 | 手机 M3 读回后才能确认。生产器从已提交版本取输入。把重试当新操作会重复出现 |
| R2 [声音采集](specs/sound-capture/spec.md)的导入、回听与交接 | [操作页](../../../experiments/beat-picker/sound/README.md)交给 `open_sound` 对应的请求，确认后才可能写入 | `read_sound_result` 用两枚标识取结果。临时 `use` 到 T4 为止，不能凭上一次选择填空 |
| R3 表达、收藏与版本 | `manage_sound`、`capture.collect`、T5 及 [Library.read](../../../tonggan/records.py) | 读取者按具体版本查看原话，可单独取消收藏。误删原话会破坏 T2 的证据链 |
| R4 链接与历史材料 | [QQ 音乐交接](../capture-qq-music-links/specs/qq-music-bookmarks/spec.md)、[转换器](../../../tonggan/migrate.py) | 外链供回看，确认过本地版本才能试听。旧清单映射供人工核对，跳过的作品任务不能视为已迁移 |

## 协作安排与旧行为

记录方负责 `records.py` 和版本冲突。声音页与[选段变更](../connect-codex-sound-picker/proposal.md)共同检查时长、试听和按钮结果。图片、摘录与手机可以并行测输入，`bundle` 结构或操作键修改时须一起复测。手机的 `collectedAt` 和相机的 `captured_at` 分别保留。P2 可从稳定 ID 接手，不得根据文件名重绑输入。

本次保留各入口现有写入语义。确认压缩文件的转换副本、核实 QQ 音乐真实入口、核实目标设备麦克风属于不同验收。临时声音、一次取消与旧试验选择均不得批量导入。
