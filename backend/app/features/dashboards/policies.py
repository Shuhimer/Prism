"""Canvas content and geometry validation shared by dashboard writes."""
from fastapi import HTTPException


def validate_canvas_widget(widget):
    import re
    kind = widget.get('kind', 'chart')
    if kind not in {'text', 'markdown', 'image', 'background'}:
        return False
    content = widget.get('content')
    if not isinstance(content, str):
        raise HTTPException(422, '캔버스 콘텐츠를 확인해 주세요.')
    if kind in {'image', 'background'}:
        # Unconfigured image objects are safe shelf drafts, never placed content.
        if not content and widget.get('placed') is False:return True
        if len(content) > 700000 or not (content.startswith('https://') or re.fullmatch(r'data:image/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+', content)):
            raise HTTPException(422, 'PNG·JPEG·WebP·GIF 이미지 또는 HTTPS 주소를 사용해 주세요.')
    elif len(content) > 20000:
        raise HTTPException(422, '텍스트는 2만 자까지 사용할 수 있습니다.')
    return True


def validate_canvas_layout(widget):
    import math
    layout = widget.get('layout')
    if layout is None: return
    if not isinstance(layout, dict) or any(type(layout.get(key)) not in (int, float) or not math.isfinite(layout[key]) for key in ('x', 'y', 'w', 'h', 'z')):
        raise HTTPException(422, '캔버스 위치와 크기를 확인해 주세요.')
    if abs(layout['x']) > 1000000 or abs(layout['y']) > 1000000 or not 180 <= layout['w'] <= 20000 or not 100 <= layout['h'] <= 20000 or abs(layout['z']) > 10000:
        raise HTTPException(422, '캔버스 위치와 크기 범위를 확인해 주세요.')


def validate_widget_config(widget):
    config=widget.get('config')
    if 'config' not in widget and widget.get('kind') in {'text','markdown','image','background'}:
        config={'title':widget['kind']};widget['config']=config
    if not isinstance(config,dict):raise HTTPException(422,'Widget configuration must be an object.')
    if 'title' in config and (not isinstance(config['title'],str) or len(config['title'])>120):
        raise HTTPException(422,'Widget title must be text up to 120 characters.')
