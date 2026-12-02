import Foundation

@main
struct VerifyShenmeiAppearance {
    static func main() {
        let clips = ["idle", "happy", "head_nod_yes", "look_around", "sad_idle",
                     "shaking_head_no", "sitting_idle", "talking", "thankful",
                     "thinking", "walking", "waving"]
        for clip in clips {
            let logical = "shenmei_\(clip)"
            precondition(ShenmeiAppearance.original.resourceName(for: logical) == logical)
            precondition(ShenmeiAppearance.chibi.resourceName(for: logical) == "shenmeiq_\(clip)")
        }
        for name in ["", "kemei_idle", "xiaochai_talking", "oc_idle", "custom_f_idle", "shenmeiq_idle", "shenmeiish_idle"] {
            for appearance in ShenmeiAppearance.allCases {
                precondition(appearance.resourceName(for: name) == name)
            }
        }
        precondition(ShenmeiAppearance(rawValue: "unexpected") == nil)
        // Variant changes never rewrite logical API action names or persona IDs.
        let logicalWalking = "shenmei_walking"
        precondition(ShenmeiAppearance.chibi.resourceName(for: logicalWalking) == "shenmeiq_walking")
        precondition(ShenmeiAppearance.original.resourceName(for: logicalWalking) == logicalWalking)
        precondition(FacialShapeNames.score(["TiePen", "custom_outfit"]) == 0)
        let face = ["mesh.face/viseme_a", "mesh.face/viseme_i", "mesh.face/expr_blink"]
        precondition(FacialShapeNames.score(face) == 21)
        precondition(FacialShapeNames.score(["あ", "い", "う", "え", "お"]) == 5)
        precondition(FacialShapeNames.score(face) > FacialShapeNames.score(["TiePen"]))
        print("PASS: 12 action routes, both variants, unrelated characters, idempotent resolution")
        print("PASS: facial weight-set selection ignores accessory morphs and supports legacy vowels")
    }
}
