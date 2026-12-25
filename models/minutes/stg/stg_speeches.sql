{# 発言 1 件 1 行。列名と型を変更する。取得は月ごとに行を入れ替えるので、同じ発言は 1 回だけ入っている #}

select
    speechID as speech_id,
    issueID as meeting_id,
    nameOfHouse as house,
    session,
    nameOfMeeting as meeting_name,
    issue,
    date::date as date,
    imageKind as image_kind,
    closing,
    speechOrder as speech_order,
    speaker,
    speakerYomi as speaker_yomi,
    speakerGroup as speaker_group,
    speakerPosition as speaker_position,
    speakerRole as speaker_role,
    speech,
    startPage as start_page,
    speechURL as speech_url,
    meetingURL as meeting_url,
    pdfURL as pdf_url,
    retrieved_at::timestamptz as retrieved_at
from {{ ref('raw_speeches') }}
