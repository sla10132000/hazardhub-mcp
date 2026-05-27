# hazardhub-mcp

インドネシアのハザードリスク (洪水・土砂・津波・地震) を返す MCP サーバー。
緯度経度または住所文字列で照会できる。

> **免責事項**: 本ツールはハザードマップ等の公開データに基づく参考情報であり、
> 実際のリスク評価には現地調査および専門家の判断が必要です。

## What it does

- **ツール**: `get_hazard_report`, `geocode_indonesia`
- **データソース**:
  - ThinkHazard! (GFDRR/World Bank) — 洪水・土砂崩れ・津波 (CC BY-SA)
  - USGS FDSN Earthquake Catalog — 地震 (Public Domain)
  - Open-Meteo GloFAS — 河川流量補正 (無料・無認証)
  - Open-Meteo Elevation — 津波リスク補正 (無料・無認証)
  - LocationIQ — ジオコーディング (商用条件あり。APIキー必要)
- **上流リポジトリ**: `https://github.com/sla10132000/hazardhub` からコード vendored

## Requirements

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/)
- LocationIQ API key — 住所検索を使う場合のみ ([無料プラン](https://locationiq.com/) で可)

## Quick start

### Step 1: API キーを取得 (任意)

住所からの検索を使うなら [LocationIQ](https://locationiq.com/) にサインアップして API キーを取得。
緯度経度直接指定だけで使うなら不要。

### Step 2: Claude Code の MCP 設定に追加

ユーザーの `.mcp.json` (プロジェクト直下 または `~/.claude/.mcp.json`) に以下を追加:

```json
{
  "mcpServers": {
    "hazardhub": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/sla10132000/hazardhub-mcp.git",
        "hazardhub-mcp"
      ],
      "env": {
        "LOCATIONIQ_API_KEY": "pk.xxxxxxxxxxxx"
      }
    }
  }
}
```

`LOCATIONIQ_API_KEY` を使わない場合は `env` セクションごと省略可。

### Step 3: Claude Code を再起動

MCP サーバー設定の再読み込みのため Claude Code を再起動。
初回起動時は `uvx` が clone してキャッシュするため数秒〜数十秒かかる。

### Step 4: 動作確認

Claude Code に自然言語で質問:

```
ジャカルタのハザードリスクを教えて
```

または座標を直接渡す:

```
get_hazard_report tool で lat=-6.2088, lon=106.8456 を確認して
```

## Configuration

| 環境変数 | 用途 | 必須 |
|----------|------|------|
| `LOCATIONIQ_API_KEY` | ジオコーディング (住所 → 座標) | 住所入力を使う場合のみ |
| `HAZARDHUB_MCP_LOG_LEVEL` | ログレベル (デフォルト: INFO) | × |

API キーは `.mcp.json` の `env` セクションで渡すか、シェル環境変数を継承。
**公開リポジトリの `.mcp.json` に API キーをハードコードしないこと。**

### バージョン固定

特定タグに固定したい場合:

```json
"git+https://github.com/sla10132000/hazardhub-mcp.git@v0.1.0"
```

## Usage examples

### 自然言語

```
バリ島のハザードリスクを教えて
スラバヤに工場を建てる際のリスクは？
lat=-7.2575, lon=112.7521 のハザードレポートを取得して
```

### ツール直接呼び出し

**座標指定:**
```json
{
  "tool": "get_hazard_report",
  "arguments": { "lat": -6.2088, "lon": 106.8456 }
}
```

**住所指定:**
```json
{
  "tool": "get_hazard_report",
  "arguments": { "address": "Jakarta" }
}
```

**ジオコーディングのみ:**
```json
{
  "tool": "geocode_indonesia",
  "arguments": { "address": "Bandung, West Java" }
}
```

### レスポンス例

```json
{
  "input": { "mode": "coordinates", "address": null },
  "resolved": {
    "latitude": -6.2088,
    "longitude": 106.8456,
    "display_name": null,
    "source": "user"
  },
  "flood_risk":     { "level": "high",   "source": "ThinkHazard! (GFDRR/World Bank)", "available": true },
  "landslide_risk": { "level": "medium", "source": "ThinkHazard! (GFDRR/World Bank)", "available": true },
  "tsunami_risk":   { "level": "low",    "source": "ThinkHazard! (GFDRR/World Bank)", "available": true },
  "ground_risk":    { "level": "high",   "source": "USGS FDSN Earthquake Catalog",    "available": true, "count": 42, "max_magnitude": 6.1 },
  "risk_summary": {
    "overall_level": "high",
    "levels": { "flood": "high", "landslide": "medium", "tsunami": "low", "ground": "high" },
    "unavailable_count": 0,
    "has_partial_data": false,
    "disclaimer": "本情報はハザードマップ等の公開データに基づく参考情報です。実際のリスク評価には現地調査および専門家の判断が必要です。"
  }
}
```

## Output schema

### `get_hazard_report` レスポンス

| フィールド | 型 | 説明 |
|-----------|-----|------|
| `input.mode` | `"coordinates"` \| `"address"` | 入力モード |
| `resolved.latitude` | float | 解決済み緯度 |
| `resolved.longitude` | float | 解決済み経度 |
| `resolved.display_name` | str \| null | 住所モード時の地名 |
| `resolved.source` | `"user"` \| `"locationiq"` | 座標の由来 |
| `flood_risk.level` | string | `low` / `medium` / `high` / `unknown` |
| `landslide_risk.level` | string | 同上 |
| `tsunami_risk.level` | string | 同上 |
| `ground_risk.level` | string | 同上 |
| `risk_summary.overall_level` | string | 全ハザードの最大リスクレベル |
| `out_of_country` | bool | インドネシア領域外の場合 true (warning も付く) |

### リスクレベル定義

| レベル | 意味 |
|--------|------|
| `low` | 低リスク |
| `medium` | 中リスク |
| `high` | 高リスク |
| `unknown` | データ取得不可 |

ThinkHazard! は行政区分 (admin2 → admin1 → 国) 単位の精度。洪水リスクは GloFAS 河川流量データで補正される。

## Troubleshooting

| 症状 | 原因 | 対処 |
|------|------|------|
| 「MCP server not found」 | `uvx` が PATH にない | `uv` 公式手順で再インストール |
| address 指定で常にエラー | `LOCATIONIQ_API_KEY` 未設定 | `.mcp.json` の `env` に追加 |
| 起動が遅い (初回のみ) | git clone とビルド中 | 仕様。2 回目以降は速い |
| `out_of_country: true` | 座標がインドネシア国外 | 警告のみ、結果は返している |
| `available: false` の項目がある | 該当 API がタイムアウト/エラー | 一時的なネットワーク問題の可能性 |

## Updating

新バージョンが公開されたら uvx のキャッシュをクリアして再取得:

```bash
uv cache clean hazardhub-mcp
```

## Limitations

- ThinkHazard! は国〜行政区分レベル粒度のため、地点精度は低い
- LocationIQ Free プランにはレート制限あり (2 req/s)
- インドネシア国外の座標でも動作するが `out_of_country: true` が付く
- DEM・浸水シミュレーションは提供しない (hazardatlas/riverscope が担当)

## How this repo is maintained

本リポジトリは [`hazardhub`](https://github.com/sla10132000/hazardhub) モノレポから
コードを vendor した派生リポジトリ。

- `VENDOR_INFO` ファイルに vendor 元コミットハッシュを記録
- バグ報告・機能要望は **hazardhub** リポジトリに Issue を立てること
- 本リポジトリへの直接 PR は vendor 同期コミット (`chore(vendor): sync from hazardhub@<hash>`) のみ

## データソースのライセンス・出典

| データソース | ライセンス |
|------------|----------|
| [ThinkHazard!](https://thinkhazard.org/) (GFDRR/World Bank) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [USGS FDSN Earthquake Catalog](https://earthquake.usgs.gov/fdsnws/event/1/) | Public Domain |
| [Open-Meteo](https://open-meteo.com/) (GloFAS / Elevation) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [LocationIQ](https://locationiq.com/) | [利用規約](https://locationiq.com/tos) を参照 |

## License

MIT — 本ソフトウェアのライセンス。データソースのライセンスは上表を参照。
