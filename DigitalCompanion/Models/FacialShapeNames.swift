import Foundation

/// Select the face rather than an accessory when RealityKit merges skinned meshes.
enum FacialShapeNames {
    static func score(_ names: [String]) -> Int {
        names.reduce(0) { score, name in
            let leaf = name.split(whereSeparator: { $0 == "/" || $0 == "." }).last.map(String.init) ?? name
            if leaf.hasPrefix("viseme_") { return score + 10 }
            if leaf.hasPrefix("expr_") || ["あ", "い", "う", "え", "お"].contains(leaf) {
                return score + 1
            }
            return score
        }
    }
}
