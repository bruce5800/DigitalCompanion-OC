#if DEBUG
import RealityKit
import simd
enum StoreHugPoseData {
static let rotations: [String: [String: SIMD4<Float>]] = [
"shenmei": [
"mixamorig_LeftArm": [-0.221288654, 0.016917033, -0.285477560, 0.932334548],
"mixamorig_LeftForeArm": [-0.126707649, 0.001692409, -0.208805706, 0.969712578],
"mixamorig_RightArm": [0.293179285, 0.328162218, -0.250615683, 0.862291856],
"mixamorig_RightForeArm": [0.188672619, 0.703833246, 0.155402074, 0.666986957],
],
"kemei": [
"mixamorig_LeftArm": [0.475182768, 0.399455918, 0.709006621, -0.334583200],
"mixamorig_LeftForeArm": [-0.251708698, 0.005942654, -0.559464906, 0.789687556],
"mixamorig_RightArm": [0.736923557, -0.348847450, 0.367429479, 0.447487101],
"mixamorig_RightForeArm": [0.231629034, -0.016065989, -0.559611648, 0.795565634],
],
"xiaochai": [
"mixamorig_LeftArm": [-0.006397457, -0.201905123, 0.082997630, 0.975861049],
"mixamorig_LeftForeArm": [0.811687302, -0.064557616, 0.052864236, -0.578101557],
"mixamorig_RightArm": [-0.073276015, 0.170310099, 0.041161717, 0.981799780],
"mixamorig_RightForeArm": [0.820695470, 0.079217881, -0.075288297, -0.560816499],
],
"jinmei": [
"mixamorig_LeftArm": [0.121845296, 0.108919911, -0.271676378, 0.948410313],
"mixamorig_LeftForeArm": [0.637703585, 0.003796034, -0.334101775, 0.694043033],
"mixamorig_RightArm": [0.208852677, -0.153906505, 0.175758972, 0.949632629],
"mixamorig_RightForeArm": [0.652846157, -0.016824412, 0.290810296, 0.699241165],
],
]
static let chibiHips: [String: SIMD3<Float>] = [
"shenmei": [-0.000225184, 0.074631426, 0.004355193],
"kemei": [-0.000545745, 0.196795523, 0.010360464],
"xiaochai": [-0.000601279, 0.187369153, 0.011422254],
"jinmei": [-0.000081101, 0.174915150, 0.130166128],
]
}
#endif
