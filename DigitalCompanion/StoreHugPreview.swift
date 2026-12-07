#if DEBUG
import ARKit
import Combine
import Foundation
import QuartzCore
import RealityKit
import SwiftUI

/// A reversible marketing-pose study, separate from normal interaction and
/// the accepted screenshot routes. Original mesh and animation files stay intact.
@MainActor final class StoreHugPreview {
    private var originals: [(String, Entity)] = []
    private var subscription: (any Cancellable)?
    private let session = ARKitSession()
    private let world = WorldTrackingProvider()
    private var lastTelemetry: TimeInterval = 0
    private var posedModels = 0
    private var usesCarrying = true

    func install(into content: RealityViewContent, appModel: AppModel) async {
        let door = ProcessInfo.processInfo.arguments.contains("--hug-placement=door")
        usesCarrying = !ProcessInfo.processInfo.arguments.contains("--hug-motion=ik")
        for (index, persona) in ["shenmei", "kemei", "xiaochai", "jinmei"].enumerated() {
            let x = Float(index) * 0.83 - 1.245
            let group = Entity()
            group.position = [x + (door ? -0.45 : 0), 0, door ? -1.35 : -4.45]
            if door {
                group.scale = .init(repeating: 0.92)
                group.orientation = simd_quatf(angle: atan2(Float(-0.5) - group.position.x, Float(0.4) - group.position.z), axis: [0, 1, 0])
            }
            content.add(group)
            guard let original = await appModel.loadModel(fileName: persona + (usesCarrying ? "_carrying" : "_idle")),
                  let toy = await appModel.loadModel(fileName: persona + "q_sitting_idle") else { continue }
            let scale: Float = 1.55
            original.scale = .init(repeating: scale)
            let foot: [String: Float] = ["shenmei": 0.0009520563, "kemei": -0.0000001227,
                                        "xiaochai": 0.0004013303, "jinmei": 0.0007380283]
            original.position = [0, usesCarrying ? 0 : -(foot[persona] ?? 0) * scale, 0]
            group.addChild(original)
            freeze(original)
            originals.append((persona, original))

            let toyScale: Float = ["shenmei": 0.381667, "kemei": 0.394552,
                                   "xiaochai": 0.369282, "jinmei": 0.391816][persona] ?? 0.38
            toy.scale = .init(repeating: toyScale)
            let hips = StoreHugPoseData.chibiHips[persona] ?? .zero
            // A small seated companion rests between both supporting palms.
            let hands = usesCarrying ? (StoreCarryingPoseData.wrists[persona] ?? [0, 0.615, 0.185]) : [0, 0.615, 0.185]
            toy.position = original.position + hands * scale + [0, -0.030, 0] - hips * toyScale
            group.addChild(toy)
            freeze(toy)
        }
        try? await Task.sleep(for: .milliseconds(500))
        tick()
        if let scene = originals.first?.1.scene {
            subscription = scene.subscribe(to: SceneEvents.Update.self) { [weak self] _ in
                MainActor.assumeIsolated { self?.tick() }
            }
        }
        if WorldTrackingProvider.isSupported { try? await session.run([world]) }
    }

    private func freeze(_ entity: Entity) {
        if let animation = entity.availableAnimations.first {
            let playback = entity.playAnimation(animation)
            playback.pause()
            playback.time = StoreCarryingPoseData.sampleTime
        }
    }

    private func tick() {
        posedModels = 0
        for (persona, root) in originals {
            func visit(_ entity: Entity) {
                if let model = entity as? ModelEntity,
                   let rotations = StoreHugPoseData.rotations[persona] {
                    var transforms = model.jointTransforms
                    var modified = false
                    for (index, name) in model.jointNames.enumerated() where index < transforms.count {
                        let leaf = name.split(separator: "/").last.map(String.init) ?? name
                        if !usesCarrying, let rotation = rotations[leaf] {
                            transforms[index].rotation = simd_quatf(vector: rotation)
                            modified = true
                        }
                    }
                    if modified { model.jointTransforms = transforms }
                    if modified || (usesCarrying && !transforms.isEmpty) { posedModels += 1 }
                }
                for child in entity.children { visit(child) }
            }
            visit(root)
        }
        let now = CACurrentMediaTime()
        guard now - lastTelemetry > 0.5 else { return }
        lastTelemetry = now
        var info: [String: Any] = ["posedModels": posedModels, "sourceMotion": usesCarrying ? "Carrying.fbx" : "manual IK", "worldSupported": WorldTrackingProvider.isSupported]
        if let camera = world.queryDeviceAnchor(atTimestamp: now) {
            let m = camera.originFromAnchorTransform
            info["position"] = [m.columns.3.x, m.columns.3.y, m.columns.3.z]
            info["forward"] = [-m.columns.2.x, -m.columns.2.y, -m.columns.2.z]
        }
        if let data = try? JSONSerialization.data(withJSONObject: info, options: [.prettyPrinted]),
           let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first {
            try? data.write(to: directory.appendingPathComponent("store-hug-camera.json"), options: .atomic)
        }
    }

    func stop() { subscription?.cancel(); subscription = nil; session.stop(); originals.removeAll() }
}
#endif
