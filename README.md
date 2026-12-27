# StudyPilot · 知行

StudyPilot 通过 ADB 连接安卓手机上的学习通，支持播放课程视频、处理视频弹题、参与讨论、查看进度和管理正确答案库。Windows 程序可以独立运行。

**Windows v0.4.1 已恢复可重试章节测验的预览、提交、错题修正和批阅入库。** 独立作业功能仍已移除，正式考试请自行处理。如果页面明确只允许一次作答或仅剩最后一次机会，程序不会自动作答或提交，即使已填写章节号或勾选提交也一样。

此前的版本仍在历史发布页，可能包含旧的交卷功能。想避免误用，请使用最新 Windows 程序。仓库另附的 Agent Skill 仍按各自的指令工作，本次 Windows 改动不限制它的操作。

## 下载与开始

在 [Releases](https://github.com/SPV233e6/StudyPilot/releases/latest) 下载所需文件。

| 文件 | 使用方法 |
| --- | --- |
| StudyPilot-Windows.zip | 解压后阅读《从这里开始》，运行 StudyPilot.exe，跟随向导连接安卓手机、选择课程、配置模型 |
| StudyPilot.exe | 已配置 ADB 的 Windows x64 电脑可直接使用 |
| android-chaoxing.zip | 将解压得到的 android-chaoxing 文件夹放进 Agent 的技能目录，入口见 [SKILL.md](skills/android-chaoxing/SKILL.md) |

手机需启用 USB 调试并授权连接，电脑需有 [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)。完整操作见[新手指南](从这里开始.txt)。仅用于已获授权的课程操作。

## 视频与讨论

在手机上打开目标课程的章节目录，在电脑上点「读取当前页」核对课程和进度，再点「开始 / 续跑」。默认预览会播放视频，遇到视频弹题或讨论时会给出建议并暂停。只有勾选「提交视频弹题」才会提交播放器内的弹题。「发布讨论回复」和「允许移动流量」分别控制发帖和流量使用。

命令行默认也使用预览模式。

```powershell
.\StudyPilot.exe run --course "人工智能导论" --out run.txt
```

需要提交视频弹题时添加 `--submit-video`。发布讨论用 `--discussion`，移动流量用 `--data`。旧命令 `homework` 和参数 `--assignment`、`--submit` 已移除，请同步修改旧脚本。

## 可重试章节测验

页面明确显示不限次数、允许重做或剩余至少两次时，程序可处理该测验。目录未显示重试信息且未指定章节号时，程序跳过该项。可在手机上自行打开测验，再让程序读取页面。若页面仍未显示次数，请先核实该测验可以重试，再在「可重试章节号」填写一个编号，如 `2.5`。编号只用于当前课程的本次运行。无法确认时请留空。

默认只预览。需要交卷时勾选「提交可重试测验」。要在批阅后更正错题，另勾选「允许修正一次错题」。程序根据批阅页公布的正确答案或单题满分记录入库。各题分值相同且已核实单题满分时才填写分值，未知或分值不统一时填 0。

例如，已核实本次课程的 2.5 节允许重试，每题满分均为 2 分，且希望提交并允许修正一次时，可使用以下命令。

```powershell
.\StudyPilot.exe run --course "人工智能导论" --retryable-chapter 2.5 --submit-quiz --correct --max-score 2 --out run.txt
```

以上四个测验参数默认均不启用。只预览时不要添加 `--submit-quiz` 和 `--correct`。视频弹题的开关不授权提交章节测验。

## 题库和模型

《人工智能导论》内置 137 条由课程反馈确认的记录。其他课程使用独立题库。同名课程需填写不同的班级标记。程序按题干和选项内容匹配，命中后直接使用已验证的答案。

从 v0.3.0 起，Windows 程序仅通过 DeepSeek 官方 API 处理未命中的文本题。在向导第 3 步验证并保存自己的 API Key，或配置环境变量 DEEPSEEK_API_KEY。向导用 Windows DPAPI 加密本机密钥。关闭 API 后仅使用题库。

启用 API 时，程序会发送题面和相关课程资料摘录。选择题逐题使用 high 强度推理，独立复核可能产生两次请求费用。复核未通过或需要图片转录时暂停。运行数据保存在当前用户 LocalAppData 下的 StudyPilot 目录。

## 源码与验证

Windows 程序源码位于仓库根目录。建议在 Windows x64、Python 3.13 的独立虚拟环境运行以下命令。

```powershell
python -m pip install -r requirements.txt
python regression.py
python safety_test.py
python retry_test.py
python ui_smoke.py
python build.py
```

产物为 dist/StudyPilot.exe。构建时包含 [ADB Keyboard](https://github.com/senzhk/ADBKeyBoard) 中文输入辅助包。需要输入中文时可能临时安装，结束时尝试恢复输入法。技能的操作参考和独立脚本位于 [skills/android-chaoxing](skills/android-chaoxing)。

界面识别依赖手机上显示的文字和控件。学习通版本、课程布局和网络状态都可能影响识别。遇到未识别页面时，请先在手机上确认当前内容，再回到章节目录继续。仓库不包含独立安卓客户端。
