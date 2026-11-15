import Foundation

/// Apple TTS-specific cleanup. Keep visible dialogue unchanged and let
/// the synthesizer use punctuation for prosody instead of flattening lines.
enum AppleSpeechText {
    static func prepare(_ text: String) -> String {
        var spoken = text
        // Remove fenced blocks and markup, but retain the words in links
        // and emphasis. Stage directions have already been stripped by TTS.
        let replacements = [
            ("(?s)```.*?```", ""),
            ("(?m)^[ \\t]*(?:#{1,6}[ \\t]+|[-•>][ \\t]+|\\d+[.)、][ \\t]+)", ""),
            ("[`*_]", ""),
            ("[ \\t\\u3000]+", " "),
        ]
        for (pattern, value) in replacements {
            spoken = spoken.replacingOccurrences(of: pattern, with: value, options: .regularExpression)
        }

        let lines = spoken.components(separatedBy: .newlines)
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
        return lines.enumerated().map { index, line in
            guard index < lines.count - 1,
                  let last = line.last(where: { !"」』”’\"".contains($0) }),
                  !"。！？；，、：…!?;,:.".contains(last) else { return line }
            // Avoid a mid-word pause on wrapped Latin prose; for Mandarin
            // dialogue, a newline is usually a sentence or item boundary.
            return line.unicodeScalars.contains { (0x3400...0x9FFF).contains($0.value) }
                ? line + "。" : line
        }.joined(separator: " ")
    }

    /// Match regional aliases of Mandarin without automatically choosing
    /// Cantonese (zh-HK/yue) for a zh-CN request.
    static func localeRank(_ candidate: String, for requested: String) -> Int? {
        func parts(_ tag: String) -> [String] {
            tag.lowercased().replacingOccurrences(of: "_", with: "-").split(separator: "-").map(String.init)
        }
        let voice = parts(candidate)
        let target = parts(requested)
        if voice == target { return 3 }
        guard let language = target.first, let spoken = voice.first else { return nil }
        if ["zh", "cmn"].contains(language), !target.contains("hk"), !target.contains("mo") {
            guard ["zh", "cmn"].contains(spoken), !voice.contains("hk"), !voice.contains("mo") else { return nil }
            if target.contains("cn") || target.contains("hans") {
                return voice.contains("cn") || voice.contains("hans") ? 2 : 1
            }
            if target.contains("tw") || target.contains("hant") {
                return voice.contains("tw") || voice.contains("hant") ? 2 : 1
            }
            return 1
        }
        return spoken == language ? 1 : nil
    }
}
