//
//  ImmersiveView.swift
//  DigitalCompanion
//
//  Created by 李卓伦 on 2026/3/28.
//

import SwiftUI
import RealityKit
import RealityKitContent
import ARKit
import Combine
import CompanionCore

struct ImmersiveView: View {

    @Environment(AppModel.self) private var appModel

    /// 当前已加载的动画 fileName（用于避免重复加载）
    @State private var loadedAnimationName: String = ""

    /// 上一次处理的手势
    @State private var lastHandledGesture: HandGestureType = .none

    /// 是否正在切换模型（防止并发加载）
    @State private var isSwitching = false
    @State private var isSceneActive = false
    @State private var failedAssetName: String?

    /// One driver fans the same smoothed values out to all facial submeshes/sets.
    @State private var facialDriver: FacialBlendShapeDriver?
    @State private var visemeWeightStore = VisemeWeightStore()

    /// 每帧订阅句柄
    @State private var frameSubscription: (any Cancellable)?
    @State private var tickCounter = FrameTickCounter()

    /// 移动/转身子步进的时间基准（上一帧时间戳）。用引用类型 box，避免在
    /// RealityView.update 闭包里写 @State 触发 SwiftUI 警告。
    @State private var moveClock = MoveClock()

    /// 场景可视化 renderer（Phase 2 调试）——持有 plane → ModelEntity 的镜像字典，
    /// 每次 sceneService 变化时做增量 diff。
    @State private var sceneOverlay = SceneOverlayRenderer()

    #if DEBUG
    @State private var hugPreview = StoreHugPreview()
    #endif

    var body: some View {
        RealityView { content, attachments in
            isSceneActive = true
            isSwitching = true
            defer { isSwitching = false }
            // 创建根锚点
            let anchor = Entity()
            anchor.name = "characterAnchor"
            #if DEBUG
            // 截图演示：人物站在聊天窗右侧，避免遮住对话内容。
            let screenshotRoute = ScreenshotDemoData.isEnabled ? ScreenshotDemoData.route : nil
            switch screenshotRoute {
            case "hero":
                anchor.position = SIMD3<Float>(0.74, 0.37, -1.78)
                anchor.orientation = simd_quatf(angle: -0.83, axis: [0, 1, 0])
            case "immersive", "gesture-guide", "conversation":
                anchor.position = SIMD3<Float>(0.86, 0.05, -2.06)
                anchor.orientation = simd_quatf(angle: -0.20, axis: [0, 1, 0])
            case "movement":
                anchor.position = SIMD3<Float>(0.85, 0.43, -2.08)
                anchor.orientation = simd_quatf(angle: -0.25, axis: [0, 1, 0])
            default:
                anchor.position = SIMD3<Float>(0, 0, -2.0)
            }
            #else
            anchor.position = SIMD3<Float>(0, 0, -2.0)
            #endif
            content.add(anchor)

            // 场景可视化的 overlay 根（Phase 2 调试专用）
            // 放在世界系原点，所有 plane entity 都挂它下面，方便整体显示/隐藏
            let overlayRoot = Entity()
            overlayRoot.name = "sceneOverlayRoot"
            content.add(overlayRoot)

            // 正面主光
            let frontLight = Entity()
            var frontLightComp = DirectionalLightComponent()
            frontLightComp.intensity = 800
            frontLightComp.color = .white
            frontLight.components.set(frontLightComp)
            frontLight.position = SIMD3<Float>(0, 2.0, 1.0)
            frontLight.look(at: SIMD3<Float>(0, 1.0, -2.0), from: frontLight.position, relativeTo: nil)
            content.add(frontLight)

            // 补光
            let fillLight = Entity()
            var fillLightComp = DirectionalLightComponent()
            fillLightComp.intensity = 400
            fillLightComp.color = .init(white: 0.9, alpha: 1.0)
            fillLight.components.set(fillLightComp)
            fillLight.position = SIMD3<Float>(-2.0, 1.5, 0)
            fillLight.look(at: SIMD3<Float>(0, 1.0, -2.0), from: fillLight.position, relativeTo: nil)
            content.add(fillLight)

            #if DEBUG
            if ScreenshotDemoData.isEnabled, ScreenshotDemoData.route == "hug-study" {
                await hugPreview.install(into: content, appModel: appModel)
                return
            }
            // Store captures use the actual shipped meshes, not illustrated stand-ins.
            // Keep this staging separate from normal single-character interaction.
            if ScreenshotDemoData.isEnabled,
               ["lineup", "pair"].contains(ScreenshotDemoData.route ?? "") {
                if ScreenshotDemoData.route == "pair", let chat = attachments.entity(for: "storeChat") {
                    chat.position = [-1.55, 0.95, -1.30]
                    chat.scale = .init(repeating: 1.6)
                    content.add(chat)
                }
                let lineup = ScreenshotDemoData.route == "lineup"
                let personas = lineup ? ["shenmei", "kemei", "xiaochai", "jinmei"] : [ScreenshotDemoData.personaID]
                for (index, persona) in personas.enumerated() {
                    // Stage on the unobstructed floor IN FRONT of the sofa.
                    // Furniture must stay behind the feet, never across the sightline.
                    let center: Float = lineup ? Float(index) * 0.68 - 1.05 : 0.50
                    let placements: [(String, Float)] = lineup
                        ? [(persona, Float(-0.16)), (persona + "q", Float(0.15))]
                        : [(persona, Float(-0.35)), (persona + "q", Float(0.35))]
                    for (variant, offset) in placements {
                        let asset = variant + "_idle"
                        guard let model = await appModel.loadModel(fileName: asset) else { continue }
                        model.scale = SIMD3<Float>(repeating: AppModel.immersiveModelScale(for: asset) * (lineup ? 0.72 : 0.90))
                        let chibi = variant.hasSuffix("q")
                        model.position = [center + offset - 0.55, 0, (lineup ? -1.35 : -1.45) + (chibi ? 0.18 : 0)]
                        // Face the calibrated lens without changing the asset's
                        // existing basis (notably Shenmei Q's Z-up conversion).
                        let lensYaw = atan2(Float(-0.5) - model.position.x, Float(0.65) - model.position.z)
                        model.orientation = simd_quatf(angle: lensYaw, axis: [0, 1, 0]) * model.orientation
                        content.add(model)
                        // Freeze one reproducible idle pose so localized captures match.
                        if let animation = model.availableAnimations.first {
                            let playback = model.playAnimation(animation)
                            playback.pause()
                            playback.time = 0.5
                        }
                        // Skinned visualBounds includes the REST-pose envelope, which
                        // extends below the actual feet. Using its min.y lifts idle
                        // characters into the air. These are posed vertex minima at
                        // idle t=0.5 s, in asset meters (see verify_capture_floor.py).
                        let posedMinimumY: [String: Float] = [
                            "shenmei": 0.0009520563, "shenmeiq": -0.007563606,
                            "kemei": -0.0000001227, "kemeiq": -0.0000002294,
                            "xiaochai": 0.0004013303, "xiaochaiq": -0.0000003789,
                            "jinmei": 0.0007380283, "jinmeiq": -0.023677267
                        ]
                        model.position.y = -(posedMinimumY[variant] ?? 0) * model.scale.y
                        func enableContactShadows(_ entity: Entity) {
                            if entity.components.has(ModelComponent.self) {
                                entity.components.set(GroundingShadowComponent(castsShadow: true))
                            }
                            for child in entity.children { enableContactShadows(child) }
                        }
                        enableContactShadows(model)
                    }
                }
                return
            }
            #endif

            // 加载默认动画
            let initialAnimation = appModel.selectedAnimation
            let initialAsset = appModel.selectedModelAssetName
            if await loadAndAttach(fileName: initialAnimation, assetName: initialAsset, to: anchor) {
                loadedAnimationName = initialAsset
                failedAssetName = nil
            }

            // 启动 ARKit 追踪
            #if DEBUG
            if ScreenshotDemoData.isEnabled { return }
            #endif
            Task {
                await appModel.trackingService.startTracking()
            }
        } update: { content, attachments in
            #if DEBUG
            if ScreenshotDemoData.isEnabled,
               ["lineup", "pair", "hug-study"].contains(ScreenshotDemoData.route ?? "") { return }
            #endif
            guard let anchor = content.entities.first(where: { $0.name == "characterAnchor" }) else {
                return
            }
            let overlayRoot = content.entities.first(where: { $0.name == "sceneOverlayRoot" })

            // 场景可视化（Phase 2 调试）——这里读 sceneService 的数组也会建立观察依赖，
            // 每次 plane 更新 SwiftUI 会自动重跑这个闭包，renderer 做增量 diff
            if let overlayRoot {
                sceneOverlay.sync(
                    from: appModel.sceneService,
                    enabled: appModel.isSceneVisualizationEnabled,
                    to: overlayRoot
                )
            }

            // 动画切换
            let targetName = appModel.selectedModelAssetName
            if isSceneActive && loadedAnimationName != targetName
                && failedAssetName != targetName && !isSwitching {
                Task {
                    guard !isSwitching else { return }
                    isSwitching = true
                    defer { isSwitching = false }
                    // Drain to the latest requested variant/action, including changes
                    // made while an earlier asynchronous model load was in flight.
                    while isSceneActive && !Task.isCancelled
                        && loadedAnimationName != appModel.selectedModelAssetName {
                        let logicalName = appModel.selectedAnimation
                        let assetName = appModel.selectedModelAssetName
                        if await loadAndAttach(fileName: logicalName, assetName: assetName, to: anchor) {
                            loadedAnimationName = assetName
                            failedAssetName = nil
                        } else if assetName == appModel.selectedModelAssetName {
                            failedAssetName = assetName
                            break
                        }
                    }
                }
            }

            // 强制读一下 headPosition，建立对它的 SwiftUI 观察依赖。
            // 走位期间 gaze 被禁用，若不做这步 update 就不再被 ARKit 头部位姿
            // 驱动重跑，走位会降到 ~2Hz（看上去"原地踏步没走"）。
            _ = appModel.trackingService.headPosition

            // 走位优先：每帧朝 MovementService 的目标平移 / 转身
            // isActive 期间 gaze 让位，避免两路旋转打架
            updateMovement(anchor: anchor)

            // 目光跟随（走位期间禁用；坐姿期间也禁用——否则角色会在椅子上旋转）
            if appModel.trackingService.isTracking
                && !appModel.movementService.isActive
                && !appModel.isSitting {
                updateGaze(anchor: anchor)
            }

            // 把当前锚点位姿汇报给 MovementService，供 AppModel 计算目标
            appModel.movementService.currentAnchorPosition = anchor.position
            appModel.movementService.currentAnchorYaw = extractYRotation(from: anchor.transform.rotation)

            // 手势响应
            let gesture = appModel.trackingService.detectedGesture
            if gesture != .none && gesture != lastHandledGesture {
                let g = gesture
                Task {
                    lastHandledGesture = g
                    handleGesture(g)
                }
            } else if gesture == .none && lastHandledGesture != .none {
                Task {
                    lastHandledGesture = .none
                }
            }
        } attachments: {
            #if DEBUG
            if ScreenshotDemoData.isEnabled, ScreenshotDemoData.route == "pair" {
                Attachment(id: "storeChat") {
                    ContentView(isStoreChatAttachment: true)
                        .environment(appModel)
                        .frame(width: 600, height: 800)
                        .glassBackgroundEffect()
                }
            }
            #endif
        }
        .gesture(
            TapGesture().targetedToAnyEntity().onEnded { _ in
                // 从当前角色的动画列表中随机选一个
                guard let persona = appModel.currentPersona else { return }
                let others = persona.animations.filter { $0.fileName != appModel.selectedAnimation }
                if let random = others.randomElement() {
                    appModel.selectedAnimation = random.fileName
                }
            }
        )
        .onDisappear {
            #if DEBUG
            hugPreview.stop()
            #endif
            isSceneActive = false
            frameSubscription?.cancel()
            facialDriver = nil
            appModel.trackingService.stopTracking()
        }
        .onChange(of: appModel.selectedModelAssetName) { _, _ in
            // A new request may retry a failed asset; a failure itself must not
            // trigger an endless RealityView update/load loop.
            failedAssetName = nil
        }
        // 握拳 push-to-talk：用 onChange 而不是 RealityView.update 里读状态，
        // 因为 update 闭包不保证对每次 @Observable 变化都重跑（尤其是非场景相关的状态）
        .onChange(of: appModel.trackingService.isFistHeld) { _, fistNow in
            if fistNow {
                // 录音和 TTS 同时开会自激 → 先打断 TTS
                appModel.ttsService.stop()
                Task { await appModel.speechService.startListening() }
            } else {
                appModel.speechService.stopListening()
            }
        }
    }

    // MARK: - 加载并挂载角色

    private func loadAndAttach(fileName: String, assetName: String, to anchor: Entity) async -> Bool {
        guard let character = await appModel.loadModel(fileName: assetName) else {
            print("❌ 无法加载 \(assetName)")
            return false
        }
        // A late result must never replace a newer action or visual variant.
        guard isSceneActive, !Task.isCancelled, appModel.selectedAnimation == fileName,
              appModel.selectedModelAssetName == assetName else { return false }

        // 只缩放模型，保留世界锚点、脚底原点和场景走位的米制坐标。
        character.scale = SIMD3<Float>(repeating: AppModel.immersiveModelScale(for: assetName))
        character.generateCollisionShapes(recursive: true)
        character.components.set(InputTargetComponent())

        frameSubscription?.cancel()
        // 移除旧模型
        for child in anchor.children {
            child.removeFromParent()
        }

        anchor.addChild(character)

        let displayName = appModel.currentPersona?.animations.first(where: { $0.fileName == fileName })?.displayName ?? fileName
        playAnimations(on: character, name: displayName)

        // 通知 AppModel：该动画已经挂到场景并开始播放。
        // performWalk 等在这个信号上，确保走路动画起来后才开始平移。
        appModel.notifyAnimationAttached(fileName)

        let driver = FacialBlendShapeDriver(root: character, assetName: assetName)
        facialDriver = driver
        visemeWeightStore.reset()
        if driver.bindingCount > 0, let scene = character.scene {
            let lipSyncSvc = appModel.lipSyncService
            let exprSvc = appModel.expressionService
            let store = visemeWeightStore
            // Smoothing and the expression clock advance ONCE per scene frame,
            // not once for each oral/lash/face weight set.
            frameSubscription = scene.subscribe(to: SceneEvents.Update.self) { _ in
                exprSvc.tick()
                var weights: [String: Float] = [:]
                for vowel in Viseme.vowels {
                    let target: Float = vowel == lipSyncSvc.currentViseme ? lipSyncSvc.mouthOpenness : 0
                    let previous = store.weight(for: vowel)
                    let next = previous + (target - previous) * 0.35
                    store.setWeight(next, for: vowel)
                    weights[vowel.shapeName] = next
                }
                for (expression, weight) in exprSvc.expressionWeights {
                    if let name = expression.shapeName { weights[name] = weight }
                }
                weights[BlinkShape.name] = exprSvc.blinkWeight
                driver.apply(weights)
            }
        } else {
            frameSubscription = nil
            print("⚠️ 未找到可驱动的面部形态：\(assetName)")
        }
        return true
    }

    // MARK: - 播放动画

    private func playAnimations(on character: Entity, name: String) {
        let allAnimations = Self.findAllAnimations(in: character)
        if allAnimations.isEmpty {
            print("⚠️ \(name) 没有内嵌动画")
        } else {
            for (entity, anim) in allAnimations {
                let controller = entity.playAnimation(anim.repeat())
                controller.speed = 1.0
            }
        }
    }

    // MARK: - 走位插值

    /// 每帧朝 MovementService 的 targetPosition / targetYaw 插值；到达后通知服务唤醒等待方。
    /// 使用实际帧间时长（dt）做速率积分，避免帧率抖动导致速度不一致。
    private func updateMovement(anchor: Entity) {
        let now = Date().timeIntervalSince1970
        let dt: Float
        if moveClock.last == 0 {
            dt = 0
        } else {
            dt = min(Float(now - moveClock.last), 0.1)  // 卡一下、长帧时 clamp
        }
        moveClock.last = now
        guard dt > 0 else { return }

        let svc = appModel.movementService

        // ---- 转身 ----
        if let targetYaw = svc.targetYaw {
            let currentYaw = extractYRotation(from: anchor.transform.rotation)
            let delta = normalizeAngle(targetYaw - currentYaw)
            let step = svc.turnSpeed * dt
            if abs(delta) <= max(step, svc.arriveYaw) {
                anchor.transform.rotation = simd_quatf(angle: targetYaw, axis: SIMD3<Float>(0, 1, 0))
                svc.notifyYawArrived()
            } else {
                let newYaw = currentYaw + (delta > 0 ? step : -step)
                anchor.transform.rotation = simd_quatf(angle: newYaw, axis: SIMD3<Float>(0, 1, 0))
            }
        }

        // ---- 平移 ----
        if let targetPos = svc.targetPosition {
            let current = anchor.position
            let diff = SIMD3<Float>(targetPos.x - current.x, 0, targetPos.z - current.z)
            let dist = simd_length(diff)
            let step = svc.moveSpeed * dt
            if dist <= max(step, svc.arriveDistance) {
                anchor.position = SIMD3<Float>(targetPos.x, current.y, targetPos.z)
                svc.notifyPositionArrived()
            } else {
                let unit = diff / dist
                anchor.position = current + unit * step
            }
        }
    }

    // MARK: - 目光跟随

    private func updateGaze(anchor: Entity) {
        let headPos = appModel.trackingService.headPosition
        guard headPos != .zero else { return }

        let characterPos = anchor.position
        let direction = SIMD2<Float>(
            headPos.x - characterPos.x,
            headPos.z - characterPos.z
        )

        guard simd_length(direction) > 0.1 else { return }

        let targetAngle = atan2(direction.x, direction.y)
        let currentAngle = extractYRotation(from: anchor.transform.rotation)

        let smoothFactor: Float = 0.05
        let angleDiff = normalizeAngle(targetAngle - currentAngle)
        let newAngle = currentAngle + angleDiff * smoothFactor

        anchor.transform.rotation = simd_quatf(angle: newAngle, axis: SIMD3<Float>(0, 1, 0))
    }

    private func extractYRotation(from q: simd_quatf) -> Float {
        let siny = 2.0 * (q.real * q.imag.y + q.imag.x * q.imag.z)
        let cosy = 1.0 - 2.0 * (q.imag.x * q.imag.x + q.imag.y * q.imag.y)
        return atan2(siny, cosy)
    }

    private func normalizeAngle(_ angle: Float) -> Float {
        var a = angle
        while a > .pi { a -= 2 * .pi }
        while a < -.pi { a += 2 * .pi }
        return a
    }

    // MARK: - 手势响应

    private func handleGesture(_ gesture: HandGestureType) {
        guard let persona = appModel.currentPersona else { return }
        // print("👋 响应手势: \(gesture.rawValue)")

        // 走位优先：招手→过来，推手→退后
        switch gesture {
        case .wave:
            Task { await appModel.performWalk(.towardUser) }
            return
        case .push:
            Task { await appModel.performWalk(.backward) }
            return
        default:
            break
        }

        // 其余手势 → 查找匹配动画
        let targetID: String?
        switch gesture {
        case .thumbsUp:
            targetID = "shyBow"
        case .openPalm:
            targetID = "palmRight"
        default:
            targetID = nil
        }

        if let id = targetID,
           let mapping = persona.animation(forAPIName: id) {
            appModel.selectedAnimation = mapping.fileName
        }
    }

    // MARK: - 工具

    final class FrameTickCounter {
        private var n: Int = 0
        func tick(_ body: (Int) -> Void) { n += 1; body(n) }
    }

    /// 走位时间基准 box，用于在 RealityView.update 闭包里安全地写入而不触发
    /// "Modifying state during view update" 警告。
    final class MoveClock {
        var last: TimeInterval = 0
    }

    final class VisemeWeightStore {
        private var weights: [Viseme: Float] = [:]
        func weight(for v: Viseme) -> Float { weights[v] ?? 0 }
        func setWeight(_ w: Float, for v: Viseme) { weights[v] = w }
        func reset() { weights.removeAll() }
    }

    private static func findAllAnimations(in entity: Entity) -> [(Entity, AnimationResource)] {
        var results: [(Entity, AnimationResource)] = []
        for anim in entity.availableAnimations {
            results.append((entity, anim))
        }
        for child in entity.children {
            results.append(contentsOf: findAllAnimations(in: child))
        }
        return results
    }
}

#Preview(immersionStyle: .mixed) {
    ImmersiveView()
        .environment(AppModel())
}
