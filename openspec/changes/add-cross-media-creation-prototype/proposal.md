# 从孩子的收藏到可重开的 Ardot 作品

## Why

孩子听到一段鼓点，可能想把它画成一条街。通感需要把这段个人经验带到孩子已经打开的作品里，让孩子保留自己的图形、修改建议，并在下次能找回启发它的素材。

## What Changes

- 2026 年 12 月 17 日确定首个创作工具为腾讯设计 Ardot。首版由孩子或陪同者在 Codex 中发起创作。先用明确选定的本地素材包和项目内的创意 Skill 跑通，目前通感本地 MCP 已能读写收藏、查询线索和返回预览数据，作品回执还要另行接入。
- Codex 作为创意 Agent 协调两端。通感保留原件、个人观察和引用。Ardot 负责编排后的可编辑对象、修改、撤销、保存与导出。
- 保留音乐、文字、画面七种来源的目标设计和关联白板。先验证本地声音片段与孩子画的图形，再扩展图片配色、文字提示。儿童可以先看见不同素材再决定想做什么。
- 从“收下时的基础标签”扩展到“取用时的情境特质”和“素材交叉产生的新联想”。只有明确保存的想法和有证据的使用才计入对应关系。
- 首次验收用一颗星和两段节奏。第一组可单独移动。换鼓点做第二组，原星和孩子改过的第一组仍在。能从作品找原片段，也能从片段找曾经的应用。

## Capabilities

### New Capabilities

- [`inspiration-library`](specs/inspiration-library/spec.md) — 通感的素材与关系。先提供本地样例，长期覆盖七个入口、检索、自由组合与复用。
- [`creative-middleware`](specs/creative-middleware/spec.md) — 保留规格标识，由 Codex 与通感创意 Skill 承担观察、选择、预览与协调。无需另建推理服务。
- [`drawing-workspace`](specs/drawing-workspace/spec.md) — 保留规格标识，职责改为通过腾讯官方插件使用 Ardot，核对外部作品并记录出处。

### Modified Capabilities

当前文档分支没有已发布规格。沿用现有变更修订，原绘画工作区验收由外部作品交接验收取代。

## Impact

先在同一库取回某一版片段，允许只预览、改选和取消。选区变化时停下核对。接通个人作品写入与来源回查前，分别演示收藏、预览和已知节点的对照实验。

[变更影响](impact.md) · [概要设计](design.md) · [详细设计](detailed-design.md) · [任务](tasks.md) · [审阅](review.md)

首版保留可复用的取色、音频选段、ID 和版本思路。停止扩展自建画笔、画布、画稿存储与导出。原型的浏览器存储、Flutter、后端和 Ardot 各自独立，不能假定已经互通。历史依据为 [PR #2 的代码基线](https://github.com/york-zhouuu/cross-media-creation-agent/tree/78bd6fa8e5204508aafb457c89e67e0e15e016e1)。
