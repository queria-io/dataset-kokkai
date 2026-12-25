"""国会会議録検索システムの検索用 API から、発言を 1 件ずつ取得する。

発言単位出力（/api/speech）を、開会日（from・until）で 1 か月ずつに絞って取得する。1 回で
返るのは 100 件までなので、nextRecordPosition をたどってページを送る。

取得の単位は月。shared.ingest が、月ごとに kokkai._source.speeches の行を入れ替える。
会議録は開会から数週間〜数か月たって登録されるので、終わってから REFETCH_DAYS 日以内の月は
毎回取り直し、それより前の月は 1 度だけ取得する。MAX_MINUTES 分を超えたら残りの月を次の回に回す
（1 年の発言数は年代で 10 万〜21 万件と差があり、月数だけでは Sync の制限時間に収まらない）。

出力: kokkai._source.speeches（1 行 = 1 発言、API の speechRecord の項目のまま。_unit 列は月）

データソース: 国会会議録検索システム 検索用 API（国立国会図書館）
https://kokkai.ndl.go.jp/api.html
"""

import json
import logging
import os
import time
from collections.abc import Iterator, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode

from shared.fetch import fetch
from shared.ingest import Result, ingest, periods, seed, working_catalog, write_rows

logger = logging.getLogger("pipelines")

API = "https://kokkai.ndl.go.jp/api/speech"
USER_AGENT = "dataset-kokkai (+https://github.com/queria-io/dataset-kokkai)"
TABLE = "kokkai._source.speeches"
# 第 1 回国会の開会日
FIRST_DAY = date(1947, 5, 20)
REFETCH_DAYS = 180
# Sync の timeout_minutes (150) から dbt build と fdl commit・push の時間を引いた残り
MAX_MINUTES = int(os.environ.get("KOKKAI_MAX_MINUTES", "100"))
PAGE_SIZE = 100
# 利用条件は短時間の大量アクセスを控えるよう求めている。1 回ずつ間を空ける
INTERVAL_SECONDS = 1.0
SPURIOUS_400_RETRIES = 3
RETRY_SECONDS = 10.0


def page(start: date, end: date, record: int, attempt: int = 0) -> dict:
    query = urlencode(
        {"from": start.isoformat(), "until": end.isoformat(), "startRecord": record,
         "maximumRecords": PAGE_SIZE, "recordPacking": "json"}
    )
    try:
        body = json.loads(fetch(f"{API}?{query}", user_agent=USER_AGENT))
    except HTTPError as error:
        # 条件の誤りは 400 と JSON の message で返る
        detail = error.read()[:300].decode("utf-8", "replace")
        # API は正しい条件にもときどき 19005（maximumRecords の範囲外）の 400 を返す。同じ要求を送り直すと通る
        if error.code == 400 and "19005" in detail and attempt < SPURIOUS_400_RETRIES:
            wait = RETRY_SECONDS * 2**attempt
            logger.warning("API が 19005 を返したので %.0f 秒後に送り直す: %s〜%s %s", wait, start, end, record)
            time.sleep(wait)
            return page(start, end, record, attempt + 1)
        raise RuntimeError(f"API が {error.code} を返した: {start}〜{end} {record}: {detail}") from None
    if "message" in body:
        raise RuntimeError(f"API がエラーを返した: {start}〜{end} {record}: {body['message']}")
    return body


def speeches(start: date, end: date) -> Iterator[dict]:
    record = 1
    while record:
        body = page(start, end, record)
        yield from body.get("speechRecord", [])
        record = body.get("nextRecordPosition")
        time.sleep(INTERVAL_SECONDS)


def next_month(day: date) -> date:
    return date(day.year + day.month // 12, day.month % 12 + 1, 1)


TEXT = (
    "speechID issueID imageKind nameOfHouse nameOfMeeting issue date closing speaker speakerYomi speakerGroup "
    "speakerPosition speakerRole speech speechURL meetingURL pdfURL retrieved_at"
).split()
NUMBERS = "searchObject session speechOrder startPage".split()


def schema():
    import pyarrow as pa

    return pa.schema([*((name, pa.string()) for name in TEXT), *((name, pa.int32()) for name in NUMBERS)])


def fetch_month(month: str, out: Path) -> None:
    first = date.fromisoformat(f"{month}-01")
    retrieved_at = datetime.now(UTC).isoformat()
    rows = speeches(max(first, FIRST_DAY), next_month(first) - timedelta(days=1))
    write_rows(({**row, "retrieved_at": retrieved_at} for row in rows), out, schema())


# 公開中の minutes.speeches と minutes.meetings を、API の項目名と fetch_month が書く型に戻す
PUBLISHED = """
select
    strftime(s.date, '%Y-%m') as _unit,
    s.speech_id as "speechID", s.meeting_id as "issueID", m.image_kind as "imageKind",
    s.house as "nameOfHouse", s.meeting_name as "nameOfMeeting", m.issue, s.date::varchar as date, m.closing,
    s.speaker, s.speaker_yomi as "speakerYomi", s.speaker_group as "speakerGroup",
    s.speaker_position as "speakerPosition", s.speaker_role as "speakerRole", s.speech,
    s.source_url as "speechURL", m.source_url as "meetingURL", m.pdf_url as "pdfURL",
    s.retrieved_at::varchar as retrieved_at,
    null::integer as "searchObject", m.session, s.speech_order as "speechOrder", s.start_page as "startPage"
from kokkai.minutes.speeches as s
join kokkai.minutes.meetings as m using (meeting_id)
"""


def seed_published(units: Mapping[str, str | None]) -> None:
    """公開中の表にある、取り直さない月の行を kokkai._source.speeches に写す。初回の公開の後に消す。

    公開中の表に 1 行も無い月は写さず、API から取得して発言が無いことを確かめる。
    """
    if not os.environ.get("FDL_WORKING"):
        return
    import duckdb

    with working_catalog("kokkai") as con:
        try:
            published = {m for (m,) in con.sql("select distinct strftime(date, '%Y-%m') from kokkai.minutes.speeches").fetchall()}
        except duckdb.CatalogException as error:
            logger.info("  公開中の表が無い: %s", error)
            return
        seed(TABLE, {u: v for u, v in units.items() if v is not None and u in published}, PUBLISHED, con=con)


def download_kokkai() -> Result:
    units = periods(FIRST_DAY, "month", refetch_days=REFETCH_DAYS)
    seed_published(units)
    return ingest(TABLE, units, fetch_month, max_minutes=MAX_MINUTES)
