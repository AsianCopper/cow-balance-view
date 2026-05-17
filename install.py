#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BocchiBot API Balance View — Installer
Adds real-time API balance monitoring to the chatgpt-on-wechat Web console.

Usage:
    python install.py                  # Install (auto-detect path)
    python install.py --path <dir>     # Specify chatgpt-on-wechat root
    python install.py --uninstall      # Uninstall (restore from backup)
    python install.py --backup-only    # Backup original files only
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
    """Auto-detect chatgpt-on-wechat project root"""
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

    # Candidate paths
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
            print(f"  ✓ Backed up {rel_path} → {bak_name}")

    # Write manifest
    manifest_path = os.path.join(backup_path, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"  ✓ Manifest written to {manifest_path}")
    return backup_path


def restore_backup(root):
    """Restore original files from backup"""
    backup_path = os.path.join(root, BACKUP_DIR)
    manifest_path = os.path.join(backup_path, "manifest.json")
    if not os.path.isfile(manifest_path):
        print("  ✗ No backup manifest found. Nothing to restore.")
        return False

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    for key, info in manifest.items():
        bak_file = os.path.join(backup_path, info["backup"])
        target = os.path.join(root, info["original"])
        if os.path.isfile(bak_file):
            shutil.copy2(bak_file, target)
            print(f"  ✓ Restored: {info['original']}")
        else:
            print(f"  ✗ Backup missing: {info['backup']}")

    print(f"  ✓ All files restored. Delete backup dir to clean up: {backup_path}")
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
    Insert new_code after the marker line in file.
    Skips if the new code already exists (idempotent).
    """
    if not os.path.isfile(filepath):
        print(f"  ✗ File not found: {filepath}")
        return False

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Check if already patched (using first 80 chars as fingerprint)
    fingerprint = new_code.strip()[:80]
    if fingerprint in content:
        print(f"  → Already installed, skipped: {description or filepath}")
        return True

    # Find marker
    if marker not in content:
        print(f"  ✗ Marker '{marker}' not found in {filepath}")
        return False

    # Insert after marker
    new_content = content.replace(marker, marker + "\n" + new_code.strip(), 1)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)

    print(f"  ✓ Patched: {description or filepath}")
    return True


def install(root):
    """Main installation flow"""
    print(f"\n{'='*50}")
    print(f"  {PROJECT_NAME} v{VERSION}")
    print(f"  Project path: {root}")
    print(f"{'='*50}\n")

    # 1. Backup
    print("[1/4] Backing up original files...")
    make_backup(root)

    # 2. Backend: web_channel.py
    print("\n[2/4] Installing backend balance API...")
    backend_path = os.path.join(root, TARGETS["backend"])
    marker_backend = "class VersionHandler:"
    patch_file(backend_path, marker_backend, BACKEND_PATCH.strip() + "\n", "web_channel.py (BalanceHandler)")

    # Add route
    print("  Adding route...")
    with open(backend_path, "r", encoding="utf-8") as f:
        content = f.read()
    route_marker = "'/api/version', 'VersionHandler',"
    route_new = "'/api/balances', 'BalanceHandler',"
    if route_new not in content:
        content = content.replace(route_marker, route_marker + "\n            " + route_new, 1)
        with open(backend_path, "w", encoding="utf-8") as f:
            f.write(content)
        print("  ✓ Route added")
    else:
        print("  → Route exists, skipped")

    # 3. HTML: chat.html
    print("\n[3/4] Installing sidebar balance HTML...")
    html_path = os.path.join(root, TARGETS["html"])
    marker_html = "<!-- Sidebar Footer -->"
    patch_file(html_path, marker_html, HTML_PATCH.strip() + "\n", "chat.html (sidebar balance)")

    # 4. JS: console.js
    print("\n[4/4] Installing frontend balance script...")
    js_path = os.path.join(root, TARGETS["js"])

    # Find initApp function end
    print("  Adding fetchBalances function...")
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
            print("  ✓ fetchBalances function added")
        else:
            print("  ✗ Cannot locate insertion point")
    else:
        print("  → fetchBalances exists, skipped")

    # Add calls inside initApp
    print("  Adding auto-refresh timer...")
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
            "    // First fetch on load\n    fetchBalances();\n    // Auto-refresh every 60s\n    setInterval(fetchBalances, 60000);\n\n    " + call_marker,
            1
        )
        with open(js_path, "w", encoding="utf-8") as f:
            f.write(js_content)
        print("  ✓ Auto-refresh timer added")
    elif "fetchBalances();" in js_content:
        print("  → Auto-refresh exists, skipped")

    # Refresh after conversation completes
    response_marker = "} else if (sessionPanelOpen) {"
    if response_marker in js_content and "fetchBalances(true)" not in js_content:
        response_code = """
                // Refresh balance after conversation completes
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
        print("  ✓ Post-chat refresh added")
    else:
        print("  → Post-chat refresh exists, skipped")

    print(f"\n{'='*50}")
    print(f"  ✅ Installation complete! Restart chatgpt-on-wechat to apply.")
    print(f"  ⚠️  Backups stored at: {os.path.join(root, BACKUP_DIR)}")
    print(f"  💡 To uninstall: python install.py --uninstall")
    print(f"{'='*50}\n")


def main():
    import argparse

    parser = argparse.ArgumentParser(description=f"{PROJECT_NAME} v{VERSION} — Install/Uninstall API balance viewer")
    parser.add_argument("--path", help="Path to chatgpt-on-wechat root directory")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall (restore from backup)")
    parser.add_argument("--backup-only", action="store_true", help="Backup original files only")
    args = parser.parse_args()

    if args.uninstall:
        root = args.path or find_project_root()
        if not root:
            print("✗ Cannot find chatgpt-on-wechat directory. Use --path to specify.")
            sys.exit(1)
        print(f"\nRestoring from backup: {root}\n")
        restore_backup(root)
        return

    root = args.path or find_project_root()
    if not root:
        print("✗ Cannot find chatgpt-on-wechat directory.")
        print("  Use --path to specify the project root.")
        print("  Example: python install.py --path D:/chatgpt-on-wechat")
        sys.exit(1)

    if args.backup_only:
        print(f"\nBackup only: {root}\n")
        make_backup(root)
        return

    install(root)


if __name__ == "__main__":
    main()
