import Foundation
import RealityKit
@main struct VerifyShenmeiLashAssets {
    @MainActor static func main() async throws {
        guard CommandLine.arguments.count >= 3 else { exit(2) }
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let prefix = CommandLine.arguments[2]
        let clips = ["idle", "happy", "head_nod_yes", "look_around", "sad_idle", "shaking_head_no",
                     "sitting_idle", "talking", "thankful", "thinking", "walking", "waving"]
        for clip in (CommandLine.arguments.count > 3 ? Array(CommandLine.arguments.dropFirst(3)) : clips) {
            let entity = try await Entity(contentsOf: root.appendingPathComponent(prefix + "_" + clip + ".usdc"))
            let clone = entity.clone(recursive: true)
            let driver = FacialBlendShapeDriver(root: clone, assetName: prefix + "_" + clip)
            precondition(driver.bindingCount >= 1, "Native face targets must remain morphable")
            var models: [ModelEntity] = []
            func visit(_ e: Entity) {
                if let m = e as? ModelEntity, m.model != nil { models.append(m) }
                for child in e.children { visit(child) }
            }
            visit(clone)
            // Set sentinel non-facial weights; the driver must never zero them.
            var sentinels: [String: Float] = [:]
            for model in models {
                guard let mesh = model.model?.mesh else { continue }
                var component = model.components[BlendShapeWeightsComponent.self]
                    ?? BlendShapeWeightsComponent(weightsMapping: BlendShapeWeightsMapping(meshResource: mesh))
                let ids = component.weightSet.map(\.id)
                for id in ids {
                    guard var data = component.weightSet[id] else { continue }
                    for (i, name) in data.weightNames.enumerated() where FacialShapeNames.semanticName(name) == nil {
                        data.weights[i] = 0.37
                        sentinels[model.name + "/" + id + "/" + name] = 0.37
                    }
                    component.weightSet.set(data)
                }
                model.components.set(component)
            }
            driver.apply(["viseme_a": 0.75, "expr_blink": 0.9, "expr_smile": 0.4])
            var vowelSets = 0, blinkSets = 0, testedSets = 0, checkedSentinels = 0
            for model in models {
                guard let component = model.components[BlendShapeWeightsComponent.self] else { continue }
                for data in component.weightSet {
                    var tested = false, vowel = false, blink = false
                    for (i, name) in data.weightNames.enumerated() {
                        if let semantic = FacialShapeNames.semanticName(name) {
                            let expected: Float = ["viseme_a": 0.75, "expr_blink": 0.9, "expr_smile": 0.4][semantic] ?? 0
                            precondition(abs(data.weights[i] - expected) < 0.001, "Unsynchronized \(name)")
                            tested = true; vowel = vowel || semantic == "viseme_a"; blink = blink || semantic == "expr_blink"
                        } else if let expected = sentinels[model.name + "/" + data.id + "/" + name] {
                            precondition(abs(data.weights[i] - expected) < 0.001); checkedSentinels += 1
                        }
                    }
                    testedSets += tested ? 1 : 0; vowelSets += vowel ? 1 : 0; blinkSets += blink ? 1 : 0
                }
            }
            precondition(vowelSets >= 1 && blinkSets >= 1 && testedSets == driver.bindingCount)
            // Do not fabricate or animate a facial weight in a body clip.
            driver.apply(["viseme_a": .nan, "expr_blink": 5])
            for model in models {
                guard let c = model.components[BlendShapeWeightsComponent.self] else { continue }
                for data in c.weightSet {
                    for (i, name) in data.weightNames.enumerated() {
                        if FacialShapeNames.semanticName(name) == "viseme_a" { precondition(data.weights[i] == 0) }
                        if FacialShapeNames.semanticName(name) == "expr_blink" { precondition(data.weights[i] == 1) }
                    }
                }
            }
            guard let animation = clone.availableAnimations.first else { fatalError("Missing animation") }
            let playback = clone.playAnimation(animation)
            playback.pause(); precondition(playback.duration > 0); playback.time = playback.duration * 0.5
            // Fresh clone gets its own components; no live weights bleed into cache templates.
            let fresh = entity.clone(recursive: true)
            let freshDriver = FacialBlendShapeDriver(root: fresh, assetName: prefix + "_" + clip)
            precondition(freshDriver.bindingCount == driver.bindingCount)
            func verifyFresh(_ e: Entity) {
                if let m = e as? ModelEntity, let c = m.components[BlendShapeWeightsComponent.self] {
                    for data in c.weightSet {
                        for (i, name) in data.weightNames.enumerated() where FacialShapeNames.semanticName(name) != nil {
                            precondition(data.weights[i] == 0, "Weights leaked into a cached template")
                        }
                    }
                }
                for child in e.children { verifyFresh(child) }
            }
            verifyFresh(fresh)
            print("PASS \(prefix)_\(clip): sets=\(testedSets), oral=\(vowelSets), blink=\(blinkSets), protected=\(checkedSentinels), duration=\(playback.duration)")
        }
    }
}
