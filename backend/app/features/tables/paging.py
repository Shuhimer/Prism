"""Exact filtered totals shared by windows over the same authorized snapshot."""
from collections import OrderedDict
import os
from threading import Lock

from ... import storage
from ...cluster.context import identity
from ...result_basis import digest

_totals = OrderedDict()
_lock = Lock()
_MAX_TOTALS = 256


def page_result(spec, columns, selected, *, limit, window, row_order, rows, total_rows,
                cache_key=None, count=None):
    if count is not None:
        # An empty projection provides no rows from which to infer a filtered total.
        total_rows = filtered_total(
            cache_key, offset=spec.offset, limit=limit,
            page_size=len(rows) if selected else None, count=count,
        )
    page = rows[:limit]
    return {
        'columns': selected,
        'column_types': {column: columns[column] for column in selected},
        'rows': page,
        'returned_rows': len(page),
        'has_more': len(rows) > limit,
        'limit': limit,
        'offset': spec.offset,
        **window,
        'row_order': row_order,
        'total_rows': total_rows,
    }


def count_key(identifier, spec, definition, backend):
    # Join, pivot, external-file and relationship queries can depend on other
    # versions or files. Those totals stay tied to the current execution.
    if spec.related_filters or not (spec.filters or spec.table_filters):
        return None
    if definition['kind'] != 'file' or 'external_files' in definition:
        return None
    if 'object' in definition:
        snapshot = (os.environ.get('PRISM_S3_ENDPOINT'), os.environ.get('PRISM_S3_BUCKET'),
                    digest(definition['object']))
    elif 'path' in definition:
        root = storage.catalog_path().parent.resolve()
        path = (root / definition['path']).resolve()
        if not path.is_relative_to(root):
            return None
        try:
            stat = path.stat()
        except OSError:
            return None
        snapshot = (str(path), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    else:
        return None
    filters = digest(([item.model_dump() for item in spec.filters],
                      [item.model_dump() for item in spec.table_filters]))
    return (identity(), storage.resolve_identifier(identifier), snapshot, backend, filters)


def filtered_total(key, *, offset, limit, page_size, count):
    if key is not None:
        with _lock:
            cached = _totals.get(key)
            if cached is not None:
                _totals.move_to_end(key)
                return cached

    # A page includes one lookahead row. An empty page at a positive offset
    # cannot distinguish an exact endpoint from an offset past the endpoint.
    complete_page = page_size is not None and page_size <= limit and (offset == 0 or page_size > 0)
    total = offset + page_size if complete_page else count()
    if key is not None:
        with _lock:
            _totals[key] = total
            _totals.move_to_end(key)
            if len(_totals) > _MAX_TOTALS:
                _totals.popitem(last=False)
    return total
