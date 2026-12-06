import AppKit
import RealityKit
import Combine
@MainActor final class SnapshotWeights { var driver: FacialBlendShapeDriver?; var values: [String: Float] = [:] }
@main struct SnapshotApp {
    @MainActor static func main() {
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        let delegate = SnapshotDelegate()
        app.delegate = delegate
        app.run()
    }
}
@MainActor final class SnapshotDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var view: ARView!
    func applicationDidFinishLaunching(_ notification: Notification) {
        view = ARView(frame: CGRect(x: 0, y: 0, width: 640, height: 800))
        window = NSWindow(contentRect: view.frame, styleMask: [.borderless], backing: .buffered, defer: false)
        window.contentView = view
        window.orderFrontRegardless()
        Task { @MainActor in
            do { try await render() } catch { print("RENDER_ERROR",error) }
            NSApp.terminate(nil)
        }
    }
    func render() async throws {
        let assets = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let prefix = CommandLine.arguments[3]
        let output = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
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
        anchor.addChild(camera)
        func settle() async { try? await Task.sleep(for: .milliseconds(450)) }
        func shot(_ name: String) async {
            let path = output.appendingPathComponent(name + ".png")
            await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
                view.snapshot(saveToHDR: false) { image in
                    if let image, let tiff = image.tiffRepresentation,
                       let rep = NSBitmapImageRep(data: tiff), let png = rep.representation(using: .png, properties: [:]) {
                        try? png.write(to: path)
                        print("SNAPSHOT",path.path)
                    }
                    continuation.resume()
                }
            }
        }
        let clips = ["idle", "happy", "head_nod_yes", "look_around", "sad_idle", "shaking_head_no", "sitting_idle", "talking", "thankful", "thinking", "walking", "waving"]
        for clip in clips {
            let entity = try await Entity(contentsOf: assets.appendingPathComponent(prefix + "_" + clip + ".usdc"))
            anchor.addChild(entity)
            let driver = FacialBlendShapeDriver(root: entity, assetName: prefix + "_" + clip)
            let subscription = view.scene.subscribe(to: SceneEvents.Update.self) { _ in driver.apply([:]) }
            let playback = entity.playAnimation(entity.availableAnimations[0]); playback.pause()
            camera.look(at: [0,0.50,0], from: [0.65,0.65,1.80], relativeTo: nil)
            for (suffix, fraction) in [("early", Float(0.1)), ("middle", Float(0.5)), ("late", Float(0.9))] {
                playback.time = TimeInterval(fraction) * playback.duration
                await settle(); await shot(clip + "_" + suffix)
            }
            subscription.cancel(); entity.removeFromParent()
        }
        print("REALITYKIT_RENDER_DONE")
    }
}
