{# 発言 1 件 1 行。開会日の年・月ごとに前のバージョンと比べ、行が変わった月だけを入れ替える #}
{{ config(materialized='incremental', incremental_strategy='replace_partitions', partitioned_by=['year(date)', 'month(date)']) }}

select
    speech_id,
    meeting_id,
    date,
    house,
    meeting_name,
    speech_order,
    speaker,
    speaker_yomi,
    speaker_group,
    speaker_position,
    speaker_role,
    speech,
    start_page,
    speech_url as source_url,
    retrieved_at
from {{ ref('stg_speeches') }}
order by date, meeting_id, speech_order
