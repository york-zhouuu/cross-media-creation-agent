# 一次创作能追溯到哪一步

[提案](proposal.md) · [详细设计](detailed-design.md) · [四个变更的验收位置](tasks.md) · [审阅](review.md)

## 从哪里发现问题

孩子想用自己存的鼓点排列一颗星，隔天还要回听当时的片段。按 `5916138` 核对，[路线图](../../../docs/inspiration-library-mvp.md)描述了终点，[星形实验](../verify-ardot-star-rhythm/result.md)证明了部分外部操作。实验用的是合成素材。个人收藏、跨会话工具与外部写入之间，还缺一份能由同一个操作标识串起的记录。

此次只迁移四份活动变更及相关协作说明，保留原名、创建时间、附属结果和另外五份旧流程。没有改作品、代码、运行库或正式规格。

## 追到第一次使用

| 用途与条款 | 已核实的入口与写入方 | 首次消费与限制 | 接错时孩子会遇到什么 |
| --- | --- | --- | --- |
| A1 [灵感库](specs/inspiration-library/spec.md)的收下、定位与取用 | [声音与采集服务](../../../tonggan/sound.py)和 M3 写入 R1 的 `records.sqlite3` | R3 按版本打开，T3 由线索回到选区。宿主指定同一库才可见 | 换了目录查不到。只用标题会拿错同名片段 |
| A2 [创意中间件](specs/creative-middleware/spec.md)的观察与决定 | T4 读已选材料，T5 经确认保存想法。独立的[节奏样例](../../../.agents/skills/tonggan-create/scripts/rhythm.py)读清单 | Codex 先给预览。按 ID 手选可用，时间筛选和随机探索仍属 P3 | 把口述时间当拍摄时间，或把提示当成孩子的决定 |
| A3 [作品工作区](specs/drawing-workspace/spec.md)的定位和写入 | [创意 Skill](../../../.agents/skills/tonggan-create/SKILL.md)规定复核与明确应用，Ardot 管理对象 | P0 能对已知节点回读。实时选区、拒绝写入和部分成功仍要在目标宿主核实 | 预览后换选区可能改错对象，超时重做会多一排星 |
| A4 两端的使用证据 | [旧清单函数](../../../tonggan/workflow.py)只接受调用者提供的事件，[旧库导入](../../../tonggan/migrate.py)跳过任务 | 本机脚本可按文件或来源检查历史。当前 MCP 工具清单没有这条写回路径 | 重开只找得到原声，无法证明作品用了哪一段 |

## 变动边界与协作安排

- [记录与声音](../add-inspiration-records-and-sound-capture/impact.md)维护身份、版本和收藏。[手机](../pair-mobile-capture-relay/impact.md)交付确认过的素材。[特质](../produce-inspiration-traits/impact.md)生产可查依据。三方先用同一条手机照片和一段桌面声音核对 ID，再交给 P3。参数变化要同查 `tonggan/capture.py` 和 `experiments/beat-picker/sound/server.mjs`。
- P3 可用已保存目标开发发现体验。P4 可以单独测试无写权限和预览取消。两组在 A2 共用同一选段、版本和读数。P5 接手 A4 前先确定谁能提供真实回读，旧清单仅作兼容样本。
- 保留图片、文字、QQ 音乐、声音操作页和 Ardot 实验各自的活动条款。已核实的本地行为可以继续演示，旧白板、清单和个人库不自动互认。没有指定作品或可核实回执时，停在预览或待核实状态。
