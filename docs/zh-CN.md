# BlinkQA · 让 AI 自主测试你的应用

[English](../README.md) · [其他语言](languages.md) · [下载发布包](https://github.com/invlwz/software-testing-skill/releases/latest)

**给编程助手一个测试目标，让它自己找入口、实际操作、复现问题，带着证据回来。** BlinkQA 是面向网页、iOS、Android 和桌面应用的软件测试 Skill。它会检查操作结果、交互过程，以及退出再回来后数据和界面是否正确。

![助手梳理可达功能，尝试保存、取消和重试，检查双向转场，最后精简复现步骤并附上证据。](zh-CN/workflow.png)

## 开始第一次测试

运行 [Skills CLI](https://github.com/vercel-labs/skills) 安装命令，选择 Codex、Claude Code 等编程助手。

```sh
npx skills add invlwz/software-testing-skill --skill software-testing
```

在项目里直接告诉助手你想测什么。

> 用 software-testing 的 Lite 档实测当前版本的笔记编辑。保存和取消都试一次，重新打开核对内容。进出编辑页的动画都要看。给我复现步骤和证据，保留应用代码原样。

实测时需要提供隔离环境、测试数据和已授权的操作工具，例如 Playwright、XCUITest 或 ADB。助手会先核对版本和有辨识度的页面，再扩大测试范围。安装 Skill 本身不会授予设备操作或录屏权限。**手里只有录屏？** 可以直接[盲审录屏](#盲审录屏)。

也可从 [Releases](https://github.com/invlwz/software-testing-skill/releases/latest) 下载 `software-testing.zip`，将解压后的整个 `software-testing` 文件夹放进助手的技能目录。

## 三档测试怎么选

![同一款笔记应用，Lite 检查保存与取消，Full 还会遍历菜单、筛选和边界输入，Ultra 增加新用户首次体验与长时间使用。](zh-CN/modes.png)

| 档位 | 适用场景 | 可以这样说 |
| --- | --- | --- |
| **Lite 快速** | 刚改完一项功能，验证高频操作及直接关联的分支。 | “编辑笔记，改到一半取消，再打开看内容有没有变。” |
| **Full 全面** · 默认 | 发布前梳理全部可达功能，包括手势、设置、条件入口和失败路径。 | “把笔记应用完整测一遍，别漏掉多选后才出现的操作。” |
| **Ultra 深度** | 先以新用户身份独立尝试，再做 Full 和长时间探索。 | “先别看使用说明，试着整理一组研究笔记。编辑中途切到其他应用，回来继续。” |

三档都会检查功能结果和交互过程。以编辑笔记为例，点完保存还要继续验证。

- **数据是否一致** — 取消的改动会不会出现在搜索结果里？保存后重启应用，内容还在吗？
- **布局和手势是否可靠** — 标题很长、键盘弹起时还能点到保存吗？滑动返回到一半又往回拖会怎样？
- **转场是否连贯** — 背景和编辑面板是否同时启动？退出时列表是平滑出现，还是先白屏，内容再突然跳出来？

## 盲审录屏

看这段[合成演示](../examples/rise.mp4)，留意播放面板的上边缘。左右两边同时开始上滑，**滑到一半，右边的面板突然消失了 83 毫秒**，随后重新出现，继续滑到全屏。如果只看最终截图，两边完全一样。

![四分之一速度慢放。左侧面板平滑上升，右侧面板上滑到一半时消失了五帧，随后继续上滑。](zh-CN/comparison.gif)

扫描器给这段上滑动画标出了 `return` 提示，画面变化最大的是第 **90** 帧。逐帧核对后，可以把闪动定位在 **1.500–1.583 秒**。跟着封面上的橙色太阳看，红框前后各有 20 帧，能看出同一个面板是怎样继续上滑的。

![按行从左到右看连续 45 帧。第 70 至 89 帧面板逐渐上滑，第 90 至 94 帧突然消失，第 95 至 114 帧重新出现并继续上滑至全屏。](zh-CN/flash.png)

做盲审时，只交给助手原始录屏。等它提交观察结果后，再拿自己的问题清单核对。

> 用 software-testing 盲审这段录屏。自己识别操作，进入和退出都看，分别检查起步、运动和落位。每个问题给出帧号、时间点和画面依据，说明哪些地方还不能确定。

本地扫描器通过帧间差异、结构相似度、光流和亮度变化筛选值得复查的片段。助手也会检查没有被标记的操作，对照多次交互，解释哪些变化属于正常淡入或切换。环境支持且获得授权时，还可以让多个审查者各自独立看完，再对照发现。

## 测完会拿到什么

![合成录屏的缺陷报告示例。播放器最终打开，功能通过。第 90 至 94 帧播放面板消失，视觉异常。设备性能尚未实测。](zh-CN/report.png)

一轮实测会留下**缺陷报告、覆盖清单和证据索引**。上图展示了仅凭录屏可以做出的判断。要确认设备是否真的卡顿，还需要关闭录屏单独复测，结合平台性能数据判断。

| 交付内容 | 可以核对什么 |
| --- | --- |
| 缺陷报告 | 严重程度、测试版本、最短复现步骤、预期与实际结果、尝试和复现次数 |
| 分设备覆盖清单 | 哪些路径通过、失败、受阻，哪些还没测到 |
| 证据索引 | 出问题的界面区域、时间戳、关键帧和原始证据链接 |
| 历史复测结果 | 有历史报告时，区分新增、持续存在、再次出现和本轮未复现的问题 |

交付前，助手会把功能清单和实际操作记录逐项核对。测试进度保存在源码目录之外，中断后可以接着测。

## 不用 AI 也能运行本地扫描器

安装 [uv](https://docs.astral.sh/uv/) 后运行以下命令，无需 API 密钥。

```sh
git clone https://github.com/invlwz/software-testing-skill.git
cd software-testing-skill
uv run skills/software-testing/scripts/scan.py examples/rise.mp4 out
```

打开 **out/report.html**，查看事件索引、画面拼图、运动轨迹和 CSV 数据。下面的命令可以导出面板消失时的五帧原图。

```sh
uv run skills/software-testing/scripts/scan.py examples/rise.mp4 detail --window 1.50 1.57
```

还可以对照[渐变](../examples/fade.mp4)和[横向滑动](../examples/flash.mp4)两个示例，看看发生在转场结束后的闪动有什么区别。[下载滑动示例的离线报告](https://github.com/invlwz/software-testing-skill/releases/download/v1.0.0/blinkqa-demo.zip)即可免安装查看扫描结果。

每次扫描使用新的输出目录。如果用 pip，请在 Python 3.12 虚拟环境安装 `skills/software-testing/scripts/requirements.txt` 中的依赖，把命令中的 `uv run` 换成 `python`。详见[扫描说明](scan.zh-CN.md)。

## 隐私与贡献

依赖安装完成后，扫描器在本地运行。助手可能将媒体或工具输出发送给模型服务。只处理有权查看的可信录像，分享前清除截图和报告中的个人信息。

遇到扫描器漏报或误报的转场，欢迎[贡献可复现的合成示例](../CONTRIBUTING.md)或[提交问题](https://github.com/invlwz/software-testing-skill/issues/new/choose)。[MIT 许可证](../LICENSE)
