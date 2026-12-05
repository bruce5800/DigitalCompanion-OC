import Foundation

/// Presentation only: both models share the same persona, history and API action IDs.
enum CharacterAppearance: String, CaseIterable {
    case original
    case chibi

    static let preferenceKey = "shenmei.modelAppearance.v1"
    static let supportedPersonaIDs: Set<String> = ["shenmei", "kemei", "xiaochai", "jinmei"]

    static func preferenceKey(for personaID: String) -> String {
        "\(personaID).modelAppearance.v1"
    }

    func resourceName(for logicalAnimation: String, personaID: String = "shenmei") -> String {
        let prefix = personaID + "_"
        guard self == .chibi, Self.supportedPersonaIDs.contains(personaID),
              logicalAnimation.hasPrefix(prefix) else {
            return logicalAnimation
        }
        return personaID + "q_" + logicalAnimation.dropFirst(prefix.count)
    }
}

/// Compatibility for existing preferences/tests; routing is now per persona.
typealias ShenmeiAppearance = CharacterAppearance
