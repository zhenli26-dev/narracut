# NarraCut

**把一文件夹原始素材，做成带旁白、字幕和配乐的短片。**

指向素材目录、挑镜头、写事实，然后得到成片：英文旁白、烧录字幕、旁白压乐，
**同一套剪辑同时输出横版和竖版**。

它面向的是**可重复生产**——一批城市、一系列解说、一组旅行短片——不是一次性的手工剪辑。

> **刻意保留人在环。** 机器负责建索引、对时间轴、渲染、校验；
> 它不判断"这个镜头拍的是不是那座庙"，也不判断"这句话的事实对不对"。这两件事归你。

---

## 它能做什么

- **建索引**：扫描素材目录，记录时长和分辨率
- **联系表**：把每条候选素材抽一帧拼成一张图，让你用眼睛选
- **定点抽查**：一条素材沿时长抽 8 帧，用来定入点
- **对齐旁白**：逐句配音 + 词级时间戳，字幕按语义分页
- **旁白压乐**：说话时自动把 BGM 压下去（侧链压缩）
- **烧录字幕**：按语义断句，不按字数硬切
- **一次剪辑，横竖两版**：旁白、字幕、配乐完全一致
- **校验成片**：分辨率、音轨、逐镜抽帧核对

## 它不做什么

- 不替你选镜头——请自己看画面
- 不替你核实事实——请自己查证
- 不下载、不打包任何素材——请自带
- 不替代剪辑师做叙事结构

---

## 快速开始

```bash
git clone <this repo>
cd narracut
pip install pillow            # 字幕排版必需
pip install edge-tts          # 可选：旁白合成
pip install faster-whisper    # 可选：词级字幕时间

# 1. 先用合成素材做冒烟测试（不需要任何素材）
python narracut.py demo ./my-demo
python narracut.py build  ./my-demo/project
python narracut.py render ./my-demo/project --orientation both

# 2. 用自己的素材
python narracut.py survey  /path/to/footage
python narracut.py sheet   /path/to/footage
#    ^ 打开 review/sheet.jpg，看画面挑镜头

python narracut.py probe   /path/to/footage "<clip-key>" 8
#    ^ 打开 review/probe.jpg，定入点

# 写 spec.json（格式见 SKILL.md）
python narracut.py build   /path/to/footage
python narracut.py render  /path/to/footage --orientation both
python narracut.py qc      /path/to/footage
```

## 环境要求

| | |
|---|---|
| Python | 3.10+ |
| ffmpeg / ffprobe | 必需 |
| pillow | 必需（字幕排版） |
| edge-tts | 可选（旁白合成） |
| faster-whisper | 可选（词级时间，模型约 1.5GB） |
| PySceneDetect | 可选（自动切镜） |

`ffmpeg` 会从 `PATH` 查找，也可以设 `NARRACUT_FFMPEG=/path/to/ffmpeg`。
运行 `python narracut.py caps` 可以看本机当前具备哪些能力。

## 项目结构

```
<project>/
  cand.json              素材索引
  spec.json              镜头与旁白（你来写）
  plan/edit_plan.json    解析后的时间轴
  plan/subs.json         字幕条目
  work/                  切片、字体、中间音频
  output/                成片
  review/                联系表、QC 抽帧
```

## 素材与授权

- 代码：MIT（见 `LICENSE`）
- 内置字体：SIL Open Font License（再分发前请自行确认）
- 演示片段：由 ffmpeg 本地生成，**不含任何第三方素材**
- **本仓库不附带任何样片和音乐**。请自带素材，或使用 demo 生成器合成的占位片段。

## 为什么要有这些校验

流水线里的每一道闸门，都是因为曾经**出过错但没有报错**才加上的。
`references/verification.md` 列出了每道闸门拦什么，
`references/pitfalls.md` 记录了全部踩过的坑。
如果你 fork 这个项目，**请保留这些检查**——它们是最省时间的部分。

## English docs

[README.md](README.md)
