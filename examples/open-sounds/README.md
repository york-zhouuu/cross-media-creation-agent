# 两段可复用的实录声音

2026 年 12 月 17 日核对。两段都可以离线使用，测试不会调用电脑的实物麦克风。

| 文件 | 来源、作者与授权 | 在 P1.2 中的用途 |
| --- | --- | --- |
| [手鼓](djembe.wav) | RutgerMuller 于 2016 年录制的 [Ceramic Djembe](https://commons.wikimedia.org/wiki/File:Ceramic_Djembe.wav)，[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | 原始双声道 96 kHz、16 位 PCM WAV，验证本地文件导入、毫秒定位与原件恢复 |
| [雷雨](rain.wav) | Caesar 于 2006 年录制的 [Rain and thunder](https://commons.wikimedia.org/wiki/File:Rain_and_thunder.ogg)，作者声明放入公有领域 | 由 Ogg Vorbis 转为 48 kHz 单声道 16 位 PCM WAV，作为浏览器虚拟麦克风的声音来源 |

## 核对原文件

两份下载的 SHA-1 均与 Wikimedia Commons 文件页的校验值一致。手鼓原文件为 `f4742b9a732408ac953de6e51a6a148709a768c8`，雷雨原文件为 `5cee3290a09118a6d2fcdcbaa17f451f9ec09499`。

雷雨的转换命令为 `ffmpeg -i Rain_and_thunder.ogg -ar 48000 -ac 1 -c:a pcm_s16le rain.wav`。此转换仅用于准备测试素材，插件首批仍按 WAV 验收。
