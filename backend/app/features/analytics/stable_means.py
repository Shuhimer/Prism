"""Bounded raw-observation mean accumulation for new statistical features."""
from decimal import Decimal, localcontext
import math
import numpy as np

def mean_rows(values):
    # fsum retains cancellation residues (e.g. [1e308, 1, -1e308]).
    # Its finite sum can overflow even though the mean is finite; that rare
    # case uses enough Decimal precision to span every binary64 exponent.
    wide=np.finfo(np.longdouble).maxexp > np.finfo(np.float64).maxexp
    output=[]
    for row in values.reshape(-1,values.shape[-1]):
        try:
            total=math.fsum(row)
            if wide:
                mean=np.longdouble(total)/len(row)
            else:
                with localcontext() as context:
                    context.prec=1100
                    mean=Decimal.from_float(total)/len(row)
        except OverflowError:
            # Exact power-of-two division bounds the sum without the cost of
            # Decimal per observation on ordinary huge positive cohorts.
            exponent=(len(row)-1).bit_length()
            with np.errstate(under='ignore'):
                reduced=np.ldexp(row,-exponent)
                lossless=np.array_equal(np.ldexp(reduced,exponent),row)
            if wide and lossless:
                mean=np.ldexp(np.longdouble(math.fsum(reduced)),exponent)/len(row)
            else:
                with localcontext() as context:
                    context.prec=1100
                    mean=sum((Decimal.from_float(float(x)) for x in row),Decimal(0))/len(row)
                    if wide:mean=np.longdouble(str(mean))
        output.append(mean)
    return np.array(output,dtype=np.longdouble if wide else object).reshape(values.shape[:-1])
