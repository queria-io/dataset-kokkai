{# 取得した発言 (kokkai._source.speeches)。API の speechRecord の項目をそのまま読む。_unit は取得の単位（月） #}

select * exclude (_unit)
from {{ source('source', 'speeches') }}
