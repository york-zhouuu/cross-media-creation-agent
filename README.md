# 通感 · 跨媒介创作 Agent

**孩子在腾讯设计 Ardot 里画一颗星，借一段自己收藏的鼓点把它排成星河，然后亲手挪动其中一颗。** 通感让孩子把已有的灵感带进正在使用的工具，也能从下一次创作回到原来的那段声音。

2026 年 12 月 18 日更新。首版采用 **通感灵感库 + 通感创意 Skill + Codex + Ardot**。P0 已在独立 Ardot 测试稿完成两组星形排列、单颗移动恢复与跨连接回读。真实选区、个人素材和儿童试玩仍待验证。

[查看 P0 结果与导出图](openspec/changes/verify-ardot-star-rhythm/result.md) · [试听两段鼓点](openspec/changes/verify-ardot-star-rhythm/evidence/listen.html) · 架构图保留联调前的设计快照。

## 和 Agent 一起写提案

用 Codex 打开仓库根目录，在新会话中说 **“请先读协作手册，带我看现有变更。我想讨论怎样找回一张照片，先别改文件。”** 决定写入时说 **“请用 `$tonggan-propose` 把刚才确认的方案写进合适的变更。”**

[协作手册](docs/writing-workflow.md#通感项目里的四个入口)介绍了提案、审阅、实施和归档。四个 Skill、[工作流](openspec/schemas/tonggan/schema.yaml)及七类模板随 Git 一起交付，无需复制个人配置。[四个核心变更及五个原流程入口](docs/writing-workflow.md#四个核心变更在哪里)列出了各自的设计、任务和检查位置。

## 项目推进顺序

按 [P0–P5 路线图](docs/inspiration-library-mvp.md#项目推进顺序) 依次推进。P0 和 [P1.1 统一记录](openspec/changes/add-inspiration-records-and-sound-capture/p1-1-result.md)已验证。[P1.2 第一批](openspec/changes/connect-codex-sound-picker/result.md)已跑通从操作页收藏、重开 Codex 后回听和查原话。[P1.2 第二批至 P1.4](docs/p1-collection-results.md)已完成本机联合测试。[P1.5 手机采集与电脑接收](openspec/changes/pair-mobile-capture-relay/result.md)已通过本机隔离联调，未发布到公网，实体设备与跨网使用仍待验收。

| 阶段 | 目标 |
| --- | --- |
| P0 | 验证 Codex 与 Ardot 的创作能力 |
| P1 | [灵感库基础能力 · 素材导入与存储](docs/p1-inspiration-capture.md) |
| P2 | [特质生产 · 理解孩子收藏的内容](openspec/changes/produce-inspiration-traits/proposal.md) |
| P3 | [灵感发现 · 检索、关联、随机探索](docs/p3-discovery.md)（本机已联调，待真机与儿童试玩） |
| P4 | [创意消费 · 交叉联想与跨媒介转换](openspec/changes/apply-inspirations-to-ardot/proposal.md)（设计已定稿，待开发） |
| P5 | 作品关联 · 记录、回查与再次创作 |

### 灵感库当前进展

感受和灵感共用同一种表达记录。给片段补一句、单独收藏这句话、临时用一段声音，是三个不同的操作。取消单独收藏后，片段下的原话仍然保留。

[产品设计](openspec/changes/add-inspiration-records-and-sound-capture/design.md) · [统一记录规格](openspec/changes/add-inspiration-records-and-sound-capture/specs/inspiration-records/spec.md) · [声音收藏规格](openspec/changes/add-inspiration-records-and-sound-capture/specs/sound-capture/spec.md) · [实施与验收任务](openspec/changes/add-inspiration-records-and-sound-capture/tasks.md)

[QQ 音乐标记](openspec/changes/capture-qq-music-links/proposal.md) · [画面收藏](openspec/changes/capture-image-regions/proposal.md) · [文字摘录](openspec/changes/capture-text-excerpts/proposal.md) · [操作页与启动说明](experiments/beat-picker/capture/README.md)

### 手机采集与电脑接收

手机扫电脑生成的一次性二维码，拍、录、写或选择文件。收下后先保存在手机上，网络恢复时经中转投递密文。电脑接收程序独立运行，读回本地库后才确认。下一次打开 Codex，用 `recent_mobile` 查看已到电脑的素材。长期收藏与配对密钥保留在电脑，中转只作临时保管。

[P1.5 提案](openspec/changes/pair-mobile-capture-relay/proposal.md) · [设计与数据边界](openspec/changes/pair-mobile-capture-relay/design.md) · [手机与电脑启动说明](mobile/README.md) · [中转部署](mobile/deploy/README.md)

### P2 特质生产 · 本机验收通过

**[拍照说一句](docs/p2-traits.md#拍照说一句)**　首次在电脑上运行 `python3.11 scripts/setup-voice.py`。拍照时说话，停止后勾选这段录音的离线转写。电脑入库后自动生成检索线索。换一个会话能找回圈选位置、查看依据、回听和纠正。手机、画面页和声音页的示例共用 `$HOME/.tonggan/demo`，已有私人库请继续用原目录。

[P2.1 到 P2.5 的 28 个场景已通过自动化测试](openspec/changes/produce-inspiration-traits/result.md)。可以用“移动感”找回原话只写“光往后跑”的照片，查看依据、纠正解释、固定照片换一段声音，再把想留下的联想带进新会话。[使用和复跑](docs/p2-traits.md)说明了本地规则、可选处理器和实际测试边界。

2026 年 12 月 18 日确认。收下时先保留基础线索，取用时带着新问题再看。任何两份素材都能先相遇。可独立核实的细节可以复用，创意联想由孩子主动收藏。孩子也能改正、否定或补充系统的解释。

[数据结构与生产流程](openspec/changes/produce-inspiration-traits/design.md) · [入库和个人解释](openspec/changes/produce-inspiration-traits/specs/inspiration-traits/spec.md) · [取用和交叉](openspec/changes/produce-inspiration-traits/specs/contextual-associations/spec.md) · [实施与验收任务](openspec/changes/produce-inspiration-traits/tasks.md)

### P3 灵感发现与召回

试着问“上周在展厅拍的、有移动感的窗户”，再问“以前还用它想过什么”。保留窗户、换一段声音，再返回原框与鼓点甲的第 1 至 9 秒。没有主题时说“随便看看”先看一件。需要提示时由孩子主动开口。

[用隔离样本试一遍](docs/p3-discovery.md) · [21 个验收案例与实测边界](openspec/changes/discover-and-recall-inspirations/result.md) · [剩余任务](openspec/changes/discover-and-recall-inspirations/tasks.md)

## 谁负责什么

| 角色 | 负责的体验 | 交给下一步 |
| --- | --- | --- |
| 孩子 | 在 Codex 里提出想法或自由探索，在 Ardot 选图形、决定采用、亲手修改 | 选定的片段、对象和愿意尝试的做法 |
| 通感灵感库 | 保存音乐、文字、画面与个人点评，维护版本、片段和关系。关联白板用于自由试摆 | 原件、出处、可用特质、过去的联系 |
| Codex 与通感创意 Skill | 理解当前任务，读取两侧上下文，按需提取特质、提出跨媒介用法，协调执行并核对结果 | 可拒绝的预览、经选择的改动、核实后的使用记录 |
| 腾讯设计 Ardot | 原图和副本、图层、移动、撤销、作品保存及导出 | 文件与节点的可核对信息。作品始终留在 Ardot |

首版由 Codex 分别访问灵感库和 Ardot 官方插件。[声音操作页](experiments/beat-picker/sound/README.md)已接入[本地库](tonggan/records.py)，可用[两份公开实录](examples/open-sounds/README.md)复跑。通过 Codex App Server 调用 MCP 工具，本机宿主展示操作页。桌面原生消息卡片仍需单独验证。

## 从这里开始

- **看架构**　[交互总图与白板](docs/inspiration-library-architecture.html) · [打印版](docs/inspiration-library-architecture.pdf) · [产品设计与数据边界](openspec/changes/add-cross-media-creation-prototype/design.md)
- **跑样例**　[首版操作与验收](docs/inspiration-library-mvp.md) · [通感创意 Skill](.agents/skills/tonggan-create/SKILL.md) · [合成素材包](examples/star-rhythm/library.json)
- **看范围**　[项目提案](openspec/changes/add-cross-media-creation-prototype/proposal.md) · [任务清单](openspec/changes/add-cross-media-creation-prototype/tasks.md) · [灵感库](openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md) · [Codex 创作流程](openspec/changes/add-cross-media-creation-prototype/specs/creative-middleware/spec.md) · [Ardot 交付与回查](openspec/changes/add-cross-media-creation-prototype/specs/drawing-workspace/spec.md)
- **看依据**　[创意研究与 12 项资料](docs/creative-associations-research.md) · [节奏与反向链接实验](docs/examples/rhythm-backlinks.html) · [Obsidian 样例库](docs/examples/obsidian-links.zip) · [旧原型测试与复用判断](docs/inspiration-library-mvp.md#旧原型实测)

从仓库根目录运行以下命令，得到第 1 至 9 秒内的声响位置。将 `beat-a` 换成 `beat-b` 可比较两种相反的节奏。只需 Python 3 标准库，不修改作品。

```sh
python3 .agents/skills/tonggan-create/scripts/rhythm.py examples/star-rhythm/library.json beat-a
```

也可下载交互 HTML 用浏览器打开，在“项目架构”试听并切换节奏。页面为本地演示，无远程写入。[首版验证记录](docs/inspiration-library-mvp.md)保留了星星实验的操作步骤、证据与待验证项。

## 协作与历史

按 [协作说明](AGENTS.md) 和 [OpenSpec 写作手册](docs/writing-workflow.md) 继续。总项目变更保留架构和阶段边界，P1.1 至 P1.5 的实施以本页上方的独立提案和任务为准。与 [PR #2](https://github.com/york-zhouuu/cross-media-creation-agent/pull/2) 的归档规格及旧画布代码分开看。此前的网页绘画实验提供历史证据，交付作品以 Ardot 为准。
