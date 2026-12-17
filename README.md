# 通感 · 跨媒介创作 Agent

**孩子在腾讯设计 Ardot 里画一颗星，借一段自己收藏的鼓点把它排成星河，然后亲手挪动其中一颗。** 通感让孩子把已有的灵感带进正在使用的工具，也能从下一次创作回到原来的那段声音。

2026 年 12 月 17 日更新。首版采用 **通感灵感库 + 通感创意 Skill + Codex + Ardot**。本地素材预览可运行。Ardot 连接、真实作品读写、重开回查和儿童试玩仍待验证。

## 谁负责什么

| 角色 | 负责的体验 | 交给下一步 |
| --- | --- | --- |
| 孩子 | 在 Codex 里提出想法或自由探索，在 Ardot 选图形、决定采用、亲手修改 | 选定的片段、对象和愿意尝试的做法 |
| 通感灵感库 | 保存音乐、文字、画面与个人点评，维护版本、片段和关系。关联白板用于自由试摆 | 原件、出处、可用特质、过去的联系 |
| Codex 与通感创意 Skill | 理解当前任务，读取两侧上下文，按需提取特质、提出跨媒介用法，协调执行并核对结果 | 可拒绝的预览、经选择的改动、核实后的使用记录 |
| 腾讯设计 Ardot | 原图和副本、图层、移动、撤销、作品保存及导出 | 文件与节点的可核对信息。作品始终留在 Ardot |

首版由 Codex 分别访问本地素材包和 Ardot 官方插件。通感 MCP 是后续的灵感库接入方式。自建绘画画布、独立 Agent 框架、嵌入 Ardot 的第三方侧栏已退出首版范围。

## 从这里开始

- **看架构**　[交互总图与白板](docs/inspiration-library-architecture.html) · [打印版](docs/inspiration-library-architecture.pdf) · [产品设计与数据边界](openspec/changes/add-cross-media-creation-prototype/design.md)
- **跑样例**　[首版操作与验收](docs/inspiration-library-mvp.md) · [通感创意 Skill](.agents/skills/tonggan-create/SKILL.md) · [合成素材包](examples/star-rhythm/library.json)
- **看范围**　[项目提案](openspec/changes/add-cross-media-creation-prototype/proposal.md) · [任务清单](openspec/changes/add-cross-media-creation-prototype/tasks.md) · [灵感库](openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md) · [Codex 创作流程](openspec/changes/add-cross-media-creation-prototype/specs/creative-middleware/spec.md) · [Ardot 交付与回查](openspec/changes/add-cross-media-creation-prototype/specs/drawing-workspace/spec.md)
- **看依据**　[创意研究与 12 项资料](docs/creative-associations-research.md) · [节奏与反向链接实验](docs/examples/rhythm-backlinks.html) · [Obsidian 样例库](docs/examples/obsidian-links.zip) · [旧原型测试与复用判断](docs/inspiration-library-mvp.md#旧原型实测)

从仓库根目录运行以下命令，得到第 1 至 9 秒内的声响位置。将 `beat-a` 换成 `beat-b` 可比较两种相反的节奏。只需 Python 3 标准库，不修改作品。

```sh
python3 .agents/skills/tonggan-create/scripts/rhythm.py examples/star-rhythm/library.json beat-a
```

也可下载交互 HTML 用浏览器打开，在“项目架构”试听并切换节奏。页面为本地演示，无远程写入。下一步是在可编辑的 Ardot 测试文件里确认目标节点可读，见[验收清单](docs/inspiration-library-mvp.md)。

## 协作与历史

按 [协作说明](AGENTS.md) 和 [OpenSpec 写作手册](docs/writing-workflow.md) 继续。本地规格沿用已有变更目录与能力标识，名称与边界见提案。与 [PR #2](https://github.com/york-zhouuu/cross-media-creation-agent/pull/2) 的归档规格及旧画布代码分开看。此前的网页绘画实验提供历史证据，交付作品以 Ardot 为准。
