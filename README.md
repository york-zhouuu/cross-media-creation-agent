# 跨媒介创作 Agent

这是一个面向孩子的创作 Demo。孩子可以收集音乐、文字和画面，找回曾经留意过的细节，再把它们用进一件新作品。

## 灵感库产品架构与首版验证

2026 年 12 月 16 日 · 基于 [PR #2](https://github.com/york-zhouuu/cross-media-creation-agent/pull/2) 的独立设计与实验。建议先让孩子用一张图和一段声音画出第一张画，再从原素材找回旧搭配，做出第二张画。

| 你想了解什么 | 阅读或体验 |
| --- | --- |
| 入库、消费时重新提取特质、自由交叉和复用如何衔接 | [七页架构图](docs/inspiration-library-architecture.pdf) · [交互白板](docs/inspiration-library-architecture.html) |
| 哪些代码能复用，首版如何验收 | [PR #2 实测、建设取舍与最小闭环](docs/inspiration-library-mvp.md) |
| 为什么要允许素材偶然相遇，让孩子先发现联系 | [创意研究笔记与 12 项参考资料](docs/creative-associations-research.md) |
| 鼓点如何影响灯距，如何反查后续想法 | [声音与关联实验](docs/examples/rhythm-backlinks.html) · [Obsidian 示例库](docs/examples/obsidian-links.zip) |

在 GitHub 可直接阅读 Markdown 和 PDF。交互页面下载后用浏览器打开，白板和实验分别在本机保存。Obsidian 样例解压后从“从这里开始”阅读。示例使用合成素材。真实音乐分析和孩子试玩仍需验证。

## 第一次参加协作

从 [OpenSpec 与 GitHub 协作写作手册](docs/writing-workflow.md) 开始。打开仓库文件夹后，把下面这句话发给 Agent，它会带着你一步一步走。

> 我是第一次在这个项目里协作。请先读 `AGENTS.md` 和协作写作手册，检查我的环境。用中文带我一步一步写 OpenSpec，再教我怎么开分支、提交和推送。

- [Agent 的启动说明](AGENTS.md)
- [当前项目提案](openspec/changes/add-cross-media-creation-prototype/proposal.md)
- [当前设计](openspec/changes/add-cross-media-creation-prototype/design.md)
