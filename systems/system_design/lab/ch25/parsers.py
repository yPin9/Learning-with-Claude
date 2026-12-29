"""舊的與新的解析器。舊的照七年來的樣子；新的照規格書寫，所以第一版漏了規格書沒寫的事。"""
from datetime import datetime


def old(line):
    """2019 年起一路補上來的版本。「已送達」用包含判斷；時間沒有時區；單號去空白。"""
    no, word, ts = line.split("|"); no = no.strip()
    if ts[4] == "/": at = datetime.strptime(ts, "%Y/%m/%d %H:%M")
    else: at = datetime.strptime(f"{int(ts[:4]) + 1911}{ts[4:]}", "%Y-%m-%d %H%M%S")
    if "已送達" in word: st = "delivered"
    elif word == "配送中": st = "out_for_delivery"
    elif word == "運送中": st = "line_haul"
    else: st = "picked_up"
    return no, st, at.strftime("%Y-%m-%d %H:%M:%S")


CODES = {"已收件": "picked_up", "運送中": "line_haul", "配送中": "out_for_delivery", "已送達": "delivered"}


def new_v1(line):
    """規格書說：時間是 YYYY/MM/DD HH:MM，狀態有四種。"""
    no, word, ts = line.split("|")
    return no, CODES.get(word, "unknown"), datetime.strptime(ts, "%Y/%m/%d %H:%M").strftime("%Y-%m-%dT%H:%M:%S+08:00")


def new_v2(line):
    """看完第一輪差異之後：認得民國年、去空白、把兩個新詞放進對照表。"""
    no, word, ts = line.split("|"); codes = {**CODES, "已送達.": "delivered", "已送達管理室待領": "at_dest_hub"}
    if ts[4] != "/": ts = datetime.strptime(f"{int(ts[:4]) + 1911}{ts[4:]}", "%Y-%m-%d %H%M%S").strftime("%Y/%m/%d %H:%M:%S")
    else: ts += ":00"
    return no.strip(), codes.get(word, "unknown"), datetime.strptime(ts, "%Y/%m/%d %H:%M:%S").strftime("%Y-%m-%dT%H:%M:%S+08:00")
