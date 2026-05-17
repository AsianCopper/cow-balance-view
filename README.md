# BocchiBot Balance View 🎸

> 为 [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat) 的 Web 控制台添加 API 余额显示功能。

在左侧边栏底部展示 DeepSeek、Kimi (Moonshot) 等 API 提供商的余额，实时刷新。

## ✨ 功能

- 📊 在侧边栏显示各 API 提供商余额
- 🕐 每 60 秒自动刷新
- 🔄 对话完成后自动更新
- 🔐 无需额外配置 —— 自动读取已有的 API Key
- 🪶 无侵入 —— 备份原始文件，一键卸载

## 📸 截图

*（你的侧边栏底部会多出类似这样的区域）*

```
┌──────────────┐
│ DeepSeek  ¥6.40 │
│ Kimi     ¥12.50 │
└──────────────┘
```

## 📦 安装

### 前提

- 已安装并运行 [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat)
- Python 3.7+

### 快速安装

```bash
# 1. 下载本项目
git clone https://github.com/AsianCopper/cow-balance-view.git
cd cow-balance-view

# 2. 自动安装（会自动查找 chatgpt-on-wechat 目录）
python install.py

# 3. 如果找不到目录，指定路径
python install.py --path D:/chatgpt-on-wechat

# 4. 重启 chatgpt-on-wechat 服务生效
```

### 手动安装

如果你不喜欢自动脚本，也可以手动修改三个文件：

| 文件 | 修改内容 |
|------|---------|
| `channel/web/web_channel.py` | 添加 `BalanceHandler` 类 + 路由 |
| `channel/web/chat.html` | 侧边栏底部添加余额 div |
| `channel/web/static/js/console.js` | 添加 `fetchBalances()` 函数 + 定时器 |

详情见 `patches/` 目录下的示例代码。

## 🗑️ 卸载

```bash
python install.py --uninstall
```

这会从备份目录恢复原始文件，并删除补丁代码。

## ⚙️ 支持的 API 提供商

| 提供商 | 配置项 | 余额接口 |
|--------|--------|----------|
| **DeepSeek** | `deepseek_api_key` | `/user/balance` |
| **Kimi (Moonshot)** | `moonshot_api_key` | `/v1/users/me/balance` |

> 更多提供商可自行扩展 —— 提 Issue 或 PR 都可以！

## 📄 许可证

MIT
