# P2 · 在通感里查看特质、换搭配和保留新想法

2026 年 12 月 18 日 · [提案](../openspec/changes/produce-inspiration-traits/proposal.md) · [数据设计](../openspec/changes/produce-inspiration-traits/design.md) · [验收记录](../openspec/changes/produce-inspiration-traits/result.md)

**孩子说“找那张有移动感的照片”，通感可以从“窗上的光往后跑”找到原位置。** 再选一段鼓点，孩子可以只听和看，也可以请 Codex 从疏密、变化或反差给一点提示。明确说要收下，才会在个人收藏里多出一条可再次组合的想法。

## 可以在 Codex 里试什么

| 对 Codex 说 | 应看到的结果 |
| --- | --- |
| 找出有移动感的照片。你从哪里看出来的？ | 显示匹配的原图或圈选、实际原句和提炼方法。区分个人表达与系统概括 |
| 我觉得它在等人，别再说它孤独了 | 更新这份素材上这条解释的使用状态。以后优先显示孩子的解释，查看历史可见原判断 |
| 给我看这张图和那段鼓点，先别提示 | 可以直接并置。没有共同标签或尚未分析也允许继续 |
| 保留照片，把鼓点换成另一段，看看间隔有什么区别 | 核对新的音频选段，保留可核实的图像细节。原组合不会写回照片 |
| 帮我记下“最后一盏灯没赶上车” | 生成一条独立表达，记录孩子的原话和这次使用的多个来源版本。重开后可继续组合 |

## 从哪里开始

沿用[已有桌面服务](../experiments/beat-picker/sound/README.md)和[手机接收程序](../mobile/README.md)。新工具需要重新启动原 MCP 进程。库目录要与原来的 TONGGAN_LIBRARY 相同。联调使用单独目录。本次在 Python 3.14、Node.js 26 环境验证，图片取色依赖本机 FFmpeg，PDF 仍依赖 Poppler。

在仓库根目录运行。全新检出先在 experiments/beat-picker 下执行 `npm ci` 和 `npm run build`。以下例子新建临时库，避免把演示内容放进私人收藏。

```sh
export PYTHON_BIN="$(command -v python3)"
export TONGGAN_LIBRARY="$(mktemp -d)"
codex -c "mcp_servers.tonggan_sound.command=\"$(command -v node)\"" \
  -c "mcp_servers.tonggan_sound.args=[\"$PWD/experiments/beat-picker/sound/server.mjs\",\"$TONGGAN_LIBRARY\",\"$PYTHON_BIN\"]"
```

- 正式入库时在同一事务中登记待分析版本。MCP 进程用独立数据库连接运行后台任务。手机电脑接收端执行 `watch` 时在接收轮次结束后另起本地处理进程。只执行 `sync` 时保留队列，可由下次启动的 MCP 处理。
- 只处理现有队列可运行 `python3 -m tonggan.traits "$TONGGAN_LIBRARY"`。加 `--backfill` 补算旧库并重试失败或不可用的输入，加 `--watch` 持续处理。单个对象可以直接按版本重算。任务中断后，过期的处理锁可以重新领取。
- 停用时停止独立处理进程，在相关进程启动环境设置 `TONGGAN_TRAITS=0` 后重启。原件、历史表达、独立收藏和原文查询继续可用。只停用不会删除旧特质和反馈。恢复后按需补算遗漏的版本。
- 现有库第一次启用会增加 SQLite 表。建议先做一致性备份。仅补算提取结果，不覆盖历史原件、标签作者或孩子的原话。

## 哪些结果能复用

| 能力 | 当前实现 | 边界 |
| --- | --- | --- |
| 声音 | 复用 P0 的离散声响起点与间隔计算，按选段起点计毫秒。可给出相对排列位置 | 适合短 PCM WAV 中清楚分开的声响。连续声音、静音和仅有链接时不猜节奏。手动模式明确标明来源 |
| 图像 | 整图和区域分别采样。按颜色分组统计代表色和占比，按需计算暗部占比和横向亮区间距 | 色彩取自可见样本，所示为主要色组。亮区来自亮度投影，不能证明检测到了路灯或运动 |
| 文字 | 使用本地可核对的规则识别动作、物体、比喻和重复词，支持开放描述。仅分析已保存文字或摘录 | 中文规则覆盖有限。关键词和特质匹配还未提供 P3 的语义排序 |
| 解释与联想 | 内置问题模板支持相似、反差、结构迁移和想象。Codex 可带入当前对话的提议。临时条目只属于当前工具会话 | 没有全库组合预计算。会话退出、替换搭配或到期后旧句柄不可用。不会写入 Ardot |
| 个人反馈 | 以具体对象版本和规范化判断文字记录修改、否定、补充及争议。改写和保留提议分别署名 | 相同文字重算时能沿用反馈。尚不判断所有同义改写是不是同一条判断 |

## 工具怎么交接

以下输入中 target 指原件、范围或表达的 `{id, version}`。trait 指特质或本次候选的 `{id, version}`，二者不能互换。

| 工具 | 主要输入 | 主要结果 |
| --- | --- | --- |
| `search_capture` | query | 原文字面命中和可检索特质，返回目标、依据与来源 |
| `read_traits`、`trace_trait` | target 和可选 history，或 trait | 对象的生产状态和有效线索，或指定版本的证据、反馈、上游依据 |
| `produce_traits` | target、task | base 重新提取，suggest 登记临时判断，interpret 或 transcribe 调用明确获准的本地处理方式 |
| `respond_trait` | operation、trait、action、可选 text | 修正、否定、补充、认同或质疑，返回处理依据 |
| `observe_source` | target 或 temporary、可选 intent、region、manual | 这次观察问题与可用预览参数。临时声音不写入库 |
| `mix_sources` | targets、style、可选 intent、previous、locked、suggestion | 本次 mix_id、各自贡献、可选提示。默认 together |
| `keep_association`、`close_mix` | mix_id，收藏时还需明确确认和 operation | 新表达及收藏标识，或终止临时搭配 |

## 模型与转写

默认不配置模型，不向外发送原始素材。普通入库、查找和并置不会启动模型程序。使用本机受信任的程序时，可以由宿主配置 `TONGGAN_LOCAL_TRAIT_PROVIDER` 为可执行文件绝对路径。该程序出网与否由部署方负责，路径不从工具请求接收。要将任务限定为离线处理，请只配置已核对的本机程序。

仅在用户明确授权后，将选定的文本片段或一条口述交给处理器。标准输入是 UTF-8 JSON，对应 `{"task":"interpret","text":"所选原文"}` 或 `{"task":"transcribe","wav_base64":"…"}`。标准输出包含 `text` 和 `version`。转写结果保留机器来源，提炼结果指回转写版本。解读先留在当前会话，未经确认不作为孩子的说法。处理失败或被拒绝时保留原始输入，仍可按权限回听。

本次测试用受控返回验证授权、来源、失败回退和纠错流程。尚未接入真实识别模型，也没有检验真人口述识别率或创意建议质量。
