---
name: tonggan-propose
description: 为通感新建或修订 OpenSpec 提案，分析模块影响、完成详细设计、规格和分组任务，组织设计审阅。适用于明确要求写入方案的请求。只想聊想法时保持讨论。
---

# 通感提案

在项目根目录遵循 [AGENTS.md](../../../AGENTS.md) 和[协作手册](../../../docs/writing-workflow.md)。只推进用户委托的写作范围。先介绍变更和预期产物，写完用一个孩子实际操作的例子带同伴看结果。

## 选择变更

1. 用 `openspec list --json`、[路线图](../../../docs/inspiration-library-mvp.md)、实际入口和版本差异确认原承诺、负责方与首次使用方。分清已有缺陷、新增能力和规则调整。优先在同一职责的活动变更中续写。
2. 确实需要新变更时用小写短横线名称执行 `openspec new change "<name>" --schema tonggan`。已有变更保留原 `.openspec.yaml`。读取 `openspec status --change "<name>" --json` 和每个就绪产物的 `openspec instructions <id> --change "<name>" --json`，按输入依赖读取原文。无全局 CLI 时按手册运行固定版本或直接读[仓库模板](../../../openspec/schemas/tonggan/schema.yaml)。
3. 修订旧稿也要追查受影响的条款、任务和下游。旧四类产物可在原设计中补充影响和详细交接，在现有验收记录中注明审阅情况，无需迁移流程。

## 写到可以交付

- 用 impact、proposal、design 解释孩子从哪里开始、得到什么、系统由谁作决定、已有体验如何延续。技术上能自行查明的问题先调查并给依据。涉及跨模块共享数据、授权或职责重新划分且方向未定时，先把概要方案、代价和建议交给用户决定。已有明确取舍直接沿用。
- 将 detailed-design 与各能力 specs 对照。为每个交接给出同一个用途编号，双方引用同一约定。按实际影响写授权、版本、首次消费、中断、重试和旧数据去向。例子可以从“用一句话找到窗户”倒查到具体选区、口述和转写依据。
- 用 tasks 拆成有前置条件、可验收、可回退的交付组。涉及跨模块接口、权限、持久化、共同切换或恢复的组标为重要组。分别检查提供方和消费方有没有任务。未来接入单列。
- 按[审阅入口](../tonggan-review/SKILL.md)组织只读设计审阅。由主笔在 review 里记录真实结论与决定，缺独立意见写待审。核对全部条款，运行 `openspec validate "<name>" --type change --strict --no-interactive`。报告验收方式、未决定事项、实际审阅范围和文档位置。提案阶段不自动进入实施。
