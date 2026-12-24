# 通感声音收藏 · P1.2 第一批

从 Codex 选一段声音，试听后点“收藏选段”，再点“在新 Codex 会话取回”。宿主会结束发起收藏的 Codex App Server 进程，启动新的临时会话，按收藏 ID、版本和选段范围核对后再加载声音。[验收记录](../../../openspec/changes/connect-codex-sound-picker/result.md)列出实测场景与限制。

## 先试一段手鼓

在仓库根目录运行。要求本机有 Codex CLI、Node.js 24 以上和 Python 3.11 以上。已有依赖时可跳过 `npm ci`。

```sh
cd experiments/beat-picker
npm ci
npm run build
export PYTHON_BIN="$(command -v python3.11 || command -v python3)"
export TONGGAN_LIBRARY="$HOME/.tonggan/demo"
TONGGAN_FILE="$PWD/../../examples/open-sounds/djembe.wav" npm run sound
```

用 Codex 内置浏览器或本机浏览器打开终端输出的完整地址。链接仅用于这次本机宿主。不要对外转发。退出用 Ctrl+C，收藏仍在指定的 SQLite 库中。个人库与演练库应分别指定。

| 目的 | 在同一终端启动 |
| --- | --- |
| 选择本地文件或启动录音 | `npm run sound` |
| 复现鼓点甲 3.42–9.00 秒 | `TONGGAN_TARGET=beat-a npm run sound` |
| 临时使用鼓点乙 | `TONGGAN_TARGET=beat-b TONGGAN_INTENT=create npm run sound` |
| 给已有片段补一句 | `TONGGAN_TARGET='{"id":"替换为片段 ID","version":1}' TONGGAN_INTENT=comment npm run sound` |
| 按标识回听 | 将上行操作改为 `TONGGAN_INTENT=listen` |

支持 8 MiB 以内、单声道或双声道、16 位 PCM WAV。浏览器能解码的 MP3、M4A 限 8 MiB 和 170 秒，本机转为 24 kHz 单声道 WAV 副本后试听和收藏。原压缩文件仍在设备上，收藏位置以试听副本为准。单次录音最长两分钟，停止后在浏览器转为 24 kHz 单声道 WAV，回听并确认才会保存。口述单独关联指定目标。开启录音需要浏览器允许麦克风。新声音和口述不会在页面加载时申请权限。

## 在 Codex 会话中使用

[项目 Skill](../../../.agents/skills/tonggan-create/SKILL.md)说明什么时候打开页面。若需要单独启动带工具的 Codex CLI，以下命令将工具只挂在本次进程。先沿用上面的目录和变量。

```sh
codex -c "mcp_servers.tonggan_sound.command=\"$(command -v node)\"" \
  -c "mcp_servers.tonggan_sound.args=[\"$PWD/sound/server.mjs\",\"$TONGGAN_LIBRARY\",\"$PYTHON_BIN\"]"
```

向 Codex 提出“用通感查我收藏的声音片段，列出起止时间和原话”。可以通过 `read_library` 的 favorites 视图查 span，再用 record、expressions 或 spans。精确选段调用 `open_sound`。若客户端没有呈现 MCP Apps 组件，用上面的本机宿主打开。宿主启动自己的 Codex 会话，两种入口使用同一指定库即可共享长期收藏。每个页面的临时选择只属于发起它的会话，30 分钟后失效。保存结果以 `read_sound_result` 为准。

启动 `server.mjs` 时依次传入库目录、Python 路径、可选的预授权 WAV 路径。最后一项对应 provided。页面选文件时通过用户选择器交付音频，模型工具没有任意读文件路径的参数。操作页从 `sound_audio` 的返回元数据加载音频，普通库查询只返回记录信息。旧实验的 `selection.json` 不参与。

## 复跑测试

压缩格式用例用 FFmpeg 转换仓库的雨声样例。可用系统 FFmpeg 或[安装脚本](../../../docs/p2-traits.md#在电脑上安装一次)提供的版本。

```sh
# 在 experiments/beat-picker 下。若 playwright 模块和 Chrome 不在默认位置，指定本机路径
export PLAYWRIGHT_PATH=/path/to/node_modules/playwright
export BROWSER_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
npm run test:sound
TEST_CODEX=1 npm test
cd ../..
TEST_CODEX=1 python3 -m unittest discover -s tests -v
OPENSPEC_TELEMETRY=0 openspec validate --all --strict --no-interactive
```

新测试创建独立临时目录、无头浏览器和临时 MCP 配置。旧实验的 Codex 回归需要已注册的 `tonggan_music`。录音测试用 [公开实录](../../../examples/open-sounds/README.md)喂给浏览器虚拟设备。测试覆盖录音功能和目标关联，仍需在实物设备上确认现场拾音、系统权限和真人口述听感。
