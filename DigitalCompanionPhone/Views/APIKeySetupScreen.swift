//
//  APIKeySetupScreen.swift
//  DigitalCompanionPhone
//
//  首次启动 / 用户主动设置时输入 API Key。
//  与 visionOS 的 APIKeySetupView 同源，但去掉 Fish Audio（iPhone 端不做 TTS）。
//

import SwiftUI
import CompanionCore

struct APIKeySetupScreen: View {

    @Environment(PhoneAppModel.self) private var appModel
    @Environment(\.dismiss) private var dismiss

    @State private var selectedProvider: LLMProvider = .claude
    @State private var claudeKey = ""
    @State private var openAIKey = ""
    @State private var customName = ""
    @State private var customAddress = ""
    @State private var customModel = ""
    @State private var testing = false
    @State private var testResult: String?
    @State private var deepSeekKey = ""
    @State private var saved = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Picker("服务商", selection: $selectedProvider) {
                        ForEach(LLMProvider.allCases) { provider in
                            Text(provider == .openAI ? customProviderLabel : provider.displayName).tag(provider)
                        }
                    }
                } header: {
                    Text("选择 LLM 服务商")
                } footer: {
                    Text("可以填多个的 Key，切换时不用重填。")
                }

                Section("Claude") {
                    SecureField("sk-ant-…", text: $claudeKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                        .textInputAutocapitalization(.never)
                }

                Section("自定义 Provider") {
                    TextField("名称（如 DeepSeek）", text: $customName)
                    TextField("API 地址（HTTPS）", text: $customAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                    TextField("模型名称", text: $customModel)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    SecureField("API Key", text: $openAIKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                        .textInputAutocapitalization(.never)
                    Text("需为 OpenAI 兼容格式服务（chat/completions 接口）。")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Button(testing ? "正在测试…" : "测试连接") {
                        Task { await testConnection() }
                    }
                    .disabled(testing || !customConfiguration.isValid || !hasCustomKey)
                    if let testResult {
                        Text(testResult).font(.caption)
                    }
                }

                Section("DeepSeek") {
                    SecureField("sk-…", text: $deepSeekKey)
                        .textContentType(.password)
                        .autocorrectionDisabled()
                        .textInputAutocapitalization(.never)
                }

                if saved {
                    Section {
                        Label("已保存", systemImage: "checkmark.seal.fill")
                            .foregroundStyle(.green)
                    }
                }
            }
            .navigationTitle("API Key 设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("完成") { dismiss() }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button("保存") { save() }
                        .disabled(!canSave)
                        .bold()
                }
            }
            .onAppear { loadExisting() }
            .onChange(of: selectedProvider) { _, new in
                appModel.selectedProvider = new
            }
        }
    }

    // MARK: - Logic

    private var canSave: Bool {
        (selectedProvider != .openAI || (customConfiguration.isValid && hasCustomKey))
            && (!claudeKey.trimmingCharacters(in: .whitespaces).isEmpty
            || (hasCustomKey && customConfiguration.isValid)
            || !deepSeekKey.trimmingCharacters(in: .whitespaces).isEmpty)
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

    private func loadExisting() {
        selectedProvider = appModel.selectedProvider
        let configuration = CustomProviderConfiguration.load()
        customName = configuration.name
        customAddress = configuration.apiAddress
        customModel = configuration.model
        // 只预填非空占位符标记，而不是真 key（安全起见不回显）
        if KeychainService.load(forAccount: KeychainService.claudeAPIKeyAccount) != nil {
            claudeKey = "••••••••"
        }
        if KeychainService.load(forAccount: KeychainService.openAIAPIKeyAccount) != nil {
            openAIKey = "••••••••"
        }
        if KeychainService.load(forAccount: KeychainService.deepSeekAPIKeyAccount) != nil {
            deepSeekKey = "••••••••"
        }
    }

    private func save() {
        let trimmed: (String) -> String = { $0.trimmingCharacters(in: .whitespacesAndNewlines) }

        let c = trimmed(claudeKey)
        if !c.isEmpty, c != "••••••••" {
            _ = KeychainService.save(key: c, forAccount: KeychainService.claudeAPIKeyAccount)
        }
        let o = trimmed(openAIKey)
        if customConfiguration.isValid {
            customConfiguration.save()
        }
        if customConfiguration.isValid, !o.isEmpty, o != "••••••••" {
            _ = KeychainService.save(key: o, forAccount: KeychainService.openAIAPIKeyAccount)
        }
        let d = trimmed(deepSeekKey)
        if !d.isEmpty, d != "••••••••" {
            _ = KeychainService.save(key: d, forAccount: KeychainService.deepSeekAPIKeyAccount)
        }

        appModel.selectedProvider = selectedProvider
        saved = true
    }

    private func testConnection() async {
        let key = openAIKey == "••••••••"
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
}
