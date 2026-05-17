# BocchiBot Balance View 🎸

> A lightweight plugin that adds **real-time API balance monitoring** to the [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat) Web console sidebar.

Displays remaining credits for DeepSeek, Kimi (Moonshot), and other API providers — auto-refreshed, zero configuration.

## ✨ Features

- 📊 **Live balances** in the sidebar — DeepSeek, Kimi, and more
- 🕐 **Auto-refresh** every 60 seconds
- 🔄 **Post-chat refresh** — balances update right after each conversation
- 🔐 **Zero config** — reads your existing API keys from config.json
- 🪶 **Non-invasive** — backs up originals, one-click uninstall

## 📸 Preview

```
┌──────────────┐
│ DeepSeek  ¥6.40 │
│ Kimi     ¥12.50 │
└──────────────┘
```

*Shows up at the bottom of the left sidebar, just above the version number.*

## 📦 Installation

### Prerequisites

- A working [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat) instance
- Python 3.7+

### Quick Install

```bash
# 1. Download
git clone https://github.com/AsianCopper/cow-balance-view.git
cd cow-balance-view

# 2. Auto-install (detects chatgpt-on-wechat path automatically)
python install.py

# 3. Or specify the path manually
python install.py --path D:/chatgpt-on-wechat

# 4. Restart your chatgpt-on-wechat server
```

### Manual Install

If you prefer to patch by hand, see the reference patches in `patches/`:

| File | What to add |
|------|------------|
| `channel/web/web_channel.py` | `BalanceHandler` class + route |
| `channel/web/chat.html` | Balance div in sidebar footer |
| `channel/web/static/js/console.js` | `fetchBalances()` function + timers |

## 🗑️ Uninstall

```bash
python install.py --uninstall
```

Restores original files from the backup directory.

## ⚙️ Supported Providers

| Provider | Config Key | Balance API |
|----------|-----------|-------------|
| **DeepSeek** | `deepseek_api_key` | `/user/balance` |
| **Kimi (Moonshot)** | `moonshot_api_key` | `/v1/users/me/balance` |

> More providers coming soon — PRs welcome!

## 📄 License

MIT

---

*Made with 🎸 by AsianCopper & BocchiBot*
