"""Interpret Zalo's send labels, keeping the raw label separately."""
import re
import unicodedata
from datetime import date, timedelta


def resolve(label,captured_day,upper_day="",upper_at=""):
    text="".join(c for c in unicodedata.normalize("NFD",label.casefold().replace("đ","d"))
                 if not unicodedata.combining(c))
    today=date.fromisoformat(captured_day)
    upper=date.fromisoformat(upper_day) if upper_day else today
    full=re.findall(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b",text)
    if len(set(full))==1:
        try:
            d,m,y=map(int,full[0]);return date(y,m,d).isoformat(),"viewer-explicit"
        except ValueError: return "","unknown"
    offset=0 if "hom nay" in text else 1 if "hom qua" in text else 2 if "hom kia" in text else None
    previous=re.search(r"\b(\d+)\s*ngay\s*truoc\b",text)
    if previous: offset=int(previous[1])
    if offset is not None:
        try:return (today-timedelta(days=offset)).isoformat(),"viewer-relative-device-date"
        except OverflowError:return "","unknown"
    weekday=re.search(r"\bthu\s+(hai|ba|tu|nam|sau|bay|[2-7])\b|\b(chu\s+nhat|cn)\b",text)
    if weekday:
        values={"hai":0,"ba":1,"tu":2,"nam":3,"sau":4,"bay":5,**{str(i):i-2 for i in range(2,8)}}
        target=values[weekday[1]] if weekday[1] else 6
        answer=upper-timedelta(days=(upper.weekday()-target)%7)
        clock=re.search(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b",text)
        if answer==upper and upper_at and clock and clock[0]>upper_at:
            answer-=timedelta(days=7)
        return answer.isoformat(),"viewer-weekday-backtracked"
    short=re.search(r"\b(\d{1,2})/(\d{1,2})\b|\b(\d{1,2})\s+th(?:g|ang)\s+(\d{1,2})\b",text)
    if short:
        d,m=map(int,short.groups()[:2] if short[1] else short.groups()[2:])
        for year in range(upper.year,upper.year-5,-1):
            try:answer=date(year,m,d)
            except ValueError:continue
            if answer<=upper:return answer.isoformat(),"viewer-year-backtracked"
    return "","unknown"
