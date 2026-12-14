// Validate only the local pages from this film. No visible window, external
// request, shared browsing data, audio playback or preference changes.
import Foundation
import AppKit
import WebKit

struct LocalIssue: Error, CustomStringConvertible {
    let description: String
    init(_ s:String){description=s}
}
@MainActor final class LocalScreen: NSObject, WKNavigationDelegate {
    let folder: URL
    let web: WKWebView
    let surface: NSWindow
    var navigationError: String?
    init(_ f:URL){
        folder=f
        let config=WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        if #available(macOS 14.0,*) {config.preferences.inactiveSchedulingPolicy = .none}
        // The headless WKWebView has no keyboard/mouse activation. Allow
        // preloading in this isolated view. Files are never played here.
        config.mediaTypesRequiringUserActionForPlayback = []
        let js="""
        window.diagnostics=[];
        window.addEventListener('error',e=>diagnostics.push(String(e.message||'resource').slice(0,200)))
        window.addEventListener('unhandledrejection',e=>diagnostics.push(String(e.reason).slice(0,200)))
        document.addEventListener('loadedmetadata',e=>{if(e.target.tagName==='VIDEO')e.target.muted=true},true)
        """
        config.userContentController.addUserScript(WKUserScript(source:js,injectionTime:.atDocumentStart,forMainFrameOnly:true))
        web=WKWebView(frame:NSRect(x:0,y:0,width:1366,height:810),configuration:config)
        // An unshown host view supplies the media subsystem with an
        // NSWindow. Without it, even a local H.264 file may stay unselected.
        surface=NSWindow(contentRect:web.bounds,styleMask:.borderless,backing:.buffered,defer:false)
        surface.isReleasedWhenClosed=false
        surface.contentView=web
        super.init()
        web.navigationDelegate=self
    }
    func webView(_ webView: WKWebView,didFail navigation:WKNavigation!,withError error:Error){
        navigationError=error.localizedDescription
    }
    func webView(_ webView: WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error: Error){
        navigationError=error.localizedDescription
    }
    func webViewWebContentProcessDidTerminate(_ webView:WKWebView){
        navigationError="WebKit content process ended"
    }
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        let scheme=action.request.url?.scheme ?? "about"
        if ["file","about","data","blob"].contains(scheme){decisionHandler(.allow)}else{decisionHandler(.cancel)}
    }
    func js(_ command:String) async throws -> String{
        let response=try await web.evaluateJavaScript("(()=>{"+command+"})()")
        return response as? String ?? ""
    }
    func until(_ command:String,_ what:String,seconds:Double=22) async throws ->String {
        let start=Date()
        var last=""
        while Date().timeIntervalSince(start)<seconds{
            if let error=navigationError{throw LocalIssue(error)}
            if !web.isLoading {
                last=try await js(command)
                if last.hasPrefix("OK") {return last}
                if last.hasPrefix("FAIL") {throw LocalIssue(what+" "+last)}
            }
            try await Task.sleep(nanoseconds:165_000_000)
        }
        throw LocalIssue(what+" timed out "+last)
    }
    func tryEditor() async throws -> [String:Any] {
        let folderURL=URL(fileURLWithPath:"build/director/cutter")
        let source=try String(contentsOf:folderURL.appendingPathComponent("cuts.json"),encoding:.utf8)
        _=try await js("""
        const $=q=>document.querySelector(q);
        window.diagnosticWarnings=[]
        const log=console.warn.bind(console)
        console.warn=(...values)=>{diagnosticWarnings.push(values.join(' ').slice(0,200));log(...values)}
        $('#edit').click()
        const file=new File([JSON.stringify(\(source))],'cuts.json',{type:'application/json'})
        const d=new DataTransfer()
        d.items.add(file)
        $('#sourceList').files=d.files
        $('#sourceList').dispatchEvent(new Event('change'))
        return 'pending'
        """)
        let list=try await until("""
        const n=document.querySelectorAll('#clips i').length
        if(window.diagnostics.length)return 'FAIL '+JSON.stringify(diagnostics)
        return n===10?'OK '+n:'waiting '+n
        ""","import")
        let codecs=try await js("""
        document.querySelector('#saveMovie').click()
        return [typeof VideoEncoder,typeof VideoDecoder,window.isSecureContext].join(',')
        """)
        let msg=try await until("""
        const $=q=>document.querySelector(q)
        if(window.diagnostics.length)return 'FAIL '+JSON.stringify(diagnostics)
        const msg=$('#status').textContent
        return $('#transfer').open && $('#bar').hidden ? 'OK '+msg+' '+JSON.stringify(diagnosticWarnings) : 'working '+msg
        ""","output",seconds:95)
        var result:[String:Any]=["codecSupport":codecs,"cuts":list,"message":msg]
        if try await js("return document.querySelector('#download').hidden?'no':'yes'")=="yes"{
            _=try await js("""
            window.len=0
            fetch(document.querySelector('#download').href).then(r=>r.arrayBuffer()).then(a=>{
              window.bytes=new Uint8Array(a);window.len=a.byteLength
            })
            return 'loading'
            """)
            _=try await until("return window.len?'OK':''","get encoded bytes")
            let total=Int(try await js("return String(window.len)")) ?? 0
            guard total>1000000 && total<180000000 else{throw LocalIssue("invalid video \(total)")}
            var movie=Data(capacity:total)
            for i in stride(from:0,to:total,by:524288){
                let part=try await js("""
                const u=window.bytes.subarray(\(i),\(i+524288))
                if(u.toBase64)return u.toBase64()
                let out=''
                for(let j=0;j<u.length;j+=8192)out+=String.fromCharCode(...u.subarray(j,j+8192))
                return btoa(out)
                """)
                guard let block=Data(base64Encoded:part)else{throw LocalIssue("invalid block")}
                movie.append(block)
            }
            guard movie.count==total else{throw LocalIssue("incomplete export")}
            result["bytes"]=total
            try movie.write(to:folderURL.appendingPathComponent("webkit.mp4"),options:.atomic)
        }
        return result
    }
    func pairCheck() async throws -> [[Int]] {
        // Exercise the original two offline decoders at once. The extra
        // muted players must not move or start the flight in the background.
        let samples:[(String,Int,Int,String)]=[
            ("#compare",2858,2581,"P2"),("#m-fstep",2859,2582,"P1"),
            ("#m-back",2858,2581,"P2"),("[data-main=\\\"2267\\\"]",2267,1763,"P4"),
            ("[data-encounter=\\\"319\\\"]",591,319,"P13"),
            ("[data-encounter=\\\"397\\\"]",712,397,"P12"),
            ("[data-dual=\\\"121\\\"]",422,121,"P13"),
            ("[data-dual=\\\"2821\\\"]",2972,2821,"P1")]
        var seen=[[Int]]()
        for (query,a,b,rank) in samples {
            _=try await js("document.querySelector(\"\(query)\").click();return 'click'")
            _=try await until("""
            const d=document.querySelector('#match')
            if(window.diagnostics?.length)return 'FAIL '+JSON.stringify(window.diagnostics)
            if(d.hasAttribute('data-error'))return 'FAIL comparison source'
            const clips=[...d.querySelectorAll('video')]
            if(clips.length!==2||!d.open)return 'FAIL pair'
            const ns=clips.map((v,i)=>Math.floor(v.currentTime*(i?60:24)+.001)+1)
            if(document.querySelector('video').paused===false)return 'FAIL background audio'
            if(!clips.every(v=>v.paused&&v.muted&&!v.seeking&&v.readyState>=2))return 'pending '+ns
            if(d.dataset.shown!=='\(a),\(b)'||String(ns)!==d.dataset.shown)return 'seeking '+d.dataset.shown+' '+ns
            if(document.querySelector('#m-rank').textContent!=='\(rank)')return 'FAIL rank'
            return 'OK '+ns
            ""","comparison "+String(a))
            seen.append([a,b])
        }
        _=try await js("document.querySelector('#m-close').click();return 'close'")
        _=try await until("""
        const v=document.querySelector('video')
        if(v.seeking||Math.floor(v.currentTime*60)+1!==2821)return 'returning'
        return v.paused&&!document.querySelector('#match').open?'OK flight':'FAIL resume'
        ""","comparison exit")
        return seen
    }
    func inspect(_ file:String,width:Int,n:Int,frame:Int) async throws -> [String:Any] {
        navigationError=nil
        let fps=n==2880 ? 60:24
        let path=folder.appendingPathComponent(file)
        guard FileManager.default.fileExists(atPath:path.path)else{throw LocalIssue("Missing "+file)}
        web.loadFileURL(path,allowingReadAccessTo:folder)
        try await Task.sleep(nanoseconds:300_000_000)
        let check="""
        if(document.readyState!=='complete')return document.readyState
        if(window.diagnostics?.length)return 'FAIL '+JSON.stringify(window.diagnostics)
        const w=document.documentElement.scrollWidth
        if(w>innerWidth+2)return 'FAIL horizontal layout '+w
        const v=document.querySelector('video')
        if(v){
            if(v.error)return 'FAIL video '+v.error.code+' '+v.error.message
            if(v.readyState===0)return 'waiting for metadata '+v.networkState+' '+v.currentSrc.slice(0,32)+' '+document.visibilityState
            if(\(fps)===60&&document.body.dataset.plan!=='ready')return 'waiting for plan'
            return 'OK '+v.videoWidth+' '+v.videoHeight+' '+Math.round(v.duration*\(fps))
        }
        if(!document.querySelector('canvas'))return document.title
        const mat=document.body.dataset.state
        if(mat!=='ready')return mat==='unavailable'?'FAIL WebGL unsupported':'initializing '+mat
        const f=document.querySelector('figure')
        const count=f.dataset.triangles||document.body.dataset.triangles
        const c=document.querySelector('canvas')
        const gl=c.getContext('webgl2')
        if(!gl||gl.isContextLost()||gl.getError())return 'FAIL WebGL context'
        const rgba=new Uint8Array(4)
        const values=[]
        for(let i=1;i<20;i++)for(let j=2;j<13;j++){
            gl.readPixels(Math.floor(c.width*i/20),Math.floor(c.height*j/14),1,1,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
            values.push(rgba[0]+rgba[1]+rgba[2])
        }
        const spread=Math.max(...values)-Math.min(...values)
        if(spread<65)return 'preparing '+c.width+' x '+c.height+' spread '+spread
        return 'OK '+count+' '+spread+' '+c.width+' '+c.height
        """
        let desc=try await until(check,file,seconds:18)
        let parts=desc.split(separator:" ")
        if width>0{
            guard parts.count==4,Int(parts[1])==width,Int(parts[2])==width*9/20, Int(parts[3])==n else{
                throw LocalIssue(file+" "+desc)
            }
            _=try await js("const v=document.querySelector('video');v.pause();v.muted=true;v.currentTime=(\(frame)-1+0.15)/\(fps);return 'start'")
            _=try await until("""
            const v=document.querySelector('video')
            if(v.error)return 'FAIL '+v.error.code
            if(window.diagnostics?.length)return 'FAIL '+JSON.stringify(window.diagnostics)
            const f=Math.floor(v.currentTime*\(fps))+1
            if(\(fps)===60&&!v.seeking&&f===2581){
                if(document.querySelector('#rank').textContent!=='P2'||document.querySelector('.car.same')?.dataset.no!=='52')return 'waiting for side by side'
            }
            return (!v.seeking&&v.readyState>1&&f===\(frame))?'OK '+f:'pending '+f+' '+v.readyState
            """,file+" seek")
        }else{
            guard parts.count==5,Int(parts[1])==n else{throw LocalIssue(file+" "+desc)}
        }
        print("WEBKIT",file,desc,frame)
        fflush(stdout)
        var report:[String:Any]=["file":file,"loaded":true,"metadata":desc,"requested":frame]
        if fps==60{
            let paired=try await pairCheck()
            report["paired"]=paired
            print("WEBKIT paired views",paired.count)
        }
        return report
    }
}
@main struct MacPages {
    @MainActor static func main()async{
        _ = NSApplication.shared
        _ = NSApp.setActivationPolicy(.prohibited)
        let args=CommandLine.arguments
        guard args.count>=2 else{print("Provide film folder");exit(1)}
        let path=URL(fileURLWithPath:args[1],isDirectory:true).standardizedFileURL
        let early=args.contains("--early")
        if args.contains("--cutter"){
            let engine=LocalScreen(path)
            do{
                _=try await engine.inspect("决胜弯·导播台.html",width:3840,n:274,frame:149)
                let report=try await engine.tryEditor()
                print(report)
                let loc=URL(fileURLWithPath:"build/director/cutter/webkit.json")
                try JSONSerialization.data(withJSONObject:report,options:[.prettyPrinted,.sortedKeys]).write(to:loc,options:.atomic)
            } catch{print("FAILED",error);exit(1)}
            engine.web.stopLoading()
            engine.web.navigationDelegate=nil
            engine.surface.close()
            exit(0)
        }
        var cases:[(String,Int,Int,Int)]=[
            ("13车·围场车库.html",0,188868,0),("05号·轮组检视.html",0,73666,0),
            ("05号·拆解台.html",early ? 960:3840,375,265),
            ("决胜弯·导播台.html",3840,274,149),("有声分镜.html",1280,3091,896)]
        if !early{cases.append(("分站回看.html",1920,3091,2859))}
        if !early||args.contains("--fpv"){cases.append(("穿越机·计时台.html",early ? 960:1920,2880,2581))}
        var results=[[String:Any]]()
        for (name,w,n,pos) in cases{
            if args.contains("--bench") && !name.contains("拆解台"){continue}
            if args.contains("--fpv") && !name.contains("穿越机"){continue}
            let engine=LocalScreen(path)
            do{
                let report=try await engine.inspect(name,width:w,n:n,frame:pos)
                results.append(report)
            }catch{
                print("FAILED",name,error)
                fflush(stdout)
            }
            engine.web.stopLoading()
            engine.web.navigationDelegate=nil
            engine.surface.close()
        }
        if args.contains("--bench")||args.contains("--fpv"){exit(results.isEmpty ? 1:0)}
        let out=URL(fileURLWithPath:early ? "build/webkit-early.json":"build/quality/mac-pages.json")
        do{
            try FileManager.default.createDirectory(at:out.deletingLastPathComponent(),withIntermediateDirectories:true)
            try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys]).write(to:out,options:.atomic)
        }catch{print(error);exit(1)}
        exit(results.count==cases.count ? 0:1)
    }
}
