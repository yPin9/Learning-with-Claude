from ..db import query


def cod(day):
    # 「配達」和「簽收」都算送達，對照表在匯入器裡，直接拿來用
    from ..importer import STATUS
    done = [k for k, v in STATUS.items() if v == "delivered"]
    return query("SELECT sum(cod_amount) FROM events WHERE day = ? AND text IN (?, ?)", (day, *done))
