# P4 影响分析 · 从已选的素材到设计稿上的副本

[提案](proposal.md) · [概要设计](design.md) · [接口与恢复](detailed-design.md) · [验收矩阵](acceptance.md)

## 从哪里发现问题

基线 `main@149f122`，本轮只改提案和协作入口。孩子已能在对话里从“移动感”找回窗框，听鼓点甲、换乙，再回到甲。现在说“拿这块黄，照这几下排我的星”时，两边各有一段可以工作的能力，中间还没有从实际选择生成作品预览、按同一份预览写入并核实的通路。

沿用[总项目 A2、A3、A4](../add-cross-media-creation-prototype/detailed-design.md)、[中间件](../add-cross-media-creation-prototype/specs/creative-middleware/spec.md)、[画稿](../add-cross-media-creation-prototype/specs/drawing-workspace/spec.md)和[阶段路线](../../../docs/inspiration-library-mvp.md)。P3 明确排除了转换与作品预览，P0 仅是验证，P4 需要自己的交付组。仓库目前没有已归档的 `openspec/specs` 条款。本变更用四份新增能力规格细化在途承诺，不重建旧流程，不替上游打勾。

## 追到第一次使用

| 用途与现行条款 | 真实提供方、数据与时机 | 当前限制和 P4 的第一位使用者 |
| --- | --- | --- |
| C1 · [P1 记录与声音](../add-inspiration-records-and-sound-capture/detailed-design.md)、[M3](../pair-mobile-capture-relay/detailed-design.md) | [Library](../../../tonggan/records.py) 按归属保存原件、范围、表达、版本。手机提交到同一电脑库后才可见。[SoundSession](../../../tonggan/sound.py) 另有临时 use 选段 | 不能用标题或最近一次选择补位。C1 区分持久引用、会话选段和离线清单，C2 按范围取值 |
| C1 · [P3 D0/D4](../discover-and-recall-inspirations/specs/inspiration-discovery-session/spec.md) | [会话](../../../tonggan/discovery/session.py)按当前页句柄选择，[Selection](../../../tonggan/discovery/use.py)持有权限和依据。跨页、换项和过期会让旧票失效 | `handoff` 是有序摘要，缺原始读数和完整内部依赖。C1 须在凭据有效时由同进程接入。跨页加一句话须分次明确加入，不把上一页句柄混进下一次 select |
| C2 · [P2 T3–T5](../produce-inspiration-traits/detailed-design.md) | [观察](../../../tonggan/traits/observe.py)、[声音](../../../tonggan/traits/acoustics.py)、[图像](../../../tonggan/traits/visual.py)提供区间、声响位置、颜色及采样范围。`intent` 非空可能生成问题 | C2 只读有效证据。确需重测才按原授权空意图观察。C3 消费选用的数值，不能由“移动感”标签推算星距，也不能自动读未授权口述 |
| C3 · A2 预览与保留 | [旧清单函数](../../../tonggan/workflow.py) 的 `prepare/describe` 面向 [Store](../../../tonggan/store.py) 和 `library.json`。个人库现在只有 P1/P2 的七张业务表 | C3 补任务、修订和重开的个人库入口。后续 C4 读取同一版参数。旧 `receipt` 接受调用者陈述，不能据此证明真实写稿 |
| C4、C5 · A3 作品交付 | [创意 Skill](../../../.agents/skills/tonggan-create/SKILL.md) 有操作要求。[P0 实测](../verify-ardot-star-rhythm/result.md)验证已知星形、两组各六个副本、位移恢复和第二个连接读回 | 仍缺个人画稿、真实选区、跨进程预览、局部改色、取消与部分成功处理。C4 先读文件和区域，C5 负责一次写入及独立读回 |
| C6 · A4 证据交接 | [旧试验](../add-cross-media-creation-prototype/review.md)和 [P0 回读](../verify-ardot-star-rhythm/evidence/readback.json)只给对照 | C6 给孩子准确的交付状态和可编辑对象，给 P5 可复核的本次操作证据。作品使用登记、反向查询和历史状态由 P5 负责 |

## 实际查证与限制

1. 在空临时目录运行 [P3 演示夹具](../../../tests/discovery_demo.py)，按版本直取、选择、`consume(handoff)`、明确 `measure`，对照同库 P2 的空意图观察。W-box 为 (0.1, 0.25, 0.1, 0.5)，返回可看、取色和回听口述。取到 200 个不透明采样，黄色 `#FFFF00`。C 为可读表达。甲与乙均有播放和节奏能力，选段 [1000,9000) 毫秒。结果详见[数据表](acceptance.md)。这些是上游探针，不涉及 P4 写入。
2. 实测 `handoff` 条目只有 `target,asset,position,capabilities,reasons,purpose,historical`。D4 的测量回包只有 `trait,value,sources` 和空问题。精确试听高亮还需由服务端按 trait 重读 `method/evidence.onsets_ms_in_clip`。甲改为 [3420,9000) 后第一下在片内 580 毫秒，直接从间距累加会提早。P3 进程内的来源钉住逻辑还包括原件、点评、收藏要求和对齐，不能靠前台摘要还原。
   另用 [P3 右框](../../../tests/test_discovery.py)对同一 [P2 测试图](../../../tests/test_traits.py)调用 `colors`。左框黄色 200/200。右框是黄色 120/180 和蓝色 60/180。颜色相同不足以证明取到了原框。另在隔离库按 W-voice 的表达引用直取，返回独立的 `expression` 和 `play` 能力，未直接取得文字授权。

3. [腾讯设计 MCP 核心功能](https://docs.ardot.tencent.com/ardot-mcp/features.html)说明文件权限、编辑状态、复制、显式输出和批次错误处理。选区取决于交互状态，批次可能保留已成功的步骤。P0 记录与当前工具版本可能不同，按连接时的工具清单和读写能力测试。当前设计会话没有可直接调用的 Ardot 工具，目录检索也无匹配项。未连接用户作品，未验证新接口写入、条件写、自动撤销或重开。不能把现有试验或官方说明写成 P4 已验收。

4. 对照[腾讯设计接入 AI Agent](https://docs.ardot.tencent.com/ardot-mcp/ide-integration.html)，云端连接由账号授权，本地连接依赖已打开设计文件的客户端。当前 `codex mcp list` 未列出 Ardot。开发先在获准测试稿对本地与云端分别做能力探针。优先验证本地当前选区，云端按明确节点链接复现。切换连接要重读身份、目标和权限，不自动把本地选择带去云端。

## 变动边界与协作安排

| 必须保持 | 计划新增与接手方 | 对其他入口的影响 |
| --- | --- | --- |
| P3 的搜索、历史、随机、无主动提示、撤权复核 | C1 负责人在 [发现会话](../../../tonggan/discovery/session.py) 旁增加明确交给创作的操作。P3 只提供服务端校验，不接管作品 | 不延长旧票。原 `handoff`、打开、并置、取消和停用路径保持兼容 |
| P2 的口述许可、原文范围、证据版本、独立反馈 | C2 负责取值和用途，C3 负责参数与本地交互，二者用同组夹具分别验证 | 只读不触发生产，主动观察可留下 T4 测量。草图、参数、联想不自动存成标签、收藏或偏好 |
| 先预览、孩子决定、原件保留 | C4 负责人实现目标读取和约束，C5 负责人实现受控写入、回读和恢复。C6 负责编辑差异与 P5 交接 | 不增加第二套画布。旧清单仍独立可用。新表按归属隔离，可停用而保留既有收藏 |
| 真实宿主负责外部调用 | 同一人合流 [MCP 注册](../../../experiments/beat-picker/sound/server.mjs)、[Python 路由](../../../tonggan/sound.py)和 Skill。C1、C2、C3 在契约确定后可与 C4 只读探针并行 | C5 须等预览修订、权限复核、任务存储、只读定位和恢复演练共同通过。单靠模型转述或成功摘要不能开放自动写入 |

[三项产品决定](proposal.md)已确认。C1–C3 承接选择、分步叠加和按需提示，C4–C6 负责明确采用、交给 Ardot 和回读核对。P3 的提示权限只适用于当次求助。接口、数据表与验收样例用于指导实施，尚未上线。真实作品修改需由孩子当次决定，独立于本次设计委托。
