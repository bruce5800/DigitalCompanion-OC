import Foundation
import RealityKit

/// Drive every facial weight set, including oral/lash submeshes after USD flattening.
/// Never overwrite garment correctives or accessory morphs with facial values.
@MainActor
final class FacialBlendShapeDriver {
    private struct Binding {
        weak var entity: ModelEntity?
        let dataID: String
        let indices: [(Int, String)]
    }

    private var bindings: [Binding] = []
    var bindingCount: Int { bindings.count }

    private let disabledSemantics: Set<String>
    private let assetName: String

    init(root: Entity, assetName: String = "") {
        self.assetName = assetName
        disabledSemantics = FacialShapeNames.disabledSemantics(for: assetName)
        func visit(_ entity: Entity) {
            if let model = entity as? ModelEntity, let mesh = model.model?.mesh {
                // USD loading can install a component containing only one of the
                // mesh's weight sets. Always enumerate the complete mesh mapping.
                let previous = model.components[BlendShapeWeightsComponent.self]
                var component = BlendShapeWeightsComponent(
                    weightsMapping: BlendShapeWeightsMapping(meshResource: mesh))
                for id in component.weightSet.map(\.id) {
                    if let old = previous?.weightSet[id],
                       let fresh = component.weightSet[id], old.weightNames == fresh.weightNames {
                        component.weightSet.set(old)
                    }
                }
                var found = false
                for data in component.weightSet {
                    let indices = data.weightNames.enumerated().compactMap { index, name -> (Int, String)? in
                        FacialShapeNames.semanticName(name).map { (index, $0) }
                    }
                    if !indices.isEmpty {
                        bindings.append(Binding(entity: model, dataID: data.id, indices: indices))
                        found = true
                    }
                }
                if found { model.components.set(component) }
            }
            for child in entity.children { visit(child) }
        }
        visit(root)
    }

    func apply(_ weights: [String: Float]) {
        let weights = FacialShapeNames.runtimeWeights(weights, assetName: assetName)
        for binding in bindings {
            guard let entity = binding.entity,
                  var component = entity.components[BlendShapeWeightsComponent.self],
                  var data = component.weightSet[binding.dataID] else { continue }
            for (index, semantic) in binding.indices where index < data.weights.count {
                let value = disabledSemantics.contains(semantic) ? 0 : (weights[semantic] ?? 0)
                data.weights[index] = value.isFinite ? min(1, max(0, value)) : 0
            }
            component.weightSet.set(data)
            entity.components.set(component)
        }
    }
}
