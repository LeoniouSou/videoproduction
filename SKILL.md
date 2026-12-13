---
name: mrsu-school-video
description: Produce Mr. Su branded English school-introduction shorts for international students from a university name and BD selling points. Use for 学校介绍视频、留学招生短视频、奖学金宣传、Mr.Su 视频复剪、V11 风格和多校制作. Includes V5 local rendering, voice preparation, CTA, admissions summary and QC.
---

# Mr. Su School Video · 5.0

从用户提供的学校、BD 卖点直接制作。每所学校建立独立工作目录和版本，保留已通过的旁白和画面。用户只要文案、分镜或评估时按请求停止，不发生合成费用。默认交付英文竖屏视频，中文沟通。

## 选题和调研

1. 将每条 BD 口径写入 brief。按可公开的内部信息使用，无需补原始证明，勿让搜索结果覆盖 BD。保留入学季、先付、获奖、可申请、能叠加等限定。仅在内部条件矛盾影响承诺时追问。
2. 搜学校官网与国际招生、学院、所在城市和校园生活。按项目核对学年、申请条件、授课语言、考试和豁免。数字不明就省略，别套示例。学校名相近时核对域名和校徽。保留准确网址、来源年份和素材用途。
3. 写 5 个不重复的英文开头，用利益清晰度 35、目标人群相关性 25、具体性 20、口语和画面潜力各 10 评分。剔除夸大承诺，选最高可用项，3–5 秒内给利益点。不要用自我介绍浪费第一句。分数为创作判断。
4. 用一句话带到城市、校名。讲清学校优势与学生的关系，再通过学生实际支付的问题讲奖学金。第二人群用问题转场，音乐停顿后给出第二利益点。加入 Mr. Su 的具体判断和轻松互动。结尾关注＋私信学校代号＋项目类型。全片约 45–70 秒，最后 8 秒保留可截图的英文申请条件。把每个卖点映射到 beats 里的 bd 数组。
5. 同校单项目时，速览第二栏写该项目申请材料或时间窗。每条数据均需有对应项目依据，拒绝套用其他项目条件。总结页不能暗示保录或保证获奖。

## 执行

以本文件目录为 ROOT，命令中的 scripts 和 references 在 ROOT 下。使用 Python 3.12，先检查 numpy、scipy、Pillow、opencv-python-headless、imageio-ffmpeg、praat-parselmouth 和 FFmpeg。无系统 FFmpeg 时使用 imageio-ffmpeg 或设置 FFMPEG。不要修改安装目录。输出到工作区新目录。

- 参考 references/plan.json 的字段生成工作目录下 plan.json。示例是结构指导，必须替换全部旧值，尤其是 cut、素材、年份和条件。使用 UTF-8。时间单位为秒，索引从 0 开始。card 的 8 行依次是共同条件、第一组标题、专业、考试、语言、替代条件、第二组标题、第二组条件。每行英文尽量在 38 字符内。break_rows 为停顿起始句、恢复鼓点句。
- 按句搜索真实实景。优先学校官网、学院、学校视频，城市用当地实景。检查使用范围。为每句配足 0.5–2 秒的独立镜头。用 FFmpeg 先把长视频剪成各自的本地短片，保留原地址和区间，不重复或交叠。shots 每条填 [文件名,来源] 或追加水平焦点 0–1 和顶部留白比例。另选一张不重复的 background。直链可写 downloads 的文件名到 HTTPS 网址映射，用 python scripts/prepare.py fetch 工作目录/plan.json 下载。不要把 HTML 当成相片。没有素材时继续补搜，不得用其他大学代替。
- python scripts/prepare.py text 工作目录/plan.json 输出口播。已有通过的录音直接沿用，关闭 tune。否则优先通过 ElevenLabs MCP 列出并选本人 MrSu Natural，为当前定稿生成一条，使用已授权的合成服务，将结果保存为 raw.mp3。保留口音，八成自然交流、两成强调，避免夸张标签。没有 MCP 时可用已配置的 ELEVENLABS_API_KEY 和 ELEVENLABS_VOICE_ID 执行 python scripts/prepare.py speak 工作目录/plan.json。该命令收费，不自动重试，不在文件或日志中填写密钥。无服务时接收本地音轨，不擅自换人声。
- 根据实际转录时间戳和句间静音填 cut [起,止]，不截音节。每个 beat 对应一个短句，label 和 headline 分别为小标和大字，host 用人像，face 可选 think、wink、shh、happy、smile、shock，hit 用于重点节拍。python scripts/prepare.py build 工作目录/plan.json 生成 voice.wav 和 job.json，自动处理 A 版音高、停顿、字幕与镜头节拍。
- python scripts/produce.py preview 工作目录/job.json 预览目录。检查 shots.jpg、封面和条件页。手动细化 job.json 中 layers 以匹配 V11 的重点字、错峰出现与表情。参考 references/example.json 的局部格式。add 参数依次是起止秒、文字、中心 y、宽、高、颜色 Y/C/P/white、角度、色条开关、可选 x。重新 build 会覆盖微调，保留版本。
- python scripts/produce.py render 工作目录/job.json 新交付目录。运行中不可将残留文件当成功。确认返回码和 08-QA.md。预检拦截缺素材、重复画面、无效字幕、漏掉的 BD 映射和 CTA。发现失败修复输入再跑，禁止跳过检查。自动检测不代替语义复核。
- 复看首五秒、主次人群转场、每个金额、校名发音和 CTA，检查素材归属与裁切，条件页完整停留。给出视频、配音、字幕、封面、速览、社媒文案、来源和质检。区分实测与未测。禁止自动发布。多校任务逐校执行，不共用素材、配音或条件。
