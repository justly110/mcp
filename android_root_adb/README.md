# Android Root ADB MCP Server

通过 ADB 与 Root 权限检查和操作安卓设备：读取窗口状态与控件树、点击并验证跳转、执行 root shell 命令、截取屏幕。

> 仅用于自有且已 Root 的设备。`root_shell` 以 uid=0 执行任意命令，具备最高系统权限，请勿在不可信环境中使用。

## 前置条件

- 已 Root 的安卓设备，开启 USB 调试，并通过 USB 连接到运行 MCP 的主机
- 主机已安装 `adb`，且 `adb devices` 能看到设备
- Python 3.10+，并安装 `mcp` 包（需包含 `mcp.server.mcpserver.MCPServer`）

## 安装与运行

本服务为单文件本地运行，不通过 `uvx` 分发。目录内已附带 `.venv`（含 `mcp` 依赖），直接复用即可：

```bash
cd android_root_adb
.venv/Scripts/python.exe android_root_mcp.py
```

若 `.venv` 不可用，自行创建环境：

```bash
cd android_root_adb
python -m venv .venv
.venv/Scripts/python.exe -m pip install mcp
```

服务通过 stdio 通信，由 MCP 客户端拉起，不需要手动常驻运行。

### 客户端配置示例

在 Claude Desktop / Cursor 的 MCP 配置中添加（Windows 路径注意转义）：

```json
{
  "mcpServers": {
    "android-root-adb": {
      "command": "D:\\code\\mcp\\android_root_adb\\.venv\\Scripts\\python.exe",
      "args": ["D:\\code\\mcp\\android_root_adb\\android_root_mcp.py"]
    }
  }
}
```

也可将 `command` 改为 `python` 或虚拟环境解释器的绝对路径，按实际部署位置调整。

## 工具说明

推荐操作顺序：先调用 `inspect_screen` 获取控件树，再据此点击；仅在控件树无法满足需求时用 `screenshot` 兜底。

### `inspect_screen() -> dict`

获取当前手机窗口状态以及精简后的屏幕控件树（含文字、ID、是否可点击、中心点坐标）。操作界面前优先调用此工具。

返回 `window`（`focus_window`、`top_activity`）与 `ui_elements` 列表，每项包含 `text`、`desc`、`id`、`click`、`pos`（中心点 `[x, y]`）。控件树为空时返回 `note` 提示改用 `screenshot`。

### `tap_and_verify(x: int, y: int, wait_sec: float = 0.8) -> dict`

点击屏幕坐标 `(x, y)`，对比点击前后的窗口/Activity 与控件树变化，判断跳转、弹窗或页内变化。

返回 `clicked`、`jumped_new_page`（Activity 切换）、`popup_or_dialog`（Activity 未变但焦点窗口变化）、`ui_changed`（控件树 text/desc/id 集合变化，覆盖单 Activity 页内跳转与弹窗）、`ui_stable`（`wait_sec` 内是否等到连续两次控件树一致，`false` 表示仍在加载/动画）、`ui_diff`（`added`/`removed` 各最多 8 条标签）、`current_activity`、`current_focus`。

### `root_shell(cmd: str) -> str`

在已 Root 的设备上以 uid=0 执行任意 shell 命令，用于修改系统配置、读写 `/data`、tcpdump 抓包、`input` 滑动/输入文字等。返回命令的标准输出。

内置对高危根目录删除指令（如 `rm -rf /data`、`rm -rf /system`、`rm -rf /vendor`）的基础拦截；该拦截不是安全边界，执行删除或系统级修改前仍需自行确认影响与回滚方式。

### `screenshot() -> list`

仅在 `inspect_screen` 找不到控件或需要排查视觉画面时调用，返回当前手机屏幕截图（文本说明 + PNG 图片内容）。

## 注意事项

- 设备端临时文件统一写入 `/data/local/tmp/`，任务结束后应及时清理。
- 不要通过本工具读取或输出设备中的账号 Token、Cookie、支付凭据等敏感数据。
- 所有命令作用于真实设备，涉及删除 `/data`、`/system`、`/vendor` 或修改系统分区前，务必先确认影响并备份。
