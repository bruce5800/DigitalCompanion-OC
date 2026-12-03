import Foundation

/// Select the face rather than an accessory when RealityKit merges skinned meshes.
enum FacialShapeNames {
    /// Stable XiaochaiQ ships without the unapproved eyelid deformation.
    static func disabledSemantics(for assetName: String) -> Set<String> {
        assetName.hasPrefix("xiaochaiq_") ? ["expr_blink", "expr_wink", "expr_wink_r"] : []
    }

    static func semanticName(_ name: String) -> String? {
        let leaf = name.split(whereSeparator: { $0 == "/" || $0 == "." }).last.map(String.init) ?? name
        let aliases = ["あ": "viseme_a", "い": "viseme_i", "う": "viseme_u", "え": "viseme_e", "お": "viseme_o"]
        if let alias = aliases[leaf] { return alias }
        let supported: Set<String> = ["viseme_a", "viseme_i", "viseme_u", "viseme_e", "viseme_o",
            "expr_smile", "expr_laugh", "expr_sad", "expr_angry", "expr_surprised",
            "expr_blink", "expr_wink", "expr_wink_r"]
        return supported.contains(leaf) ? leaf : nil
    }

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
