"""Generate an offline, seekable movie without relying on long data URLs."""
import base64
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def embed(html,mp4,slot='@@VIDEO@@'):
    tag=' src="'+slot+'"'
    assert html.count(tag)==1 and html.count('</video>')==1
    data=Path(mp4).read_bytes()
    assert data[4:8]==b'ftyp'
    loader=(ROOT/'src/embedded_media.js').read_text()
    insert=('<script type="application/octet-stream" id="local-picture-data" data-length="'+str(len(data))+'">'+
        base64.b64encode(data).decode('ascii')+'</script>\n<script>\n'+loader+'\n</script>')
    return html.replace(tag,'',1).replace('</video>','</video>\n'+insert,1)
