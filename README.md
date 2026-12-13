# Mr. Su School Video · V5.0 Portable Edition

从浙江理工大学 V11 定稿拆出的单校制作工程。Agent 负责调研、写作、找图和判断，Python 负责剪辑、卡点、字幕、信息页和检测。无需连接 AI 服务即可复跑样片。素材与配音仅供团队内部使用。

## 复跑浙江理工大学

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

## 新学校

把整个目录交给能读写文件、联网、运行 Python 的 Agent。让它阅读 SKILL.md，给它学校名、BD 口径、目标入学季。每所学校独立存到 work/学校代号/版本。示例中金额、日期、申请条件和镜头只用于复跑。不要把旧学校的内容复制到新项目。

输出包含视频、配音、SRT、封面、申请速览、发布文案、来源清单、质检记录和镜头联系表。preview 不需要配音。render 需要已对齐的旁白。发布前还需人工或 Agent 复核校名发音、实际画面和录取口径。没有自动发布功能。

## 协作与隐私

默认使用 ElevenLabs MCP 中的 MrSu Natural。API 模式只读取环境变量 ELEVENLABS_API_KEY、ELEVENLABS_VOICE_ID 和可选的 ELEVENLABS_MODEL。生成消耗账号积分。仓库不含密钥、原始克隆录音或克隆模型。请保持仓库私有，按学校核对素材使用范围。

V5 使用可移植的 Anton 和 Manrope，附带字体授权。样例有重新裁切与替换镜头，原始 V11 保持独立。不同平台编码结果可能不同。Windows、macOS、Linux 和 Docker 的实际验证情况以测试记录为准。
