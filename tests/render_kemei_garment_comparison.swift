import AppKit
import RealityKit
import Combine

@main struct ComparisonApp {
    @MainActor static func main() {
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        let delegate = ComparisonDelegate()
        app.delegate = delegate
        app.run()
    }
}

@MainActor final class ComparisonDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var view: ARView!
    func applicationDidFinishLaunching(_ notification: Notification) {
        view = ARView(frame: CGRect(x: 0, y: 0, width: 640, height: 440))
        window = NSWindow(contentRect: view.frame, styleMask: [.borderless], backing: .buffered, defer: false)
        window.contentView = view
        window.orderFrontRegardless()
        Task { @MainActor in
            do { try await render() } catch { print("RENDER_ERROR", error) }
            NSApp.terminate(nil)
        }
    }
    func render() async throws {
        let before = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let after = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        let output = URL(fileURLWithPath: CommandLine.arguments[3], isDirectory: true)
        view.environment.background = .color(NSColor(red: 0.17, green: 0.18, blue: 0.21, alpha: 1))
        let anchor = AnchorEntity(world: .zero)
        view.scene.addAnchor(anchor)
        for (from, intensity) in [(SIMD3<Float>(1,2,3), Float(800)), (SIMD3<Float>(-2,1,-1), Float(400))] {
            let light = Entity()
            light.components.set(DirectionalLightComponent(color: .white, intensity: intensity))
            light.look(at: [0,0.5,0], from: from, relativeTo: nil)
            anchor.addChild(light)
        }
        let camera = PerspectiveCamera()
        camera.camera.fieldOfViewInDegrees = 40
        camera.look(at: [0,0.5,0], from: [0,0.62,1.8], relativeTo: nil)
        anchor.addChild(camera)
        for (text, x) in [("BEFORE", Float(-0.40)), ("STABLE", Float(0.40))] {
            let mesh = MeshResource.generateText(text, extrusionDepth: 0.001, font: NSFont.systemFont(ofSize: 0.04))
            let label = ModelEntity(mesh: mesh, materials: [UnlitMaterial(color: .white)])
            let bounds = label.visualBounds(relativeTo: label)
            label.position = [x - bounds.center.x, 1.05, 0]
            anchor.addChild(label)
        }
        let clips: [(String, Int)] = CommandLine.arguments.count > 4
            ? Array(CommandLine.arguments.dropFirst(4)).map { ($0, 2) }
            : [("idle", 2), ("walking", 3), ("talking", 2), ("sitting_idle", 2)]
        for (clip, cycles) in clips {
            let old = try await Entity(contentsOf: before.appendingPathComponent("kemei_" + clip + ".usdc"))
            let new = try await Entity(contentsOf: after.appendingPathComponent("kemei_" + clip + ".usdc"))
            old.position.x = -0.40
            new.position.x = 0.40
            anchor.addChild(old); anchor.addChild(new)
            let oldDriver = FacialBlendShapeDriver(root: old, assetName: "kemei_" + clip)
            let newDriver = FacialBlendShapeDriver(root: new, assetName: "kemei_" + clip)
            let subscription = view.scene.subscribe(to: SceneEvents.Update.self) { _ in oldDriver.apply([:]); newDriver.apply([:]) }
            let oldPlayback = old.playAnimation(old.availableAnimations[0]); oldPlayback.pause()
            let newPlayback = new.playAnimation(new.availableAnimations[0]); newPlayback.pause()
            precondition(abs(oldPlayback.duration-newPlayback.duration) < 0.001)
            let frames = Int((oldPlayback.duration * Double(cycles) * 30).rounded())
            let dir = output.appendingPathComponent(clip, isDirectory: true)
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            for frame in 0..<frames {
                let time = (Double(frame)/30).truncatingRemainder(dividingBy: oldPlayback.duration)
                oldPlayback.time = time; newPlayback.time = time
                try? await Task.sleep(for: .milliseconds(frame == 0 ? 500 : 40))
                let path = dir.appendingPathComponent(String(format: "%05d.png", frame))
                await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
                    view.snapshot(saveToHDR: false) { image in
                        if let image, let tiff = image.tiffRepresentation,
                           let rep = NSBitmapImageRep(data: tiff), let png = rep.representation(using: .png, properties: [:]) {
                            try? png.write(to: path)
                        }
                        continuation.resume()
                    }
                }
                if frame % 60 == 0 { print("FRAME", clip, frame, frames); fflush(stdout) }
            }
            subscription.cancel(); old.removeFromParent(); new.removeFromParent()
            print("COMPARISON_DONE", clip, frames); fflush(stdout)
        }
        print("REALITYKIT_COMPARISON_DONE")
    }
}
