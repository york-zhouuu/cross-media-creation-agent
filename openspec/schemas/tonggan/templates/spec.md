<!-- 每个能力一个目录，删去无关提示。逐条核对目标、对象与状态、输入输出、触发时机、权限边界、异常恢复、孩子可见的结果、模块交接、写入与覆盖、对旧行为的影响。接口细节可引用详细设计的用途编号。 -->
## ADDED Requirements

### Requirement: 能力及可判定的行为

系统 SHALL 在约定条件下提供可观察的结果。

#### Scenario: 孩子完成一次操作

- **WHEN** 写出具体前提、实际入口及孩子的动作
- **THEN** 说明孩子看到什么、哪个对象改变、谁能取用结果

#### Scenario: 操作被打断后继续

- **WHEN** 写出与该能力相关的中断或权限变化
- **THEN** 说明保留内容、恢复动作与不得发生的副作用

<!-- 按实际变更选区段。MODIFIED Requirements 保留原有标题、完整正文与有效场景。REMOVED Requirements 说明 **Reason** 和 **Migration**。RENAMED Requirements 列出 FROM 和 TO 的完整 Requirement 标题。 -->
