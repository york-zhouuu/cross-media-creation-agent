# 通感 P1.2 第二批、P1.3 与 P1.4 联合验收

2026 年 12 月 17 日 · [路线图](inspiration-library-mvp.md) · [启动和复跑](../experiments/beat-picker/capture/README.md)

**同一个灵感库已经能保存 QQ 音乐标记、图片局部和文字摘录。** 关闭发起收藏的 Codex 会话后，可以通过长期标识回到对应位置。另一次混合测试里，图片、自写文字、公众号摘录和 PDF 共用一句点评“同一场雨”。重开后按这句话查到四条记录，逐条打开，原话都还在，旧会话的临时请求均被拒绝。

当前使用真实 Codex App Server 调用 MCP 工具，操作页通过本机 MCP Apps 宿主在无头 Chrome 中运行。还没有验证 Codex 桌面原生消息卡片、模型是否能在自由对话中自动选对工具、实体相机与麦克风的现场表现。手机采集与跨设备取用排在 P1.5。

## 三批功能的实际表现

| 入口 | 验收动作和结果 | 边界 |
| --- | --- | --- |
| [P1.2 第二批 · QQ 音乐](../openspec/changes/capture-qq-music-links/proposal.md) | 真实曲目链接标记 0:38 后，重开可看到链接、38000 毫秒和点评。选本地 WAV、试听、确认后新建对应的 3000 毫秒标记，两侧能互相回查。取消与错误校准不写入 | 实际请求只得到通用站点标题，显示“暂时无法核实”，只有明确勾选才保留。用样例 WAV 模拟校准，未证明与外部歌曲相同 |
| [P1.3 · 图片和截图](../openspec/changes/capture-image-regions/proposal.md) | 截图圈两处，点评指向第二区域。切换到窄窗口、新会话打开后仍突出第二区域，保留出处、地点和视频时间。可只存整张 | 用归一化矩形保存位置，不裁剪原件。图片支持 PNG、JPEG、WebP |
| [P1.3 · 拍照说一句](../openspec/changes/capture-image-regions/specs/image-region-capture/spec.md) | 快门后摄像轨结束，音轨仍在继续。模拟中断后补录，最终一次回归中快门在 1463 毫秒，录音全长 3300 毫秒。语音可回听。重录清除旧时刻，取消不入库 | Chrome 虚拟摄像头和[雷雨录音](../examples/open-sounds/README.md)作为虚拟麦克风输入。分别模拟拒绝摄像头、拒绝麦克风和音轨中断 |
| [P1.4 · 自写和公众号](../openspec/changes/capture-text-excerpts/proposal.md) | 一句话可直接写入，重试保留同一 ID。文章中划出两处，按原文和个人点评各自查回对应记录。跨越表情符号时也能核对字符位置 | 公众号保留链接和用户粘贴的内容。测试用示例地址，未访问私有文章 |
| [P1.4 · PDF](../openspec/changes/capture-text-excerpts/specs/text-source-excerpts/spec.md) | 第一页划选文字，第三页图形手录一句，重开定位第三页，第一条仍指回第一页。取回完整 PDF 后逐字节一致，拒绝越界和原文不符 | 本机 Poppler 渲染原页，从提取文本划选。扫描页手录会单独注明，未做 OCR |

QQ 音乐在线样例取自[腾讯音乐给出的曲目链接示例](https://github.com/tencentmusic/qqmusic-skills/blob/main/qqmusic/SKILL.md)。核对了[单曲页](https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV)和分享跳转。标题只有“QQ音乐”，因此不标为已验证。可用、明确失效、异常跳转和原标记保留另用受控响应验证。链接检查没有获取音轨。

## 测试如何复核

| 测试 | 结果 |
| --- | --- |
| [三批新增操作页与工具](../experiments/beat-picker/capture/capture.test.mjs) | 8 项通过，再单独补跑 1 项混合检索通过 |
| [本地音频、拾音和会话](../experiments/beat-picker/sound/) | 7 项通过 |
| [旧选段实验](../experiments/beat-picker/tests/) | 5 项通过 |
| [Python 测试](../tests/) | 45 项通过，包含[新增 6 项](../tests/test_capture.py)及原有记录、迁移、节奏和声音回归 |
| OpenSpec 严格校验 | 7 个变更通过，另计 |

合计 66 项自动化测试。测试库与个人库隔离。测试期间修复了试听未开始就能确认、宿主拦截本机图片预览的问题。原先临时生成的 PDF 缺少文字层，改用两页文字和一页图形的固定样本，分别覆盖划选和手录。

## 仍需单独验收

[联合清单 3.4](../openspec/changes/add-inspiration-records-and-sound-capture/tasks.md)继续保留。由本人主动使用真实设备，完成录音、快门前后说话与回听。再用真实的 QQ 音乐分享链接和获准使用的对应版本核对时间点。后续跨设备验证需检查同一标记在手机与电脑上的位置和版本是否一致。
