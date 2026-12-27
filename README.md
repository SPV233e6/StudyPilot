# StudyPilot · 知行

StudyPilot 通过 ADB 连接安卓手机上的学习通，支持播放课程视频、处理视频弹题、参与讨论、查看进度和管理正确答案库。Windows 程序可以独立运行。

**Windows v0.4.0 已移除独立作业功能和测验交卷功能。** 程序从目录跳过能识别的作业、测验和考试章节。遇到此类页面或作答次数限制提示时，程序会暂停，请在手机上自行处理。目录中仍有这些任务时，课程进度可能低于 100%。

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
python ui_smoke.py
python build.py
```

产物为 dist/StudyPilot.exe。构建时包含 [ADB Keyboard](https://github.com/senzhk/ADBKeyBoard) 中文输入辅助包。需要输入中文时可能临时安装，结束时尝试恢复输入法。技能的操作参考和独立脚本位于 [skills/android-chaoxing](skills/android-chaoxing)。

界面识别依赖手机上显示的文字和控件。学习通版本、课程布局和网络状态都可能影响识别。遇到未识别页面时，请先在手机上确认当前内容，再回到章节目录继续。仓库不包含独立安卓客户端。
