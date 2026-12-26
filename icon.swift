// Draws the app icon: a dark tile with the Jarvis rings.
import AppKit
let s = 1024.0, img = NSImage(size: NSSize(width: s, height: s))
img.lockFocus()
NSColor(red: 0.03, green: 0.05, blue: 0.06, alpha: 1).setFill()
NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 185, yRadius: 185).fill()
let ice = NSColor(red: 0.72, green: 0.9, blue: 0.94, alpha: 1)
func ring(_ r: Double, _ w: Double, _ a: Double, _ b: Double, _ o: Double) {
    let p = NSBezierPath()
    p.appendArc(withCenter: NSPoint(x: 512, y: 512), radius: r, startAngle: a, endAngle: b)
    p.lineWidth = w; p.lineCapStyle = .round
    ice.withAlphaComponent(o).setStroke(); p.stroke()
}
ring(300, 10, 0, 360, 0.3); ring(300, 26, 35, 120, 1); ring(300, 26, 215, 270, 0.8); ring(205, 12, 0, 360, 0.55)
NSGradient(colors: [.white, ice, ice.withAlphaComponent(0)])!.draw(fromCenter: NSPoint(x: 512, y: 512), radius: 0, toCenter: NSPoint(x: 512, y: 512), radius: 150, options: [])
img.unlockFocus()
try! NSBitmapImageRep(data: img.tiffRepresentation!)!.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
