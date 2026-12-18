# Mr.Su 动态海报

把**校名和 BD 原话**发给助手即可。可以直接说，也可以发聊天截图或简章。资料齐全就从选卖点开始。缺少影响承诺的信息，助手会一次追问一个问题。

## 从学校资料到成片

| 步骤 | 你会看到 | 可以这样回复 |
| --- | --- | --- |
| ① 选卖点 | 主推理由、英文标题和有差异的备选 | “做 S，先讲奖后学费。” |
| ② 审文案 | 逐页中英文、费用、推荐语和私信方式 | “数字没问题，课表放一页，改完再给我看。” |
| ③ 选封面 | 带英文场景名的校门、地标实景 | “选 02，正文你配。” |
| ④ 确认出片 | 两种画幅的完整静态分镜和配套海报 | “整版通过，出片。” |

确认整套设计后，本地制作 **3:4 和 9:16 英文动态海报**，无旁白，含品牌配乐与 Mr.Su 真人片尾。交付视频、封面、静态海报和英文发布文案。多项费用可另附项目总览。团队自留素材出处、审核记录和质检结果。不会自动发布。

## 制作人员快速开始

在根目录运行 `python scripts/daylight.py` 查看四步流程。加 `--help` 查看制作命令。

从仓库根目录使用 Python 3.12。仅跑虚构的选题和文字示例只需标准库。以下命令按示例选 S，真实任务先等 BD 选择，已有目录请换新批次。

```powershell
python scripts/daylight.py plan examples/daylight/brief.json work/sample/demo01/topics.md
python scripts/daylight.py select examples/daylight/brief.json S work/sample/demo01/selected
python scripts/daylight.py draft work/sample/demo01/selected/S/selected.json examples/daylight/design.json
```

打开 `work/sample/demo01/selected/S/poster-c1/copy.md` 审稿。示例中的学校、金额、链接及图片路径仅作结构演示。

设计和渲染需要浏览器、FFmpeg、真实校园素材和本机 Daylight 品牌文件。Windows 安装示意如下。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/daylight.py doctor
```

[本地制作工具](references/daylight-tools.md)列出品牌目录、浏览器设置、审核与渲染命令。品牌文件、招生资料和工作目录不随代码分发。

[Skill 入口](SKILL.md) · [访谈](references/bd-interview.md) · [策划和审稿](references/daylight.md) · [交稿检查](references/production-review.md) · [测试](TESTING.md)
