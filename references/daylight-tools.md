# Daylight V4 本地制作工具

这些是助手的操作说明。用户只需提供学校名和 BD 卖点，先选题，再审文案，需要出片的海报接着选封面图、审静态设计。对话、检索和事实判断由助手完成。命令读写本地文件，不抓取官网，不推断用户授权，不登录平台。

## 运行环境

在仓库根目录使用 Python 3.12。选题、纯文字稿和文案确认只需标准库。制作动态海报时安装 `python -m pip install -r requirements-daylight.txt`。优先复用本机 Chrome 或 Edge，若没有浏览器运行 `python -m playwright install chromium`。执行 `python scripts/daylight.py doctor` 核对品牌目录及渲染环境。无需语音服务。

| 可选环境变量 | 默认位置或内容 |
| --- | --- |
| MRSU_DESIGN | `D:/mr-su.com设计系统/daylight`，含 `fonts/manrope-latin.woff2`、`assets/Logos/mrsu-lockup-h-ink.png` 和 `assets/Portraits/mrsu-avatar-photo.jpg` |
| MRSU_AUDIO | `output/daylight-02`，含 `Daylight-score.wav`、`Daylight-loop.wav`、`Daylight-signature.wav` |
| MRSU_SIGNOFF | `output/daylight-04`，含两种画幅的 `Signoff-3x4.png`、`MrSu-signoff-v4-3x4.mp4` 及对应的 `9x16` 文件 |
| MRSU_CHROME | 本机 Chrome 或 Chromium 可执行文件 |
| FFMPEG | 系统 FFmpeg，未安装时读取 imageio-ffmpeg |

品牌原件不随仓库分发。缺少这些文件时可照常选题、写稿、整理素材、做复盘。不要换用陌生音乐、人物或字体。各校每批使用全新 `work/<school>/<batch>/`，仅 `work/<school>/library/` 跨批复用。用英文、数字、短横线和下划线命名。以下路径是示例，实际制作更换学校和批次。命令按用户所处阶段逐条执行，逐项按真实回复记录选题、文字和设计决定，禁止一键批准。

## 第一轮 · 口述到选题

先做[自适应访谈](bd-interview.md)，每题记录 `assessment` 六项整数分数。未满 80 分时加 `gap`、`question`，例如下方的待补题。可只填项目与评估，无需提前编标题。助手整理数据，命令只校验分数范围、选题依据和未决项。未就绪的题不出题卡，选“全部”只含可用题。旧底稿准备新稿时先补评估，原审稿与成片保留。

```json
{"project":"ug","assessment":{"benefit":20,"difference":14,"evidence":10,"concerns":8,"insight":9,"dm":8,"gap":"不清楚第一笔应缴金额，无法判断入学预算。","question":"这笔奖是直接抵扣，还是先交后发？"}}
```

参照 [brief.json](../examples/daylight/brief.json) 由助手建立 UTF-8 数据。示例中的机构、金额与 .example 链接均为测试占位，不能当作实际招生资料。每次将用户原话、核对结果和已确定决定留在本批目录。以资料为准，不复制上一学校的数字或专业。

- `school` 存代号、中文名、英文名、城市和常见别称 `aliases`。校名未指定时默认隐藏。选题的 `public` 优先于项目设置，项目设置优先于学校。隐藏时把所有可识别的英文名和简称放入别称并审图。
- `opinion` 只记 Mr.Su 实际提供的看法。区分“值得现在申请”和校方的正式时限。
- `projects` 按批次、学历、招生渠道和适用条件分组。`degree` 用于学历，`course` 用于非学历。每个项目维护自己的 `intake` 和 `facts`。每个事实有标签 `label`，保留 `bd`、`official` 及原文 `source`。记录学校原文时写明年级和年份。金额写阿拉伯数字和周期。只来自老师的可公开条件保留 BD 标记。
- 独立查阅学校国际招生原文和当期表格后，可将同义表述归一，原话保存在底稿。两栏实质不同或含 `question` 时列入待确认。已有明确决定才填 `confirmed` 作为最终口径，保留原始差异。用可选的 `must_show` 写必须同页出现的英文短语，用 `forbid` 拦截错误承诺。只验证明确写出的文字，语义仍由助手核对。
- 学历项目将校方完整行放在 `catalog`，引用 `catalog_source`，本批名单放在 `majors`。逐行记录 `cn`、`en`、`lang`（en 或 zh），`note` 写科目及条件。中英文名和语言三项共同匹配。目录缺失且只有可靠 BD 来源时才使用 `bd_only: true`。用户已明确确认的本批差异用 `confirmed: true` 并在备注写根据。不同专业政策不同则拆项目，不把某一专业的 CSCA 科目套给全校。
- `topics` 必含 S。选题指定项目 `project`，可用 `uses` 和 `majors` 仅引用该项目下本条适用的事实和专业编号。不写则使用该项目全部。为每题写 `pitch`、`why`、`angle`、`story`、`duration`、`tip`、`tip_cn` 和私信引导。
- 新动态海报在选题中填 `"dm_request": "program_contact"`，请学生私信意向项目及微信号或 WhatsApp 号码。只有用户单独指定时才用 `whatsapp` 只收 WhatsApp 号码，或用 `major` 只收意向专业。旧版 `keyword` 可单独使用，二者互斥。检查推荐页、费用总览、海报和发布文案，确认学生知道要发什么并能获得什么。画面不显示任何实际联系方式。
- 由助手按[学生关心什么](daylight.md#学生关心什么)填写 `student_question`，用学生口吻写一句中文问题。标题写在 `cover` 与 `cover_cn`，`*文字*` 表示强调，确需提专业数时用 `{count}`。主卖点另排时用 `cover_benefit` 的 `en`、`cn` 写出英文及中文意思，金额要带币种、款项性质和适用周期。标题已表达完整时省略此项。这些信息供内部选题和审稿使用，不让用户填表。

```powershell
python scripts/daylight.py plan work/sample/demo01/brief.json work/sample/demo01/topics.md
```

先在对话里给主推理由、差异、专业表和题卡，附上本地文件，等待选择。用户可以直接说推荐、编号或补充卖点。用户有修正时先更新新版底稿，再记录已明确的选择。多选用 `"S,A"`。程序只写入选中的编号，有争议的题会标注缺项。更新后的选择使用新的目录，保留旧决定。

```powershell
python scripts/daylight.py select work/sample/demo01/brief.json "按你的推荐做" work/sample/demo01/selected
```

## 第二轮 · 只审文字

选题已确定才写完整稿。同题可任选一种，也可各写一份。用 `batch` 标记批次，`copy_version` 从 `c1` 开始。以下例子假设已选 S。

- 海报默认 `mode` 为 `poster`，参照 [design.json](../examples/daylight/design.json) 写文字。手写页带 `purpose`（解决什么问题）、`visual`（拟用画面）、`seconds`、中英文与依据。此时可省 `version`、`major_media` 和每页 `media`。脚本自动带出专业、私信、固定片尾和发布文案。专业并入封面时从文案阶段起就写 `major_on_cover`。
- 口播写 `"mode":"speech"`，参照 [speech.json](../examples/daylight/speech.json)。每段 `beats` 含 `text`、`cn`、`bd` 依据编号数组，纯衔接可留空数组。所有段落合计应覆盖所选依据。用 `delivery` 给出节奏和镜头建议。私信引导与题卡一致。数字、限定和禁用语作初筛，逐段人工复核归属和语义。

```powershell
python scripts/daylight.py draft work/sample/demo01/selected/S/selected.json examples/daylight/design.json
python scripts/daylight.py draft work/sample/demo01/selected/S/selected.json examples/daylight/speech.json
```

交付对应目录的 `copy.md`，口播另有纯英文 `speech.txt`。停下等用户对具体文字版本表态。只写稿的任务到此结束。局部修改时沿用其他段落，用 `c2` 等新编号。下列命令是两个独立示例，只有用户明确通过对应稿件才可登记。

```powershell
python scripts/daylight.py approve-copy work/sample/demo01/selected/S/poster-c1 sample-demo01-S-poster-c1
python scripts/daylight.py approve-copy work/sample/demo01/selected/S/speech-c1 sample-demo01-S-speech-c1
```

**口播制作分支**　用户确认该口播并要求继续制作时，按 [V11 执行步骤](../SKILL.md#执行) 准备 `plan.json`。写入相对于该文件的 `"copy_folder":"selected/S/speech-c1"`。沿用已审的 `dm_request` 或旧版 `keyword`、英文用词和句序，允许把长段拆成短句。为各段补齐镜头、时间与其他制作字段。调用语音服务前先运行 `python scripts/daylight.py check-speech work/sample/demo01/plan.json` 离线核对记录。新付费配音命令要求通过口播稿校验。既有录音示例仍可复跑。口播无需海报设计审核。

## 项目总览

多个价格、返款或课表需要同屏留存时，参考 [course.json](../examples/daylight/course.json)，在设计文件顶层增加可选的 `overview`。文字初稿就把它交给用户看，沿用推荐页的私信要求。若未提供，视频照常在推荐后接片尾。

- 填写 `tag`、`tag_cn`、所用的 `facts` 编号，以及逐项对应的 `en` 和 `cn`。两组文字依次为项目标题、课程简介、一组或多组「费用名、金额或说明」、末行预算备注。私信句由工具补上，不占输入字段。不要填照片。
- 学费、奖学金与到账条件、奖后学费、床位费与计费单位、申请费分别列清。要写合计，先按[费用核对方法](production-review.md#费用怎么让学生一眼看懂)核算，把天数、金额、包含项和排除项留在本批依据里。工具核对数字有无依据，算式和适用对象仍需人工核对。
- `seconds` 默认 8 秒，可按阅读量调整。该页固定显示在真人片尾前，不换图、不逐行入场，额外导出两张 `overview-*.png`。画面放不下时缩短非必要措辞，保留周期、单位和条件。

## 选封面和审设计

仅对文案已通过且需要继续制作的海报执行。复用同一 `copy_version` 和文字，补充实际素材与设计版本号。纯版式可换 `v2`，改中英文、专业、私信或发布文案应先更新文字版本并确认。

在 `kind: cover` 的页面内可选 `composition`。省略时沿用经典信息卡。下列构图均从选题的 `cover` 取标题，另外填写五条 `en` 和一一对应的 `cn`。封面、首帧与海报复用同一构图和素材。

| composition | 选题标题的写法 | 五条字段依次填写 |
|---|---|---|
| `scholarship` | 专业或项目名，短至一行 | 含币种的金额、款项性质、资助周期或必要限定、专业、授课语言 |
| `blue_award` | 两行项目名和授课语言，蓝底配圆形实景 | 含币种的奖学金额、`*Scholarship*`、资助周期或必要限定、学历、补充信息 |
| `count` | 只在选题主打选择数量时使用 | 专业数量、专业类别、适用批次、具体专业、补充条件 |
| `photo` | 第一行项目名，换行后写主问题，可在重点词上加星号 | 行动动词、短语续句、申请限定、授课语言、补充条件 |

**以英授工科的首年奖学金为例。** 假定本批已核实金额，题卡可写 `"cover": "Engineering\n*in English*"` 和 `"cover_benefit": {"en": "¥20,000 Scholarship for the first year", "cn": "首年 2 万元奖学金"}`。选图后把同一卖点排进实际封面，`cover_benefit` 不会自动替代设计字段。下列数字只演示排版。

```json
{
  "composition": "blue_award",
  "en": ["¥20,000", "*Scholarship*", "For the first year", "Bachelor’s degree", "Taught in English"],
  "cn": ["2 万元", "奖学金", "适用于第一学年", "本科项目", "英语授课"]
}
```

单独标记 `*Scholarship*` 会同时放大蓝色首帧和海报上的奖项名称。不要把资助年份挤进这行，也不用 “For selected applicants” 填满第三栏。把评审说明和对应 `facts` 放进正文，复核长短发布文案。实付价、金额上限和特定适用范围按[封面和海报检查](daylight.md#封面和海报检查)处理。

实景封面遇到较长的重点短语时，可以在 `photo` 封面页加 `"fit_heading": true`，为有专业名单的学历项目分别测量首帧和海报标题。若仍放不下，先精简文案，保留完整含义和条件。

用本校优质实景，封面以校园环境为主。金额和数量必须有对应依据。实景构图将主问题放在下半屏，选对应区域便于叠字的照片。按画幅检查校名、遮挡、图片焦点和文字对比度。多题审稿附最近一期与本期的三列对比，构图变化使用新版本号和 `--previous`，正文未变时保留其原文和实景。

先检索本校库，再按[校园镜头标准](daylight.md#校园镜头标准)补齐场景。参照 [media.json](../examples/daylight/media.json) 填本地原件路径及元数据。相对路径以清单所在文件夹为基准。清单中的图片只作路径示范。

```powershell
python scripts/daylight.py assets sample
python scripts/daylight.py ingest work/sample/demo01/media.json
```

- 每张图片有固定编号，记录 `file`、`scene`、`publisher`、`source`、`campus`、`rights`，可加原图 `original`。只有检查过所有可见文字、校徽和地标后才标 `anonymous: true`，通过[校园镜头标准](daylight.md#校园镜头标准)的首图才标 `cover: true`。明确不可用时排除或记 `excluded: true`。来源不等于使用授权。可用 `focus: [50, 35]` 与 `zoom: 1.1` 微调构图。
- 实拍短片另加 `"clip": {"file":"video/lab.mp4","start":3.74,"end":4.60,"still":4.16}`，单位为秒，图片文件使用同一镜头指定时间的清晰代表帧。截取区间短于单页时长，画面进出时播放所选原片，中间停留在代表帧。不要携带短片原声。
- 重复内容按哈希复用。同一编号不能覆盖原记录。更换素材、调整裁切或更新可用性时写新编号，复核原记录是否仍适用。保留视频链接和时间点。

### 封面选图板

按[校门选图优先级](daylight.md#第三次确认--选一张封面图)比较不同机位。英文图注明确入口，如 `West Gate` 或 `South Gate at Dusk`，中文选图理由写清校区、角度、校名可见度及实景的吸引力。来自校方视频的俯拍或其他截图，记录原片链接和准确时间点。可放大读到招牌、校徽或有辨识度的地标时保留 `anonymous: false`。

文案确认后，助手先按[英文图注](daylight.md#英文图注)和场景标准选出有不同看点的本校照片，候选数量按实际质量决定，选图板自动换行。写本批 `options.json`，按展示顺序排列素材库编号。每项带 `kind`、`people`、`label_en`、`cover_reason`，人物和误报字段同下方复核规则。下例的编号与数量仅作示意。

```json
{"focus":"program","assets":{
  "gate":{"kind":"campus","people":"none","label_en":"West Gate","cover_reason":"门内步道和树荫构成完整的入校视角。"},
  "sky":{"kind":"campus","people":"none","label_en":"Lakeside Walkway","cover_reason":"湖面倒影和连续拱廊缩小后依然清楚。"},
  "clock":{"kind":"campus","people":"none","label_en":"Clock Tower","cover_reason":"钟楼与草坪同框，能看到新生常拍照的地方。"}
}}
```

```powershell
python scripts/daylight.py cover-options work/sample/demo01/selected/S/poster-c1 work/sample/demo01/options.json work/sample/demo01/options-01
```

给用户看 `options.png`，附首选建议。按用户选择和内部 `options.json` 的顺序取素材编号。沿用选中条目的英文图注和人物记录，将该项 `cover_reason` 放入 `visual_review` 顶层。选图不会登记整片通过。

### 配图复核

这一步由制作助手完成。只审文字时不需要。新建实际分镜时，在设计文件顶层填写 `visual_review`，示例见下方两个设计文件。换照片、镜头或选题后重新看图，不能照抄示例的无人标记。

- `focus` 填 `program`，只有专门介绍住宿时填 `housing`。`cover_reason` 写清缩略图里看得见的本校特色、为什么比其他候选更有吸引力。只写“校园漂亮”“有教学楼”就回到[校园镜头标准](daylight.md#校园镜头标准)重选。其余每张图在 `benefit` 写一句学生能多看到的具体好处。内部审稿展示这些判断，助手逐项复核，不让 BD 填表。
- `assets` 的键与成片实际使用的素材编号一致，包括专业页。每张的 `kind` 选 `campus`、`city`、`study`、`housing`、`life`、`detail` 或 `illustration`。局部特写和课程示意图不能当校园实景封面。
- 每项 `label_en` 是会叠在图上的英文场景名。按本校发布页核实，图注连同素材进入设计审核。修改图注时重出设计预览，检查两种画幅及海报。脚本校验缺项、字符、隐藏校名和可用空间，助手核实语义、译名、专名泄露和遮挡。示意图如需使用应标明 Illustration，避免误认实景。
- `people` 填 `none`（无人，省略 `view`）或 `unidentifiable`（核实所有人不露脸、不可辨认）。后者同时填 `view`，可选 `backs`（集体背影）、`hands`（手部动作）或 `distant`（不露脸的远景）。首图优先无人，校园实景可以远景人物点缀，限 `campus` 与 `distant`。不用第三方露脸照，旧稿的 `cleared` 记录不可沿用到新设计。固定 Mr.Su 人像独立处理。
- `review` 在本机用 OpenCV 检查源图，约每秒抽查短片 4 帧，另查片段末帧。结果随内部审稿保存。提示正脸时先看原帧，只有确实无人且检测误报才可在该项的 `false_positive` 具体写出误识别了哪个物件。侧脸、远处人物、反光和短暂出现的人像可能漏检，仍须回看实际剪辑。工具不识别身份，不认定权利归属，也不替代人工判断图意。
- 同一视频不同位置会检查素材编号、文件内容、视频原片和相似画面。剪出子片段时在 `original` 写原片唯一标识或直链。静态海报与对应首帧共用图片，固定品牌层不在查重范围。工具不能穷尽拼接片段和重裁切，也不自动读取其他账号的历史视频，同批多个版本还要对照镜头表复核。

按[学历版式](../examples/daylight/design.json)或[语言班版式](../examples/daylight/course.json)写 `design.json`。用 `batch`、`version`、选题编号和学校代号形成全流程编号。每页的 `key` 是稳定标识，修订不要改。每页填写 `tag`、`tag_cn`、`en`、`cn`、`media` 以及用到的事实编号 `facts`。首帧和建议页分别用 `cover` 和 `tip`，中间按信息增减正文页。

同一页的 `media` 按播放顺序填素材编号，如 `["classroom", "practice"]`。同一答案只写一次，图片与各自图注同步替换，不重复播放文字入场。每张图都要在 `visual_review.assets` 中单独登记。审稿时，两个画幅都会列出同页的每组画面。

`seconds` 指整页时长，`major_seconds` 指每页专业表时长。留空时按英文词数与画面组数估时。手填秒数需能按 30 fps 换算为整帧，每页至少 1.6 秒。工具预留每组至少 1.6 秒和所选视频片段的播放时间，必要时延长。以实际分镜复核，确保能读完、看清且无空等。总时长按各页累加，不设固定片长。

| kind | 文案填写顺序，英文与中文逐项对应 | 配图 |
| --- | --- | --- |
| cover | 核心数字或短词、名称、限定、条件标题、说明。可再加一组标题与说明。主标题自动取自所选题卡 | 一张环境为主的实景 |
| 自动专业页 | 在 `major_media` 用本批每个专业的编号映射实景。按语言分屏，每页一至三个。仅有一个专业且首帧已写清专业全名、简称和授课语言时，在设计顶层用 `"major_on_cover": true` 合并重复的专业页。保留 `major_media`，将该实景用在有新信息的正文页。检查海报和发布文案 | 每专业一张 |
| detail / fees / requirements | 学生问题、简短答案、补充说明 | 一张或多张，依次展示 |
| campus | 同上，用多场景说明校园体验 | 一张或多张。同屏最多三张，更多时均分为多组轮换，四张为 2＋2，七张为 3＋2＋2 |
| tip | 直接支撑选择的具体好处、私信可获得什么。自动带出所选个人判断和私信指令 | 一张或多张实景依次展示，建议页自动带头像 |
| 自动片尾 | 固定字标、真人与正式口号，3.6 秒 | 复用 V4 成品 |

在 `tags` 填英文标签。可用 `short_copy`、`full_copy` 分段优化发布文案。标题、专业、首屏条件、私信和标签由同一份数据生成。检查正文、长短文案与招生依据逐条一致。

```powershell
python scripts/daylight.py review work/sample/demo01/selected/S/selected.json work/sample/demo01/design.json
```

打开 `selected/S/v1/index.html#thumbnails` 看实际首帧和各张海报缩到 112 像素宽的效果，先读图，再与题卡的学生问题和卖点核对。仍需人工判断视觉主次。逐页核对两种画幅、来源与实际承诺，交给用户后等完整设计确认。只认可封面时不登记整稿通过。修改使用新版本 `v2` 与新的设计输入，保留原图和旧版。调整专业或事实时基于更新后的第一轮决定生成新选择记录，重审受影响的文案。

```powershell
python scripts/daylight.py review work/sample/demo01/selected/S/selected.json work/sample/demo01/design-v2.json --previous work/sample/demo01/selected/S/v1
```

## 通过后 · 制作与质检

只在用户明确批准当前展示的完整版本后使用审稿页的准确编号。确认动作由助手按用户明确答复登记，命令本身不能验证对话。部分通过就逐条处理。不要让用户再批准一次。

```powershell
python scripts/daylight.py approve work/sample/demo01/selected/S/v2 sample-demo01-S-v2
python scripts/daylight.py render work/sample/demo01/selected/S/v2 output/sample/demo01-S-v2
```

渲染前后校验审稿文件、素材、模板和品牌文件。内容变更需先更新预览。成片全量解码，核对分辨率、30 fps、帧数、音频时长、首尾有声和峰值，再把各页抽帧与静帧对照。检查 `internal/qa.json` 和两张抽帧图，播放首尾、片段过渡及音乐衔接。人工复核发丝边缘、实景归属、招生限定与校名隐藏。输出目录必须是新目录。交付 `public/index.html` 和 `MrSu-post.zip`，`internal/` 仅供内部核对。没有上传或自动发布命令。

## 复盘 · 收到数据后

内部表 `internal/performance.csv` 已带本片版本信息，可另建副本更新数据。没有成片时也能单独生成空表。一个帖子同一观察时长只留一行，建议使用发布后 24 小时或 72 小时的同口径快照。没有确切时长时先保留原始截图。

```powershell
python scripts/daylight.py template work/sample/demo01/performance.csv
python scripts/daylight.py report work/sample/demo01/results.md work/sample/demo01/performance.csv
```

| 字段 | 记录方法 |
| --- | --- |
| video_id、school、project、angle | 作品版本、学校、项目、选题角度 |
| platform、account、post_id、posted_on | 平台、账号、帖子标识、发布日期 YYYY-MM-DD |
| window_h、views | 发布后累计小时数和累计播放 |
| retention_3s_pct、avg_seconds、complete_pct | 3 秒留存百分数、平均观看秒数、完播百分数。0.46% 填 0.46 |
| shares、dms、qualified、notes | 分享次数、私信人数、有效咨询人数、口径说明。没有的数据留空，不记个人联系方式 |

`report` 可以同时读取多张表。相同记录去重，同一帖子同窗口的矛盾记录需先核实。按平台和窗口分组，千播指标为对应数量乘 1000 再除以播放量，私信有效率为有效咨询人数除以私信人数。报告给出对照，助手再根据样本解释观察与下一次试验。
