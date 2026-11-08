"""Cardinality checks for join strategies without native Polars validation."""
from fastapi import HTTPException
from ... import polars_engine as pe


def validate_keys(node,left,right):
    checks=[]
    if node.join_validation in {'1:1','1:m'}:checks.append((left,node.left_keys))
    if node.join_validation in {'1:1','m:1'}:checks.append((right,node.right_keys))
    for frame,keys in checks:
        # Null keys never match, so their repetitions cannot multiply rows.
        counter='_prism_key_count'
        while counter in keys:counter+='_'
        duplicates=(frame.filter(pe.pl.all_horizontal([pe.pl.col(key).is_not_null() for key in keys]))
                    .group_by(keys).agg(pe.pl.len().alias(counter))
                    .filter(pe.pl.col(counter)>1).limit(1))
        if pe.collect(duplicates).height:
            raise HTTPException(422,'Join key cardinality validation failed. Check duplicate keys or choose m:m.')
