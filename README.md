# Balance View

A lightweight plugin that adds real-time API balance monitoring to the [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat) Web console sidebar.

Display remaining credits for DeepSeek, Kimi (Moonshot) and other API providers with automatic refresh and zero configuration.

## Features

- Live balances in the sidebar for multiple API providers
- Auto-refresh every 60 seconds
- Post-conversation balance update
- Reads existing API keys from config.json automatically
- Non-invasive patching with backup and one-click uninstall

## Installation

### Prerequisites

- A working [chatgpt-on-wechat](https://github.com/zhayujie/chatgpt-on-wechat) instance
- Python 3.7+

### Quick Install

```bash
git clone https://github.com/AsianCopper/cow-balance-view.git
cd cow-balance-view
python install.py
```

If auto-detection fails, specify the path manually:

```bash
python install.py --path /path/to/chatgpt-on-wechat
```

Restart the chatgpt-on-wechat server after installation.

### Manual Install

Reference patches are available in the `patches/` directory:

| File | Modification |
|------|-------------|
| `channel/web/web_channel.py` | Add `BalanceHandler` class and route |
| `channel/web/chat.html` | Insert balance display div in sidebar |
| `channel/web/static/js/console.js` | Add `fetchBalances()` function and refresh logic |

## Uninstall

```bash
python install.py --uninstall
```

Restores original files from the backup directory.

## Supported Providers

| Provider | Config Key | Balance API |
|----------|-----------|-------------|
| DeepSeek | `deepseek_api_key` | `/user/balance` |
| Kimi (Moonshot) | `moonshot_api_key` | `/v1/users/me/balance` |

Additional providers can be added by extending the `BalanceHandler` class.

## License

MIT
