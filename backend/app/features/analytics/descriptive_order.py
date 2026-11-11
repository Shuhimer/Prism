"""Use source schema order for summaries, independently of selection history."""


def source_ordered_features(features, columns):
    selected = set(features)
    source = list(columns)
    known = set(source)
    # Retain unknown names so the normal input validator still rejects them.
    return [name for name in source if name in selected] + list(dict.fromkeys(name for name in features if name not in known))
