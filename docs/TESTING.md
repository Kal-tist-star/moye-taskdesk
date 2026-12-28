# 验证记录

本记录只针对通用版本和虚构数据。

| 场景 | 方法 | 结果 |
|---|---|---|
| 首次离线打开 | 隔离 Chromium，拦截网络 | 成功，不访问真实 GitHub |
| 新建、搜索、重载 | 实际点击与本地缓存 | 通过 |
| 私有仓库配置及同步 | HTTP mock + 虚构令牌 | 通过 |
| 完成及结果回读 | 实际点击、模拟远端 JSON | 通过 |
| 不同字段修改 / 同字段冲突 | 注入确定性三方数据 | 通过 |
| 无效超长字段 | 10001 字符输入的 JSON 校验 | 拒绝而非裁剪 |
| 仓库转公开 | Mock 返回 private=false | 停止同步且未写入 |
| 凭据记住及删除 | 模拟原生安全桥 | 通过；不等同真实 DPAPI |
| 窄屏 390px | Chromium 响应式页面 | 无横向溢出 |
| Windows EXE | Go 交叉编译 | 通过；未宣称实机运行 |

运行：

```bash
pip install playwright
python -m playwright install chromium
python tests/test_ui.py
```

若环境已有 Chromium，可设置 `CHROMIUM_EXECUTABLE` 使用现有浏览器。测试访问的仓库名和令牌均为无效虚构值，所有 GitHub HTTP 请求被本地 mock 截获。
