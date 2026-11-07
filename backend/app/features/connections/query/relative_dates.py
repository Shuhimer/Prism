"""Bounded execution-time date recipes; never evaluate Python or SQL expressions."""
import re
from datetime import timedelta,timezone

MAX_SHIFT_SECONDS=36600*86400
RULE=re.compile(r'\s*(today|now)\s*((?:[+-]\s*\d+\s*[wdhms]\s*)*)',re.IGNORECASE)
TERM=re.compile(r'([+-])\s*(\d+)\s*([wdhms])',re.IGNORECASE)
SCALE={'w':604800,'d':86400,'h':3600,'m':60,'s':1}
ERROR='Use today or now with signed integer offsets: today - 10d, now - 1h. Units: w, d, h, m, s; maximum 16 offsets and 36600 days total.'


def parse(expression):
    if len(expression)>256:raise ValueError(ERROR)
    match=RULE.fullmatch(expression)
    if not match:raise ValueError(ERROR)
    terms=[(int(number)*(1 if sign=='+' else -1),unit.lower()) for sign,number,unit in TERM.findall(match[2])]
    if len(terms)>16 or sum(abs(number)*SCALE[unit] for number,unit in terms)>MAX_SHIFT_SECONDS:raise ValueError(ERROR)
    return match[1].lower(),terms


def evaluate(expression,clock):
    base,terms=parse(expression)
    value=clock.replace(hour=0,minute=0,second=0,microsecond=0) if base=='today' else clock
    date_only=base=='today' and not any(unit in {'h','m','s'} for _,unit in terms)
    for number,unit in terms:
        if unit in {'d','w'}:
            # Calendar days retain local wall time across daylight-saving changes.
            value+=timedelta(days=number*(7 if unit=='w' else 1))
        else:
            # Hours/minutes/seconds are elapsed time, including across DST folds.
            value=(value.astimezone(timezone.utc)+timedelta(seconds=number*SCALE[unit])).astimezone(clock.tzinfo)
    return value,date_only
