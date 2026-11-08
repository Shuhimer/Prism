"""Exact filter edges alongside approximate plotting coordinates for precise scalars."""
from decimal import Decimal,localcontext,ROUND_FLOOR


def edges(low,high,bins):
    if isinstance(low,Decimal):
        with localcontext() as ctx:
            ctx.prec=100
            quantum=Decimal(1).scaleb(min(low.as_tuple().exponent,high.as_tuple().exponent))
            return sorted(set([low]+[(low+(high-low)*i/bins).quantize(quantum,rounding=ROUND_FLOOR) for i in range(1,bins)]+[high]))
    if isinstance(low,int) and max(abs(low),abs(high))>2**53-1:
        return sorted(set([low]+[low+(high-low)*i//bins for i in range(1,bins)]+[high]))
    return None


def literal(value):
    return format(value,'f') if isinstance(value,Decimal) else str(value)


def bin_value(lower,upper,count,inclusive):
    return {'lower':float(lower),'upper':float(upper),'filter_lower':literal(lower),'filter_upper':literal(upper),'upper_inclusive':inclusive,'count':int(count)}
