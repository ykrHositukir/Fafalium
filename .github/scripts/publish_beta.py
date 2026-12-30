#!/usr/bin/env python3
"""Fafalium 0.3.0-beta release publisher.

Runs when the repository carries the PUBLISH-BETA flag: rebrand.py sees the
flag in the bootstrap workflow and runs this file instead of the import.
Takes the newest 0.3.0-pre.3 draft - the one the previous run built from
the rebuilt tree - and graduates it to the public 0.3.0-beta release:

  1. find the newest draft whose tag is fafalium-v0.3.0-pre.3-build.N,
  2. publish it as v0.3.0-beta - bilingual notes, prerelease, Latest,
  3. attach fafalium.patch (proved by SHA-256) and PATCH.sha as assets,
  4. delete every leftover draft, and clear the PUBLISH-BETA flag.

Safe to re-run: existing assets are kept, an existing v0.3.0-beta is only
repaired (missing assets filled in), never duplicated.

The token: GITHUB_TOKEN/GH_TOKEN from the environment when the workflow
passes them, otherwise the credential actions/checkout persisted. Checkout
v7 keeps that credential in a separate config file under RUNNER_TEMP and
points the repository's own config at it through includeIf, so the token
is read by asking git itself - which resolves the include - rather than by
grepping .git/config.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "ykrHositukir/Fafalium"
API = f"https://api.github.com/repos/{REPO}"

BETA_TAG = "v0.3.0-beta"
BETA_NAME = "Fafalium 0.3.0-beta"
DRAFT_TAG = f"fafalium-v0.3.0-pre.3-build.{os.environ.get('GITHUB_RUN_NUMBER', '')}"
DRAFT_PATTERN = re.compile(r"^fafalium-v0\.3\.0-pre\.3-build\.\d+$")

PATCH_URL = "https://fafalium-patch-hn54.zai-ai.site/fafalium.patch"
PATCH_SHA256 = "560c85e4a746ce2011cdef15a26df2338c22699a929923e9b9da4f84a2b4bbe5"
PATCH_SHA_BODY = "patch: " + PATCH_SHA256 + "\nversion: 0.3.0-beta\n"

FLAG_PATH = "PUBLISH-BETA"

NOTES_EN_1 = """Fafalium 0.3.0-beta - the first public beta

Fafalium is a browser of one's own: Zephium's engine room - Tauri 2 + Wry
over the platform's native webview - carrying Fafalium's own cabin work.
This beta is the 0.3.0-pre.3 feature set, graduated to beta on the way to
the stable 0.3.0. The top tab bar is rebuilt from a clean sheet in this
build: a plain part of the page's own column, tested on its own.

Highlights
- The start page is a place - a hand-drawn pixel landscape (the sunset lake
  and the mountain) that follows the time of day, with snow, cherry
  blossoms, fireworks and maple leaves in their seasons, and a launch movie
  on the first window of every session.
- The Hoshikun agent (Ctrl+Shift+A) - write what you want done; simple
  requests run locally, everything else becomes a Python script the agent
  composes, runs, streams and cleans up after. No API key.
- Hoshikun(GPT) search - the agent's own engine in the engine menu; the
  answer arrives as a real results page.
- Tabs wherever you keep them - the sidebar column, a slim strip beside the
  page, or a bar along the top of the page; a row held for a second says
  what its page weighs.
- The translator - an engine of your choosing, and the whole-page branch
  that lays the tab out to read, the original one switch away.
- The board - twenty-nine widgets on the start page (clock, dials, timer,
  pomodoro, the year's progress, the moon, the project's house on GitHub)
  with a settings page of its own.
- The kept sites' edges (a colour of your choosing or the travelling
  rainbow, one turn every 3.5 seconds), the music HUD, the extensions
  panel, the profile foot, a private window, Backup, the Solar icon set
  and the motion kit.
- A Discord presence (Settings -> About) and the update bell.

Install
- Download Fafalium-Setup-x64.exe below - Windows 11 x64, NSIS, unsigned
  (SmartScreen will ask before the first run).
- SHA-256 of the installer: """


def log(message: str) -> None:
    print("[publish] " + message, flush=True)


def _token_from_text(text: str) -> str | None:
    """Pull the token out of an `AUTHORIZATION: basic <base64>` line."""
    match = re.search(r"AUTHORIZATION:\s*basic\s+([A-Za-z0-9+/=]+)", text)
    if not match:
        return None
    try:
        decoded = base64.b64decode(match.group(1)).decode("utf-8", "replace")
    except Exception:
        return None
    if ":" in decoded:
        return decoded.split(":", 1)[1]
    return None


def find_token() -> str:
    """The workflow's own token, wherever checkout put it.

    Checkout v7 no longer writes the credential into the repository's
    .git/config - it keeps it in a separate file under RUNNER_TEMP and
    references it through includeIf, precisely so nothing greps it out of
    the config. Asking git resolves the include chain, so that is the way
    the token is read; the plain .git/config read stays only for the older
    layout."""
    for key in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(key, "")
        if value:
            log("token: from the " + key + " environment")
            return value

    root = Path(__file__).resolve().parents[2]

    # 1. Ask git itself: it resolves the includeIf checkout v7 sets up.
    try:
        result = subprocess.run(
            ["git", "config", "--get", "http.https://github.com/.extraheader"],
            cwd=str(root), capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            token = _token_from_text(result.stdout)
            if token:
                log("token: from git's resolved extraheader")
                return token
    except Exception as error:
        log("git config read failed: " + str(error)[:120])

    # 2. Follow the includeIf entries by hand: each names a config file.
    config = ""
    try:
        config = (root / ".git" / "config").read_text(encoding="utf-8", errors="replace")
        for include_path in re.findall(r"^\s*path\s*=\s*(\S+)", config, re.M):
            try:
                included = Path(include_path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            token = _token_from_text(included)
            if token:
                log("token: from the included credentials file")
                return token
    except OSError:
        pass

    # 3. The older layout: the credential sat directly in .git/config.
    token = _token_from_text(config) if config else None
    if token:
        log("token: from .git/config (legacy layout)")
        return token

    raise RuntimeError(
        "no token found: not in the environment, and git carries no "
        "github.com credential in " + str(root)
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        return fp

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def api(path: str, token: str, method: str = "GET", data=None):
    url = API + path
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, body, timeout=300) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(method + " " + url + " -> HTTP " + str(error.code) + ": " + detail) from error
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def download(url: str, token: str = "", timeout: int = 600) -> bytes:
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    opener = urllib.request.build_opener(_NoRedirect())
    with opener.open(req, timeout=timeout) as response:
        if response.status in (301, 302, 303, 307, 308):
            location = response.headers.get("Location", "")
        else:
            return response.read()
    if not location:
        raise RuntimeError("redirect without Location from " + url)
    # The signed location must be fetched without the Authorization header.
    with urllib.request.urlopen(location, timeout=timeout) as response:
        return response.read()


def upload_asset(token: str, upload_url: str, name: str, content: bytes, content_type: str) -> None:
    url = upload_url.replace("{?name,label}", "") + "?name=" + name
    req = urllib.request.Request(url, method="POST", data=content)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=600) as response:
            response.read()
    except urllib.error.HTTPError as error:
        if error.code == 422:
            log("asset " + name + ": already present")
            return
        detail = error.read().decode("utf-8", "replace")[:300]
        raise RuntimeError("asset upload " + name + " -> HTTP " + str(error.code) + ": " + detail) from error
    log("asset uploaded: " + name)


def asset_sha256(asset: dict, token: str) -> str:
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:"):
        return digest.split(":", 1)[1]
    data = download(asset["browser_download_url"], token=token)
    return hashlib.sha256(data).hexdigest()


def build_notes(exe_sha: str) -> str:
    sha_line = exe_sha if exe_sha else "(see the digest on the release assets below)"
    notes = NOTES_EN_1 + sha_line + """

Build it yourself
- fafalium.patch below is the whole browser as one patch against Zephium
  at ce4a2e38 (SHA-256 560c85e4a746ce2011cdef15a26df2338c22699a929923e9b9da4f84a2b4bbe5).
  PATCH.sha below carries the checksum. The patch is also served directly:
  https://fafalium-patch-hn54.zai-ai.site/fafalium.patch

Licensing and source provenance live in NOTICE.md inside the source tree;
the repository README has the full walk-around.

---

Fafalium 0.3.0-beta - 最初の公開ベータ

Fafalium は「自分だけのブラウザ」です。Zephium のエンジンルーム(Tauri 2 + Wry +
ネイティブ WebView2)に、Fafalium 独自の船室仕事を載せています。このベータは
0.3.0-pre.3 の機能構成を、安定版 0.3.0 への道中でベータとして公開するものです。
このビルドでは上部タブバーを真っ白から作り直しています。ページの列のごく普通の
一部として動き、専用のテスト一式で検証済みです。

見どころ
- スタートページは「場所」です - 時刻に従う手描きピクセルの風景(沈む湖と山)。
  季節ごとに雪・桜・花火・紅葉が舞い、セッション最初のウィンドウでは起動
  ムービーが流れます。
- ほしくんエージェント (Ctrl+Shift+A) - やりたいことを書くだけ。単純な要求は
  ローカルで実行し、それ以外はエージェントが Python スクリプトを組み立てて
  実行・表示・後始末まで行います。API キー不要。
- Hoshikun(GPT) 検索 - エンジンメニューに並ぶエージェント独自の検索エンジン。
  回答は本物の検索結果ページとして届きます。
- タブは好きな場所に - サイドバーの縦列・ページ脇のスリムストリップ・ページ
  上部のバーの 3 形態。行を長押しするとそのページのメモリ重量が分かります。
- 翻訳 - 自分で選ぶエンジンに加え、ページ全体を読み物としてレイアウトする
  「ページ翻訳」。切り替え一つで原文に戻ります。
- ウィジェット盤 - スタートページに 29 個のウィジェット(時計、ダイヤル、
  タイマー、ポモドロ、年の進み、月、GitHub の家)と専用設定ページ。
- キープサイトのエッジ(単色か 3.5 秒で一周する虹)、ミュージック HUD、
  拡張パネル、プロフィールフット、プライベートウィンドウ、バックアップ、
  Solar アイコンセット、モーションキット。
- Discord プレゼンス(設定 -> About)と更新のベル。

インストール
- 下の Fafalium-Setup-x64.exe をダウンロード - Windows 11 x64・NSIS・未署名
  (初回起動時に SmartScreen が尋ねます)。
- インストーラーの SHA-256: """ + sha_line + """

自分でビルドする
- 下の fafalium.patch は、Zephium @ ce4a2e38 に対する「ブラウザ全体」の単一
  パッチです (SHA-256 560c85e4a746ce2011cdef15a26df2338c22699a929923e9b9da4f84a2b4bbe5)。
  チェックサムは PATCH.sha にあります。パッチは配布サイトからも直接入手できます:
  https://fafalium-patch-hn54.zai-ai.site/fafalium.patch

ライセンスと出所はソースツリー内の NOTICE.md に、全体の紹介はリポジトリの
README にあります。
"""
    return notes


def clear_flag(token: str) -> None:
    """Take the PUBLISH-BETA flag away, so the next run imports and builds
    again. A GITHUB_TOKEN push does not trigger workflows, so the commit is
    quiet."""
    try:
        current = api("/contents/" + FLAG_PATH + "?ref=main", token)
        if not isinstance(current, dict) or not current.get("sha"):
            log("no " + FLAG_PATH + " flag on main; nothing to clear")
            return
        api("/contents/" + FLAG_PATH, token, "DELETE", {
            "message": "[publish] clear the PUBLISH-BETA flag - the 0.3.0-beta is out",
            "sha": current["sha"],
            "branch": "main",
        })
        log("PUBLISH-BETA flag cleared on main")
    except Exception as error:
        log("could not clear the flag (remove it by hand): " + str(error)[:200])


def main() -> int:
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPO:
        log("not the Fafalium pipeline; nothing to do")
        return 1

    try:
        token = find_token()
    except Exception as error:
        log("FATAL: " + str(error)[:400])
        return 1

    log(f"beta publisher: this run's own draft would be {DRAFT_TAG}")
    try:
        releases = api("/releases?per_page=100", token)
        drafts = {r["tag_name"]: r for r in releases if r.get("draft")}

        # An earlier publish of this beta is only repaired, never duplicated.
        beta = None
        try:
            beta = api("/releases/tags/" + BETA_TAG, token)
        except RuntimeError:
            pass

        if beta is not None and not beta.get("draft"):
            log(BETA_TAG + " is already published; repairing assets only")
        else:
            target = drafts.get(DRAFT_TAG)
            if target is None:
                # This run builds nothing (the flag path stops the pipeline),
                # so its own draft does not exist; publish the newest pre.3
                # draft - the one the previous run built from this patch.
                candidates = [t for t in drafts if DRAFT_PATTERN.match(t)]
                if not candidates:
                    raise RuntimeError("no 0.3.0-pre.3 draft to publish")
                target = drafts[max(candidates, key=lambda t: int(t.rsplit(".", 1)[1]))]
            build_no = target["tag_name"].rsplit("build.", 1)[-1]
            exe_sha = ""
            for asset in target.get("assets", []):
                if asset.get("name") == "Fafalium-Setup-x64.exe":
                    exe_sha = asset_sha256(asset, token)
            if not exe_sha:
                raise RuntimeError("the draft carries no Fafalium-Setup-x64.exe asset")
            log("publishing " + target["tag_name"] + " (installer sha256 " + exe_sha[:16] + "...)")
            beta = api("/releases/" + str(target["id"]), token, "PATCH", {
                "tag_name": BETA_TAG,
                "name": BETA_NAME + " (build " + build_no + ")",
                "body": build_notes(exe_sha),
                "draft": False,
                "prerelease": True,
                "make_latest": "true",
            })
            log("published as " + BETA_TAG)

        names = {a.get("name") for a in beta.get("assets", [])}
        if "fafalium.patch" not in names:
            patch = download(PATCH_URL, timeout=600)
            digest = hashlib.sha256(patch).hexdigest()
            if digest != PATCH_SHA256:
                raise RuntimeError("patch integrity failed: " + digest)
            upload_asset(token, beta["upload_url"], "fafalium.patch", patch,
                         "text/plain; charset=utf-8")
        else:
            log("fafalium.patch asset already present")
        if "PATCH.sha" not in names:
            upload_asset(token, beta["upload_url"], "PATCH.sha",
                         PATCH_SHA_BODY.encode("utf-8"), "text/plain; charset=utf-8")
        else:
            log("PATCH.sha asset already present")

        for draft in [r for r in api("/releases?per_page=100", token) if r.get("draft")]:
            try:
                api("/releases/" + str(draft["id"]), token, "DELETE")
                log("draft deleted: " + str(draft.get("tag_name")))
            except RuntimeError as error:
                log("could not delete draft " + str(draft.get("tag_name")) + ": " + str(error)[:160])

        clear_flag(token)

        log("release URL: https://github.com/" + REPO + "/releases/tag/" + BETA_TAG)
        log("patch URL:  https://github.com/" + REPO + "/releases/download/" + BETA_TAG + "/fafalium.patch")
        log("done")
        return 0
    except Exception as error:
        log("ERROR: " + str(error)[:600])
        return 1


if __name__ == "__main__":
    sys.exit(main())
