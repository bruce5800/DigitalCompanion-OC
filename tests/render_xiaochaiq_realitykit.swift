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
        let idle = try await Entity(contentsOf: assets.appendingPathComponent("xiaochaiq_idle.usdc"))
        anchor.addChild(idle)
        let driver = FacialBlendShapeDriver(root: idle, assetName: "xiaochaiq_idle")
        let state = SnapshotWeights(); state.driver = driver
        let subscription = view.scene.subscribe(to: SceneEvents.Update.self) { _ in state.driver?.apply(state.values) }
        let playback = idle.playAnimation(idle.availableAnimations[0])
        playback.pause(); playback.time = playback.duration * 0.3
        camera.look(at: [0,0.50,0], from: [0.55,0.62,1.45], relativeTo: nil)
        await settle(); await shot("body")
        camera.look(at: [0,0.665,0.05], from: [0,0.665,0.75], relativeTo: nil)
        state.values = [:]; await settle(); await shot("neutral")
        for (name, from) in [
            ("jaw_low_front", SIMD3<Float>(0,0.40,0.60)),
            ("jaw_low_angle", SIMD3<Float>(0.40,0.40,0.55)),
            ("jaw_low_other_side", SIMD3<Float>(-0.40,0.40,0.55))
        ] {
            camera.look(at: [0,0.565,0.05], from: from, relativeTo: nil)
            await settle(); await shot(name)
        }
        camera.look(at: [0,0.665,0.05], from: [0,0.665,0.75], relativeTo: nil)
        state.values = ["viseme_a": 0.85]; await settle(); await shot("mouth_a")
        state.values = ["expr_blink": 1]; await settle(); await shot("blink")
        state.values = ["expr_smile": 0.8]; await settle(); await shot("smile")
        idle.removeFromParent()
        let seated = try await Entity(contentsOf: assets.appendingPathComponent("xiaochaiq_sitting_idle.usdc"))
        anchor.addChild(seated)
        let seatedDriver = FacialBlendShapeDriver(root: seated, assetName: "xiaochaiq_sitting_idle")
        state.driver = seatedDriver; state.values = [:]
        let sitPlayback = seated.playAnimation(seated.availableAnimations[0]); sitPlayback.pause(); sitPlayback.time = sitPlayback.duration * 0.5
        camera.look(at: [0,0.43,0], from: [0.55,0.58,1.40], relativeTo: nil)
        await settle(); await shot("seated")
        func verifySeatedCorrective(_ e: Entity) -> Int {
            var count = 0
            if let m = e as? ModelEntity, let c = m.components[BlendShapeWeightsComponent.self] {
                for data in c.weightSet {
                    for (i, name) in data.weightNames.enumerated() where name.hasSuffix("corrective_seated_skirt") {
                        precondition(abs(data.weights[i] - 1) < 0.001, "Seated corrective was overwritten")
                        count += 1
                        print("SEATED_CORRECTIVE", data.weights[i])
                    }
                }
            }
            for child in e.children { count += verifySeatedCorrective(child) }
            return count
        }
        precondition(verifySeatedCorrective(seated) > 0)
        subscription.cancel()
        print("REALITYKIT_RENDER_DONE")
    }
}
