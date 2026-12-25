# 通感项目路线图与首版验证

2026 年 12 月 18 日 · 首个创作工具为腾讯设计 Ardot

**首轮的成功标准是孩子在 Ardot 中亲手改过由自己素材启发的可编辑图形，重开后能找回原素材，换一种节奏另做一组。** 通感保留灵感和出处。Codex 按通感创意 Skill 读取两端、提议、执行并核实。Ardot 承接作品本身。

[项目架构图](inspiration-library-architecture.pdf) · [可试听的交互说明](inspiration-library-architecture.html) · [项目 Skill](../.agents/skills/tonggan-create/SKILL.md) · [分期任务](../openspec/changes/add-cross-media-creation-prototype/tasks.md)

## 项目推进顺序

2026 年 12 月 17 日确认按 P0 到 P5 依次推进。每个阶段围绕一个能独立判断的问题开展。后面的 M0–M4 是原型实验的步骤编号，保留用于复现和对照。阶段判断以本表为准。

| 阶段 | 工作重点 | 这一阶段要回答的问题 | 当前状态 |
| --- | --- | --- | --- |
| P0 | 验证 Codex 与 Ardot 的创作能力 | 能否用两段不同的鼓点排列同一个图形，独立修改并再次读回？ | [技术验证通过](../openspec/changes/verify-ardot-star-rhythm/result.md) |
| P1 | 灵感库基础能力 · 素材导入与存储 | 孩子能否随手留住在意的内容，之后仍能打开当时选的部分和自己的感受？ | [P1.1 至 P1.4 已完成本机联合测试](p1-collection-results.md)，[P1.5 手机与电脑接收](../openspec/changes/pair-mobile-capture-relay/result.md)本机联调通过，待真机跨网验收 |
| P2 | 特质生产 · 理解孩子收藏的内容 | 能否解释特质从哪里来，换搭配后哪些仍然成立？ | [28 个场景本机验收通过](../openspec/changes/produce-inspiration-traits/result.md)，待真实模型效果和儿童试玩 |
| P3 | 灵感发现 · 检索、关联、随机探索 | 有印象时能否找回，没主题时能否遇见值得尝试的搭配？ | [三条路径已通过本机联调](../openspec/changes/discover-and-recall-inspirations/result.md)，待真机及儿童试玩 · [试用步骤](p3-discovery.md) |
| P4 | 创意消费 · 交叉联想与跨媒介转换 | 孩子能否把发现用进 Ardot 作品，还能按自己的想法改？ | [设计已定稿，待开发](../openspec/changes/apply-inspirations-to-ardot/proposal.md) · [逐项验收设计](../openspec/changes/apply-inspirations-to-ardot/acceptance.md) |
| P5 | 作品关联 · 记录、回查与再次创作 | 能否从作品回到原片段，从片段找到旧作品，再发起一次创作？ | 后续 |

P0 验证的是 Codex 与 Ardot 的技术可行性。后面阶段已有部分本地实验，仍需按各自目标验收。P1 已确定手机优先收集、电脑整理与创作。首版以 Codex 插件为入口，按需打开操作页，不建设独立首页。

## P1 分步规划

[P1.1 与 P1.2 联合提案](../openspec/changes/add-inspiration-records-and-sound-capture/proposal.md)沿用[讨论中的决定](p1-inspiration-capture.md)。每次表达独立保留，不强制区分感受和灵感。独立收藏引用原话，取消收藏不删除原话。先验收本地文件和自录声音，QQ 音乐链接单独进入第二批。

| 顺序 | 工作范围 |
| --- | --- |
| P1.1 | [统一记录已实现](../tonggan/records.py)。本地库保留原件、片段和每次表达。已在两个 Codex 测试会话中核对原话与独立收藏 |
| P1.2 | [本地 WAV 和操作页](../experiments/beat-picker/sound/README.md)已接到长期库。公开手鼓录音可跨会话回听，雷雨录音用作虚拟麦克风输入。第二批已支持 QQ 音乐链接、时间点及后补音轨。实际示例页仅返回站点标题，保留为未核实 |
| P1.3 | [画面收藏](../openspec/changes/capture-image-regions/proposal.md)已支持多处矩形圈选、截图、单拍与拍照说一句。虚拟设备测试通过 |
| P1.4 | [文字收藏](../openspec/changes/capture-text-excerpts/proposal.md)已支持自写、公众号摘录、PDF 跨页划选和扫描页手录 |
| P1.5 | [手机扫码配对、离线暂存与加密中转](../mobile/README.md)已接入电脑长期库，接收程序独立于 Codex 运行。交付部署包，未上线 |

## P2 实施与验收

2026 年 12 月 18 日确认采用少量可选的共用维度和开放描述。只要孩子愿意，两份没有共同标签的素材也可以放到一起。有依据的独立观察可复用，情境解读留在当前任务，主动收藏的联想沿用 P1 的表达和来源关系。

[本地工具使用](p2-traits.md) · [验收结果与实际边界](../openspec/changes/produce-inspiration-traits/result.md)。P3 延续无共同标签也能自由组合的规则。孩子先自己看、听和换搭档，主动要求时 Agent 才给创意提示。

| 顺序 | 首要验收问题 |
| --- | --- |
| P2.1 特质记录 | 能否从一条描述回到当时的原件版本、局部范围和依据？ |
| P2.2 基础提取 | 能否区分两段等长但疏密相反的鼓点、整图和局部颜色、原文和个人点评？ |
| P2.3 个人解释 | 能否通过原文没有的新词找回素材？孩子否定的解释重算后是否仍被排除？ |
| P2.4 取用时重看 | 换主题后，哪些新发现可以保留，哪些只在这次创作里有意义？ |
| P2.5 自由交叉 | 能否先并置，再按需要给提示，最后让孩子选择把哪一句带入下一次创作？ |

[设计与待验证项](../openspec/changes/produce-inspiration-traits/design.md) · [实施与统一验收清单](../openspec/changes/produce-inspiration-traits/tasks.md)

## 当前验证进展

| 环节 | 当前证据 | 还需验证 |
| --- | --- | --- |
| 手机 → 电脑 → Codex | [移动浏览器模拟](../openspec/changes/pair-mobile-capture-relay/result.md)可断网重开，电脑恢复后读取同一份照片、口述、原文与声音范围 | 真机扫码、锁屏恢复、异地上传和设备权限 |
| 声音 → 相对星距 | 本地脚本读两个等长合成 WAV 的指定片段，得到两种相反排列。交互图内嵌这两组结果 | 复杂音乐、其他音频格式和孩子的听感 |
| 素材 → 新联想 | 本地白板能试摆、连线、保存联想和跨次回查 | 白板暂存的构想尚未对应真实 Ardot 节点 |
| 选择 → Codex | [多段声音收藏与独立取回](../openspec/changes/connect-codex-sound-picker/result.md)、[图片局部和文字原页回查](p1-collection-results.md)均已通过本机工具测试 | 原生消息卡片、自然语言自动选工具、实体设备采集 |
| Codex → Ardot | 用两段合成鼓点创建两组共 12 颗可编辑星形，10 个间距与预期一致。单颗移动、恢复与跨连接回读通过 | 实时选区、个人作品、撤销和用户关闭客户端后重开 |
| Ardot → 灵感库 | P0 已保留节点与坐标回读证据 | 产品自动回填、持久记录与历史引用失效处理 |

## M0　只用本地文件验证

把[素材清单](../examples/star-rhythm/library.json)和两个音频文件放在一起。文件取自本项目[关联样例](examples/obsidian-links.zip)里的合成鼓点。使用 Python 3 标准库，从仓库根目录运行。

```sh
python3 .agents/skills/tonggan-create/scripts/rhythm.py examples/star-rhythm/library.json beat-a
python3 .agents/skills/tonggan-create/scripts/rhythm.py examples/star-rhythm/library.json beat-b
python3 .agents/skills/tonggan-create/scripts/rhythm.py examples/star-rhythm/library.json beat-a --mode apart
python3 -m unittest discover -s tests -p 'test_rhythm.py'
```

| 输入 | 选段内相邻声响间隔（秒） | 预期结果 |
| --- | --- | --- |
| 鼓点甲，第 1 至 9 秒 | 3、2、1.5、0.7、0.5 | 越往后越密 |
| 鼓点乙，第 1 至 9 秒 | 0.5、0.7、1.5、2、3 | 越往后越疏 |
| 手动指定 `apart` | 无测量值 | 标注手动，不能称为自动分析 |

脚本输出 `stage=preview`。`onsets_ms_in_clip` 从选段起点算起。`centers` 将首尾声响归一到 0 和 1。位置等于左端中心加上相对位置乘可用跨度。实际应用前检查最小间距能否放下图形。交互图中的星星是占位示意，不代表已经拿到设计文件或写入许可。脚本只适用于分隔清楚的短打击声。个人素材请放在项目以外的独立目录并显式指定。

在该项目打开的新 Codex 会话里，可这样发起首轮预览。

> 用 $tonggan-create 读 examples/star-rhythm/library.json 的鼓点甲，给我看看把它用在一颗星上会怎样排。现在只预览，别改作品。

## M1　先确认能看到同一个对象

1. 按[腾讯官方插件说明](https://github.com/tencentdesign/ardot-plugins)安装、完成 OAuth 并开启新会话。仓库内的创意 Skill 与腾讯官方插件作用不同。前者说明如何协作，后者连接设计工具。
2. 用有编辑权限的测试文件，手动画一颗星，放在不受自动布局限制的空白处。记录文件链接和星形的节点链接。
3. 给 Codex 文件或节点链接，只要求读回文件、选区、节点名和尺寸。工具以会话实际提供为准。可核对 [Ardot MCP 的公开能力](https://docs.ardot.tencent.com/ardot-mcp/features.html)，先在 `batch_read` 中探测 `FetchFileInfo`、`FetchEditorState` 和节点读取。明确区分实时选区与按链接定位，此步不用 `batch_edit`。
4. 读不到实时选择时，尝试已给出的节点链接。仍无法确认时停在预览。没有写权限时不试写其他文件。云端及本地连接差异见[官方配置说明](https://docs.ardot.tencent.com/ardot-mcp/ide-integration.html)。

## M2　再尝试一组可编辑副本

> 用刚确认的星形和鼓点甲，在旁边空白区新增一组六颗星，保留原星和其他图层。完成后读回实际位置，告诉我有没有漏掉或重复的星。

- 写前复核原对象与空白区。孩子换了对象或布局发生变化时，重新给出预览。
- 核对六个副本可分别移动、原星不动、疏密顺序正确。放不下时先调整位置方案，不能用一张图片代替六个对象。
- 若工具返回不完整，先查现有节点，再决定是否需要补齐。只有明确对应到目标并且回读吻合时记录已插入。
- 取消、不确定、仅导出时分别记明。通感保存的是必要用途和定位，不接管整个作品。

## M3　让第一次创作成为第二次的来源

孩子自己挪最后一颗星，保存并重开。核对修改仍在。从作品找回鼓点甲的 1 至 9 秒，再从鼓点甲反查星河。保留原星和第一组，换鼓点乙在另一区域重新排列。两组各自指向正确的声音。若无法从产品读取历史定位，本轮可先用下表做人工核对，并标明尚未自动化。

| 一次试用必记 | 验收证据 |
| --- | --- |
| 来源与创作决定 | ID、版本、片段、依据、孩子选了哪种用法 |
| 交付 | 操作标识、文件与页面、原节点、新节点或可回查链接、结果状态、核实时间 |
| 重开与复用 | 原星、第一组及孩子改动、第二组的位置和来源。分清本次写入和重开后的状态 |
| 失败与恢复 | 失败位置、已完成部分、是否核实。仅回填失败时补记录，避免再次复制对象 |

## M4　根据孩子的实际选择再扩展

保留两种起点，带主题直接找、没有主题自由相遇。记录孩子提示前后做了什么、是否改变建议、有没有主动回到旧素材。根据阻断点再投入图像取色、文字提示、语义检索或通感 MCP。自建画布、自建 Agent、Ardot 内部侧栏和跨端同步均不在首轮关键路径。

## 旧原型实测

以下为 2026 年 12 月 16 日对 [PR #2 的 78bd6fa](https://github.com/york-zhouuu/cross-media-creation-agent/tree/78bd6fa8e5204508aafb457c89e67e0e15e016e1) 所做的历史对照。保留取用、波形和失败样例。旧网页中的画稿编辑不再列入通感的交付任务。

### 各模块的复用取舍

| 能力 | 现有依据 | 第一版处理 |
|---|---|---|
| 文件与存储 | [图片和音频导入](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L747-L810)、[IndexedDB 读写](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L9-L82) 已能保存原件、ID、选段和画稿 | **复用字段与读取思路。** 先从本地声音样例开始，网页导入与七入口接入后置。 |
| 原件取用 | [从灵感找候选](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L104-L119) 会把标题与标签拼成新查询。[详情音频](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L493-L510) 使用整段地址 | **修正。** 已知 ID 直接读记录。后续详情、作品引用、预览共用按起止点回放的能力。读取失败要指出缺失的原件。 |
| 找新的搭配 | [生成标签](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L27-L42) 和 [文本匹配](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L408-L423) 能支持字面查询 | **保留基础搜索，另建发现路径。** 先做浏览、随机换一件、找曾经一起用过的素材。语义检索单独验收。 |
| 创作特质 | [图片取色](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L167-L186) 可复用。[声音建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L142-L156) 以总时长计算等距排列 | **重做声音转换。** 让选段决定输入，保留声响位置或孩子自己选的节奏。换搭配时可以重新观察原件。只有外链时按听感提示。 |
| 画布与保存 | [接受建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L226-L231)、[画布初始化](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L236-L264)、[绘制和保存](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L302-L347) 有现成代码 | **保留为旧实验。** 仅复用来源和参数概念。图层、画笔、撤销、保存与导出由 Ardot 负责。 |
| 双向链接与复用 | 画稿已有起始 ID 和已接受建议。独立的 [关联白板](inspiration-library-architecture.html) 演示了反查、手动联系和二次创作 | **新增。** 核实应用时只写正向引用，从引用反查素材被用在哪。先从已核实的使用记录计算，历史变大再建索引。试摆、推荐与手动连线都不计入作品使用。 |
| 端与服务 | [Flutter 画稿](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/app/lib/screens/draft_screen.dart) 可请求建议，进入[画布](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/app/lib/screens/canvas_screen.dart)时未传入画稿。后端有[记录与画稿接口](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/backend/src/index.js)和[规则建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/backend/src/ai/rules.js) | **首轮改用本地素材包与 Codex。** 现有后端可作为以后跨端同步的起点。手机采集、电脑创作若成为首版硬要求，就应前置共享存储、文件访问和同步验收。Flutter 与后端本轮只读代码。 |

### 原网页的三个阻断点

用桌面 Chrome 独立环境跑 [网页代码](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js)，使用 390 × 844 的视口。把仓库 [七条样例](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/openspec/changes/archive/2026-12-14-add-cross-media-creation-prototype/samples.json) 的灵感记录写入存储，再刷新读取。样例文件为占位路径，因此另用合成图片和 WAV 文件测试导入。七个采集入口仍需分别做真机验收。

| 观察 | 原代码 | 隔离实验与影响 |
|---|---|---|
| 已知来源能不能打开 | 七条均能重读。从每条记录启动创作后再“找灵感”，七次都没有候选 | 按 ID 直接取回自身，7/7 成功。只证明已知对象可取，不代表找到了新的搭配。 |
| 换种说法能否找到目标 | 预设问法 1/7 命中。即使替换为样例给定标签，整句匹配仍只命中 1/7 | 简单分词后有 4/7 的候选集含目标，且混入其他条目。只靠加标签不足以解决。 |
| 画稿是否呈现预期效果 | 所选片段为第 1 至 9 秒，详情从 0 秒读完整 12 秒。两种相反节奏都得到 60 像素等距排列。第一次进入画布时绘图缓冲区为 0 × 0 | 显示后量尺寸，副本可生成 PNG。独立[波形与引用实验](examples/rhythm-backlinks.html)能区分两段合成打击声，重开后能查直接引用和间接联想。复杂歌曲仍待验证。 |

### 七条查询的原始对照

表中只显示灵感 ID 尾号。对照组按中文词切分，去掉部分通用词，任一词匹配就进入候选。只检查候选里是否出现目标，不评估排序。样例少且经过设计，不外推真实成功率。

| 问法 | 目标 | 原型 | 简单分词 |
|---|---|---|---|
| 帮我找一段有节奏感的声音 | 001 | 无 | 无 |
| 听起来像雨点的歌 | 002 | 无 | 002、003 |
| 给夜路打拍子 | 003 | 003 | 003 |
| 窗边有关的句子 | 004 | 无 | 无 |
| 回家的路的画面 | 005 | 无 | 005、006、007 |
| 有移动感的静止画面 | 006 | 无 | 006、007 |
| 蓝紫色的夜景 | 007 | 无 | 无 |
