## Why

孩子在 Codex 里圈出鼓点甲的 3.42–9.00 秒，第二天还能听到这一段吗？[P1.1](../add-inspiration-records-and-sound-capture/p1-1-result.md)已验证从本地库读取。现有选段实验只留下最近一次结果，页面的确认还没写进长期库。

## What Changes

- 在 Codex 直接收藏明确交付的整份音频。想挑几秒、再选一段或录音时再打开操作页。
- 区分“收藏选段”和“用这一段”。前者返回可跨会话取回的标识，后者只在当前请求有效。允许给明确的对象追加文字或口述。
- 从新的 Codex 会话先查收藏，再按原标识和版本打开、试听。用两个交错会话验证没有串用。真实录音和模拟输入分别留证。

## Capabilities

### New Capabilities

- `codex-sound-session` — 规定 Codex、选段页和本地库怎样交接、再次打开及核实保存结果。沿用[声音收藏规格](../add-inspiration-records-and-sound-capture/specs/sound-capture/spec.md)第一批的 18 个场景。

### Modified Capabilities

无已归档规格需要修改。

## Impact

复用[选段实验](../../../experiments/beat-picker/README.md)和[P1.1 存储](../../../tonggan/records.py)，更新项目 Skill 与本机验证说明。对应[联合清单](../add-inspiration-records-and-sound-capture/tasks.md)的 2.1–3.4。QQ 音乐独立留给第二批，本次不写入 Ardot。
