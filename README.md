# Mr.Su 招生视频 · Daylight 动态海报与 V5 长口播

制作电脑上的 `output/daylight-workflow-v1/MrSu-Daylight-使用指南.html` 是团队图文版，单个文件即可离线查看历史样例，支持切换画幅和逐页查看。它包含项目图片，未随代码分发。

## 新学校怎么开始

给我**学校名和内部 BD 卖点**，可以直接说、贴聊天截图或发简章。你对学校的个人判断也可以一起说。整理资料、核对官网、找图、写文案、排版和导出由助手完成。

| 你参与的时点 | 会收到什么 | 可以这样回复 |
| --- | --- | --- |
| 第一次选题 | 主推 S 和理由、需要核对的差异、本批专业与授课语言、矩阵选题卡，每题一个英文封面 | “按你的推荐做”或“做 S、A，A 隐藏校名” |
| 第二次审稿 | 实际封面、双画幅逐页静态设计、中英文对照、海报和英文发布文案。修订时先看改动页 | “全部通过”或“S 通过，A 第 3 页换宿舍图” |

已经通过的版本直接生成英文无配音视频、封面、海报、发布文案和本地播放页。待修改的版本保留旧稿，不会自动发布。发布后发后台截图即可比较不同账号和选题的表现。

- [Skill 入口](SKILL.md) · [策划与审稿标准](references/daylight.md) · [制作命令和复盘表](references/daylight-tools.md)
- [项目输入示例](examples/daylight/brief.json) · [学历设计](examples/daylight/design.json) · [语言班设计](examples/daylight/course.json) · [素材清单](examples/daylight/media.json)

## Daylight V4 制作环境

制作人员在仓库根目录使用 Python 3.12。新建环境时先执行 `python -m venv .venv`。下例在 Windows PowerShell 运行，macOS 或 Linux 把解释器换成 `.venv/bin/python`。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-daylight.txt
.\.venv\Scripts\python.exe scripts/daylight.py doctor
.\.venv\Scripts\python.exe scripts/daylight.py plan examples/daylight/brief.json work/sample/demo01/topics.md
```

品牌原件在制作电脑上，路径及替换方法见[本地制作工具](references/daylight-tools.md)。示例采用虚构数据，选题可离线运行，无需品牌文件。若复跑请换新输出路径。学校原片、内部资料和交付包均保存在本机。下方命令用于用户明确要求的长口播。

## 复跑浙江理工大学 V11 长口播

在项目根目录用 Python 3.12 建立虚拟环境。Windows 可用 .venv/Scripts/python.exe，macOS 与 Linux 可用 .venv/bin/python 替换下面的 python。

~~~sh
python -m venv .venv
# 先激活虚拟环境或使用上述解释器
python -m pip install -r requirements.txt
python scripts/produce.py preview examples/zstu/job.json output/preview
python scripts/produce.py render examples/zstu/job.json output/zstu
~~~

FFmpeg 优先使用 FFMPEG 环境变量，其次系统 PATH，最后 imageio-ffmpeg。需包含 libx264、AAC 及 mov_text。支持完整 Unicode 工作路径。Docker 可用以下命令。

~~~sh
docker build -t mrsu-v5 .
docker run --rm -v "${PWD}/output:/video/output" mrsu-v5
~~~

## 指定新学校长口播

明确指定长口播或 V11 风格。把整个目录交给能读写文件、联网、运行 Python 的 Agent。让它阅读 SKILL.md，给它学校名、BD 口径、目标入学季。每所学校独立存到 work/学校代号/版本。示例中金额、日期、申请条件和镜头只用于复跑。不要把旧学校的内容复制到新项目。

输出包含视频、配音、SRT、封面、申请速览、发布文案、来源清单、质检记录和镜头联系表。preview 不需要配音。render 需要已对齐的旁白。发布前还需人工或 Agent 复核校名发音、实际画面和录取口径。没有自动发布功能。

## 协作与隐私

长口播需要新配音时默认使用 ElevenLabs MCP 中的 MrSu Natural。API 模式只读取环境变量 ELEVENLABS_API_KEY、ELEVENLABS_VOICE_ID 和可选的 ELEVENLABS_MODEL。生成消耗账号积分。仓库不含密钥、原始克隆录音或克隆模型。请保持仓库私有，按学校核对素材使用范围。

V5 使用可移植的 Anton 和 Manrope，附带字体授权。样例有重新裁切与替换镜头，原始 V11 保持独立。不同平台编码结果可能不同。Windows、macOS、Linux 和 Docker 的实际验证情况以测试记录为准。
