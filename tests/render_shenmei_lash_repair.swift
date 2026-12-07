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
        let idle = try await Entity(contentsOf: assets.appendingPathComponent(prefix + "_idle.usdc"))
        anchor.addChild(idle)
        let driver = FacialBlendShapeDriver(root: idle, assetName: prefix + "_idle")
        let state = SnapshotWeights(); state.driver = driver
        let subscription = view.scene.subscribe(to: SceneEvents.Update.self) { _ in state.driver?.apply(state.values) }
        let playback = idle.playAnimation(idle.availableAnimations[0]); playback.pause(); playback.time = 0
        for (name, position) in [("eyes", SIMD3<Float>(-0.001,0.876,0.24)), ("left_eye", SIMD3<Float>(0.023,0.876,0.16)), ("left_oblique_outer", SIMD3<Float>(0.07,0.876,0.19)), ("left_oblique_inner", SIMD3<Float>(-0.02,0.876,0.19))] {
            camera.look(at: [name == "eyes" ? position.x : 0.023,position.y,0.065], from: position, relativeTo: nil)
            state.values = [:]; await settle(); await shot(name + "_neutral")
            state.values = ["expr_blink": 1]; await settle(); await shot(name + "_blink")
            state.values = ["expr_smile": 0.8]; await settle(); await shot(name + "_smile")
            state.values = ["expr_wink": 1]; await settle(); await shot(name + "_wink")
        }
        subscription.cancel()
        print("REALITYKIT_RENDER_DONE")
    }
}
