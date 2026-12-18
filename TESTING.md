# Daylight V4 验证

新增检查涵盖同页换图的标记、项目总览时序与数字依据、私信跨页一致性、新版口播片尾及旧口令兼容。用虚构示例做双画幅交付验证时，检查 `overview-3x4.png` 与 `overview-9x16.png` 和对应的审稿图一致，且随视频一起进入发布包。

- 在根目录运行 `python -m unittest test_visual_check -v`，覆盖选图理由、住宿特写误用、集体背影、取餐动作、远景人物、讲台正脸、误报记录、同图异名、同源视频和裁切复用。人物框由测试模拟，仍须用实际图像验收。

- 在根目录运行 `python -m unittest test_daylight -v`。测试采用虚构案例和临时目录，覆盖选题、口径差异、按语言分页、非学历课程、同页多图顺序与帧边界、双画幅分镜、自动估时、素材复用、私信与数字、局部修订、确认记录和复盘。无需联网或读取私有品牌资产。
- 多行封面选图板测试用临时色块验证 1、4、7 张候选的排序与图注排版，缺少浏览器依赖时跳过。该测试不判断素材内容。
- 用 `python -m unittest test_copydesk -v` 验证访谈质量分界、争议拦截、离线双语稿、两种稿件独立确认和改稿复核。测试只使用虚构项目，不发起配音请求。
- 已安装两套依赖时运行 `python -m unittest discover -v`，同时验证原长口播流程。
- 本机集成检查见[制作命令](references/daylight-tools.md)。先用 `doctor` 核对环境。在独立测试目录复用已获确认的项目，检查两版完整分镜、修订差异、封面与抽帧、音轨和英文交付包。不要对未获用户确认的真实项目登记批准。
- 事实判断、校区核验、真人与字幕、素材使用范围和品牌音乐听感仍需审阅。单元测试通过只说明程序符合已检验的条件。

# V5.0 verification

Run python test_pipeline.py after installation. Five offline tests cover a 6-shot fixture and rejection of duplicates, missing BD coverage, wrong CTA keyword and path traversal. This fixture is for integration testing only.

The Windows production run used Python 3.13, OpenCV 4.13, NumPy 2.4.4, SciPy 1.17.1, Pillow 12.1 and local FFmpeg. 55 shots, 61.5 s narration plus 8 s card. Video decode, 30 fps, 1080 × 1920, audio length and black interval checks passed. The requirements target Python 3.12 for portability. Clean 3.12 install, Docker, macOS and Linux have not been run. MCP and REST paid synthesis are not exercised by the test suite. Actual school claims, voice likeness and visual relevance still need editorial review.

The full sample is examples/zstu/job.json. references/plan.json and references/example.json are editing references only and include placeholders. Do not render them directly.
