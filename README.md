# StudyPilot · 知行

同一个仓库提供 Windows 桌面程序和供 Agent 使用的安卓学习通技能。两者均通过 ADB 操作手机上的学习通，按课程目录核验任务点。Windows 程序可以独立运行。

## 下载与开始

在 [Releases](https://github.com/SPV233e6/StudyPilot/releases/latest) 下载所需文件。

| 文件 | 使用方法 |
| --- | --- |
| StudyPilot-Windows.zip | 解压后阅读《从这里开始》，运行 StudyPilot.exe，跟随向导连接安卓手机、选择课程、配置模型 |
| StudyPilot.exe | 已配置 ADB 的 Windows x64 电脑可直接使用 |
| android-chaoxing.zip | 将解压得到的 android-chaoxing 文件夹放进 Agent 的技能目录，入口见 [SKILL.md](skills/android-chaoxing/SKILL.md) |

手机需启用 USB 调试并授权连接，电脑需有 [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)。完整操作见[新手指南](从这里开始.txt)。程序默认预览，仍可能播放视频。提交测验、发布讨论和移动数据需分别开启。仅用于已获授权的课程操作。

## 题库和模型

### 独立作业

在手机打开目标课程的作业列表或作业详情。在程序的「课程」页选择「独立作业」。默认预览，留空会选择列表中最近到期且有倒计时的未交作业。预览会进入答题页、切换题目并保存建议。遇到计时或次数限制请先自行核实规则。

需要交卷时勾选提交选项，输入完整作业名并确认。程序按题号读取单选、判断和多选，重新检查选中标记后交卷。批阅页公布正确答案时，程序按题号、题型和题干核对后更新本地题库。需要人工复核的情况包括图片选项、主观题、作业改名、答题次数限制、非标准批阅页面和断线。原始页面与建议只保存在本机的课程数据目录中。

《人工智能导论》内置 137 条由课程反馈确认的记录。其他课程使用独立题库。同名课程需填写不同的班级标记。程序按题干和选项内容匹配，命中后直接使用已验证的答案。

从 v0.3.0 起，Windows 程序仅通过 DeepSeek 官方 API 处理未命中的文本题。在向导第 3 步验证并保存自己的 API Key，或配置环境变量 DEEPSEEK_API_KEY。向导用 Windows DPAPI 加密本机密钥。关闭 API 后仅使用题库。

启用 API 时，程序会发送题面和相关课程资料摘录。选择题逐题使用 high 强度推理，独立复核可能产生两次请求费用。复核未通过或需要图片转录时暂停。运行数据保存在当前用户 LocalAppData 下的 StudyPilot 目录。

## 源码与验证

Windows 程序源码位于仓库根目录。建议在 Windows x64、Python 3.13 的独立虚拟环境运行以下命令。

```powershell
python -m pip install -r requirements.txt
python regression.py
python ui_smoke.py
python build.py
```

产物为 dist/StudyPilot.exe。构建时包含 [ADB Keyboard](https://github.com/senzhk/ADBKeyBoard) 中文输入辅助包。需要输入中文时可能临时安装，结束时尝试恢复输入法。技能的操作参考和独立脚本位于 [skills/android-chaoxing](skills/android-chaoxing)。

已测试 Windows 导出、Android 10 真机目录读取与独立作业流程，以及 Android 9 模拟器的基础连接、界面树与截图。直连版已用两道历史题进行 API 盲测，尚未在新课程上连续验证整套播放、弹题、发布讨论和交卷流程。仓库不包含独立安卓客户端。
