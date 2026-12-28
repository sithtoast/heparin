// Draws the icon: swift icon.swift SIZE FILE [wide|clear]. A drop with a play sign in it.
import AppKit
let a = CommandLine.arguments, h = Int(a[1])!, kind = a.count > 3 ? a[3] : "", w = kind == "wide" ? h * 5 / 3 : h
let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: (kind == "clear" ? CGImageAlphaInfo.premultipliedLast : .noneSkipLast).rawValue)!
func color(_ v: Int) -> CGColor { CGColor(srgbRed: CGFloat(v >> 16) / 255, green: CGFloat(v >> 8 & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1) }
let s = CGFloat(h) / 100
if kind != "clear" {
    let g = CGGradient(colorsSpace: nil, colors: [color(0xc42a3a), color(0x86131f)] as CFArray, locations: [0, 1])!
    c.drawLinearGradient(g, start: CGPoint(x: 0, y: CGFloat(h)), end: .zero, options: [])
}
c.translateBy(x: CGFloat(w) / 2, y: CGFloat(h) / 2); c.scaleBy(x: s, y: s)
let r: CGFloat = 25, y: CGFloat = -8
let drop = CGMutablePath()
drop.move(to: CGPoint(x: 0, y: 37))
drop.addCurve(to: CGPoint(x: r, y: y), control1: CGPoint(x: 7, y: 22), control2: CGPoint(x: r, y: 9))
drop.addArc(center: CGPoint(x: 0, y: y), radius: r, startAngle: 0, endAngle: .pi, clockwise: true)
drop.addCurve(to: CGPoint(x: 0, y: 37), control1: CGPoint(x: -r, y: 9), control2: CGPoint(x: -7, y: 22))
c.addPath(drop); c.setFillColor(color(0xffffff)); c.fillPath()
let t = CGMutablePath(); t.addLines(between: [CGPoint(x: -8, y: y + 13), CGPoint(x: -8, y: y - 13), CGPoint(x: 14, y: y)]); t.closeSubpath()
c.addPath(t); c.setFillColor(color(0xa81d2b)); c.setStrokeColor(color(0xa81d2b)); c.setLineWidth(4); c.setLineJoin(.round); c.drawPath(using: .fillStroke)
let d = NSBitmapImageRep(cgImage: c.makeImage()!).representation(using: .png, properties: [:])!
try! d.write(to: URL(fileURLWithPath: a[2]))
