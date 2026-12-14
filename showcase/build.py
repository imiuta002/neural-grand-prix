"""Assemble the interactive edition. Source applications remain playable on their own."""
from assets import *
from race import CARS, PASS
import html
INFO={
'director':['多机位','决胜弯 11.4 秒 · 点击画面放大，按 0 回到四路，按 E 自剪。'],
'track':['自由视角','48 秒完整赛道 · 换跟拍车、转动视角、暂停看超车。'],
'race':['完整比赛','2 分 09 秒 · 点排名看模型资料，点逐帧查看同一时刻。'],
'flight':['穿越机','48 秒一镜到底 · 点击对手定格并排，按 C 对比正片。'],
'garage':['3D 车库','13 辆赛车 · 拖动环绕，滚轮变焦，按 4 看制动器。'],
'bench':['机械拆解','05 号前轮拆解 · 放大观察，按 D 进入 3D 检视。'],
'wheel':['轮组检视','点选零件并旋转，按 6 体验制动。'],
'library':['渲染库','剧照、赛车档案、海报和影片 · 方向键翻页，双击放大。'],
'board':['有声分镜','跟着原声回顾 48 个镜头的构图和剪辑节奏。']}
NAV=['director','track','race','flight','garage','bench','library']
def text(name):return (HERE/name).read_text()
def panel(k):
    file=PAGES[k]
    orig=(BUILD/'trackview'/file) if k=='track' else (SRC/file)
    if not orig.exists():return False
    d=orig.read_bytes()
    # Playback can seek on disk immediately. Decode the source payload only
    # when the user asks for a WebCodecs export or embedded sound storyboard.
    if k in ('director','flight','bench','board'):
        marker=b'<script type="application/octet-stream" id="local-picture-data" data-length="'
        a=d.index(marker)
        b=d.index(b'">',a+len(marker))
        c=d.index(b'</script>',b)
        end=d.index(b'</script>',c+10)+9
        movie={'director':'AI大奖赛·决胜弯四机位.mp4','flight':'AI大奖赛·一镜到底·高清60.mp4','bench':'05号·裸轮组.mp4','board':'48镜·有声分镜.mp4'}[k]
        dest=ASSETS/movie
        if k in ('board','bench'):write(dest,base64.b64decode(memoryview(d)[b+2:c],validate=True))
        if k=='director':
            path=ASSETS/'导出索引.js'
            if not path.exists() or orig.stat().st_mtime>path.stat().st_mtime:
                # Kept separate from the first paint. Never fetched from the network.
                with path.open('wb') as f:
                    f.write(b'window.ngpBytes([')
                    for j in range(b+2,c,512*1024):f.write(b'"'+d[j:min(c,j+512*1024)]+b'",')
                    f.write(b']);\n')
        assert dest.stat().st_size==int(d[a+len(marker):b]),(k,movie)
        d=d[:a]+d[end:]
        d=d.replace(b'<video ',('<video src="'+movie+'" ').encode(),1)
    s=d.decode()
    if k=='director':
        marker='draw(first,true);if(v.error)showError();'
        assert marker in s
        s=s.replace(marker,r"""
v.ngpMovie={arrayBuffer(){
   return new Promise((resolve,reject)=>{
     const tag=document.createElement('script');
     const done=()=>{tag.remove();delete window.ngpBytes};
     tag.onerror=()=>{done();reject(Error('missing edit source'))};
     window.ngpBytes=(blocks)=>{
       try{
         const result=new Uint8Array(113275570);
         let pos=0;
         for(const data of blocks){
           const bytes=typeof Uint8Array.fromBase64==='function'?Uint8Array.fromBase64(data):Uint8Array.from(atob(data),x=>x.charCodeAt(0));
           result.set(bytes,pos);pos+=bytes.length;
         }
         if(pos!==result.length)throw Error('source length');
         resolve(result.buffer);
       }catch(e){reject(e)}finally{done()}
     };
     tag.src='导出索引.js';document.head.appendChild(tag);
   })
}};
window.ngpCue=(hash)=>{const h=/^frame=(\d{1,4})$/.exec(hash);if(h)hold(+h[1])};
window.ngpPlayAll=()=>{hold(first);play()};
draw(first,true);
if(location.hash)window.ngpCue(location.hash.slice(1));
else if(window.parent!==window)hold(2858);
if(v.error)showError();
""".replace('113275570',str(dest.stat().st_size)))
        s=s.replace('决胜弯导播台</h1>','决胜弯 · 四机位</h1>')
    if k=='flight':
        s=s.replace(' autofocus aria-label="关闭，回到当前穿越机画面"',' aria-label="关闭，回到当前穿越机画面"')
        # Programmatic re-cues work even when the current URL has a hash.
        needle="window.addEventListener('hashchange',hash);hash();"
        assert needle in s
        s=s.replace(needle,r"""
 window.ngpCue=(hash)=>{
   const m=/^(f|main|pair)(\d{1,4})$/.exec(hash);if(!m)return;
   if(m[1]==='f'){if(pairDialog.open)leave(false);hold(+m[2])}
   else enter(+m[2],m[1]==='main');
 };
 """+needle)
    if k in ('race','board'):
        s=s.replace('preload="metadata"','preload="auto"')
        s=s.replace('if(film.readyState>=1)seekHash()',r"""if(film.readyState>=1)seekHash()
window.ngpCue=(hash)=>{
 const m=/^frame=(\d{1,4})$/.exec(hash);if(!m)return
 const n=Math.min(3091,Math.max(1,+m[1]))
 const ready=()=>{if(storyboard){film.pause();film.currentTime=(n-.5)/24;launch.hidden=true;tick(film.currentTime)}else stopAt(n)}
 if(film.readyState>0)ready();else film.addEventListener('loadedmetadata',ready,{once:true})
 window.scrollTo({top:0,behavior:'instant'})
}
if(storyboard&&location.hash)window.ngpCue(location.hash.slice(1))""")
    if k=='bench':
        s=s.replace('paint(1,true)\nconst hash=',r"""window.ngpCue=(hash)=>{
 const h=/^frame=(\d{1,3})$/.exec(hash);if(!h)return;
 if(popup.open){resumeAfterModel=false;popup.close()}
 jump(+h[1])
}
paint(1,true)
const hash=""")
        s=s.replace(" popup.replaceChildren(nested)", """ nested.srcdoc=nested.srcdoc.replace('</head>','<style>header .logo{display:none!important}.identity h1{border:none!important;padding-left:0!important}</style></head>')
 popup.replaceChildren(nested)""")
    if k=='garage':
        needle='new ResizeObserver(fixRatio).observe(stage);'
        assert needle in s
        s=s.replace(needle,r"""window.ngpCue=(hash)=>{
 const hit=/^(?:car=)?([0-9]{1,2})(?:[\/-]([1-7]))?$/.exec(hash)
 if(!hit)return;const c=info[pad(+hit[1])];if(c)loadCar(c,Number(hit[2]||1)-1,true);
};
"""+needle)
    if k=='wheel':s=s.replace('wrapped=window.self!==window.top','wrapped=false')
    s=s.replace('<html ','<html data-room="'+k+'" ',1)
    s=s.replace('</head>','<link rel="stylesheet" href="场馆.css"></head>',1)
    # Classic local scripts keep file:// usable in an offline WebView and browser.
    if '</body>' not in s:s+='</body>'
    tail='<script>\n'+text('bridge.js').replace('@@KEY@@',k)+'\n</script>\n'
    i=s.rindex('</body>')
    s=s[:i]+tail+s[i:]
    write(ASSETS/file,s)
    print(f'{k:10}',len(s)//1024,'KB')
    return True
def portal(active):
    cfg={'pages':{k:v for k,v in PAGES.items() if k in active},'info':{k:v for k,v in INFO.items() if k in active},'media':json.loads((QC/'library.json').read_text()),'map':json.loads((QC/'sync.json').read_text())}
    cfg['battles']={str(c['number']).zfill(2):round((t-8)*60)+1 for c,t in zip(CARS,PASS)}
    cfg['battles']['63']=cfg['battles']['52']
    links=''.join(f'<a data-room="{k}" href="#{k}" title="{html.escape(INFO[k][1])}">{INFO[k][0]}</a>' for k in NAV if k in active)
    style=text('portal.css').replace('@@race@@',jsfont('race')).replace('@@num@@',jsfont('num'))
    page=text('portal.html').replace('@@CSS@@',style).replace('@@ROOMS@@',links).replace('@@CONFIG@@',short(cfg)).replace('@@JS@@',text('portal.js')+'\n'+text('gallery.js'))
    assert '@@' not in page
    write(BASE/'打开大奖赛.html',page)
    print('App entry',BASE/'打开大奖赛.html',len(page))
if __name__=='__main__':
    write(ASSETS/'场馆.css',text('frame.css'))
    if '--portal' not in sys.argv:
        for k in PAGES:
            if k=='track' and '--track' not in sys.argv:continue
            if '--only-track' in sys.argv and k!='track':continue
            panel(k)
    active=[k for k in PAGES if (ASSETS/PAGES[k]).exists()]+['library']
    if '--panels' not in sys.argv:portal(active)
