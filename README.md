# 练琴助手 · 第一步:弹琴声音 → MIDI

这是整条评分管线最该先验证的一段:**干信号转写 + 结构化音符事件**。这段跑通,后面的对齐(DTW)和三维评分(音准/节奏/技巧)才有地基。

底层用的是 Spotify 开源的 [Basic Pitch](https://github.com/spotify/basic-pitch)(MIT 许可,本地跑,不联网)。它输出带 pitch bend 的 MIDI——也就是说推弦、滑音、颤音的弯音信息会被保留下来,这正是你后面做"技巧评分"要用的原料。

---

## 已验证

我在沙箱里用一段合成的吉他单音 riff(真值:E3 G3 A3 B3 D4 E4 D4 B3 A3 G3 E3)跑了一遍:
- 不过滤:识别 16 个音,11 个是正确旋律线,5 个是高八度泛音鬼影(力度都 <0.45)。
- 加 `--min-velocity 0.5`:**精确剩下 11 个音,音高和时长全部对上**。

合成信号的泛音比真琴更杂,所以你用 THR10 直连录的干信号只会更干净。`test_guitar_riff.*` 就是这次的样例输出,可以直接打开看。

---

## 在你的 Mac 上跑

### 1. 装依赖(一次性)—— 用 Miniforge / conda

> **⚠️ 不要用 Homebrew 的 Python 建 venv。** 在 macOS 26 上 Homebrew 的 python@3.11 有个未修的 bug(`pyexpat` 链接到旧版系统 libexpat,符号 `_XML_SetAllocTrackerActivationThreshold` 找不到),导致 pip 装不上。系统默认 `python3` 又是 3.14(basic-pitch 不支持)。最省心的办法是用 Miniforge,它自带完整自包含的 Python + pip,绕过所有这些问题。

```bash
# 装 Miniforge(已有 Homebrew 的话)
brew install miniforge
conda init zsh
# 关掉终端重开一个窗口(让 conda 生效)

# 建一个 3.11 环境并装依赖
conda create -y -n piano python=3.11
conda activate piano
pip install "numpy<2" basic-pitch scipy matplotlib
```

没有 Homebrew 就去 https://conda-forge.org/download/ 下 Miniforge 的 macOS (Apple Silicon) 安装包,装完同样 `conda init zsh` 再重开终端。

以后每次练琴前,只要先 `conda activate piano` 即可。

> 注意 `numpy<2`:Basic Pitch 的推理后端目前和 numpy 2.x 不兼容,装错会报 `_ARRAY_API not found`。

<details>
<summary>(可选)为什么不用 venv?</summary>

我们先后踩了三个坑:系统 `python3` 是 3.14(basic-pitch 不支持)→ 换 Homebrew python@3.11 → 它的 ensurepip / pyexpat 在 macOS 26 上是坏的(Homebrew 已知 bug,见 issue #277330)。conda 环境自带 libexpat 和 pip,完全不依赖系统库,所以这条路最稳。
</details>

### 2. 录一段(THR10 直连,推荐)

THR10 用 USB 线接 Mac,它会作为声卡输出**干净的 DI 信号**——比房间麦克风准一个量级,还能戴耳机不出声练(顺手解决夜里噪音)。

- 用任意录音软件(QuickTime / GarageBand / Audacity 都行),输入选 "Yamaha THR"。
- 先录**单音**线条(solo、riff、音阶),别录和弦——单音转写最准。
- 几秒到十几秒就够验证。导出成 `.wav`(或 mp3/m4a)。

### 3. 转写

```bash
python transcribe.py 你的录音.wav --instrument guitar
```

如果高八度有泛音鬼影,加力度过滤:

```bash
python transcribe.py 你的录音.wav --instrument guitar --min-velocity 0.5
```

贝斯就把 `--instrument guitar` 换成 `--instrument bass`(自动切到低音域窗口)。

### 4. 看结果

每次会生成三个文件(和输入同目录):

| 文件 | 是什么 | 用途 |
|---|---|---|
| `<名字>.mid` | 标准 MIDI,带 pitch bend(原始全量输出) | 导进 DAW / Guitar Pro 回放核对 |
| `<名字>_notes.csv` | 每个音的 起始/结束/时长/音高/音名/力度 | **下游对齐和评分的标准输入** |
| `<名字>_pianoroll.png` | 钢琴卷帘图 | 肉眼一眼看转写对不对 |

---

## 可调参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--instrument` | guitar | `guitar`(70–1400Hz)或 `bass`(38–520Hz)音域窗口 |
| `--onset` | 0.5 | 0–1,越高越不容易把噪音当成新起音 |
| `--frame` | 0.3 | 0–1,越高音越短越干净 |
| `--min-note-ms` | 80 | 最短音符时长(毫秒),滤掉太短的误判 |
| `--min-velocity` | 0(关) | 力度阈值,脏信号滤泛音鬼影可试 0.5 |

`python transcribe.py --help` 看完整说明。

---

## 这一步在整张图里的位置

```
[参考谱轨]  数字TAB → 技巧标注(b/h/p/~//)
                                    \
                                     >── DTW对齐 ──→ 三维评分(音准/节奏/技巧)
                                    /
[弹奏轨]  THR10直连 →【★你现在在这★ Basic Pitch 转写】→ 音符事件(notes.csv)
```

`notes.csv` 就是右轨的产物。下一步是把它和参考谱的音符序列做 **DTW 对齐**——这样你弹快弹慢都能对上,再逐音算音准/节奏偏差。

---

## 已知边界(给下一步留的口子)

- **复音/和弦**会明显变差。MVP 阶段坚持单音线条,和弦留到后续版本。
- **MIDI 文件是未过滤的全量输出**(保留 pitch bend);`--min-velocity` 只作用于 CSV 和图。下游评分以 CSV 为准。
- **贝斯**这种纯单音线条,后面想更精的基频曲线(为技巧检测做准备),可以再叠一个 CREPE/pYIN——但那是技巧评分阶段的事,这一步不需要。
