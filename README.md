# MCP (Model Context Protocol) 仓库

本仓库收集和维护实用的 **Model Context Protocol (MCP)** 工具与服务。每个子目录是一个独立可运行的 MCP 服务，各自附有完整文档。

## 服务列表

| 服务 | 用途 | 运行方式 | 文档 |
| --- | --- | --- | --- |
| [`google-search/`](./google-search/) | 基于 Gemini API Google Search Grounding 的实时谷歌搜索 | stdio / HTTP SSE，支持 `uvx` 远程拉取 | [README](./google-search/README.md) |
| [`android_root_adb/`](./android_root_adb/) | 通过 ADB 与 Root 权限检查/操作安卓设备界面与 Shell | 本地 stdio | [README](./android_root_adb/README.md) |

各服务的安装、客户端配置、工具参数与常见问题见对应目录的 README。

## License

MIT
