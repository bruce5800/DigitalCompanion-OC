import Foundation

/// Presentation only: both models share the same persona, history and API action IDs.
enum ShenmeiAppearance: String, CaseIterable {
    case original
    case chibi

    static let preferenceKey = "shenmei.modelAppearance.v1"

    func resourceName(for logicalAnimation: String) -> String {
        guard self == .chibi, logicalAnimation.hasPrefix("shenmei_") else {
            return logicalAnimation
        }
        return "shenmeiq_" + logicalAnimation.dropFirst("shenmei_".count)
    }
}
