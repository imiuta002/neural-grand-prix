"""Losslessly repack the 1,249 grayscale identifier passes. These allow new type without a new CGI render."""
import sys,hashlib,zlib,struct,json
from pathlib import Path
from film import FRAMES,frame_name,HOME
from PIL import Image
from io import BytesIO
base=HOME/'build';dst=base/'portable-mattes';dst.mkdir(exist_ok=True)
def compact(p):
    # Preserve the PNG representation and scanline filters. Recompress only the IDAT stream.
    pos=8;head=bytearray(p[:pos]);stream=bytearray();tail=bytearray()
    assert p.startswith(b'\x89PNG\r\n\x1a\n')
    while pos<len(p):
        size=int.from_bytes(p[pos:pos+4],'big')
        ch=p[pos+4:pos+8];data=p[pos+8:pos+8+size]
        end=pos+12+size
        assert int.from_bytes(p[end-4:end],'big')==zlib.crc32(ch+data)
        if ch==b'IDAT':stream.extend(data)
        elif stream:tail.extend(p[pos:end])
        else:head.extend(p[pos:end])
        pos=end
    raw=zlib.decompress(stream)
    assert len(raw)==3841*1728
    buf=zlib.compress(raw,5)
    header=b'IDAT'+buf
    return bytes(head)+struct.pack('>I',len(buf))+header+struct.pack('>I',zlib.crc32(header))+bytes(tail)
def inventory(partial):
    report={};size=0;count=0
    for i,f in enumerate(FRAMES,1):
        if f.normal:continue
        filename='plate_'+frame_name(i)
        path=base/'feature-mattes'/filename
        if partial and (not path.is_file() or not (base/'feature'/frame_name(i)).is_file()):continue
        target=dst/filename
        src=path.read_bytes()
        out=target.read_bytes() if target.is_file() and target.stat().st_mtime_ns>=path.stat().st_mtime_ns else compact(src)
        with Image.open(BytesIO(src)) as a,Image.open(BytesIO(out)) as b:
            assert a.mode==b.mode=='L' and a.size==b.size==(3840,1728)
            assert a.tobytes()==b.tobytes()
        if not target.exists() or target.read_bytes()!=out:
            part=target.with_suffix('.tmp');part.write_bytes(out);part.replace(target)
        report[filename]=hashlib.sha256(out).hexdigest();size+=len(out);count+=1
        if count%150==0:print('Checked',count,'ID passes.',flush=True)
    print('Pixel-identical',count,'ID passes,',round(size/1000000,3),'MB')
    if not partial:
        assert count==1249
        (base/'mask-report.json').write_text(json.dumps({'dimensions':[3840,1728],'mattes':count,'pixel_mismatches':0,'bytes':size,'sha256':report},indent=2))
if __name__=='__main__':inventory('--partial' in sys.argv)
