# TOPIX 急落シグナル通知システム

TOPIX構成銘柄（約2,100銘柄）を対象に、**直近5営業日の高値→安値が -15% 以上下落した銘柄の割合**を毎日計算し、20%（二割）を超えたとき LINE Notify で通知する。

## シグナル仕様

| パラメータ     | 値                                      |
| -------------- | --------------------------------------- |
| 対象           | TOPIX全構成銘柄                         |
| 計算期間       | 直近5営業日                             |
| 急落判定       | 期間内高値 → 期間内安値が **-15% 以上** |
| 発動条件       | 急落銘柄が全体の **20% 以上**           |
| 実行タイミング | 平日 16:00 JST（東京市場クローズ後）    |

---

## セットアップ手順

### 1. LINE Notify トークンの取得

1. [LINE Notify](https://notify-bot.line.me/ja/) にアクセスしてログイン
2. 「マイページ」→「トークンを発行する」をクリック
3. トークン名を入力し、「1:1でLINE Notifyから通知を受け取る」を選択
4. 発行されたトークンをコピーして控えておく

### 2. GitHub リポジトリの作成と設定

```bash
# リポジトリを GitHub に push（private）
git init
git add .
git commit -m "initial commit"
gh repo create topix-signal --private --source=. --push
```

### 3. GitHub Secrets への LINE トークン登録

GitHub リポジトリの `Settings > Secrets and variables > Actions > New repository secret` から登録：

| Secret名            | 値                      |
| ------------------- | ----------------------- |
| `LINE_NOTIFY_TOKEN` | 手順1で取得したトークン |

### 4. 動作確認（手動実行）

GitHub リポジトリの `Actions` タブ → `TOPIX急落シグナル検出` → `Run workflow`

- `force_notify` を `true` にすると、シグナル未発動でも LINE に通知が届く（初期テスト用）

---

## ローカル実行

Dev Container 外（ファイアウォール制限なし）の環境で実行可能。

```bash
pip install -r requirements.txt

# 通常実行
LINE_NOTIFY_TOKEN=your_token python topix_signal.py

# シグナル未発動でも強制通知
LINE_NOTIFY_TOKEN=your_token python topix_signal.py --force-notify

# ネット接続不要のドライラン（ロジック確認のみ）
. .venv/bin/activate
python topix_signal.py
```

> **注意**: Dev Container 内はファイアウォールにより Yahoo Finance への接続がブロックされています。`--dry-run` オプションでロジックのみ確認してください。

---

## 実行コスト

GitHub Actions (private repo) の無料枠は **月2,000分**。本スクリプトは1回あたり約3〜5分で完了するため、平日20営業日で最大100分程度の消費となり、無料枠内で運用可能です。
