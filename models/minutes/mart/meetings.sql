{# 会議 1 件 1 行。毎回すべての会議を作り直す #}

select distinct on (meeting_id)
    meeting_id,
    house,
    session,
    meeting_name,
    issue,
    date,
    image_kind,
    closing,
    meeting_url as source_url,
    pdf_url,
    retrieved_at
from {{ ref('stg_speeches') }}
order by meeting_id, retrieved_at desc
