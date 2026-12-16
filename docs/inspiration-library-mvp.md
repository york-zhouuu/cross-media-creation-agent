# 灵感库首版怎样跑通

2026 年 12 月 16 日 · 产品与研发讨论稿

依据为 [PR #2](https://github.com/york-zhouuu/cross-media-creation-agent/pull/2) 的 [78bd6fa](https://github.com/york-zhouuu/cross-media-creation-agent/commit/78bd6fa8e5204508aafb457c89e67e0e15e016e1)、[产品架构图](inspiration-library-architecture.pdf) 和 [创意研究](creative-associations-research.md)。下文分开记录现有实现、隔离实验和建议建设的能力。

**建议先用同一浏览器中的网页原型，做通“一张图、一段声音、一次亲手改动、一次再次使用”。** 孩子可以没有主题。选中素材就按 ID 打开，留一件换另一件。能从旧画找回原片段，再从原片段带出新画，才算完成第一轮验证。

## 先看孩子能不能做出第二张画

1. **收下两件素材。** 从相册选图，导入一段本地声音，试听并圈出喜欢的部分。原件、选段和点评保存在同一浏览器。入库后立即可见，标签可以稍后补。
2. **让素材相遇。** 从一件素材开始，手选或随机遇见另一件。白板先提供两个可替换的位置。孩子可以直接动手，卡住时再请求提示。
3. **把特质用进画里。** 从图中取色。声音可按选段内的明显声响生成一排可调整的间距。依据不足时，保留试听和手动选疏密。建议要说明用的是声音分析、个人听感还是手动设置。
4. **保留孩子的改动。** 孩子移动最后一盏灯、改变颜色或改用另一种排列。保存画稿时同时记录实际采用的参数、原件 ID、版本和片段。可选地把“灯也在赶车”另存为新想法。图片导出和可编辑画稿分开验收。
5. **从旧作品继续。** 关闭重开，从路灯回听原选段，从声音反查画稿和当时搭配的照片。固定照片换一段声音，另存第二张画。再开第一张，灯的位置、引用和原选段都不变。

## PR #2 哪些可以沿用

| 能力 | 现有依据 | 第一版处理 |
|---|---|---|
| 文件与存储 | [图片和音频导入](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L747-L810)、[IndexedDB 读写](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L9-L82) 已能保存原件、ID、选段和画稿 | **复用。** 把图片和音频作为首批真实入口。保留其余入口，不用七个入口全部完成来判断创作是否可行。 |
| 原件取用 | [从灵感找候选](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L104-L119) 会把标题与标签拼成新查询。[详情音频](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L493-L510) 使用整段地址 | **修正。** 已知 ID 直接读记录。详情、画稿引用、预览共用按起止点回放的能力。读取失败要指出缺失的原件。 |
| 找新的搭配 | [生成标签](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L27-L42) 和 [文本匹配](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L408-L423) 能支持字面查询 | **保留基础搜索，另建发现路径。** 先做浏览、随机换一件、找曾经一起用过的素材。语义检索单独验收。 |
| 创作特质 | [图片取色](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L167-L186) 可复用。[声音建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L142-L156) 以总时长计算等距排列 | **重做声音转换。** 让选段决定输入，保留声响位置或孩子自己选的节奏。换搭配时可以重新观察原件。只有外链时按听感提示。 |
| 画布与保存 | [接受建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L226-L231)、[画布初始化](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L236-L264)、[绘制和保存](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/prototype/app.js#L302-L347) 有现成代码 | **修正。** 先显示再量画布。统一笔触点格式，实际使用的元素绑定来源。事务完成再提示成功，失败时保留当前画面。 |
| 双向链接与复用 | 画稿已有起始 ID 和已接受建议。独立的 [关联白板](inspiration-library-architecture.html) 演示了反查、手动联系和二次创作 | **新增。** 保存时只写正向引用，从引用反查素材被用在哪。先从画稿列表计算，历史变大再建索引。试摆、推荐与手动连线都不计入作品使用。 |
| 端与服务 | [Flutter 画稿](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/app/lib/screens/draft_screen.dart) 可请求建议，进入[画布](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/app/lib/screens/canvas_screen.dart)时未传入画稿。后端有[记录与画稿接口](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/backend/src/index.js)和[规则建议](https://github.com/york-zhouuu/cross-media-creation-agent/blob/78bd6fa8e5204508aafb457c89e67e0e15e016e1/backend/src/ai/rules.js) | **首轮只走 Web。** 现有后端可作为以后跨端同步的起点。手机采集、电脑创作若成为首版硬要求，就应前置共享存储、文件访问和同步验收。Flutter 与后端本轮只读代码。 |

## 实测揭示的三个阻断点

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

## 素材关系怎样进入同一份数据

- **素材记录**保存原件、版本、出处、片段和点评。入库标签记录依据。能够独立核实的特征可按版本复用。
- **本次探索**记录当前选中的素材、搭配、观察角度和临时建议。“快迟到了”让人留意灯的间距，换成“舍不得离开”可能让人留意最后一盏。临时解读不覆盖原标签。
- **作品引用**由采用动作产生。画稿中保留元素或元素组、所用来源及版本、片段、用途、生成依据和实际参数。删除某个元素后若没有其他元素再使用该来源，保存时同步移除该条作品引用。已知 ID 的重开路径不依赖重新检索。
- **孩子收藏的联想**单独分配 ID，保留原话和多条来源。草稿直接引用过鼓点，和只引用过“灯也在赶车”的草稿，分别显示为直接使用和间接启发。两件素材共同出现在同一记录时，可据此找回旧搭配。用[Obsidian 关联样例](examples/obsidian-links.zip)可核对结构。
- **手写联系**作为独立关系保存。**系统推荐**只作为候选。两者是否被采纳，以画稿或新灵感的实际引用为准。

## 按什么顺序验收

| 顺序 | 先交付的行为 | 对照验证 |
|---|---|---|
| 1. 选到还能取回 | 两个文件可导入、预览、定位和按 ID 重开 | 改点评后 ID 不变，原片段不丢。没有标签也能开始。 |
| 2. 两件素材进入一幅画 | 图供颜色，声音供间距，孩子能亲手改动并保存 | 等长反向节奏应该给出不同排列。手动模式标出依据。重开画稿与导出图像核对改动。 |
| 3. 一次创作能带来下一次 | 从作品找原片段，从原件找作品，保留一个来源换另一个 | 只预览过的素材不会多出作品引用。第二张画保留新搭配，第一张不变。 |
| 4. 交给孩子试玩 | 同一批个人素材分别试自由并置、主题查找、按需提示 | 记录孩子在提示前后提出的联系、实际改变过什么、有没有主动复用。先用一次试玩定位障碍。 |

**暂缓的范围**包括全库两两关系预计算、复杂音乐自动分析、全局图谱、跨端同步和全自动生成作品。只有当首轮观察到“知道要找什么却总找不到”时，才把语义召回作为下一项主要投入。若主要问题是“不知道怎么用”，优先改善可操作的预览和孩子的改法。
