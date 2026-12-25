"""国会会議録検索システムの会議録のパイプライン。

1. kokkai: 国会会議録検索システムの検索用 API から発言を取り出す
2. dbt: 取り直した月の会議と発言を入れ替える
"""

import logging

from dbt.cli.main import dbtRunner

from pipelines.kokkai import download_kokkai
from pipelines.rename_published import rename_published

# dbt を読み込むとルートロガーが先に設定されるので、force で上書きする
logging.basicConfig(level=logging.INFO, format="%(message)s", force=True)
logger = logging.getLogger("pipelines")


def dbt_build():
    dbt = dbtRunner()
    for command in (["deps"], ["build"], ["docs", "generate"]):
        if not dbt.invoke(command).success:
            raise SystemExit(f"dbt {' '.join(command)} failed")


def download() -> None:
    logger.info("1/2: kokkai (国会会議録)")
    download_kokkai()


def main():
    # 公開中のバージョンの旧い列名を付け替える。初回の公開の後に消す
    rename_published()

    download()
    logger.info("2/2: dbt build")
    dbt_build()


if __name__ == "__main__":
    main()
