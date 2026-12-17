# BlinkQA · 软件测试 Skill

[English](../README.md) · [其他语言](languages.md) · [下载发布包](https://github.com/invlwz/software-testing-skill/releases/latest)

**找出截图前就消失的界面问题。** BlinkQA 让编程助手实际操作应用、复现缺陷并整理证据。自带本地录屏分析工具，可检查页面闪回、弹层错位、文字遮挡、分段启动、转场停顿和白屏。适用于网页、iOS、Android 和桌面应用。

![播放器打开后，旧列表在 1.500 秒突然闪回，1.583 秒恢复](flash.png)

这个[三秒合成示例](../examples/flash.mp4)中，播放器最后显示正确，但中途旧列表又出现了 5 帧。只看最终截图就会漏掉这 83 毫秒。

## 安装

在项目中运行下方命令，选择 Codex、Claude Code 等适用的助手。

```sh
npx skills add invlwz/software-testing-skill --skill software-testing
```

也可在 [Releases](https://github.com/invlwz/software-testing-skill/releases/latest) 下载 `software-testing.zip`，解压后将整个 `software-testing` 文件夹放入助手的技能目录。实际操作需要可用的测试驱动、隔离环境和相应授权。

## 直接这样说

> 用 software-testing 的 Lite 档实测新建、编辑、取消和重新打开。检查数据是否保留，弹窗进出是否连贯。给我复现步骤和时间点，保留应用代码原样。

> 用 software-testing 盲审这段录屏。自己识别操作，分别评价起步、运动和落位。每个问题附关键帧和时间，列明正常动画与证据不足的地方。

| 档位 | 测试范围 |
| --- | --- |
| Lite 快速 | 高频任务及直接关联分支 |
| Full 默认 | 逐项检查可达功能、二级入口、手势、边界数据和异常路径 |
| Ultra 深度 | 增加首次体验、长程探索、前后台切换与状态恢复 |

所有档位都检查功能结果、视觉和动效。录屏里的间隔只能提示疑点。设备卡顿需要关闭录屏独立复测，结合平台性能数据确认。

## 不用 AI 也能试

安装 [uv](https://docs.astral.sh/uv/) 后运行以下命令。第一次会准备 Python 3.12 和依赖。

```sh
git clone https://github.com/invlwz/software-testing-skill.git
cd software-testing-skill
uv run skills/software-testing/scripts/scan.py examples/flash.mp4 out
```

打开 **out/report.html**。第一段是正常切页，第二段带有 `return` 提示，旧列表在 1.500–1.583 秒间闪回。点击图片可核对关键帧。用下面的命令导出这五帧原图。

```sh
uv run skills/software-testing/scripts/scan.py examples/flash.mp4 detail --window 1.50 1.57
```

每次选择新的输出目录。扫描器在本地运行，不需要 API 密钥。助手可能将工具输出发送给模型服务。只处理有权查看的可信录像，分享前检查截图和报告里的隐私信息。

[扫描说明](scan.zh-CN.md) · [报告问题](https://github.com/invlwz/software-testing-skill/issues/new/choose) · [MIT 许可证](../LICENSE)
