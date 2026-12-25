# ビルドと更新

データセットの概要は [README.md](README.md) にあります。ここにはこのリポジトリでデータセットをビルド・更新する手順を書きます。

## ビルド

```bash
uv sync
scripts/build.sh
```

取得の間隔は 1 秒です。取得は月ごとに行い、終わってから 180 日を過ぎた月は 1 度だけ取得します。100 分（`KOKKAI_MAX_MINUTES`）を超えたら残りの月を次のビルドに回します。1947 年からすべてを取得するときは手元で `KOKKAI_MAX_MINUTES=2000 scripts/build.sh` を実行します。
