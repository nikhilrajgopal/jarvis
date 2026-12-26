// The Jarvis window: a full-screen Mac app around the page that server.py serves to this Mac only.
import AVFoundation
import Cocoa
import CoreLocation
import WebKit

let home = URL(string: "http://localhost:4747/")!
let launcher = NSHomeDirectory() + "/Applications/Jarvis.app"  // starts the server

final class Window: NSWindow {
    override func cancelOperation(_ sender: Any?) {}
    override func noResponder(for event: Selector) {}  // no beep for keys the page already used
}

final class App: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler, CLLocationManagerDelegate {
    var win: Window!, web: WKWebView!
    let note = NSTextField(labelWithString: "Starting Jarvis"), places = CLLocationManager()
    var ready = false, misses = 0, launched = Date.distantPast, page = home, spot: CLLocation?

    func applicationDidFinishLaunching(_ n: Notification) {
        menu()
        let c = WKWebViewConfiguration()
        c.mediaTypesRequiringUserActionForPlayback = []
        c.preferences.inactiveSchedulingPolicy = .none  // keep the calendar and mail fresh behind other apps
        c.userContentController.add(self, name: "jarvis")
        // Escape quiets Jarvis. Marked as used, it doesn't also leave full screen.
        c.userContentController.addUserScript(WKUserScript(source: "addEventListener('keydown',e=>{if(e.key=='Escape')e.preventDefault()},true)", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: .zero, configuration: c)
        web.uiDelegate = self; web.navigationDelegate = self; web.isHidden = true
        web.autoresizingMask = [.width, .height]
        win = Window(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 800),
                     styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        win.title = "Jarvis"; win.titleVisibility = .hidden; win.titlebarAppearsTransparent = true
        win.backgroundColor = NSColor(red: 0.012, green: 0.031, blue: 0.059, alpha: 1)
        win.minSize = NSSize(width: 900, height: 640); win.isReleasedWhenClosed = false
        win.collectionBehavior = [.fullScreenPrimary]; win.center()
        let box = win.contentView!
        note.textColor = .init(white: 1, alpha: 0.6); note.font = .systemFont(ofSize: 20, weight: .light)
        note.translatesAutoresizingMaskIntoConstraints = false
        web.frame = box.bounds; box.addSubview(web); box.addSubview(note)
        NSLayoutConstraint.activate([note.centerXAnchor.constraint(equalTo: box.centerXAnchor), note.centerYAnchor.constraint(equalTo: box.centerYAnchor)])
        win.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
        win.toggleFullScreen(nil)
        check()
        Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.tick() }
        places.delegate = self; places.desiredAccuracy = kCLLocationAccuracyKilometer; places.distanceFilter = 1000
        places.requestWhenInUseAuthorization()
    }

    // ---------- Keeping the server and page up ----------
    var ticks = 0
    func tick() { ticks += 1; if !ready || ticks % 5 == 0 { check() } }

    func check() {
        var r = URLRequest(url: home.appendingPathComponent("alive")); r.timeoutInterval = 3
        URLSession.shared.dataTask(with: r) { _, resp, _ in
            let up = (resp as? HTTPURLResponse)?.statusCode == 200
            DispatchQueue.main.async { self.found(up) }
        }.resume()
    }

    func found(_ up: Bool) {
        if up {
            misses = 0
            if !ready { ready = true; web.load(URLRequest(url: page)) }
            return
        }
        misses += 1
        if misses >= 3, Date().timeIntervalSince(launched) > 60, FileManager.default.fileExists(atPath: launcher) {
            launched = Date()
            let o = NSWorkspace.OpenConfiguration(); o.activates = false
            NSWorkspace.shared.openApplication(at: URL(fileURLWithPath: launcher), configuration: o)
        }
    }

    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { web.isHidden = false; note.isHidden = true; win.makeFirstResponder(web); tellPlace() }
    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) {
        if (e as NSError).code != NSURLErrorCancelled && (e as NSError).domain == NSURLErrorDomain { ready = false }
    }
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { ready = false }

    // ---------- Links: only Jarvis's own pages open here ----------
    func ours(_ u: URL?) -> Bool { u?.scheme == "http" && u?.host == "localhost" && u?.port == 4747 }
    func outside(_ u: URL?) { if let u, ["http", "https"].contains(u.scheme ?? "") { NSWorkspace.shared.open(u) } }

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if ours(a.request.url) { return decisionHandler(.allow) }
        decisionHandler(.cancel); outside(a.request.url)
    }
    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if ours(a.request.url) { web.load(a.request) } else { outside(a.request.url) }
        return nil
    }
    func application(_ a: NSApplication, open urls: [URL]) {  // jarvis://about, sent by the server
        guard let u = urls.first, u.scheme == "jarvis", u.host == "about" else { return }
        page = home.appendingPathComponent("about")
        if ready { web.load(URLRequest(url: page)) }
        page = ready ? home : page
        win?.makeKeyAndOrderFront(nil)
    }

    // ---------- Microphone, full screen, location ----------
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(type == .microphone && f.isMainFrame && o.host == "localhost" && o.port == 4747 ? .grant : .deny)
    }
    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        if m.frameInfo.isMainFrame, m.body as? String == "full" { win.toggleFullScreen(nil) }
    }
    func locationManager(_ m: CLLocationManager, didUpdateLocations l: [CLLocation]) { spot = l.last; tellPlace() }
    func locationManager(_ m: CLLocationManager, didFailWithError e: Error) {}
    func locationManagerDidChangeAuthorization(_ m: CLLocationManager) {
        if m.authorizationStatus == .authorizedAlways || m.authorizationStatus == .authorized { m.startUpdatingLocation() }
    }
    func tellPlace() {
        guard let c = spot?.coordinate, ours(web.url), web.url?.path == "/" else { return }
        web.evaluateJavaScript("api('/api/location',JSON.stringify({lat:\(c.latitude),lon:\(c.longitude)})).then(poll,()=>{});0")
    }

    // ---------- App ----------
    func applicationShouldHandleReopen(_ a: NSApplication, hasVisibleWindows v: Bool) -> Bool { win.makeKeyAndOrderFront(nil); return true }
    func applicationShouldTerminateAfterLastWindowClosed(_ a: NSApplication) -> Bool { true }
    @objc func reload() { ready = false; check() }

    func menu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let m = NSMenu(title: title), i = NSMenuItem(); i.submenu = m; bar.addItem(i)
            for (t, s, k) in items { m.addItem(withTitle: t, action: s, keyEquivalent: k) }
        }
        add("Jarvis", [("Hide Jarvis", #selector(NSApplication.hide(_:)), "h"), ("Quit Jarvis", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [("Undo", Selector(("undo:")), "z"), ("Redo", Selector(("redo:")), "Z"), ("Cut", #selector(NSText.cut(_:)), "x"), ("Copy", #selector(NSText.copy(_:)), "c"),
                     ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("View", [("Reload", #selector(App.reload), "r"), ("Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f")])
        bar.item(at: 2)?.submenu?.items.last?.keyEquivalentModifierMask = [.command, .control]
        add("Window", [("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), ("Close", #selector(NSWindow.performClose(_:)), "w")])
        NSApp.mainMenu = bar
    }
}

let app = NSApplication.shared, delegate = App()
app.delegate = delegate
app.setActivationPolicy(.regular)
#if TEST
runTests(delegate)
#endif
app.run()
