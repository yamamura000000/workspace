#!/usr/bin/env python3
"""
TOPIX急落シグナル検出スクリプト

TOPIX構成銘柄を対象に、直近5営業日の高値から安値への下落率が
-15%以上の銘柄比率を計算し、20%以上でDiscord Webhookへ通知する。
"""

import os
import sys
import argparse
import io
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()


# ─── 定数 ───────────────────────────────────────────────
DRAWDOWN_THRESHOLD = -0.15   # 急落判定: 高値から安値が -15% 以上
SIGNAL_THRESHOLD   = 0.20    # シグナル発動: 急落銘柄が全体の 20% 以上
LOOKBACK_PERIOD    = "5d"    # 直近5営業日
MAX_TICKERS        = 800     # ウエイト上位銘柄数（yfinance負荷軽減）
DAILY_SUMMARY_HOUR = 15      # この時刻(JST)以降の実行は消灯時も通知する

# JPX TOPIX構成銘柄リスト (Excel)
JPX_TOPIX_URL = (
      "https://www.jpx.co.jp/automation/markets/indices/topix/files/topixweight_j.csv"
)


# ─── TOPIX銘柄リスト取得 ──────────────────────────────────
def fetch_topix_tickers() -> list[str]:
    """JPXからTOPIX構成銘柄コードを取得し、yfinance形式(XXXX.T)で返す。"""
    print("JPXからTOPIX構成銘柄リストを取得中...")
    try:
        resp = requests.get(JPX_TOPIX_URL, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[ERROR] JPXダウンロード失敗: {e}", file=sys.stderr)
        sys.exit(1)

    # JPXはShift-JIS形式のCSVを提供
    try:
        df = pd.read_csv(io.BytesIO(resp.content), encoding="shift_jis")
    except Exception as e:
        print(f"[ERROR] CSV解析失敗: {e}", file=sys.stderr)
        sys.exit(1)

    # 「コード」列を探す（列名が変わっても対応できるよう動的に探索）
    code_col = None
    for col in df.columns:
        if str(col).strip() in ("コード", "銘柄コード", "Code"):
            code_col = col
            break

    if code_col is None:
        print(f"[ERROR] 「コード」列が見つかりません。列一覧: {df.columns.tolist()}", file=sys.stderr)
        sys.exit(1)

    # ウエイト列を探す（部分一致でも対応）
    weight_col = None
    for col in df.columns:
        if any(kw in str(col) for kw in ("ウエイト", "構成比率", "比率", "Weight", "weight")):
            weight_col = col
            break

    # コードとウエイトを抽出
    rows = []
    for _, row in df.iterrows():
        code_val = row[code_col]
        try:
            code_str = str(int(float(str(code_val)))).zfill(4)
        except (ValueError, TypeError):
            continue
        if len(code_str) != 4 or not code_str.isdigit():
            continue

        weight = None
        if weight_col is not None:
            try:
                # "0.0059%" のような形式に対応
                weight = float(str(row[weight_col]).replace(",", "").replace("%", ""))
            except (ValueError, TypeError):
                weight = None

        rows.append({"ticker": f"{code_str}.T", "weight": weight})

    if not rows:
        print("[ERROR] 銘柄コードを取得できませんでした。", file=sys.stderr)
        sys.exit(1)

    ticker_df = pd.DataFrame(rows).dropna(subset=["ticker"])

    # ウエイト列があれば降順ソートして上位400銘柄に絞る
    if weight_col is not None and ticker_df["weight"].notna().any():
        ticker_df = ticker_df.sort_values("weight", ascending=False)
        print(f"  全銘柄数: {len(ticker_df)}  → ウエイト上位 {MAX_TICKERS} 銘柄に絞り込み")
    else:
        print(f"  全銘柄数: {len(ticker_df)}  → ウエイト列なし: 先頭 {MAX_TICKERS} 銘柄を使用")

    tickers = ticker_df["ticker"].head(MAX_TICKERS).tolist()
    print(f"  使用銘柄数: {len(tickers)}")
    return tickers


# ─── 株価データ取得 ───────────────────────────────────────
def fetch_price_data(tickers: list[str]) -> pd.DataFrame:
    """yfinanceで直近5営業日のOHLCデータを一括取得する。"""
    print(f"株価データを取得中 ({len(tickers)}銘柄)...")
    raw = yf.download(
        tickers,
        period=LOOKBACK_PERIOD,
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        threads=True,
        progress=False,
    )
    return raw


# ─── シグナル計算 ─────────────────────────────────────────
def calculate_signal(tickers: list[str], price_data: pd.DataFrame) -> dict:
    """
    各銘柄の5日高値→安値ドローダウンを計算し、集計結果を返す。

    Returns:
        dict with keys:
          total        - 有効銘柄数
          flagged      - 急落銘柄数
          ratio        - 急落銘柄比率 (0.0 ~ 1.0)
          signal       - シグナル点灯フラグ (bool)
          flagged_list - 急落銘柄ティッカーのリスト
    """
    flagged = []
    valid = 0

    # 単一銘柄の場合は MultiIndex にならないので正規化
    if len(tickers) == 1:
        ticker = tickers[0]
        if "High" in price_data.columns and "Low" in price_data.columns:
            high = price_data["High"].dropna()
            low  = price_data["Low"].dropna()
            if not high.empty and not low.empty:
                valid += 1
                dd = (low.min() / high.max()) - 1
                if dd <= DRAWDOWN_THRESHOLD:
                    flagged.append(ticker)
    else:
        for ticker in tickers:
            try:
                high = price_data[ticker]["High"].dropna()
                low  = price_data[ticker]["Low"].dropna()
            except (KeyError, TypeError):
                continue

            if high.empty or low.empty:
                continue

            valid += 1
            dd = (low.min() / high.max()) - 1
            if dd <= DRAWDOWN_THRESHOLD:
                flagged.append(ticker)

    ratio = len(flagged) / valid if valid > 0 else 0.0

    return {
        "total":        valid,
        "flagged":      len(flagged),
        "ratio":        ratio,
        "signal":       ratio >= SIGNAL_THRESHOLD,
        "flagged_list": flagged,
    }


# ─── Discord Webhook 通知 ────────────────────────────────
def send_discord(message: str) -> None:
    """Discord Webhookにメッセージを送信する。"""
    url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not url:
        print("[WARN] DISCORD_WEBHOOK_URL が設定されていません。通知をスキップします。")
        return

    try:
        resp = requests.post(
            url,
            json={"content": message},
            timeout=10,
        )
        resp.raise_for_status()
        print("Discord 通知送信完了")
    except requests.RequestException as e:
        print(f"[ERROR] Discord 通知送信失敗: {e}", file=sys.stderr)


def build_message(result: dict, now: datetime) -> str:
    """通知メッセージを組み立てる。"""
    pct = result["ratio"] * 100
    flag = "🔴" if result["signal"] else "🟢"
    lines = [
        "",
        f"{flag} TOPIX急落シグナル{'【点灯】' if result['signal'] else '【消灯】'}",
        f"日時: {now.strftime('%Y-%m-%d %H:%M')} JST",
        "※株価は約20分遅れ。取引時間中は途中経過の値",
        f"有効銘柄数: {result['total']:,}",
        f"急落銘柄数: {result['flagged']:,}（{pct:.1f}%）",
        f"判定条件: 5日高値→安値 {abs(DRAWDOWN_THRESHOLD*100):.0f}%以上下落",
        f"発動条件: {SIGNAL_THRESHOLD*100:.0f}%以上で点灯",
    ]
    return "\n".join(lines)


# ─── エントリーポイント ───────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="TOPIX急落シグナル検出")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="JPXリストをスキップし、ダミーデータでロジックのみ検証",
    )
    parser.add_argument(
        "--always-notify",
        action="store_true",
        help="シグナル消灯時も Discord に通知する（動作確認用）",
    )
    args = parser.parse_args()

    # Actions ランナーは UTC なので、時刻は日本時間で取る
    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    if args.dry_run:
        print("[DRY-RUN] ダミーデータで動作確認中...")
        result = {
            "total": 100,
            "flagged": 25,
            "ratio": 0.25,
            "signal": True,
            "flagged_list": ["1234.T", "5678.T"],
        }
    else:
        tickers    = fetch_topix_tickers()
        price_data = fetch_price_data(tickers)
        result     = calculate_signal(tickers, price_data)

    # 結果サマリー表示
    pct = result["ratio"] * 100
    print(f"\n--- 計算結果 ---")
    print(f"有効銘柄数 : {result['total']:,}")
    print(f"急落銘柄数 : {result['flagged']:,}（{pct:.1f}%）")
    print(f"シグナル   : {'点灯 🔴' if result['signal'] else '消灯 🟢'}")

    # 通知: 点灯時は常に送る。消灯時は 15:00 以降の回（その日のまとめ）か
    # --always-notify のときだけ送る（12:00 の回は点灯時のみ）
    is_daily_summary = now.hour >= DAILY_SUMMARY_HOUR
    if not result["signal"] and not (is_daily_summary or args.always_notify):
        print("\nシグナル消灯のため通知しません。")
        return

    message = build_message(result, now)
    print(f"\n送信メッセージ:{message}")
    send_discord(message)

    # シグナル点灯時は exit code 0、未発動も 0（GitHub Actionsでfailにしない）


if __name__ == "__main__":
    main()
