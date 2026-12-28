# 墨夜指挥台 · Moye TaskDesk

> 一个面向 AI 协作场景的轻量个人任务与项目接续工具。  
> Local-first, optional private GitHub synchronization.

**v0.2.0｜数据安全与同步体验改进**

使用 AI 辅助学习或开发时，项目常散落在对话、文件和代码仓库中。墨夜指挥台把「现在要做什么、项目做到哪、下一步是什么、谁来处理」收拢在一个本地工作台。它不是团队项目管理平台，也不宣称内置自动执行任务的 AI Agent。

![虚构示例首页](docs/demo-home.png)

## 产品能力

- **今天**：优先待办与待核对招聘示例，协作事项和等待结果按需展开。
- **任务**：列表、状态筛选、搜索、直接完成、选填解决结果、进展时间线。
- **项目**：各项目进度与下一步，以及决定备忘。
- **本地优先**：离线可用；读取缓存异常时锁定编辑与推送，保留原始缓存，先备份再恢复上一有效快照或只读云端。合并导入保留冲突副本；支持 JSON 备份。
- **可选私有同步**：用户自行配置 GitHub 私有仓库，使用 revision、blob SHA 和三方字段合并；同字段或删除/编辑冲突逐项比较，保留其他双端修改；远端再次变化时作废旧选择，支持双方备份。
- **Windows 应用**：Go + WebView2，系统 DPAPI 加密保存令牌；浏览器预览只在当前会话持有令牌。
- **明确的边界**：此公开项目只含虚构示例、可配置的同步机制及界面，不接入任何人的聊天、邮箱、招聘平台或私有任务数据。外部 AI 助手需由使用者自行授权并实现与同一私有库的协作。

## 快速使用

1. 下载或克隆项目源码，用现代浏览器打开 `index.html`，不需要服务器、不需要 API Key。
2. 使用「新建任务」记录名称、所属项目、进展和下一步。高级字段折叠在「更多属性」中。
3. 点击待办左侧方框，填写可选的解决结果，再确认完成。
4. 「设置 → 备份与恢复」可以导出自己的 JSON。演示数据可自行删除或更改。

### Windows 编译

需 Go 1.22+、Windows 10/11 的 Microsoft Edge WebView2 Runtime。项目的图标和 DPI manifest 可以通过 `go-winres` 生成；不生成资源也能交叉编译，在启动时会尝试使用系统默认图标。

```powershell
go build -trimpath -ldflags "-H windowsgui -s -w" -o MoyeTaskDeskCommunity.exe .
```

若在 Linux 交叉编译：

```bash
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -buildvcs=false -trimpath -ldflags="-H windowsgui -s -w" -o MoyeTaskDeskCommunity.exe .
```

此通用版使用独立的 Windows 用户配置目录 `MoyeTaskDeskCommunity`，不加载私人定制版本的数据或凭据。

## 可选：连接你自己的私有 GitHub 仓库

不需要同步就不必设置。请勿将任务数据提交到这个公开源码仓库。

1. 新建 **Private** 数据仓库，默认分支为 `main`。
2. 将 `examples/workspace.json` 的内容保存至该仓库的 `taskdesk/workspace.json`，作为虚构起始模板。
3. 创建 Fine-grained personal access token，仅选择该私有仓库的 **Contents: Read and write**，设置适当期限，其他权限保持最小。
4. 在应用设置中填入 `owner/repository` 和令牌。Windows 默认使用 DPAPI 加密存储；普通浏览器关闭页面后需要重新输入。
5. 首次连接后，应用会核验仓库私有属性、名称和分支。网络可用时定期检查版本；本地修改先保存，再尝试写入。仓库转为公开、权限失效或文件格式不合法时停止写入。
6. 已同步的本地配置锁定仓库名称，避免把原工作区意外写入另一仓库。更换目标前先导出备份，使用独立的本地配置再导入。
7. 可选协作回执：外部协作者实际读取工作区后，可在**数据私有仓库**的 `taskdesk/read-receipt.json` 写入 `{schema_version:1, revision:<已读版本>, sha:<工作区 blob SHA>, read_at:<ISO时间>}`。仅精确匹配当前版本时才显示“协作者已读取”；未配置回执也能正常同步。应用不代替外部协作者生成回执，不内置 AI 服务。

**安全提醒：** 令牌不会写入工作区 JSON 或备份。任务内容在本地缓存、恢复副本、导出的 JSON 及你的私有 GitHub 仓库中并非端到端加密；不要存放密码、令牌、身份证件或其他敏感原文。GitHub 同步是定期轮询，不是严格实时数据库。

## 结构

```text
.
├── index.html                  # 单文件响应式界面与本地/同步业务
├── main_windows.go             # WebView2、DPAPI、DPI、系统文件对话框
├── winres.json                 # 可选 Windows 资源配置
├── examples/workspace.json     # 纯虚构样例
├── tests/test_ui.py            # 隔离 Chromium 实际交互和模拟 GitHub
├── tests/test_recovery.py      # 字段冲突、缓存恢复与读取回执回归
├── docs/                       # 架构、设计说明、虚构示例截图
└── .github/workflows/ci.yml     # 自动化测试与 Windows 交叉编译配置
```

更多说明：[设计和架构](docs/DESIGN.md) · [验证记录](docs/TESTING.md)。

## 实际验证边界

项目由 AI 辅助开发，针对个人工作流真实使用反馈进行了多轮迭代。通用版使用独立虚构数据，已经在 Chromium 中验证离线、任务交互、模拟 GitHub 同步、逐字段冲突合并、陈旧选择失效、缓存损坏恢复保护、凭据恢复模拟、读取回执、链接历史保留与窄屏布局。Windows 交叉编译成功；**通用 Windows 应用实际 DPAPI/WebView2、真实 GitHub 私有库、双设备并发和原生 Android 尚未完成验收**。不将模拟测试等同于生产环境测试。

本项目暂未选择开源许可证；公开源码可用于阅读与评审，其他许可由作者另行明确。
