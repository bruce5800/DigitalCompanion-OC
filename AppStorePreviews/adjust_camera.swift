// Local capture helper. Only sends camera-navigation input to the frontmost
// Simulator window; it never changes macOS settings or permissions.
// Compile: swiftc adjust_camera.swift -o /tmp/dc-adjust-camera
import AppKit
import ApplicationServices
import Foundation

let args = Array(CommandLine.arguments.dropFirst())
guard NSWorkspace.shared.frontmostApplication?.bundleIdentifier == "com.apple.iphonesimulator" else {
    fputs("Bring Simulator to the front before adjusting its camera.\n", stderr)
    exit(1)
}
guard AXIsProcessTrusted() else {
    fputs("This process does not have macOS Accessibility permission.\n", stderr)
    exit(1)
}
let source = CGEventSource(stateID: .hidSystemState)
if args.first == "drag", args.count == 5,
   let x = Double(args[1]), let y = Double(args[2]),
   let dx = Double(args[3]), let dy = Double(args[4]) {
    func mouse(_ type: CGEventType, _ point: CGPoint, _ delta: CGPoint = .zero) {
        let event = CGEvent(mouseEventSource: source, mouseType: type,
                            mouseCursorPosition: point, mouseButton: .left)!
        event.setIntegerValueField(.mouseEventDeltaX, value: Int64(delta.x))
        event.setIntegerValueField(.mouseEventDeltaY, value: Int64(delta.y))
        event.post(tap: .cgSessionEventTap)
    }
    let start = CGPoint(x: x, y: y)
    mouse(.mouseMoved, start)
    usleep(100_000)
    mouse(.leftMouseDown, start)
    let steps = 60
    for _ in 1...steps {
        usleep(16_667)
        mouse(.leftMouseDragged,
              start,
              CGPoint(x: dx / Double(steps), y: dy / Double(steps)))
    }
    mouse(.leftMouseUp, CGPoint(x: x + dx, y: y + dy))
    usleep(200_000)
} else if args.first == "key", args.count == 3,
          let duration = Double(args[2]), duration > 0, duration <= 2 {
    let keys: [String: CGKeyCode] = ["w": 13, "a": 0, "s": 1, "d": 2, "q": 12, "e": 14]
    guard let code = keys[args[1]] else { exit(2) }
    CGEvent(keyboardEventSource: source, virtualKey: code, keyDown: true)?.post(tap: .cghidEventTap)
    usleep(useconds_t(duration * 1_000_000))
    CGEvent(keyboardEventSource: source, virtualKey: code, keyDown: false)?.post(tap: .cghidEventTap)
} else {
    fputs("Usage: adjust_camera drag X Y DX DY | key w|a|s|d|q|e SECONDS\n", stderr)
    exit(2)
}
