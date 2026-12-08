//
//  APIKeySetupView.swift
//  DigitalCompanion
//
//  Created by 李卓伦 on 2026/4/12.
//

import SwiftUI
import AVFoundation
import CompanionCore

/// API Key 设置界面，支持 Claude、自定义接口、DeepSeek、Gemini 和 Fish Audio
struct APIKeySetupView: View {

    @Environment(AppModel.self) private var appModel
    @Environment(\.dismiss) private var dismiss
    @AppStorage("uiLanguage") private var uiLanguage = "system"

    @State private var claudeKey: String = ""
    @State private var openAIKey: String = ""
    @State private var customName = ""
    @State private var customAddress = ""
    @State private var customModel = ""
    @State private var testing = false
    @State private var testResult: String?
    @State private var deepSeekKey: String = ""
    @State private var testingClaude = false
    @State private var claudeTestResult: String?
    @State private var testingDeepSeek = false
    @State private var deepSeekTestResult: String?
    @State private var geminiKey = ""
    @State private var geminiModel = GeminiAPIConfiguration.defaultModel
    @State private var testingGemini = false
    @State private var geminiTestResult: String?
    @State private var fishAudioKey: String = ""
    @State private var fishAudioReferenceID: String = ""
    @State private var selectedProvider: LLMProvider = .claude
    @State private var selectedTTSEngine: TTSEngine = .fishAudio

    var body: some View {
        NavigationStack {
            Form {
                Section("语言") {
                    Picker("应用语言", selection: $uiLanguage) {
                        Text("跟随系统").tag("system")
                        Text("简体中文").tag("zh-Hans")
                        Text("English").tag("en")
                    }
                }
                Section {
                    Toggle("显示旧版角色", isOn: Binding(
                        get: { appModel.characterPreferences.showsLegacyCharacters },
                        set: { appModel.characterPreferences.setShowsLegacyCharacters($0) }
                    ))
                } header: {
                    Text("备选角色")
                } footer: {
                    Text("显示克姐、深哥和小欧。使用同一 Apple 账户时，此设置通过 iCloud 同步。")
                }
                // MARK: - LLM 设置
                Section("LLM 服务选择") {
                    Picker("默认服务", selection: $selectedProvider) {
                        ForEach(LLMProvider.allCases) { provider in
                            Text(provider == .openAI ? customProviderLabel : provider.displayName).tag(provider)
                        }
                    }
                    .pickerStyle(.segmented)
                }

                Section {
                    SecureField("sk-ant-...", text: $claudeKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                    Button(testingClaude ? "正在测试…" : "测试连接") {
                        Task { await testProviderConnection(.claude) }
                    }
                    .disabled(testingClaude || claudeKey.isEmpty)
                } header: {
                    Text("Claude API Key")
                } footer: {
                    VStack(alignment: .leading) {
                        Text("从 console.anthropic.com 获取")
                        if let claudeTestResult { Text(claudeTestResult) }
                    }
                    .foregroundStyle(.secondary)
                }

                Section {
                    SecureField("sk-...", text: $deepSeekKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                    Button(testingDeepSeek ? "正在测试…" : "测试连接") {
                        Task { await testProviderConnection(.deepSeek) }
                    }
                    .disabled(testingDeepSeek || deepSeekKey.isEmpty)
                } header: {
                    Text("DeepSeek API Key")
                } footer: {
                    VStack(alignment: .leading) {
                        Text("从 platform.deepseek.com 获取")
                        if let deepSeekTestResult { Text(deepSeekTestResult) }
                    }
                    .foregroundStyle(.secondary)
                }

                Section {
                    TextField("模型名称", text: $geminiModel)
                        .autocorrectionDisabled()
                    SecureField("API Key", text: $geminiKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                    Button(testingGemini ? "正在测试…" : "测试 Gemini 连接") {
                        Task { await testGeminiConnection() }
                    }
                    .disabled(testingGemini || !hasGeminiKey || geminiModel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                } header: {
                    Text("Gemini")
                } footer: {
                    VStack(alignment: .leading) {
                        Text("从 Google AI Studio 获取 API Key。")
                        if let geminiTestResult { Text(geminiTestResult) }
                    }
                    .foregroundStyle(.secondary)
                }

                Section {
                    TextField("名称（如 DeepSeek）", text: $customName)
                    TextField("API 地址（HTTPS）", text: $customAddress)
                        .autocorrectionDisabled()
                    TextField("模型名称", text: $customModel)
                        .autocorrectionDisabled()
                    SecureField("API Key", text: $openAIKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                    Button(testing ? "正在测试…" : "测试连接") {
                        Task { await testConnection() }
                    }
                    .disabled(testing || !customConfiguration.isValid || !hasCustomKey)
                } header: {
                    Text("自定义 Provider")
                } footer: {
                    VStack(alignment: .leading) {
                        Text("需为 OpenAI 兼容格式服务（chat/completions 接口）。")
                        if let testResult { Text(testResult) }
                    }
                    .foregroundStyle(.secondary)
                }

                // MARK: - TTS 设置
                Section("TTS 语音引擎") {
                    Picker("语音引擎", selection: $selectedTTSEngine) {
                        ForEach(TTSEngine.allCases) { engine in
                            Text(engine.displayName).tag(engine)
                        }
                    }
                    .pickerStyle(.segmented)
                }

                Section {
                    if let voice = appModel.ttsService.localMandarinVoice {
                        LabeledContent("本地普通话音色") {
                            VStack(alignment: .trailing) {
                                Text(voice.name)
                                switch voice.quality {
                                case .premium: Text("优质").foregroundStyle(.secondary)
                                case .enhanced: Text("增强").foregroundStyle(.secondary)
                                default: Text("标准").foregroundStyle(.secondary)
                                }
                            }
                        }
                    }
                    Button {
                        if appModel.ttsService.isSpeaking {
                            appModel.ttsService.stop()
                        } else {
                            appModel.ttsService.previewAppleVoice(applePreviewLine)
                        }
                    } label: {
                        if appModel.ttsService.isSpeaking {
                            Label("停止朗读", systemImage: "stop.fill")
                        } else {
                            Label("试听当前角色", systemImage: "speaker.wave.2")
                        }
                    }
                } header: {
                    Text("Apple 本地语音")
                } footer: {
                    Text("未配置 Fish Audio 时使用本地语音。可在头显的辅助功能设置中下载增强语音。")
                }

                if selectedTTSEngine == .fishAudio {
                    Section {
                        SecureField("API Key", text: $fishAudioKey)
                            .textContentType(.password)
                            .autocorrectionDisabled()
                        TextField("音色 ID（可选）", text: $fishAudioReferenceID)
                            .autocorrectionDisabled()
                    } header: {
                        Text("Fish Audio 设置")
                    } footer: {
                        VStack(alignment: .leading) {
                            Text("从 fish.audio 获取 API Key；音色 ID 可在 fish.audio 搜索角色音色后复制。")
                        }
                        .foregroundStyle(.secondary)
                    }
                }

                Section {
                    Button("保存") {
                        saveAll()
                    }
                    .frame(maxWidth: .infinity)
                    .disabled(!canSave)
                }

                Section("关于") {
                    Link("隐私政策", destination: URL(string: "https://bruce5800.github.io/DigitalCompanion-OC/privacy.html")!)
                    Link("帮助与支持", destination: URL(string: "https://bruce5800.github.io/DigitalCompanion-OC/")!)
                }
            }
            .navigationTitle("API 设置")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("关闭") { dismiss() }
                }
            }
            .onAppear {
                loadExistingKeys()
            }
        }
    }

    private var applePreviewLine: String {
        switch appModel.currentPersona?.id {
        case "shenmei": return "嗨，我是深妹！要不要交换一件今天的小事？"
        case "kemei": return "你好，我是克妹。别着急，我们慢慢聊。"
        case "xiaochai": return "我是小柴。想说就说吧……我听着呢。"
        case "jinmei": return "你好，我是金妹。今天想聊点什么？"
        default: return "你好。想聊聊今天过得怎么样吗？"
        }
    }

    private var canSave: Bool {
        let llmAccount = selectedProvider.keychainAccount
        let llmKey: String
        switch selectedProvider {
        case .claude: llmKey = claudeKey
        case .openAI: llmKey = openAIKey
        case .deepSeek: llmKey = deepSeekKey
        case .gemini: llmKey = geminiKey
        }
        let llmReady = (!llmKey.isEmpty && !llmKey.hasPrefix("••••"))
            || KeychainService.load(forAccount: llmAccount) != nil

        // Fish Audio Key 不是必须的（会 fallback 到 Apple TTS）
        return llmReady
            && (selectedProvider != .openAI || customConfiguration.isValid)
            && (selectedProvider != .gemini || !geminiModel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
    }

    private var customConfiguration: CustomProviderConfiguration {
        CustomProviderConfiguration(name: customName, apiAddress: customAddress, model: customModel)
    }

    private var customProviderLabel: String {
        let name = customName.trimmingCharacters(in: .whitespacesAndNewlines)
        return name.isEmpty || name == "OpenAI" ? "自定义接口" : name
    }

    private var hasCustomKey: Bool {
        !openAIKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    private var hasGeminiKey: Bool {
        !geminiKey.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    private func loadExistingKeys() {
        let configuration = CustomProviderConfiguration.load()
        customName = configuration.name
        customAddress = configuration.apiAddress
        customModel = configuration.model
        geminiModel = GeminiAPIConfiguration.loadModel()
        if KeychainService.load(forAccount: KeychainService.claudeAPIKeyAccount) != nil {
            claudeKey = "••••••••已设置"
        }
        if KeychainService.load(forAccount: KeychainService.openAIAPIKeyAccount) != nil {
            openAIKey = "••••••••已设置"
        }
        if KeychainService.load(forAccount: KeychainService.deepSeekAPIKeyAccount) != nil {
            deepSeekKey = "••••••••已设置"
        }
        if KeychainService.load(forAccount: KeychainService.geminiAPIKeyAccount) != nil {
            geminiKey = "••••••••已设置"
        }
        if KeychainService.load(forAccount: KeychainService.fishAudioAPIKeyAccount) != nil {
            fishAudioKey = "••••••••已设置"
        }
        fishAudioReferenceID = appModel.ttsService.fishAudioReferenceID
        selectedProvider = appModel.selectedProvider
        selectedTTSEngine = appModel.ttsService.engine
    }

    private func saveAll() {
        // 保存 LLM Keys
        if customConfiguration.isValid { customConfiguration.save() }
        if !claudeKey.isEmpty && !claudeKey.hasPrefix("••••") {
            _ = KeychainService.save(key: claudeKey, forAccount: KeychainService.claudeAPIKeyAccount)
        }
        if !openAIKey.isEmpty && !openAIKey.hasPrefix("••••") {
            _ = KeychainService.save(key: openAIKey, forAccount: KeychainService.openAIAPIKeyAccount)
        }
        if !deepSeekKey.isEmpty && !deepSeekKey.hasPrefix("••••") {
            _ = KeychainService.save(key: deepSeekKey, forAccount: KeychainService.deepSeekAPIKeyAccount)
        }
        GeminiAPIConfiguration.saveModel(geminiModel)
        if !geminiKey.isEmpty && !geminiKey.hasPrefix("••••") {
            _ = KeychainService.save(key: geminiKey, forAccount: KeychainService.geminiAPIKeyAccount)
        }

        // 保存 Fish Audio Key
        if !fishAudioKey.isEmpty && !fishAudioKey.hasPrefix("••••") {
            _ = KeychainService.save(key: fishAudioKey, forAccount: KeychainService.fishAudioAPIKeyAccount)
        }

        // 更新 AppModel
        appModel.selectedProvider = selectedProvider
        appModel.ttsService.engine = selectedTTSEngine
        appModel.ttsService.fishAudioReferenceID = fishAudioReferenceID

        dismiss()
    }

    private func testConnection() async {
        let key = openAIKey.hasPrefix("••••")
            ? KeychainService.load(forAccount: KeychainService.openAIAPIKeyAccount)
            : openAIKey.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let key, !key.isEmpty else { return }
        testing = true
        testResult = nil
        defer { testing = false }
        do {
            try await customConfiguration.testConnection(apiKey: key)
            testResult = "连接成功"
        } catch {
            testResult = "连接失败：\(error.localizedDescription)"
        }
    }

    private func testGeminiConnection() async {
        let key = geminiKey.hasPrefix("••••")
            ? KeychainService.load(forAccount: KeychainService.geminiAPIKeyAccount)
            : geminiKey.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let key, !key.isEmpty else { return }
        testingGemini = true
        geminiTestResult = nil
        defer { testingGemini = false }
        do {
            try await GeminiAPIConfiguration.testConnection(apiKey: key, model: geminiModel)
            geminiTestResult = "连接成功"
        } catch {
            geminiTestResult = "连接失败：\(error.localizedDescription)"
        }
    }

    private func testProviderConnection(_ provider: LLMProvider) async {
        let enteredKey = provider == .claude ? claudeKey : deepSeekKey
        let key = enteredKey.hasPrefix("••••")
            ? KeychainService.load(forAccount: provider.keychainAccount)
            : enteredKey.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let key, !key.isEmpty else { return }
        if provider == .claude {
            testingClaude = true
            claudeTestResult = nil
        } else {
            testingDeepSeek = true
            deepSeekTestResult = nil
        }
        defer {
            if provider == .claude { testingClaude = false }
            else { testingDeepSeek = false }
        }
        let result: String
        do {
            try await LLMServiceFactory.testConnection(provider: provider, apiKey: key)
            result = "连接成功"
        } catch {
            result = "连接失败：\(error.localizedDescription)"
        }
        if provider == .claude { claudeTestResult = result }
        else { deepSeekTestResult = result }
    }
}
