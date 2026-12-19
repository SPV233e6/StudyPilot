# 安卓连接与操作

需要 Python 3（脚本主体只用标准库）、Android platform-tools、已开启 USB 调试且已授权的设备。Word 导出额外需要 python-docx。先发现本机工具，不能硬编码上次 WindowsApps 版本路径。

ADB 搜索顺序：显式 `--adb`、`ADB` 环境变量、PATH、Windows `%LOCALAPPDATA%/Android/Sdk/platform-tools/adb.exe`。用 `adb devices -l` 检查 `device` 状态。记录所选序列号，所有操作传 `--serial`，避免多设备误操作。用户处理手机端 USB 授权弹窗；不要自动绕过锁屏。

```powershell
python scripts/phone.py devices
python scripts/phone.py --serial SERIAL inspect --out evidence/current.xml
python scripts/phone.py --serial SERIAL screenshot --out evidence/current.png
python scripts/phone.py --serial SERIAL tap 500 1000
python scripts/phone.py --serial SERIAL swipe 900 2200 900 900 --duration 400
python scripts/phone.py --serial SERIAL back
```

`inspect` 输出文字、无障碍描述、坐标、选中属性。只点击屏幕可见、宽高大于零的控件。WebView 往往保留屏幕外文字，却把边界写为 `[0,0][0,0]` 或零高度：这些可以用于读取题目，不能用于点击。选项的选中状态有时藏在父节点文字“已选择”中，不只看 `checked`。

Android 操作优先 ADB + UIAutomator；无法读取的播放器、浮层和图片用 ADB 截图并视觉检查。若改用 Windows 手机投屏窗口，遵循用户的桌面 UI Automation 优先偏好；读取适用 computer-use 技能后再做桌面坐标操作。手机 ADB 坐标和投屏窗口坐标不是同一坐标系。

## 中文输入

首选现有可用输入方式。需要 ADB Keyboard 时：检查是否已安装，记录 `adb shell settings get secure default_input_method`；从官方项目 `https://github.com/senzhk/ADBKeyBoard` 验证来源后安装，不把 APK 打进技能。安装失败/需要用户确认时请用户完成该具体安装步骤；不要反复安装。

记录是否本任务安装，不卸载用户预先存在的键盘。典型包名 `com.android.adbkeyboard`、输入法 `com.android.adbkeyboard/.AdbIME`；先用 `adb shell ime list -s` 核验后再启用、切换。不得假定所有版本相同。

```powershell
adb -s SERIAL shell ime enable com.android.adbkeyboard/.AdbIME
adb -s SERIAL shell ime set com.android.adbkeyboard/.AdbIME
python scripts/phone.py --serial SERIAL text --file answer.txt
```

`text` 读取 UTF-8 文本，Base64 编码后广播 `ADB_INPUT_B64`，不会主动清空原文字。先聚焦正确输入框、检查是否已有内容，输入后再次读取全文，防止追加或重复发布。不把中文直接塞进 `adb shell input text`，它经常乱码或丢字。

结束时恢复记录中的原输入法；仅卸载本任务新增的临时键盘，并用 `settings get secure default_input_method` 与 `pm list packages` 核验。中断时先保存恢复信息；不要为保存输入法状态而记录账号密码。
