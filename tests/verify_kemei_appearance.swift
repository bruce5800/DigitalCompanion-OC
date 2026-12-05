import Foundation
@main struct VerifyKemeiAppearance {
    static func main() {
        let clips = ["idle", "happy", "head_nod_yes", "look_around", "sad_idle", "shaking_head_no",
                     "sitting_idle", "talking", "thankful", "thinking", "walking", "waving"]
        for persona in ["shenmei", "kemei", "xiaochai", "jinmei"] {
            for clip in clips {
                let logical = persona + "_" + clip
                precondition(CharacterAppearance.chibi.resourceName(for: logical, personaID: persona) == persona + "q_" + clip)
                precondition(CharacterAppearance.original.resourceName(for: logical, personaID: persona) == logical)
            }
        }
        for logical in ["xiaochai_idle", "custom_f_idle", "kemeiq_idle", "kemeiish_idle", ""] {
            precondition(CharacterAppearance.chibi.resourceName(for: logical, personaID: "kemei") == logical)
        }
        precondition(CharacterAppearance.chibi.resourceName(for: "kemei_idle", personaID: "shenmei") == "kemei_idle")
        precondition(CharacterAppearance.chibi.resourceName(for: "xiaochai_idle", personaID: "xiaochai") == "xiaochaiq_idle")
        precondition(CharacterAppearance.preferenceKey(for: "shenmei") == ShenmeiAppearance.preferenceKey)
        precondition(CharacterAppearance.preferenceKey(for: "kemei") != ShenmeiAppearance.preferenceKey)
        precondition(FacialShapeNames.semanticName("a.b/viseme_a") == "viseme_a")
        precondition(FacialShapeNames.semanticName("face/あ") == "viseme_a")
        for name in ["corrective_seated_skirt", "TiePen", "expr_outfit", "viseme_unknown"] {
            precondition(FacialShapeNames.semanticName(name) == nil)
        }
        precondition(FacialShapeNames.disabledSemantics(for: "xiaochaiq_idle") == ["expr_blink", "expr_wink", "expr_wink_r"])
        for name in ["xiaochai_idle", "kemeiq_idle", "shenmeiq_idle"] {
            precondition(FacialShapeNames.disabledSemantics(for: name).isEmpty)
        }
        for prefix in ["jinmei_", "jinmeiq_"] {
            let w = FacialShapeNames.runtimeWeights(["viseme_a": 1, "viseme_e": 1,
                "expr_blink": 0.7, "expr_wink": 1, "expr_wink_r": .nan], assetName: prefix + "idle")
            precondition(abs(w["viseme_a"]! - 0.5) < 0.0001)
            precondition(abs(w["viseme_e"]! - 0.5) < 0.0001)
            precondition(abs(w["expr_wink"]! - 0.3) < 0.0001)
            precondition(w["expr_wink_r"]! == 0)
        }
        print("PASS: per-persona original/chibi routes, unchanged API IDs, separate preferences, safe facial semantics")
    }
}
