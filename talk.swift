// Hold Option-J in any app, talk, let go. Shows a small panel and lets the Jarvis server do the rest.
// The mic stays ready for a minute after use so first words aren't lost; sound is only sent (to this Mac) while the key is held.
import AVFoundation
import Carbon.HIToolbox
import Cocoa

let base = "http://localhost:4747"

final class Panel {
    let win = NSPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    let top = NSTextField(labelWithString: ""), body = NSTextField(wrappingLabelWithString: ""), box = NSView()
    var bye: Timer?

    init() {
        win.level = .statusBar; win.isOpaque = false; win.backgroundColor = .clear; win.hasShadow = true
        win.ignoresMouseEvents = true; win.hidesOnDeactivate = false
        win.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        box.wantsLayer = true
        box.layer?.backgroundColor = NSColor(red: 0.02, green: 0.045, blue: 0.065, alpha: 0.94).cgColor
        box.layer?.cornerRadius = 14; box.layer?.borderWidth = 1
        box.layer?.borderColor = NSColor(red: 0.66, green: 0.86, blue: 0.9, alpha: 0.28).cgColor
        top.font = .monospacedSystemFont(ofSize: 11, weight: .regular)
        body.font = NSFont(name: "HelveticaNeue-Light", size: 17) ?? .systemFont(ofSize: 17, weight: .light)
        body.textColor = NSColor(red: 0.9, green: 0.96, blue: 0.97, alpha: 1); body.isSelectable = false
        box.addSubview(top); box.addSubview(body); win.contentView = box
    }

    func show(_ head: String, _ text: String, live: Bool = false, for seconds: Double = 0) {
        bye?.invalidate()
        top.stringValue = head; body.stringValue = String(text.prefix(420))
        top.textColor = live ? NSColor(red: 1, green: 0.48, blue: 0.24, alpha: 1) : NSColor(red: 0.66, green: 0.86, blue: 0.9, alpha: 1)
        let w: CGFloat = 440, inner = w - 40
        let h = text.isEmpty ? 0 : ceil(body.sizeThatFits(NSSize(width: inner, height: 1000)).height)
        let tall = 40 + h + (h > 0 ? 6 : 0)
        let mouse = NSEvent.mouseLocation
        let s = (NSScreen.screens.first { $0.frame.contains(mouse) } ?? NSScreen.main)?.visibleFrame ?? .zero
        win.setFrame(NSRect(x: s.midX - w / 2, y: s.maxY - tall - 12, width: w, height: tall), display: true)
        top.frame = NSRect(x: 20, y: tall - 28, width: inner, height: 16)
        body.frame = NSRect(x: 20, y: 14, width: inner, height: h)
        win.alphaValue = 1; win.orderFrontRegardless()
        if seconds > 0 { bye = .scheduledTimer(withTimeInterval: seconds, repeats: false) { _ in self.win.orderOut(nil) } }
    }
}

struct Trouble: LocalizedError { let errorDescription: String? }

final class Server {
    var key = ""

    func call(_ path: String, _ body: Data? = nil, retry: Bool = true) async throws -> [String: Any] {
        if key.isEmpty { try await signIn() }
        var r = URLRequest(url: URL(string: base + path)!, timeoutInterval: 70)
        r.httpMethod = body == nil ? "GET" : "POST"; r.httpBody = body
        r.setValue(key, forHTTPHeaderField: "X-Jarvis")
        let (d, resp) = try await URLSession.shared.data(for: r)
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        if code == 403 && retry { key = ""; return try await call(path, body, retry: false) }  // Jarvis was restarted
        let j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any] ?? [:]
        if code != 200 { throw Trouble(errorDescription: j["error"] as? String ?? "Something went wrong.") }
        return j
    }

    func signIn() async throws {
        let (d, _) = try await URLSession.shared.data(from: URL(string: base + "/")!)
        let page = String(decoding: d, as: UTF8.self)
        guard let a = page.range(of: "KEY='"), let b = page[a.upperBound...].firstIndex(of: "'") else { throw Trouble(errorDescription: "Jarvis isn't ready.") }
        key = String(page[a.upperBound..<b])
    }
}

final class Mic {
    var engine: AVAudioEngine?, recording = false, chunks: [Data] = [], cool: Timer?
    let lock = NSLock(), out = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true)!

    func on() throws {
        cool?.invalidate()
        if engine?.isRunning == true { return }
        let e = AVAudioEngine(), form = e.inputNode.outputFormat(forBus: 0)
        guard form.sampleRate > 0, form.channelCount > 0, let conv = AVAudioConverter(from: form, to: out) else { throw Trouble(errorDescription: "I can't find a microphone.") }
        e.inputNode.installTap(onBus: 0, bufferSize: 1024, format: form) { [weak self] buf, _ in
            guard let self, let b = AVAudioPCMBuffer(pcmFormat: self.out, frameCapacity: AVAudioFrameCount(Double(buf.frameLength) * 16000 / form.sampleRate) + 32) else { return }
            var given = false
            conv.convert(to: b, error: nil) { _, status in
                if given { status.pointee = .noDataNow; return nil }
                given = true; status.pointee = .haveData; return buf
            }
            guard b.frameLength > 0, let p = b.int16ChannelData else { return }
            self.lock.lock(); defer { self.lock.unlock() }
            self.chunks.append(Data(bytes: p[0], count: Int(b.frameLength) * 2))
            if !self.recording {  // keep about the last 0.4 s
                var n = self.chunks.reduce(0) { $0 + $1.count }
                while n > 12800, self.chunks.count > 1 { n -= self.chunks.removeFirst().count }
            }
        }
        chunks = []; try e.start(); engine = e
    }

    var hears: Bool { lock.lock(); defer { lock.unlock() }; return !chunks.isEmpty }
    func start() { lock.lock(); recording = true; lock.unlock() }
    func stop() -> Data {
        lock.lock(); defer { lock.unlock() }
        recording = false; let d = chunks.reduce(Data(), +); chunks = []
        return d
    }
    func rest(_ s: Double = 60) { cool?.invalidate(); cool = .scheduledTimer(withTimeInterval: s, repeats: false) { _ in self.off() } }
    func off() { engine?.inputNode.removeTap(onBus: 0); engine?.stop(); engine = nil; lock.lock(); chunks = []; lock.unlock() }
}

@MainActor final class App: NSObject, NSApplicationDelegate {
    let panel = Panel(), server = Server(), mic = Mic()
    var held = false, began = Date(), job: Task<Void, Never>?, limit: Timer?, onEnd: (() -> Void)?

    func applicationDidFinishLaunching(_: Notification) {
        if let i = CommandLine.arguments.firstIndex(of: "--pcm"), CommandLine.arguments.count > i + 1 {  // for tests: send a recording instead of the mic
            onEnd = { print(self.panel.top.stringValue, "|", self.panel.body.stringValue); exit(0) }
            send((try? Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[i + 1]))) ?? Data()); return
        }
        var kinds = [EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed)),
                     EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyReleased))]
        InstallEventHandler(GetApplicationEventTarget(), { _, e, me in
            let down = GetEventKind(e) == UInt32(kEventHotKeyPressed), app = Unmanaged<App>.fromOpaque(me!).takeUnretainedValue()
            MainActor.assumeIsolated { down ? app.down() : app.up() }
            return noErr
        }, 2, &kinds, Unmanaged.passUnretained(self).toOpaque(), nil)
        var ref: EventHotKeyRef?
        let ok = RegisterEventHotKey(UInt32(kVK_ANSI_J), UInt32(optionKey), EventHotKeyID(signature: 0x4A525653, id: 1), GetApplicationEventTarget(), 0, &ref)
        NSLog("Jarvis talk key: %@", ok == noErr ? "ready" : "taken (\(ok))")
        if ok != noErr { panel.show("Jarvis", "Another app is already using Option-J.", for: 8) }
        AVCaptureDevice.requestAccess(for: .audio) { ok in NSLog("Jarvis microphone: %@", ok ? "allowed" : "not allowed") }
    }

    func down() {
        guard !held else { return }
        held = true; job?.cancel()
        Task { _ = try? await server.call("/api/hush", Data()) }  // stop talking when the user talks
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else {
            AVCaptureDevice.requestAccess(for: .audio) { _ in }
            return panel.show("Jarvis", "Allow the microphone for Jarvis Talk in System Settings, Privacy & Security.", for: 8)
        }
        do { if mic.engine == nil { panel.show("One moment", "") }; try mic.on() } catch { return panel.show("Jarvis", error.localizedDescription, for: 6) }
        ready(0)
    }

    func ready(_ tries: Int) {  // wait until sound really arrives
        guard held else { return }
        if !mic.hears && tries < 60 { DispatchQueue.main.asyncAfter(deadline: .now() + 0.025) { self.ready(tries + 1) }; return }
        mic.start(); began = Date(); panel.show("Listening", "", live: true)
        limit?.invalidate(); limit = .scheduledTimer(withTimeInterval: 60, repeats: false) { _ in MainActor.assumeIsolated { self.up() } }
    }

    func up() {
        guard held else { return }
        held = false; limit?.invalidate()
        guard mic.recording else { mic.rest(); if mic.engine != nil { panel.show("Jarvis", "Hold Option-J while you talk.", for: 3) }; return }
        let long = Date().timeIntervalSince(began)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {  // a moment longer, so the last word isn't cut off
            if self.held { return }
            let d = self.mic.stop(); self.mic.rest()
            long < 0.35 ? self.panel.show("Jarvis", "Hold Option-J while you talk.", for: 3) : self.send(d)
        }
    }

    func send(_ sound: Data) {
        panel.show("Hearing you", "")
        job = Task {
            do {
                let text = try await server.call("/api/listen", sound)["text"] as? String ?? ""
                try Task.checkCancellation()
                if text.isEmpty { return end("Jarvis", "I didn't catch that.", 3) }
                panel.show("You said", text)
                let old = (try await server.call("/api/state")["reply"] as? [String: Any])?["id"] as? Double ?? 0
                let r = try await server.call("/api/command", JSONSerialization.data(withJSONObject: ["text": text]))
                if let reply = r["reply"] as? String, !reply.isEmpty { return end("Jarvis", reply, linger(reply)) }
                if !(r["reply"] is NSNull) { return end("You said", text, 2) }
                for _ in 0..<600 {  // Claude or Spotify is working on it
                    try await Task.sleep(nanoseconds: 300_000_000)
                    let s = try await server.call("/api/state")
                    guard let a = s["reply"] as? [String: Any], (a["id"] as? Double ?? 0) > old else { continue }
                    var said = a["text"] as? String ?? ""
                    if s["pending"] is String { said += "\nHold Option-J and say yes or no." }
                    if let c = s["choices"] as? [String], !c.isEmpty, said.contains("Which one should I play") {
                        said = "Which one?\n" + c.prefix(4).enumerated().map { "\($0.offset + 1)  \($0.element)" }.joined(separator: "\n")
                    }
                    return end("Jarvis", said, linger(said))
                }
                end("Jarvis", "That took too long. Try again.", 5)
            } catch is CancellationError {
            } catch let e as URLError where e.code == .cancelled {
            } catch let e as URLError where e.code == .cannotConnectToHost {
                server.key = ""; end("Jarvis", "Jarvis isn't running. Open it from your desktop.", 6)
            } catch { end("Jarvis", error.localizedDescription, 5) }
        }
    }

    func linger(_ s: String) -> Double { min(22, 3 + Double(s.count) / 14) }
    func end(_ a: String, _ b: String, _ t: Double) { panel.show(a, b, for: t); onEnd?() }
}

let app = NSApplication.shared, me = MainActor.assumeIsolated { App() }
app.setActivationPolicy(.accessory)
app.delegate = me
app.run()
