# Awesome Copilot MCP（本地 HTTP 版，无需 Docker）

本目录把 awesome-copilot 的 MCP 服务以**本地 .NET 进程 + HTTP** 的方式接进 MultiSpace，替代官方的 Docker 容器方案。

```text
VS Code  ──HTTP──▶  http://localhost:5250/mcp  ──▶  McpSamples.AwesomeCopilot.HybridApp
                                    │
                                    └─ 搜索 metadata.json / 拉取 awesome-copilot 仓库文件
```

## 前置条件

| 依赖 | 版本 | 安装 |
| --- | --- | --- |
| .NET SDK | 10.0.100 及以上 | `winget install Microsoft.DotNet.SDK.10` |
| VS Code | 支持 MCP 的版本 | 正常升级即可 |
| Git | 任意较新版本 | 已具备 |

> 先执行 `dotnet --list-sdks`，确认已安装 10.x SDK；如未安装，请按上表安装。
> 启动脚本也会检查当前用户的 `%USERPROFILE%\.dotnet\dotnet.exe`，因此用户目录安装无需修改系统 PATH。

不需要 Docker，也不需要 Docker Desktop。

## 快速开始

1. 安装 .NET 10 SDK（见上表）。
2. 在 VS Code 中打开 MultiSpace 文件夹，或打开包含 MultiSpace 的工作区，例如 `05-New_FPGA.code-workspace`。
3. 运行任务：`Terminal → Run Task → awesome-copilot: start MCP server`
   （或 `Ctrl+Shift+P` → `Tasks: Run Task`）。
4. 终端保持打开，看到 `Now listening on: http://localhost:5250` 即成功。
5. 在 Copilot Chat 的工具体系里确认 `awesome-copilot` 服务器已连接；
   必要时执行 `Ctrl+Shift+P` → `MCP: List Servers` → 选中 `awesome-copilot` → `Start`。

MultiSpace 的 `.vscode/mcp.json` 已经配好：

```json
{
  "servers": {
    "awesome-copilot": {
      "type": "http",
      "url": "http://localhost:5250/mcp"
    }
  }
}
```

## 命令行方式

在 MultiSpace 根目录运行：

```powershell
$mcp = ".\tools\awesome-copilot\start-mcp.ps1"

# 启动（前台运行，Ctrl+C 停止）
powershell -ExecutionPolicy Bypass -File $mcp -Action Start

# 查看状态（SDK、仓库、端口）
powershell -ExecutionPolicy Bypass -File $mcp -Action Status

# 停止占用 5250 端口的进程（先确认该进程属于此服务）
powershell -ExecutionPolicy Bypass -File $mcp -Action Stop

# 首次准备（校验 SDK + 克隆样例仓库）
powershell -ExecutionPolicy Bypass -File $mcp -Action Setup

# 更新服务端源码（会强制重置克隆仓库，先备份本地修改）
powershell -ExecutionPolicy Bypass -File $mcp -Action Update
```text

服务端源码默认克隆到：

```
%LOCALAPPDATA%\awesome-copilot-mcp\mcp-dotnet-samples
```

想换位置就设置环境变量 `AWESOME_COPILOT_MCP_HOME`。

## 已安装的推荐类 Skill

MultiSpace 的 `.github/skills/` 下有三个推荐类 skill：

| Skill | 用途 |
| --- | --- |
| `suggest-awesome-github-copilot-instructions` | 基于仓库上下文推荐 instructions，并识别重复/过时项 |
| `suggest-awesome-github-copilot-skills` | 同上，推荐 skills |
| `suggest-awesome-github-copilot-agents` | 同上，推荐 custom agents |

用法示例（在 Copilot Chat 中）：

```text
用 suggest-awesome-github-copilot-instructions 分析本仓库，
给出建议安装的 instructions 清单，先不要落盘。
```text

```
依次运行 suggest-awesome-github-copilot-instructions、
suggest-awesome-github-copilot-skills、suggest-awesome-github-copilot-agents，
合并成一张表：类别 / 资源 / 理由 / 是否已存在 / 是否过时。
我确认后再安装。
```

这三个 skill 主要依赖 Copilot 的 `#fetch` 能力，MCP 服务则为 `search_instructions` / `load_instruction` 提供更稳的检索与下载入口。

## MCP 提供的工具

| 工具 | 作用 |
| --- | --- |
| `search_instructions` | 按关键词搜索 agents / hooks / instructions / prompts / skills / workflows |
| `load_instruction` | 按 mode + filename 加载并返回文件内容 |

注意：`load_instruction` 会访问 `raw.githubusercontent.com` 拉取文件。若本机网络访问该域名受限，搜索仍然可用，但下载会失败——此时需要配置代理，或改用本地克隆方式安装（见下节）。

## 排查

**端口被占用**

```powershell
$mcp = ".\tools\awesome-copilot\start-mcp.ps1"
powershell -ExecutionPolicy Bypass -File $mcp -Action Status
```

`Stop` 会强制终止占用指定端口的进程，不验证进程是否为 MCP 服务。先确认端口归属，避免终止其他用户或应用的进程。

**提示找不到 .NET 10 SDK**

```powershell
dotnet --list-sdks
winget install Microsoft.DotNet.SDK.10
```text

**MCP 服务器显示连接失败**

1. 确认终端里服务仍在运行、没有异常退出。
2. 浏览器访问 `http://localhost:5250/mcp`（返回 4xx 正常，只要能连通）。
3. `MCP: List Servers` 里重启 `awesome-copilot`。

**`load_instruction` 超时**

`raw.githubusercontent.com` 在本机可能很慢或被限制。可先用 `curl` 验证：

```powershell
curl.exe -I https://raw.githubusercontent.com/github/awesome-copilot/main/README.md
```

若要完全离线，可把 awesome-copilot 仓库克隆到本地并按文件复制安装；本目录的 MCP 只负责检索。

**`dotnet run` 首次启动慢**

首次会还原 NuGet 包并编译，属正常现象；之后启动会快很多。

## 与官方 Docker 方案的差异

| 项 | 官方容器 | 本方案 |
| --- | --- | --- |
| 运行时 | Docker Desktop | .NET 10 进程 |
| 启动方式 | 插件自动拉起容器 | 手动/任务启动脚本 |
| 端口 | 8080（容器）或 5250（本地） | 5250 |
| 更新 | 拉取新镜像 | `-Action Update`（git） |
| 插件 slash 命令 | 可用 | 不可用，改用三个 skill |

## 目录

```
.vscode/mcp.json                    MCP 客户端配置（HTTP）
.vscode/tasks.json                  启动/停止/状态/更新任务
tools/awesome-copilot/start-mcp.ps1 服务管理脚本
tools/awesome-copilot/README.md     本文档
.github/skills/suggest-awesome-*    推荐类 skill
```
