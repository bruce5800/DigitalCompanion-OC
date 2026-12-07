#if DEBUG
import simd
enum StoreCarryingPoseData {
static let sampleTime: Double = 0.5
static let wrists: [String: SIMD3<Float>] = [
"shenmei": [0.002617635, 0.635013018, 0.105591179],
"kemei": [-0.001955277, 0.610649059, 0.145370045],
"xiaochai": [-0.011886836, 0.633916937, 0.203386577],
"jinmei": [0.002213436, 0.602337057, 0.166931884],
]
}
#endif
