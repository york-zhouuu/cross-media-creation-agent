---
name: tonggan-archive
description: 在用户明确要求归档通感 OpenSpec 变更时，核对交付依据、同步正式规格、移动指定变更并修复交接引用。询问是否可以归档时只读评估。
---

# 通感归档

遵循 [AGENTS.md](../../../AGENTS.md) 和[协作手册](../../../docs/writing-workflow.md)。仅处理已明确指定的变更，不顺带归档相邻工作或推送 Git。

1. 在仓库根目录用 `openspec list --json` 和实际目录定位变更。已归档则报告位置。读元数据、`openspec status --change "<name>" --json`、`openspec instructions apply --change "<name>" --json` 指向的全部材料及附件。检查当前差异和并行工作。
2. 从提案承诺逐条核对交付与下游采用。检查设计、重要组和整体的[独立审阅记录](../tonggan-review/SKILL.md)及实际验收。旧流程用其原有材料。标明未验证项和未交付范围。存在影响本次交付的缺口、条款冲突或未确认的产品决定时保留活动变更，指出处理路径。不能用归档掩盖未完成的任务。
3. 将各能力增量与 `openspec/specs/<capability>/spec.md` 和并行变更逐条比较。保留他人的有效场景，区分新增、修改、更名、移除和已同步的内容。先验证 `openspec validate "<name>" --type change --strict --no-interactive`。正常归档用 `openspec archive "<name>"` 一次完成规格合并与移动，按实际授权处理提示。避免手动合并后再次应用相同增量。
4. 只有用户明确终止或要求只留历史时才跳过规格同步，保留原因和未兑现的范围。目标目录已存在或执行中断时先检查主规格、原目录和已移动的文件，避免覆盖或重复操作。没有 CLI 时可以先做只读核对。
5. 确认归档目录中保留元数据、附件和审阅记录，修复移动影响的内外链接及 README 入口。检查正式规格的 Purpose 与 Requirements，清理自动生成的占位说明。运行 `openspec validate --all --strict --no-interactive` 与 `git diff --check`，报告归档路径、同步结果、遗留限制和未提交范围。
