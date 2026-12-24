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

沿用[已有桌面服务](../experiments/beat-picker/sound/README.md)和[手机接收程序](../mobile/README.md)。新工具需要重新启动原 MCP 进程。库目录要与原来的 TONGGAN_LIBRARY 相同。联调使用单独目录。建议 Python 3.11 和 Node.js 24 以上。图片取色依赖本机 FFmpeg，语音安装脚本也提供一份备用程序。PDF 仍依赖 Poppler。

在仓库根目录运行。全新检出先在 experiments/beat-picker 下执行 `npm ci` 和 `npm run build`。以下例子和手机、声音、画面操作页共用演练库。正式收藏请在各终端统一改用自己的目录，已有库保持原路径。

```sh
export PYTHON_BIN="$(command -v python3.11 || command -v python3)"
export TONGGAN_LIBRARY="$HOME/.tonggan/demo"
codex -c "mcp_servers.tonggan_sound.command=\"$(command -v node)\"" \
  -c "mcp_servers.tonggan_sound.args=[\"$PWD/experiments/beat-picker/sound/server.mjs\",\"$TONGGAN_LIBRARY\",\"$PYTHON_BIN\"]"
```

- 正式入库时在同一事务中登记待分析版本。MCP 进程用独立数据库连接运行后台任务。电脑接收端的 `watch` 和 `sync` 都在接收结束后启动本地处理。手机回执先于识别，单次 `sync` 命令等本轮处理结束再退出。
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
| `search_capture` | query，可选 include_full_text | 原文和特质，返回目标、依据与来源。公众号只收摘录时默认在摘录中找，明确搜全文时传 true |
| `read_traits`、`trace_trait` | target 和可选 history，或 trait | 对象的生产状态和有效线索，或指定版本的证据、反馈、上游依据 |
| `produce_traits` | target、task | base 重新提取，suggest 登记临时判断，interpret 或 transcribe 调用明确获准的本地处理方式 |
| `respond_trait` | operation、trait、action、可选 text | 修正、否定、补充、认同或质疑，返回处理依据 |
| `observe_source` | target 或 temporary、可选 intent、region、manual | 这次观察问题与可用预览参数。临时声音不写入库 |
| `mix_sources` | targets、style、可选 intent、previous、locked、suggestion | 本次 mix_id、各自贡献、可选提示。默认 together |
| `keep_association`、`close_mix` | mix_id，收藏时还需明确确认和 operation | 新表达及收藏标识，或终止临时搭配 |

## 拍照说一句

**孩子不需要打字。** 在手机或桌面点“拍照说一句”，看到录音计时后开始说话。说到一半按快门，讲完再停止。可以回听、补录或框选图中想留下的地方。勾选“允许电脑离线转写这段话，用来找回灵感”，点“收下”。保留同一段录音的草稿可以改选。重录或补录后需要重新选择。

1. 手机断网时先存本地，联网后打开页面继续交接。“电脑已收”只表示电脑核实了原件和定位。电脑在入库后独立生成线索。
2. 在同一库重新打开照片或选区，可以回听原声、跳到按快门时刻、查看“电脑转写”和搜索词。处理中可点“查看转写进度”。没有授权时保留原声和补写入口。
3. 例如孩子说“车一开，窗上的光往后跑”。转写里出现“往后跑”时，会产生“方向”维度的“向后”和“变化”维度的“奔跑”“移动感”。“窗上的光”也能单独查找。搜“有移动感的照片”会回到当时圈选的区域。向 Codex 问“为什么找到了这里”，可以看到这三个字在转写里的位置和关联的录音。这里描述的是孩子说到的感觉，不能据此断言照片里真的有物体在运动。
4. 听错了点“纠正转写”。保存后按新句重建线索，旧结果只留在历史里，原声不变。比如改为“灯真的没有在移动”，旧的“移动感”就不再由这段录音命中。没有安装模型或没听清时可以先补写文字，或在安装后点“重试离线转写”。
5. 目前支持部分照片问法和词语改写。“速度感”会同时查“移动感”。“下午5点”可按“17:00”搜，这是说话时提到的时间，与拍摄时间分开。复杂问句仍可先用原词查找。

### 在电脑上安装一次

在仓库根目录执行。已验证 macOS Apple Silicon、Python 3.11。首次安装联网下载 Python 依赖及约 160 MiB 的 [SenseVoice 量化模型](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2)，核对包摘要后仅取模型、词表、许可说明和普通话样例。模型及隔离环境保存在本项目的 `.tonggan/`，不进 Git。样例校验会打印识别结果。转写过程中不下载模型。

```sh
python3.11 scripts/setup-voice.py
```

已有原版压缩包时可加 `--archive /path/to/model.tar.bz2`。手机接收程序和桌面服务要从装好模型的同一份项目运行。新电脑或新检出需要重新安装。如果只想保存原声，可以跳过安装。只有录音的旧记录不会因安装、检索或补算而自动获得许可。

### 授权、处理和故障恢复

- 每段授权写在口述记录中。后台只调用内置离线处理器，通过标准输入传这一段 WAV，在独立进程内执行。图像、地点、相邻录音均不传入。识别目标是普通话。模型输出可能出现同音字错误，特别是远距离、童声和展厅噪声。需要核实的内容先听原声。
- 在 Codex 中按 `open_capture` 返回的 `notes` 取口述的 ID 和版本。用 `read_traits` 查状态与线索，`trace_trait` 追溯转写。若要改听错的词，`respond_trait` 的 `correct` 指向转写特质本身。若只想否定“移动感”，就指向该标签。未授权的老录音可以在本人明确同意后单次调用 `produce_traits`，指定口述目标、`task=transcribe` 和 `authorized=true`。
- 没有自定义配置时，手动转写也走内置模型。若宿主设置了 `TONGGAN_LOCAL_TRAIT_PROVIDER` 的绝对路径，只有明确授权的手动转写或解读才会用它。请先核对该程序如何使用数据、是否出网。采集页勾选的离线授权不会传给这个程序。
- 自定义处理器从标准输入读取 `{"task":"interpret","text":"所选原文"}` 或 `{"task":"transcribe","wav_base64":"…"}`，向标准输出返回包含 `text` 和 `version` 的 JSON。只有转写进入长期索引。临时解读需经单独确认才能保留。

### 复跑语音演示

先按上面的说明安装模型、构建桌面项目，并按[手机联调说明](../mobile/README.md)配置 Playwright 和 Chrome。以下命令从仓库根目录运行。测试用模型自带的普通话样例，经浏览器虚拟麦克风进入真实录音流程，使用临时库。没有安装样例时语音端到端用例标为跳过，不能据此判断语音已通过。

```sh
(cd experiments/beat-picker && npm run test:p1)
(cd mobile && npm test)
"$PYTHON_BIN" -m unittest discover -s tests -v
```
