# TOPIX 急落シグナル通知システム

TOPIX構成銘柄（約2,100銘柄）を対象に、**直近5営業日の高値→安値が -15% 以上下落した銘柄の割合**を毎日計算し、20%（二割）を超えたとき Discord Webhook で通知する。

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

### 1. Discord Webhook URL の取得

1. Discord でサーバー（または個人用サーバー）を開く
2. 通知を受け取りたいチャンネルを右クリック → **チャンネルの編集**
3. **連携サービス** → **ウェブフック** → **新しいウェブフック**
4. **ウェブフックURLをコピー**

### 2. GitHub リポジトリの作成と設定

```bash
# リポジトリを GitHub に push（private）
git init
git add .
git commit -m "initial commit"
gh repo create topix-signal --private --source=. --push
```

### 3. GitHub Secrets への Webhook URL 登録

GitHub リポジトリの `Settings > Secrets and variables > Actions > New repository secret` から登録：

| Secret名               | 値                      |
| ---------------------- | ----------------------- |
| `DISCORD_WEBHOOK_URL`  | 手順1で取得した Webhook URL |

### 4. 動作確認（手動実行）

GitHub リポジトリの `Actions` タブ → `TOPIX急落シグナル検出` → `Run workflow`

---

## ローカル実行

Dev Container 外（ファイアウォール制限なし）の環境で実行可能。

```bash
pip install -r requirements.txt

# .env ファイルに Webhook URL を設定（.env.example をコピーして編集）
cp .env.example .env
# DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/... を記入

# 通常実行（.env が自動で読み込まれる）
. .venv/bin/activate
python topix_signal.py

# ネット接続不要のドライラン（ロジック確認のみ）
python topix_signal.py --dry-run
```

> **注意**: Dev Container 内はファイアウォールにより Yahoo Finance への接続がブロックされています。`--dry-run` オプションでロジックのみ確認してください。

---

## 実行コスト

GitHub Actions (private repo) の無料枠は **月2,000分**。本スクリプトは1回あたり約3〜5分で完了するため、平日20営業日で最大100分程度の消費となり、無料枠内で運用可能です。
