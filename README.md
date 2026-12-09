# TOPIX 急落シグナル通知システム

TOPIX構成銘柄（約2,100銘柄）を対象に、**直近5営業日の高値→安値が -15% 以上下落した銘柄の割合**を平日の取引時間中に計算し、20%（二割）を超えたとき Discord Webhook で通知する。

## シグナル仕様

| パラメータ     | 値                                      |
| -------------- | --------------------------------------- |
| 対象           | TOPIX全構成銘柄                         |
| 計算期間       | 直近5営業日                             |
| 急落判定       | 期間内高値 → 期間内安値が **-15% 以上** |
| 発動条件       | 急落銘柄が全体の **20% 以上**           |
| 実行タイミング | 平日 12:00 / 15:00 JST（cron-job.org から起動） |
| 通知           | 12:00 は**点灯したときだけ**、15:00 は**点灯・消灯どちらでも毎回** |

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

通知の届き方を確かめたいときは「消灯時も Discord に通知する」にチェックを入れて実行する（消灯中でも通知が届く）。

### 5. 定期実行の設定（cron-job.org）

GitHub の定期実行は混んでいると数時間遅れるため、無料サービス **cron-job.org** に「平日12:00と15:00にワークフローを起動して」と頼む。
作業は **A → B → C** の3つ。15分ほどで終わる。

#### A. GitHub で「合鍵（トークン）」を作る

cron-job.org が GitHub のワークフローを動かすための鍵。

1. https://github.com/settings/personal-access-tokens/new を開く
2. 次のように入力する
   - **Token name**：`cron-job` など何でもよい
   - **Expiration**：`1 year` など（期限が切れたら作り直して、B の手順7を貼り替える）
   - **Repository access**：`Only select repositories` を選び、このリポジトリを選ぶ
   - **Permissions**：`Add permissions` → `Actions` を追加し、右側を **`Read and write`** にする（ほかは触らない）
3. 一番下の **`Generate token`** を押す
4. `github_pat_...` で始まる文字列が出るので **コピーしてメモ帳に貼っておく**（この画面を閉じると二度と見られない）

#### B. cron-job.org にジョブを登録する

1. https://cron-job.org を開き、右上の **Sign up** で無料アカウントを作ってログイン
2. **`CREATE CRONJOB`** を押す
3. **Title**：`TOPIX急落シグナル`
4. **URL**：次をそのまま貼る
   ```
   https://api.github.com/repos/yamamura000000/workspace/actions/workflows/topix_signal.yml/dispatches
   ```
5. **Execution schedule**：`Custom` を選び
   - Days of week：**月〜金** だけチェック
   - Hours：**12** と **15**（2つ選ぶ）
   - Minutes：**0**
6. 画面上の **`ADVANCED`** タブに切り替える
7. **Headers**：`ADD` を3回押して、次の3行を入れる

   | Key | Value |
   | --- | ----- |
   | `Authorization` | `Bearer github_pat_...`（A でコピーした文字列。`Bearer` と半角スペースを忘れずに） |
   | `Accept` | `application/vnd.github+json` |
   | `X-GitHub-Api-Version` | `2022-11-28` |

8. **Time zone**：`Asia/Tokyo`
9. **Request method**：`POST`
10. **Request body**：次をそのまま貼る
    ```
    {"ref":"main"}
    ```
11. **`CREATE`**（保存）を押す

#### C. 動くか試す

1. 作ったジョブの **`TEST RUN`** → **`START TEST RUN`** を押す
2. 結果を見る
   - **`204`** → 成功。GitHub の Actions タブに新しい実行が出る（消灯中なら Discord には何も届かない）
   - **`401`** → B の手順7のトークンが間違っている（`Bearer ` の付け忘れが多い）
   - **`403`** → A の権限が `Actions: Read and write` になっていない
   - **`404`** → B の手順4の URL か、A で選んだリポジトリが違う
   - **`422`** → B の手順10の `{"ref":"main"}` が抜けている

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
