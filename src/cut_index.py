"""Index our own packed 2×2 H.264 + AAC file for the local replay cutter.
Original bytes, decode order, picture numbers and sound edit list are retained.
Only files made here are accepted. No user-supplied movies are parsed."""
from pathlib import Path
import json,struct,subprocess as sp,mmap,hashlib
from fractions import Fraction
from finish import FP,OUT,BUILD

def media_index(path):
    path=Path(path)
    info=json.loads(sp.check_output([FP,'-v','error','-show_packets','-show_streams','-show_entries',
        'stream=codec_type,codec_name,time_base,width,height,avg_frame_rate,nb_frames:packet=stream_index,pts,pos,size,flags',
        '-of','json',str(path)]))
    video,audio=info['streams']
    assert video['codec_name']=='h264' and audio['codec_name']=='aac'
    assert video['avg_frame_rate']=='24/1' and video['width']==3840 and video['height']==1728
    ordered=sorted(info['packets'],key=lambda p:int(p['pos']))
    frames=[];sound=[]
    for p in ordered:
        a=int(p['pos']);n=int(p['size'])
        if p['stream_index']==0:
            idx=Fraction(video['time_base'])*int(p['pts'])*24
            assert idx==int(idx)
            frames.append([int(idx),a,n,int('K' in p['flags'])])
        else:
            assert p['stream_index']==1
            if not sound or sound[-1][0]+sound[-1][1]!=a:sound.append([a,n])
            else:sound[-1][1]+=n
    assert sorted(t[0] for t in frames)==list(range(274))
    assert frames[0][0]==0 and frames[0][3] and len(frames)==int(video['nb_frames'])
    with path.open('rb') as src, mmap.mmap(src.fileno(),0,access=mmap.ACCESS_READ) as b:
        def u32(n):return struct.unpack_from('>I',b,n)[0]
        def find(parent,key,skip=8,nth=0):
            start,size=parent
            t=start+skip
            while t<start+size:
                length=u32(t)
                assert 8<=length<=start+size-t
                if b[t+4:t+8]==key.encode('ascii'):
                    if nth==0:return [t,length]
                    nth-=1
                t+=length
            raise ValueError(key)
        i=[0,len(b)]
        ftyp=find(i,'ftyp',0)
        moov=find(i,'moov',0)
        data=find(i,'mdat',0)
        assert data[1]==8+sum(v[2]for v in frames)+sum(v[1] for v in sound)
        mvhd=find(moov,'mvhd')
        vtrk,atrk=find(moov,'trak'),find(moov,'trak',nth=1)
        tkhd=find(vtrk,'tkhd')
        mdia=find(vtrk,'mdia')
        mdhd,hdlr,minf=[find(mdia,k) for k in ['mdhd','hdlr','minf']]
        vmhd,dinf,stbl=[find(minf,k) for k in ['vmhd','dinf','stbl']]
        stsd=find(stbl,'stsd')
        avc=find(stsd,'avc1',16)
        config=find(avc,'avcC',86)
        assert b[config[0]+8]==1
        codec='avc1.'+b[config[0]+9:config[0]+12].hex().upper()
        tr=atrk
        for key in ['mdia','minf','stbl','stco']:tr=find(tr,key)
        assert u32(tr[0]+12)==len(sound)
        assert [u32(tr[0]+16+i*4) for i in range(len(sound))]==[a for a,n in sound]
        delta=Fraction(u32(mdhd[0]+20),24)
        assert int(delta)==delta and delta*274==u32(mdhd[0]+24)
        assert u32(mvhd[0]+20)==48000 and u32(tkhd[0]+28)==u32(mvhd[0]+24)==548000
        assert tkhd[1]==92 and u32(tkhd[0]+84)==3840<<16
        assert u32(avc[0]+32)==(3840<<16)+1728
        parts=dict(ftyp=ftyp,mvhd=mvhd,tkhd=tkhd,mdhd=mdhd,hdlr=hdlr,vmhd=vmhd,dinf=dinf,
            desc=[config[0]+8,config[1]-8],sample=[avc[0]+8,78],audio=atrk)
        return dict(codec=codec,delta=int(delta),parts=parts,chunks=sound,frames=frames,
                    table=tr[0]+16-atrk[0],hash=hashlib.sha256(b).hexdigest())
if __name__=='__main__':
    data=media_index(OUT/'AI大奖赛·决胜弯四机位.mp4')
    print(data['codec'],data['delta'],len(data['frames']),len(data['chunks']),len(json.dumps(data)))
    (BUILD/'director/cutter.json').write_text(json.dumps(data,indent=2))
