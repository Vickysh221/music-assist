#!/usr/bin/env python3
"""
练琴助手 · 第一步:把弹琴的声音识别成 MIDI
--------------------------------------------------
用 Spotify 开源的 Basic Pitch 把一段(单音)吉他/贝斯录音转写成:
  1. <名字>.mid        —— 标准 MIDI,带 pitch bend(保留推弦/滑音/颤音的弯音信息)
  2. <名字>_notes.csv  —— 每个音的 起始/结束/音高/音名/力度,后续对齐+评分要用的结构化事件
  3. <名字>_pianoroll.png —— 钢琴卷帘图,肉眼检查转写对不对

用法:
    python transcribe.py 你的录音.wav
    python transcribe.py 你的录音.wav --instrument bass
    python transcribe.py 你的录音.wav -o 输出目录

说明:
- 默认参数针对【单音吉他】调过。--instrument bass 会切到贝斯音域。
- 单音线条转写最准。和弦/扫弦(复音)准确率会明显下降,属于后续版本的事。
"""

import argparse
import csv
import os
import sys

# 吉他/贝斯的频率窗口(Hz)。限定音域能挡掉很多杂音误判。
INSTRUMENT_RANGE = {
    # 标准吉他:低 E2≈82Hz,到高把位 ~E6。留点余量。
    "guitar": {"min_freq": 70.0,  "max_freq": 1400.0},
    # 4 弦贝斯:低 E1≈41Hz,到高把位 ~G4。
    "bass":   {"min_freq": 38.0,  "max_freq": 520.0},
}

# MIDI 音高 -> 音名(C4 = 60)
_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
def midi_to_name(p):
    return f"{_NAMES[p % 12]}{p // 12 - 1}"


def main():
    ap = argparse.ArgumentParser(description="把弹琴录音转写成 MIDI")
    ap.add_argument("audio", help="输入音频文件 (wav/mp3/flac/m4a ...)")
    ap.add_argument("-o", "--outdir", default=None,
                    help="输出目录(默认与输入文件同目录)")
    ap.add_argument("--instrument", choices=["guitar", "bass"], default="guitar",
                    help="乐器,决定音域窗口(默认 guitar)")
    ap.add_argument("--onset", type=float, default=0.5,
                    help="onset 阈值 0-1,越高越不容易把噪音当成新音(默认 0.5)")
    ap.add_argument("--frame", type=float, default=0.3,
                    help="frame 阈值 0-1,越高音越短越干净(默认 0.3)")
    ap.add_argument("--min-note-ms", type=float, default=80.0,
                    help="最短音符时长(毫秒),滤掉过短的误判(默认 80)")
    ap.add_argument("--min-velocity", type=float, default=0.0,
                    help="力度阈值 0-1,滤掉过轻的泛音鬼影(默认 0 不过滤;脏信号可试 0.5)")
    args = ap.parse_args()

    if not os.path.isfile(args.audio):
        sys.exit(f"找不到音频文件: {args.audio}")

    rng = INSTRUMENT_RANGE[args.instrument]
    outdir = args.outdir or os.path.dirname(os.path.abspath(args.audio))
    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(args.audio))[0]

    print(f"乐器: {args.instrument}  音域窗口: {rng['min_freq']}–{rng['max_freq']} Hz")
    print("加载 Basic Pitch 模型并转写中(首次运行会稍慢)...")

    # 延迟导入:让 --help 之类不必加载模型
    from basic_pitch.inference import predict
    from basic_pitch import ICASSP_2022_MODEL_PATH

    model_output, midi_data, note_events = predict(
        args.audio,
        model_or_model_path=ICASSP_2022_MODEL_PATH,
        onset_threshold=args.onset,
        frame_threshold=args.frame,
        minimum_note_length=args.min_note_ms,
        minimum_frequency=rng["min_freq"],
        maximum_frequency=rng["max_freq"],
        multiple_pitch_bends=False,   # 单音:每个音单独弯音
        melodia_trick=True,           # 改善单音旋律线连续性
    )

    # note_events: list of (start_s, end_s, pitch_midi, amplitude, [pitch_bends])
    notes = sorted(note_events, key=lambda n: n[0])
    if args.min_velocity > 0:
        before = len(notes)
        notes = [n for n in notes if n[3] >= args.min_velocity]
        print(f"力度过滤: {before} -> {len(notes)} 个音 (阈值 {args.min_velocity})")

    # 1) MIDI
    mid_path = os.path.join(outdir, f"{stem}.mid")
    midi_data.write(mid_path)

    # 2) CSV
    csv_path = os.path.join(outdir, f"{stem}_notes.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_s", "end_s", "dur_s", "midi", "note", "velocity_0_1"])
        for n in notes:
            start, end, pitch = n[0], n[1], int(n[2])
            amp = n[3]
            w.writerow([f"{start:.4f}", f"{end:.4f}", f"{end-start:.4f}",
                        pitch, midi_to_name(pitch), f"{amp:.3f}"])

    # 3) 钢琴卷帘可视化
    png_path = os.path.join(outdir, f"{stem}_pianoroll.png")
    _plot_pianoroll(notes, png_path, stem)

    # 摘要
    print("\n===== 转写完成 =====")
    print(f"识别到音符数: {len(notes)}")
    if notes:
        pitches = [int(n[2]) for n in notes]
        print(f"音高范围: {midi_to_name(min(pitches))} ~ {midi_to_name(max(pitches))}")
        print(f"总时长: {max(n[1] for n in notes):.2f} s")
        print("\n前几个音:")
        for n in notes[:8]:
            print(f"  {n[0]:6.2f}s  {midi_to_name(int(n[2])):>4}  "
                  f"({n[1]-n[0]:.2f}s)")
    print("\n输出文件:")
    print(f"  MIDI : {mid_path}")
    print(f"  CSV  : {csv_path}")
    print(f"  图   : {png_path}")


def _plot_pianoroll(notes, png_path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    fig, ax = plt.subplots(figsize=(12, 5))
    if notes:
        for start, end, pitch, *_ in notes:
            ax.add_patch(Rectangle((start, int(pitch) - 0.4),
                                   end - start, 0.8,
                                   facecolor="#6c5ce7", edgecolor="#2d2d44",
                                   linewidth=0.5))
        pitches = [int(n[2]) for n in notes]
        ax.set_xlim(0, max(n[1] for n in notes) * 1.02)
        ax.set_ylim(min(pitches) - 2, max(pitches) + 2)
        # y 轴标音名
        yticks = list(range(min(pitches) - 1, max(pitches) + 2))
        ax.set_yticks(yticks)
        ax.set_yticklabels([midi_to_name(p) for p in yticks], fontsize=8)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Pitch")
    ax.set_title(f"Transcription piano roll - {title}")
    ax.grid(True, axis="x", alpha=0.3)
    plt.tight_layout()
    plt.savefig(png_path, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    main()
