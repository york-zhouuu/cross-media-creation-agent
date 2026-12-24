---
name: tonggan-apply
description: 在用户要求实现或继续通感 OpenSpec 变更时，依照设计和任务分组开发、回归验收、处理设计变化与交付审阅。进度咨询和只读审阅不启动开发。
---

# 通感分组开发

遵循 [AGENTS.md](../../../AGENTS.md) 和[协作手册](../../../docs/writing-workflow.md)。先定位用户委托的变更和任务范围。根据 `openspec list --json` 与当前上下文判断，只有存在多个合理目标而无法判断时才请用户选择。

## 开始或接续

1. 读变更的 `.openspec.yaml`、`openspec status --change "<name>" --json` 和 `openspec instructions apply --change "<name>" --json`。按返回的 contextFiles 读全部相关规格、设计、任务和附件，检查差异与并行归属。旧变更沿用原流程，补看已有 result.md 等交接资料。
2. 对照用户决定、前置能力和[审阅范围](../tonggan-review/SKILL.md)。新流程检查 review.md 的设计结论是否覆盖当前版本；缺审阅据实补审或标待审。文件齐全只代表可读。遇到实质阻塞先处理受影响范围，可继续无关组。
3. blocked 时按 missingArtifacts 回到[提案入口](../tonggan-propose/SKILL.md)查缺件和前置条件。ready 时按依赖选组。all_done 时核对真实交付和待验事项，发现遗漏在原变更补具体任务，避免重复实现。

## 每次完成一组

- 从孩子能观察的结果倒推入口、写入、下游采用与失败反馈。说明同组必须同时生效的部分和回退点。保留别人的未提交改动。
- 接口语义、授权、数据归属或迁移方式发生变化时，回到[提案入口](../tonggan-propose/SKILL.md)修订同一变更的相关材料，更新双方交接，重开失去依据的任务。局部实现细节自行处理。
- 在隔离库复现关键操作并运行相关回归。参考[手机接收](../../../mobile/README.md)和[特质生产](../../../docs/p2-traits.md)。按实际范围核实正常、失败、重试与重开。记录证据后再勾任务，分开写“已提供”和“已实际接入”。
- 重要组完成及整体交付前分别按[审阅入口](../tonggan-review/SKILL.md)复核，跟踪发现及修复。执行严格校验和差异检查。报告实际完成、未验证范围、后续依赖和回退点。提交、推送和归档遵循用户授权。
