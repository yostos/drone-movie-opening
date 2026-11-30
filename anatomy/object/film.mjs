// DJI Avata 2 の分解図と動画が読む、対象物ごとの設定
export const FILM = {
  fig: "Fig 3",
  title: "FPV drone",
  radius: 170,
  label:
    "A compact FPV drone with ducted propellers, turning, seen close on its gimbal camera, its battery and its propellers, the camera tilting and the battery sliding out, then taken apart into its guards, motors, propellers, cover, boards, battery and camera and put back together.",
  bounds: [
    [-106, 106],
    [-92, 92],
    [0, 60],
  ],
};

export const FIGURE = {
  title: "FPV drone · anatomy",
  start: { yaw: -35, pitch: 22 },
  label:
    "A compact FPV drone (185 × 212 × 64 mm) built from {parts} solid parts: a black frame of tray, side walls and four arms, four ducted propeller guards, four brushless motors with three-blade propellers, a top cover held by four screws, a GNSS module, a cooling fan over the main board's SoC, an ESC board, two antennas, a rear-loading battery, a single-axis gimbal camera and the downward vision and ToF sensors. Apart, it opens into {assemblies} assemblies.",
  keys: [
    { mark: "raised", label: "Frame: tray, side walls, arms, propeller guards" },
    { mark: "lit", label: "Power: battery, ESC, motors, propellers" },
    { mark: "edge", label: "Brain: main board, SoC, GNSS, camera, sensors" },
  ],
  caption:
    "{parts} convex parts, re-projected and re-shaded every frame and painted in an order solved from separating planes. The propellers and motor bells lift first, the guards move outward, the battery slides out of the back, the camera slides forward, and the cover, GNSS module, fan and boards rise out of the frame in layers. The internal layout is an informed estimate.",
};

export const FEATURE_DEFAULTS = { tilt: 0, battery: 0, spin: 0 };

export const FEATURE_KEYS = [
  { key: "t", channel: "tilt", name: "gimbal", unit: "°", values: [0, -20, 20], ease: 0.3, verb: "tilts the gimbal camera" },
  { key: "b", channel: "battery", name: "battery", unit: "", values: [0, 1], ease: 0.35, verb: "slides the battery out" },
  { key: "s", channel: "spin", name: "propellers", unit: "°", step: 360, ease: 0.25, verb: "spins the propellers" },
];

const clamp01 = (x) => Math.max(0, Math.min(1, x));

export function featureValues(s, values) {
  return {
    ...values,
    gimbal: s.tilt,
    "battery.out": 60 * clamp01(s.battery),
    // 対角のモーターは逆回転
    "spin.Rf": s.spin,
    "spin.Lb": s.spin,
    "spin.Rb": -s.spin,
    "spin.Lf": -s.spin,
  };
}

export function featureTravel(a, b) {
  return Math.max(
    (Math.abs(b.tilt - a.tilt) * Math.PI * 17) / 180,
    Math.abs(b.battery - a.battery) * 60,
    (Math.abs(b.spin - a.spin) * Math.PI * 37) / 180,
  );
}
