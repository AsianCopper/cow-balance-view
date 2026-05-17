#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BocchiBot API Balance View — Installer
为 chatgpt-on-wechat 的 Web 控制台添加 API 余额显示功能。

用法:
    python install.py                  # 安装（自动查找路径）
    python install.py --path <目录>    # 指定 chatgpt-on-wechat 路径
    python install.py --uninstall      # 卸载（恢复备份）
    python install.py --backup-only    # 仅备份原始文件
"""

import os
import sys
import json
import shutil
import hashlib

# ── 配置 ──────────────────────────────────────────────
PROJECT_NAME = "BocchiBot Balance View"
VERSION = "1.0.0"
BACKUP_DIR = ".balance-view-backup"

# ── 需要修改的文件（相对 chatgpt-on-wechat 根目录） ──
TARGETS = {
    "backend": "channel/web/web_channel.py",
    "html": "channel/web/chat.html",
    "js": "channel/web/static/js/console.js",
}


def find_project_root(start=None):
    """自动寻找 chatgpt-on-wechat 项目根目录"""
    if start and os.path.isdir(os.path.join(start, "channel", "web")):
        return os.path.abspath(start)

    candidates = [
        os.path.expanduser("~/chatgpt-on-wechat"),
        os.path.expanduser("~/cow/chatgpt-on-wechat"),
        os.path.expanduser("~"),
    ]
    # 扫描当前目录及父目录
    cwd = os.path.abspath(os.getcwd())
    d = cwd
    while True:
        if os.path.isdir(os.path.join(d, "channel", "web")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent

    # 候选路径
    for c in candidates:
        if os.path.isfile(os.path.join(c, "app.py")) or os.path.isdir(os.path.join(c, "channel", "web")):
            return os.path.abspath(c)

    return None


def file_sha256(path):
    """计算文件 SHA256"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_backup(root):
    """备份原始文件"""
    backup_path = os.path.join(root, BACKUP_DIR)
    os.makedirs(backup_path, exist_ok=True)

    manifest = {}
    for key, rel_path in TARGETS.items():
        src = os.path.join(root, rel_path)
        if os.path.isfile(src):
            sha = file_sha256(src)
            bak_name = f"{key}_{sha[:12]}.bak"
            bak_dst = os.path.join(backup_path, bak_name)
            shutil.copy2(src, bak_dst)
            manifest[key] = {
                "original": rel_path,
                "backup": bak_name,
                "sha256": sha,
            }
            print(f"  ✓ 已备份 {rel_path} → {bak_name}")

    # 写 manifest
    manifest_path = os.path.join(backup_path, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"  ✓ 备份清单已写入 {manifest_path}")
    return backup_path


def restore_backup(root):
    """从备份恢复原始文件"""
    backup_path = os.path.join(root, BACKUP_DIR)
    manifest_path = os.path.join(backup_path, "manifest.json")
    if not os.path.isfile(manifest_path):
        print("  ✗ 未找到备份清单，无法恢复")
        return False

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    for key, info in manifest.items():
        bak_file = os.path.join(backup_path, info["backup"])
        target = os.path.join(root, info["original"])
        if os.path.isfile(bak_file):
            shutil.copy2(bak_file, target)
            print(f"  ✓ 已恢复: {info['original']}")
        else:
            print(f"  ✗ 备份文件缺失: {info['backup']}")

    print(f"  ✓ 还原完成！如需彻底移除，可删除备份目录: {backup_path}")
    return True


# ══════════════════════════════════════════════════════
# 补丁代码
# ══════════════════════════════════════════════════════

BACKEND_PATCH = '''
class BalanceHandler:
    _cache = {"data": None, "timestamp": 0}
    _CACHE_TTL = 60  # seconds

    def GET(self):
        _require_auth()
        web.header('Content-Type', 'application/json; charset=utf-8')
        web.header('Cache-Control', 'no-cache')

        params = web.input(refresh='')
        force_refresh = params.refresh == '1'

        now = time.time()
        if not force_refresh and self._cache["data"] and (now - self._cache["timestamp"]) < self._CACHE_TTL:
            return json.dumps(self._cache["data"])

        import urllib.request
        import urllib.error

        result = {"providers": {}}

        # ---- DeepSeek ----
        ds_key = conf().get("deepseek_api_key", "")
        ds_base = conf().get("deepseek_api_base", "https://api.deepseek.com/v1")
        if ds_key:
            try:
                ds_url = ds_base.rstrip("/v1").rstrip("/") + "/user/balance"
                req = urllib.request.Request(
                    ds_url,
                    headers={"Authorization": f"Bearer {ds_key}"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    body = json.loads(resp.read().decode())
                balance_info = (body.get("balance_infos") or [{}])[0]
                total = balance_info.get("total_balance", "0.00")
                result["providers"]["DeepSeek"] = {
                    "available": body.get("is_available", True),
                    "total_balance": total,
                    "granted_balance": balance_info.get("granted_balance", "0.00"),
                    "topped_up_balance": balance_info.get("topped_up_balance", "0.00"),
                }
            except urllib.error.HTTPError as e:
                result["providers"]["DeepSeek"] = {"error": f"HTTP {e.code}"}
            except Exception as e:
                result["providers"]["DeepSeek"] = {"error": str(e)[:100]}
        else:
            result["providers"]["DeepSeek"] = {"error": "no_api_key"}

        # ---- Moonshot (Kimi) ----
        ms_key = conf().get("moonshot_api_key", "")
        ms_base = conf().get("moonshot_base_url", "https://api.moonshot.cn/v1")
        if ms_key:
            try:
                ms_url = ms_base.rstrip("/v1").rstrip("/") + "/v1/users/me/balance"
                req = urllib.request.Request(
                    ms_url,
                    headers={"Authorization": f"Bearer {ms_key}"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    body = json.loads(resp.read().decode())
                data = body.get("data", {})
                result["providers"]["Kimi"] = {
                    "available": body.get("status", True),
                    "available_balance": data.get("available_balance"),
                    "voucher_balance": data.get("voucher_balance"),
                    "cash_balance": data.get("cash_balance"),
                }
            except urllib.error.HTTPError as e:
                result["providers"]["Kimi"] = {"error": f"HTTP {e.code}"}
            except Exception as e:
                result["providers"]["Kimi"] = {"error": str(e)[:100]}
        else:
            result["providers"]["Kimi"] = {"error": "no_api_key"}

        self._cache["data"] = result
        self._cache["timestamp"] = now
        return json.dumps(result)
'''

HTML_PATCH = '''            <!-- API 余额 -->
            <div id="sidebar-balance" class="px-4 py-2 border-t border-slate-200 dark:border-white/10 flex-shrink-0 hidden">
                <div id="balance-content" class="space-y-1.5"></div>
            </div>'''

JS_FETCH_BALANCES = '''
/** 查询各 API 提供商余额并渲染到侧边栏 */
function fetchBalances(force) {
    const container = document.getElementById('sidebar-balance');
    const content = document.getElementById('balance-content');
    if (!container || !content) return;

    const url = force ? '/api/balances?refresh=1' : '/api/balances';
    fetch(url).then(r => r.json()).then(data => {
        const providers = data.providers || {};
        const keys = Object.keys(providers);
        if (keys.length === 0) return;

        container.classList.remove('hidden');
        content.innerHTML = '';

        keys.forEach(name => {
            const info = providers[name];
            const item = document.createElement('div');
            item.className = 'flex items-center justify-between text-[11px]';

            const label = document.createElement('span');
            label.className = 'text-slate-400 dark:text-neutral-500';
            label.textContent = name;

            const value = document.createElement('span');
            if (info.error) {
                if (info.error === 'no_api_key') return;
                value.className = 'text-red-400 dark:text-red-500';
                value.textContent = 'ERR';
                value.title = info.error;
            } else if (name === 'DeepSeek') {
                value.className = 'text-emerald-500 dark:text-emerald-400 font-medium';
                value.textContent = '\\u00a5' + parseFloat(info.total_balance || 0).toFixed(2);
            } else if (name === 'Kimi') {
                const bal = info.available_balance;
                if (bal !== null && bal !== undefined) {
                    value.className = 'text-emerald-500 dark:text-emerald-400 font-medium';
                    value.textContent = '\\u00a5' + parseFloat(bal).toFixed(2);
                } else {
                    value.className = 'text-slate-400 dark:text-neutral-500';
                    value.textContent = 'N/A';
                }
            }

            item.appendChild(label);
            item.appendChild(value);
            content.appendChild(item);
        });

        const validItems = content.querySelectorAll('div:not(:empty)');
        if (validItems.length === 0) container.classList.add('hidden');
    }).catch(() => {});
}
'''


def patch_file(filepath, marker, new_code, description=""):
    """
    在文件中找到 marker 行，在其后插入 new_code。
    如果 new_code 已存在则跳过。
    """
    if not os.path.isfile(filepath):
        print(f"  ✗ 文件不存在: {filepath}")
        return False

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # 检查是否已经打过补丁
    # 用新代码的前 80 个字符作为指纹
    fingerprint = new_code.strip()[:80]
    if fingerprint in content:
        print(f"  → 已安装，跳过: {description or filepath}")
        return True

    # 找到 marker
    if marker not in content:
        print(f"  ✗ 未找到标记 '{marker}' 在 {filepath}")
        return False

    # 在 marker 后插入新代码
    new_content = content.replace(marker, marker + "\n" + new_code.strip(), 1)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)

    print(f"  ✓ 已补丁: {description or filepath}")
    return True


def install(root):
    """主安装流程"""
    print(f"\n{'='*50}")
    print(f"  {PROJECT_NAME} v{VERSION}")
    print(f"  项目路径: {root}")
    print(f"{'='*50}\n")

    # 1. 备份
    print("[1/4] 备份原始文件...")
    make_backup(root)

    # 2. 后端: web_channel.py
    print("\n[2/4] 安装后端余额 API...")
    backend_path = os.path.join(root, TARGETS["backend"])
    marker_backend = "class VersionHandler:"
    patch_file(backend_path, marker_backend, BACKEND_PATCH.strip() + "\n", "web_channel.py (BalanceHandler)")

    # 添加路由
    print("  添加路由...")
    with open(backend_path, "r", encoding="utf-8") as f:
        content = f.read()
    route_marker = "'/api/version', 'VersionHandler',"
    route_new = "'/api/balances', 'BalanceHandler',"
    if route_new not in content:
        content = content.replace(route_marker, route_marker + "\n            " + route_new, 1)
        with open(backend_path, "w", encoding="utf-8") as f:
            f.write(content)
        print("  ✓ 路由已添加")
    else:
        print("  → 路由已存在，跳过")

    # 3. HTML: chat.html
    print("\n[3/4] 安装侧边栏余额 HTML...")
    html_path = os.path.join(root, TARGETS["html"])
    marker_html = "<!-- Sidebar Footer -->"
    patch_file(html_path, marker_html, HTML_PATCH.strip() + "\n", "chat.html (sidebar balance)")

    # 4. JS: console.js
    print("\n[4/4] 安装前端余额脚本...")
    js_path = os.path.join(root, TARGETS["js"])

    # 查找 initApp 函数末尾 —— 在 function initApp() 后加调用
    print("  添加 fetchBalances 函数...")
    with open(js_path, "r", encoding="utf-8") as f:
        js_content = f.read()

    # 插入 fetchBalances 函数（在文件末尾前）
    js_fingerprint = "function fetchBalances(force)"
    if js_fingerprint not in js_content:
        # 在最后一个 "// Initialization" 或文件末尾插入
        init_marker = "// ====================================================================="
        if init_marker in js_content:
            # 找到最后一个这样的标记
            last_pos = js_content.rindex(init_marker)
            before = js_content[:last_pos]
            after = js_content[last_pos:]
            js_content = before + JS_FETCH_BALANCES.strip() + "\n\n" + after
            with open(js_path, "w", encoding="utf-8") as f:
                f.write(js_content)
            print("  ✓ fetchBalances 函数已添加")
        else:
            print("  ✗ 无法定位插入位置")
    else:
        print("  → fetchBalances 已存在，跳过")

    # 在 initApp 末尾添加调用
    print("  添加余额自动刷新...")
    with open(js_path, "r", encoding="utf-8") as f:
        js_content = f.read()

    calls = [
        "fetchBalances();",
        "setInterval(fetchBalances, 60000);",
    ]
    call_marker = "chatInput.focus();"
    if call_marker in js_content and "fetchBalances();" not in js_content:
        js_content = js_content.replace(
            call_marker,
            "    // 首次获取余额\n    fetchBalances();\n    // 每 60s 自动刷新余额\n    setInterval(fetchBalances, 60000);\n\n    " + call_marker,
            1
        )
        with open(js_path, "w", encoding="utf-8") as f:
            f.write(js_content)
        print("  ✓ 自动刷新定时器已添加")
    elif "fetchBalances();" in js_content:
        print("  → 自动刷新已存在，跳过")

    # 对话完成后刷新余额
    response_marker = "} else if (sessionPanelOpen) {"
    if response_marker in js_content and "fetchBalances(true)" not in js_content:
        # 在 else if 块后面加
        response_code = """
                // 对话完成后立即刷新余额
                setTimeout(() => fetchBalances(true), 2000);"""
        js_content = js_content.replace(
            "} else if (sessionPanelOpen) {",
            response_code + "\n                } else if (sessionPanelOpen) {",
            1
        )
        js_content = js_content.replace(
            response_code + "\n                } else if (sessionPanelOpen) {",
            response_code + "\n                } else if (sessionPanelOpen) {",
            1
        )
        with open(js_path, "w", encoding="utf-8") as f:
            f.write(js_content)
        print("  ✓ 对话完成刷新已添加")
    else:
        print("  → 对话完成刷新已存在，跳过")

    print(f"\n{'='*50}")
    print(f"  ✅ 安装完成！请重启 chatgpt-on-wechat 服务生效")
    print(f"  ⚠️  备份文件位于: {os.path.join(root, BACKUP_DIR)}")
    print(f"  💡 如需卸载: python install.py --uninstall")
    print(f"{'='*50}\n")


def main():
    import argparse

    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME} v{VERSION} — 安装/卸载 API 余额显示")
    parser.add_argument("--path", help="chatgpt-on-wechat 项目根目录路径")
    parser.add_argument("--uninstall", action="store_true", help="卸载（从备份恢复）")
    parser.add_argument("--backup-only", action="store_true", help="仅备份原始文件")
    args = parser.parse_args()

    if args.uninstall:
        root = args.path or find_project_root()
        if not root:
            print("✗ 未找到 chatgpt-on-wechat 项目目录，请使用 --path 指定")
            sys.exit(1)
        print(f"\n恢复备份: {root}\n")
        restore_backup(root)
        return

    root = args.path or find_project_root()
    if not root:
        print("✗ 未找到 chatgpt-on-wechat 项目目录")
        print("  请使用 --path 参数指定项目根目录")
        print("  例如: python install.py --path D:/chatgpt-on-wechat")
        sys.exit(1)

    if args.backup_only:
        print(f"\n仅备份: {root}\n")
        make_backup(root)
        return

    install(root)


if __name__ == "__main__":
    main()
