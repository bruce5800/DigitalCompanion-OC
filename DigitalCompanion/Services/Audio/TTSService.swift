//
//  TTSService.swift
//  DigitalCompanion
//
//  Created by 李卓伦 on 2026/4/12.
//

import AVFoundation
import CompanionCore

/// TTS 引擎类型
enum TTSEngine: String, CaseIterable, Identifiable, Codable {
    case apple
    case fishAudio

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .apple: return "Apple 内置"
        case .fishAudio: return "Fish Audio"
        }
    }
}

/// Apple TTS 的角色音色配置：指定音色(空 = 运行时自动挑最佳) + 音高 + 语速 +
/// 自动挑选时的性别偏好。三个原创角色靠"性别 + pitch + rate"保证可辨，
/// 即使设备只装了 compact 音色也能区分开。
struct AppleVoiceProfile {
    var voiceIdentifier: String? = nil
    var pitch: Float = 1.0
    var rate: Float = AVSpeechUtteranceDefaultSpeechRate
    var preferredGender: AVSpeechSynthesisVoiceGender = .unspecified

    /// 角色预设（克姐沉稳女声 / 深哥温暖男声 / 小欧跳脱男声）。
    /// 具体音色运行时按"最高质量可用"挑，这里只定方向。
    /// 捏人角色可选的声线预设(名称即持久化 key,存 persona.appleVoicePreset)
    static let customChoices: [(id: String, name: String, profile: AppleVoiceProfile)] = [
        ("f_sweet",  "甜美女声", AppleVoiceProfile(pitch: 1.06, rate: AVSpeechUtteranceDefaultSpeechRate * 1.00, preferredGender: .female)),
        ("f_gentle", "温柔女声", AppleVoiceProfile(pitch: 0.97, rate: AVSpeechUtteranceDefaultSpeechRate * 0.94, preferredGender: .female)),
        ("f_lively", "元气女声", AppleVoiceProfile(pitch: 1.10, rate: AVSpeechUtteranceDefaultSpeechRate * 1.06, preferredGender: .female)),
        ("m_deep",   "沉稳男声", AppleVoiceProfile(pitch: 0.88, rate: AVSpeechUtteranceDefaultSpeechRate * 0.93, preferredGender: .male)),
        ("m_warm",   "温暖男声", AppleVoiceProfile(pitch: 0.95, rate: AVSpeechUtteranceDefaultSpeechRate * 0.96, preferredGender: .male)),
        ("m_clear",  "清朗男声", AppleVoiceProfile(pitch: 1.00, rate: AVSpeechUtteranceDefaultSpeechRate * 1.02, preferredGender: .male)),
    ]

    /// 按预设名取 profile(persona.appleVoicePreset → profile);未知名返回 nil
    static func preset(named name: String) -> AppleVoiceProfile? {
        customChoices.first { $0.id == name }?.profile
    }

    static func resolved(for persona: CharacterPersona) -> AppleVoiceProfile {
        switch persona.id {
        case "shenmei":
            return chineseFemale(pitch: 1.07, speed: 1.00)
        case "kemei":
            return chineseFemale(pitch: 0.97, speed: 0.90)
        case "xiaochai":
            return chineseFemale(pitch: 1.015, speed: 0.94)
        case "jinmei":
            return chineseFemale(pitch: 1.03, speed: 1.00)
        default:
            if let name = persona.appleVoicePreset, let profile = preset(named: name) {
                return profile
            }
            return preset(forPersonaID: persona.id)
        }
    }

    private static func chineseFemale(pitch: Float, speed: Float) -> AppleVoiceProfile {
        AppleVoiceProfile(pitch: pitch, rate: AVSpeechUtteranceDefaultSpeechRate * speed,
                          preferredGender: .female)
    }

    private static func preset(forPersonaID id: String) -> AppleVoiceProfile {
        switch id {
        case "oc":  // 克姐 — 知性姐姐：女声，沉稳、略慢
            return AppleVoiceProfile(pitch: 0.97,
                                     rate: AVSpeechUtteranceDefaultSpeechRate * 0.96,
                                     preferredGender: .female)
        case "sg":  // 深哥 — 温暖：男声，低沉、平稳
            return AppleVoiceProfile(pitch: 0.90,
                                     rate: AVSpeechUtteranceDefaultSpeechRate * 0.95,
                                     preferredGender: .male)
        case "xo":  // 小欧 — 搞笑：男声，略高、略快、跳脱
            return AppleVoiceProfile(pitch: 1.12,
                                     rate: AVSpeechUtteranceDefaultSpeechRate * 1.08,
                                     preferredGender: .male)
        default:
            return AppleVoiceProfile()
        }
    }
}

/// 文字转语音服务，支持 Apple 内置和 Fish Audio
@MainActor
@Observable
class TTSService: NSObject {

    var isSpeaking = false
    var engine: TTSEngine = .fishAudio

    /// Fish Audio 音色 ID（可在 fish.audio 上查找角色音色）
    var fishAudioReferenceID: String = ""

    /// Apple TTS 角色音色配置（音色 + 音高 + 语速），AppModel 切角色时设置
    var appleVoiceProfile = AppleVoiceProfile()

    /// 口型同步服务（可选注入，由 AppModel 设置）
    weak var lipSyncService: LipSyncService?

    private let synthesizer = AVSpeechSynthesizer()
    private var audioPlayer: AVAudioPlayer?
    @ObservationIgnored private var activeUtteranceID: ObjectIdentifier?
    @ObservationIgnored private var fishRequest: Task<Void, Never>?
    @ObservationIgnored private var requestID = UUID()

    /// 等待本次朗读结束的订阅者；isSpeaking 转 false 时一并唤醒
    private var completionContinuations: [CheckedContinuation<Void, Never>] = []

    override init() {
        super.init()
        synthesizer.delegate = self
    }

    /// 等待当前朗读结束；若当前未在朗读，立即返回
    /// 用于 performance 等"说完话再动作"的编排
    func waitForCompletion() async {
        guard isSpeaking else { return }
        await withCheckedContinuation { continuation in
            completionContinuations.append(continuation)
        }
    }

    /// 内部：朗读结束（无论来源），置位 + 唤醒等待方
    private func finishSpeaking() {
        activeUtteranceID = nil
        guard isSpeaking else {
            // 已是 false，仍然可能有残留等待者（极罕见，防御式处理）
            let pending = completionContinuations
            completionContinuations.removeAll()
            pending.forEach { $0.resume() }
            return
        }
        isSpeaking = false
        lipSyncService?.stop()
        let pending = completionContinuations
        completionContinuations.removeAll()
        pending.forEach { $0.resume() }
    }

    /// 朗读文本
    func speak(_ text: String, language: String = "zh-CN") {
        beginSpeaking(text, language: language, preferApple: false)
    }

    /// Always demonstrate the current character's local voice, even with a Fish key configured.
    func previewAppleVoice(_ text: String) {
        beginSpeaking(text, language: "zh-CN", preferApple: true)
    }

    private func beginSpeaking(_ text: String, language: String, preferApple: Bool) {
        stop()

        // 剥离括号里的动作/神态描写（"剧本注释"），TTS 不读、口型也不按它走
        let spoken = Self.stripStageDirections(text)
        guard !spoken.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }

        isSpeaking = true

        // A missing Fish key is the normal local path, not a request failure.
        guard !preferApple, engine == .fishAudio,
              let key = KeychainService.load(forAccount: KeychainService.fishAudioAPIKeyAccount)?
                .trimmingCharacters(in: .whitespacesAndNewlines), !key.isEmpty else {
            speakWithApple(spoken, language: language)
            return
        }
        let id = requestID
        fishRequest = Task { [weak self] in
            await self?.speakWithFishAudio(spoken, apiKey: key, language: language, requestID: id)
        }
    }

    /// 去掉 LLM 回复里的"剧本注释"——括号/星号包裹的动作神态描写，只保留要开口说的话。
    /// 支持：全角括号（）、半角括号 ()、方括号 []、星号 *…*
    static func stripStageDirections(_ text: String) -> String {
        // 注：贪婪度用 .*? 以防一句里多处括号被一口气吃掉
        let patterns = [
            "（[^）]*）",       // 全角
            "\\([^)]*\\)",    // 半角
            "\\[[^\\]]*\\]",  // 方括号
            "\\*[^\\*]*\\*"   // *...*
        ]
        // Read the display label of Markdown links, not the URL or brackets.
        var cleaned = text.replacingOccurrences(
            of: "\\[([^\\]\\n]+)\\]\\(https?://[^\\s)]+\\)", with: "$1",
            options: .regularExpression)
        for pattern in patterns {
            cleaned = cleaned.replacingOccurrences(
                of: pattern,
                with: "",
                options: .regularExpression
            )
        }
        // 折叠横向空白；保留换行让本地语音处理句间停顿。
        cleaned = cleaned.replacingOccurrences(
            of: "[ \\t\\u3000]+",
            with: " ",
            options: .regularExpression
        )
        return cleaned.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// 停止朗读
    func stop() {
        requestID = UUID()
        fishRequest?.cancel()
        fishRequest = nil
        activeUtteranceID = nil
        synthesizer.stopSpeaking(at: .immediate)
        audioPlayer?.stop()
        audioPlayer = nil
        finishSpeaking()
    }

    // MARK: - Apple TTS

    /// 按"最高质量可用"挑该语言的音色：premium > enhanced > default。
    /// 给了 identifier 就用指定音色；否则按性别偏好过滤后挑质量最高的。
    /// 注：enhanced/premium 音色需用户在系统里下载，没装时只能挑到 compact。
    static func bestVoice(language: String,
                          identifier: String?,
                          gender: AVSpeechSynthesisVoiceGender) -> AVSpeechSynthesisVoice? {
        if let id = identifier, !id.isEmpty,
           let v = AVSpeechSynthesisVoice(identifier: id) {
            return v
        }
        return AVSpeechSynthesisVoice.speechVoices()
            .compactMap { voice -> (voice: AVSpeechSynthesisVoice, score: Int)? in
                guard let locale = AppleSpeechText.localeRank(voice.language, for: language) else { return nil }
                let genderMatch = gender != .unspecified && voice.gender == gender ? 1 : 0
                return (voice, locale * 100 + genderMatch * 10 + voice.quality.rawValue)
            }
            .sorted {
                if $0.score != $1.score { return $0.score > $1.score }
                return $0.voice.identifier < $1.voice.identifier
            }
            .first?.voice
            ?? AVSpeechSynthesisVoice(language: language)
    }

    var localMandarinVoice: AVSpeechSynthesisVoice? {
        Self.bestVoice(language: "zh-CN", identifier: appleVoiceProfile.voiceIdentifier,
                       gender: appleVoiceProfile.preferredGender)
    }

    private func speakWithApple(_ text: String, language: String) {
        let spoken = AppleSpeechText.prepare(text)
        guard spoken.contains(where: { $0.isLetter || $0.isNumber }) else {
            finishSpeaking()
            return
        }
        let profile = appleVoiceProfile
        let utterance = AVSpeechUtterance(string: spoken)
        utterance.voice = Self.bestVoice(language: language,
                                         identifier: profile.voiceIdentifier,
                                         gender: profile.preferredGender)
        utterance.rate = profile.rate
        utterance.pitchMultiplier = profile.pitch
        utterance.volume = 1.0
        activeUtteranceID = ObjectIdentifier(utterance)
        synthesizer.speak(utterance)
    }

    // MARK: - Fish Audio TTS

    private func speakWithFishAudio(_ text: String, apiKey: String, language: String,
                                    requestID id: UUID) async {
        guard requestID == id, !Task.isCancelled else { return }
        defer { if requestID == id { fishRequest = nil } }
        do {
            let audioData = try await requestFishAudio(text: text, apiKey: apiKey)
            guard requestID == id, !Task.isCancelled else { return }
            lipSyncService?.setTextSchedule(text, totalDuration: nil)
            try playAudioData(audioData)
        } catch {
            guard requestID == id, !Task.isCancelled else { return }
            print("⚠️ Fish Audio 朗读失败，使用 Apple 内置语音")
            speakWithApple(text, language: language)
        }
    }

    private func requestFishAudio(text: String, apiKey: String) async throws -> Data {
        let url = URL(string: "https://api.fish.audio/v1/tts")!

        var body: [String: Any] = [
            "text": text,
            "format": "mp3",
            "model": "s2-pro"
        ]

        // 如果设置了音色 ID，使用指定音色
        if !fishAudioReferenceID.isEmpty {
            body["reference_id"] = fishAudioReferenceID
        }

        let jsonData = try JSONSerialization.data(withJSONObject: body)

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("Bearer \(apiKey)", forHTTPHeaderField: "Authorization")
        request.httpBody = jsonData
        request.timeoutInterval = 30

        let (data, response) = try await URLSession.shared.data(for: request)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw TTSError.invalidResponse
        }

        guard httpResponse.statusCode == 200 else {
            let errorBody = String(data: data, encoding: .utf8) ?? "Unknown error"
            throw TTSError.apiError(statusCode: httpResponse.statusCode, message: errorBody)
        }

        return data
    }

    private func playAudioData(_ data: Data) throws {
        let player = try AVAudioPlayer(data: data)
        player.delegate = self
        audioPlayer = player
        guard player.play() else {
            audioPlayer = nil
            throw TTSError.playbackFailed
        }
        // print("🔊 Fish Audio 开始播放（\(data.count) 字节），启动振幅驱动口型")
        // Fish Audio 模式：用真实音频振幅驱动口型
        lipSyncService?.startMetering(player: player)
    }
}

// MARK: - AVSpeechSynthesizerDelegate

extension TTSService: AVSpeechSynthesizerDelegate {
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        let text = utterance.speechString
        Task { @MainActor in
            guard self.activeUtteranceID == id else { return }
            self.lipSyncService?.startAppleSpeech(text: text)
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer,
                                      willSpeakRangeOfSpeechString range: NSRange,
                                      utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        let text = utterance.speechString
        guard let slice = Range(range, in: text) else { return }
        let segment = String(text[slice])
        Task { @MainActor in
            guard self.activeUtteranceID == id else { return }
            self.lipSyncService?.syncAppleSpeechRange(segment)
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor in
            guard self.activeUtteranceID == id else { return }
            self.finishSpeaking()
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        speechSynthesizer(synthesizer, didFinish: utterance)
    }
}

// MARK: - AVAudioPlayerDelegate

extension TTSService: AVAudioPlayerDelegate {
    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        let id = ObjectIdentifier(player)
        Task { @MainActor in
            guard self.audioPlayer.map(ObjectIdentifier.init) == id else { return }
            self.audioPlayer = nil
            self.finishSpeaking()
        }
    }

    nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: (any Error)?) {
        audioPlayerDidFinishPlaying(player, successfully: false)
    }
}

// MARK: - Error

enum TTSError: LocalizedError {
    case invalidResponse
    case playbackFailed
    case apiError(statusCode: Int, message: String)

    var errorDescription: String? {
        switch self {
        case .invalidResponse: return "TTS 服务无响应"
        case .playbackFailed: return "无法播放语音"
        case .apiError(let code, let msg): return "TTS 错误 (\(code)): \(msg)"
        }
    }
}
