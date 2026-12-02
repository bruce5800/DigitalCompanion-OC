import Foundation
import RealityKit

/// Compile with Models/ShenmeiAppearance.swift and Models/FacialShapeNames.swift.
/// Pass the shenmeiq directory from the *built App bundle* to cover copied resources.
@main
struct VerifyChibiAssets {
    @MainActor
    static func main() async {
        guard CommandLine.arguments.count == 2 else { exit(2) }
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let clips = ["idle", "happy", "head_nod_yes", "look_around", "sad_idle",
                     "shaking_head_no", "sitting_idle", "talking", "thankful",
                     "thinking", "walking", "waving"]
        var failed = false
        for clip in clips {
            do {
                let resource = ShenmeiAppearance.chibi.resourceName(for: "shenmei_" + clip)
                let entity = try await Entity(contentsOf: root.appendingPathComponent(resource + ".usdc"))
                var models: [ModelEntity] = []
                func walk(_ e: Entity) {
                    if let model = e as? ModelEntity, model.model != nil { models.append(model) }
                    for child in e.children { walk(child) }
                }
                walk(entity)
                var testedFace = false
                var totalShapes = 0
                for model in models {
                    guard let mesh = model.model?.mesh else { continue }
                    let mapping = BlendShapeWeightsMapping(meshResource: mesh)
                    model.components.set(BlendShapeWeightsComponent(weightsMapping: mapping))
                    guard var comp = model.components[BlendShapeWeightsComponent.self] else { continue }
                    totalShapes += comp.weightSet.reduce(0) { $0 + $1.weightNames.count }
                    guard var face = comp.weightSet.max(by: {
                        FacialShapeNames.score($0.weightNames) < FacialShapeNames.score($1.weightNames)
                    }), FacialShapeNames.score(face.weightNames) > 0 else { continue }
                    func hasName(_ actual: String, _ expected: String) -> Bool {
                        actual == expected || actual.hasSuffix("/" + expected) || actual.hasSuffix("." + expected)
                    }
                    for vowel in ["a", "i", "u", "e", "o"] {
                        precondition(face.weightNames.contains { hasName($0, "viseme_" + vowel) })
                    }
                    guard let mouth = face.weightNames.firstIndex(where: { hasName($0, "viseme_a") }),
                          let blink = face.weightNames.firstIndex(where: { hasName($0, "expr_blink") }) else {
                        throw NSError(domain: "MissingFaceShapes", code: 1)
                    }
                    face.weights[mouth] = 0.8
                    face.weights[blink] = 0.9
                    comp.weightSet.set(face)
                    model.components.set(comp)
                    let written = model.components[BlendShapeWeightsComponent.self]!.weightSet[face.id]!
                    precondition(abs(written.weights[mouth] - 0.8) < 0.001)
                    precondition(abs(written.weights[blink] - 0.9) < 0.001)
                    // Accessories must not be selected or changed by mouth/blink writes.
                    for entry in comp.weightSet where entry.id != face.id {
                        for i in entry.weightNames.indices where hasName(entry.weightNames[i], "TiePen") {
                            precondition(entry.weights[i] == 0)
                        }
                    }
                    testedFace = true
                }
                precondition(testedFace && totalShapes == 17)
                guard let animation = entity.availableAnimations.first else {
                    throw NSError(domain: "MissingAnimation", code: 1)
                }
                let playback = entity.playAnimation(animation)
                playback.pause()
                precondition(playback.duration > 0)
                playback.time = playback.duration * 0.5
                print("PASS \(resource): models=\(models.count) morphs=\(totalShapes) duration=\(playback.duration) face+visemes+blink+seek")
            } catch {
                failed = true
                print("FAIL \(clip): \(error)")
            }
        }
        if failed { exit(1) }
    }
}
