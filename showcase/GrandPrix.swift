import AppKit
@preconcurrency import WebKit
import UniformTypeIdentifiers

let title = "AI 大奖赛"
let bundleRoot = Bundle.main.resourceURL!.appendingPathComponent("赛道", isDirectory: true)

@MainActor final class GrandPrix: NSObject, NSApplicationDelegate, NSWindowDelegate,
                                  WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var window: NSWindow!
    var view: WKWebView!
    var root = bundleRoot
    var home: URL { root.appendingPathComponent("打开大奖赛.html") }
    var saves: [ObjectIdentifier:(URL,String)] = [:]
    var failedOnce = false
    let trackItems = ["多机位导播","自由视角","完整比赛","穿越机","3D 车库","机械拆解","渲染库","轮组检视","有声分镜"]
    let routes = ["director","track","race","flight","garage","bench","library","wheel","board"]
    #if CHECK
    var testBridge: Probe?
    #endif
    func applicationDidFinishLaunching(_ note: Notification) {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.isElementFullscreenEnabled = true
        config.mediaTypesRequiringUserActionForPlayback = []
        config.allowsAirPlayForMediaPlayback = false
        #if CHECK
        root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory:true)
        let bridge = Probe()
        self.testBridge = bridge
        config.userContentController.add(bridge,name:"verify")
        let js = try! String(contentsOfFile:CommandLine.arguments[2],encoding:.utf8)
        config.userContentController.addUserScript(WKUserScript(source:js, injectionTime:.atDocumentEnd,forMainFrameOnly:false))
        #endif
        let area = NSScreen.main?.visibleFrame ?? NSRect(x:0,y:0,width:1512,height:900)
        var rect = NSRect(x:0,y:0,width:min(1930,area.width-40),height:min(1180,area.height-54))
        #if CHECK
        rect = NSRect(x:0,y:0,width:1440,height:820)
        #endif
        window = NSWindow(contentRect:rect,styleMask:[.titled,.closable,.resizable,.miniaturizable],
                          backing:.buffered,defer:false)
        window.delegate=self
        window.title="AI 大奖赛 · 互动完整版"
        window.tabbingMode = .disallowed
        window.collectionBehavior = [.fullScreenPrimary]
        window.minSize=NSSize(width:760,height:540)
        window.backgroundColor=NSColor(srgbRed:8/255,green:15/255,blue:18/255,alpha:1)
        window.appearance=NSAppearance(named:.darkAqua)
        window.isReleasedWhenClosed=false
        view=WKWebView(frame:rect,configuration:config)
        view.underPageBackgroundColor=window.backgroundColor
        view.navigationDelegate=self
        view.uiDelegate=self
        view.autoresizingMask = [.width,.height]
        view.allowsBackForwardNavigationGestures=true
        window.contentView=view
        window.center()
        menus()
        #if CHECK
        testBridge?.view=view
        window.orderBack(nil)
        #else
        window.setFrameAutosaveName("GrandPrixStudio")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        #endif
        if FileManager.default.fileExists(atPath:home.path) {
            view.loadFileURL(home,allowingReadAccessTo:root)
            window.makeFirstResponder(view)
        }else{error("赛道资源未找到。请保留完整的互动应用。")}
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool) -> Bool {
        window.makeKeyAndOrderFront(nil);return true
    }
    func windowWillMiniaturize(_ notification: Notification) {view.evaluateJavaScript("window.ngpStop?.()")}
    private func menus(){
        let bar=NSMenu()
        func group(_ label:String)->NSMenu {
            let item=NSMenuItem()
            let menu=NSMenu(title:label)
            item.submenu=menu
            bar.addItem(item)
            return menu
        }
        let app=group(title)
        app.addItem(withTitle:"关于 "+title,action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)),keyEquivalent:"")
        app.addItem(.separator())
        app.addItem(withTitle:"隐藏 "+title,action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        app.addItem(withTitle:"退出 "+title,action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let edit=group("编辑")
        edit.addItem(withTitle:"复制",action:#selector(NSText.copy(_:)),keyEquivalent:"c")
        edit.addItem(withTitle:"粘贴",action:#selector(NSText.paste(_:)),keyEquivalent:"v")
        edit.addItem(withTitle:"全选",action:#selector(NSText.selectAll(_:)),keyEquivalent:"a")
        let jump=group("赛道")
        for (idx,name) in trackItems.enumerated() {
            let i=jump.addItem(withTitle:name,action:#selector(changeRoom(_:)),keyEquivalent:String(idx+1))
            i.tag=idx;i.target=self
        }
        jump.addItem(.separator())
        jump.addItem(withTitle:"返回上一页",action:#selector(back),keyEquivalent:"[").target=self
        jump.addItem(withTitle:"前往下一页",action:#selector(next),keyEquivalent:"]").target=self
        let win=group("窗口")
        win.addItem(withTitle:"最小化",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        let full=win.addItem(withTitle:"进入全屏",action:#selector(NSWindow.toggleFullScreen(_:)),keyEquivalent:"f")
        full.keyEquivalentModifierMask=[.command,.control]
        win.addItem(withTitle:"关闭窗口",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        win.addItem(.separator())
        win.addItem(withTitle:"在浏览器打开互动版",action:#selector(inBrowser),keyEquivalent:"").target=self
        NSApp.windowsMenu=win
        let help=group("帮助")
        help.addItem(withTitle:"操作指南",action:#selector(guide),keyEquivalent:"/").target=self
        NSApp.mainMenu=bar
    }
    @objc private func changeRoom(_ item:NSMenuItem){
        guard routes.indices.contains(item.tag) else{return}
        view.evaluateJavaScript("window.ngpRoute?.('\(routes[item.tag])')")
        window.makeFirstResponder(view)
    }
    @objc private func guide(){view.evaluateJavaScript("window.ngpGuide?.()")}
    @objc private func back(){if view.canGoBack{view.goBack()}}
    @objc private func next(){if view.canGoForward{view.goForward()}}
    @objc private func inBrowser(){
        view.evaluateJavaScript("window.ngpStop?.()")
        let ws=NSWorkspace.shared
        let live=view.url ?? home
        let link=(live.isFileURL && live.path==home.path) ? live:home
        let browser=ws.urlForApplication(withBundleIdentifier:"com.google.Chrome") ?? ws.urlForApplication(withBundleIdentifier:"com.apple.Safari")
        if let app=browser{ws.open([link],withApplicationAt:app,configuration:NSWorkspace.OpenConfiguration())}
        else{ws.open(home)}
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url=action.request.url else{decisionHandler(.cancel);return}
        if ["https","http"].contains(url.scheme){
            if action.navigationType == .linkActivated{NSWorkspace.shared.open(url)}
            decisionHandler(.cancel);return
        }
        if url.isFileURL {
            guard url.standardizedFileURL.path.hasPrefix(root.standardizedFileURL.path+"/") else{
                decisionHandler(.cancel);return
            }
            // An original already lives in the bundle. Hand it to the native
            // save panel while keeping the current web page and race clock.
            if ["jpg","png","mp4","csv","usdz","glb"].contains(url.pathExtension.lowercased()){
                decisionHandler(.cancel)
                let source=url.resolvingSymlinksInPath().standardizedFileURL
                guard source.path.hasPrefix(root.resolvingSymlinksInPath().standardizedFileURL.path+"/"),
                      FileManager.default.isReadableFile(atPath:source.path) else{return}
                saveAsset(source,name:source.lastPathComponent,temporary:false)
                return
            }
        }else if !["about","blob","data"].contains(url.scheme){
            decisionHandler(.cancel);return
        }
        if action.shouldPerformDownload{decisionHandler(.download);return}
        decisionHandler(.allow)
    }
    func webView(_ webView:WKWebView,navigationAction:WKNavigationAction,didBecome download:WKDownload){
        download.delegate=self
    }
    func webView(_ webView:WKWebView,navigationResponse:WKNavigationResponse,didBecome download:WKDownload) {
        download.delegate=self
    }
    func download(_ download:WKDownload,decideDestinationUsing response:URLResponse,suggestedFilename:String,completionHandler:@escaping (URL?)->Void){
        let folder=FileManager.default.temporaryDirectory.appendingPathComponent("NGP-"+UUID().uuidString,isDirectory:true)
        do{
            try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
            let name=URL(fileURLWithPath:suggestedFilename).lastPathComponent
            let temp=folder.appendingPathComponent("asset")
            saves[ObjectIdentifier(download)]=(temp,name)
            completionHandler(temp)
        }catch{completionHandler(nil);self.error("无法准备保存文件。")}
    }
    func downloadDidFinish(_ download:WKDownload){
        guard let (temp,name)=saves.removeValue(forKey:ObjectIdentifier(download)) else{return}
        saveAsset(temp,name:name,temporary:true)
    }
    func saveAsset(_ source:URL,name:String,temporary:Bool){
        #if CHECK
        let qc=URL(fileURLWithPath:CommandLine.arguments[3],isDirectory:true)
        let testing=qc.appendingPathComponent("native-"+name)
        do{
            try? FileManager.default.removeItem(at:testing)
            try FileManager.default.copyItem(at:source,to:testing)
            if temporary{try? FileManager.default.removeItem(at:source.deletingLastPathComponent())}
            print("NATIVE SAVED",name);fflush(stdout)
            view.evaluateJavaScript("window.dispatchEvent(new Event('verification-saved'))")
        }catch{print("NATIVE SAVE ERROR",error);exit(1)}
        #else
        let save=NSSavePanel()
        save.canCreateDirectories=true
        save.nameFieldStringValue=name
        save.directoryURL=FileManager.default.urls(for:.downloadsDirectory,in:.userDomainMask).first
        save.beginSheetModal(for:window){[weak self] result in
            let fm=FileManager.default
            defer{if temporary{try? fm.removeItem(at:source.deletingLastPathComponent())}}
            guard result == .OK,let file=save.url else{return}
            let stage=file.deletingLastPathComponent().appendingPathComponent(".ngp-"+UUID().uuidString)
            do{
                try fm.copyItem(at:source,to:stage)
                if fm.fileExists(atPath:file.path){
                    _=try fm.replaceItemAt(file,withItemAt:stage)
                }else{try fm.moveItem(at:stage,to:file)}
            }catch{
                try? fm.removeItem(at:stage)
                self?.error("保存未完成。"+error.localizedDescription)
            }
        }
        #endif
    }
    func download(_ download:WKDownload,didFailWithError error:Error,resumeData:Data?){
        if let (tmp,_)=saves.removeValue(forKey:ObjectIdentifier(download)){try? FileManager.default.removeItem(at:tmp.deletingLastPathComponent())}
        self.error("保存未完成。"+error.localizedDescription)
    }
    func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ([URL]?)->Void) {
        let open=NSOpenPanel();open.allowsMultipleSelection=parameters.allowsMultipleSelection
        open.canChooseDirectories=false;open.canChooseFiles=true
        open.beginSheetModal(for:window){completionHandler($0 == .OK ? open.urls:nil)}
    }
    func webView(_ webView:WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error:Error){
        if (error as NSError).code != NSURLErrorCancelled{self.error("无法载入界面。"+error.localizedDescription)}
    }
    func webViewWebContentProcessDidTerminate(_ webView:WKWebView){
        if !failedOnce{failedOnce=true;view.loadFileURL(home,allowingReadAccessTo:root)}
        else{error("显示进程已退出。请通过“窗口”菜单在浏览器打开互动版。")}
    }
    func error(_ text:String) {
        #if CHECK
        print("NATIVE ERROR",text);exit(2)
        #else
        let a=NSAlert();a.messageText="AI 大奖赛";a.informativeText=text;a.addButton(withTitle:"好");a.beginSheetModal(for:window)
        #endif
    }
}
#if CHECK
@MainActor final class Probe:NSObject,WKScriptMessageHandler {
    weak var view:WKWebView?
    func userContentController(_ userContentController:WKUserContentController,didReceive message:WKScriptMessage) {
        guard let body=message.body as? String else{return}
        print("WK",body);fflush(stdout)
        if body=="PASS"{exit(0)}
        if body.hasPrefix("FAIL"){exit(1)}
        if body.hasPrefix("SNAP "),let view=view{
            let path=CommandLine.arguments[3]+"/wk-"+String(body.dropFirst(5))+".jpg"
            view.takeSnapshot(with:nil){image,error in
                if let data=image?.tiffRepresentation,let rep=NSBitmapImageRep(data:data),
                   let out=rep.representation(using:.jpeg,properties:[.compressionFactor:NSNumber(value:0.88)]){
                    try? out.write(to:URL(fileURLWithPath:path))
                }
            }
        }
    }
}
#endif
let application=NSApplication.shared
let delegate=MainActor.assumeIsolated { GrandPrix() }
#if CHECK
application.setActivationPolicy(.accessory)
DispatchQueue.main.asyncAfter(deadline:.now()+105){print("WK TIMEOUT");exit(3)}
#else
application.setActivationPolicy(.regular)
#endif
application.delegate=delegate
application.run()
