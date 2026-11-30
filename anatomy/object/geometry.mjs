// DJI Avata 2（機体のみ）の分解図。単位は実寸の mm。
// 座標: x が機体の右、y が前（カメラ側）、z が上。x × y = z の右手系。
// 寸法は公式値 185 × 212 × 64 mm（長さ × 幅 × 高さ）と、手持ちの STL の実測に合わせた。
// 内部の配置（基板、ファン、GPS、アンテナ）は分解記事がないため推定。
import * as G from "../kit/lathe.mjs";
const TAU = Math.PI * 2;
const unit = G.unit3;
const add = G.add3;
const mul = G.mul3;
const sub = G.sub3;
const dot = G.dot3;
const cross = G.cross3;
export const frame = (o, a, u) => {
  const A = unit(a);
  const U = unit(sub(u, mul(A, dot(u, A))));
  return { o, a: A, u: U, v: cross(A, U) };
};
const AX = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] };
const NX = [-1, 0, 0];
const NY = [0, -1, 0];
const NZ = [0, 0, -1];
const FONT = "Helvetica, Arial, sans-serif";

// 主要寸法
export const BODY = {
  // プロペラ（中心 x=±59、半径 36）の回転範囲に食い込まない太さ
  W: 21,            // 胴体の半幅（壁の外側）
  wallIn: 18,       // 壁の内側
  rear: -80,        // 胴体の後端（壁）
  front: 60,        // 壁の前端
  nose: 82,         // 底板の前端（カメラの下）
  tray: [8, 14],    // 底板
  top: 44,          // 壁の上端 = 上カバーの下面
  cover: 48,        // 上カバーの上面
};
const PROP = { X: 59, Y: 45, ringIn: 40, ringOut: 44, blade: 36 };
const CAM = { y: 72, z: 31 };   // ジンバルの回転軸

const text = (x, y, s, size, { tone = "hi", anchor = "middle", weight = 400 } = {}) =>
  `<text class="iso-face-text" data-tone="${tone}" font-size="${size}" text-anchor="${anchor}"${weight !== 400 ? ` font-weight="${weight}"` : ""} style="font-family:${FONT};letter-spacing:.08em" transform="translate(${x.toFixed(3)} ${y.toFixed(3)})">${s}</text>`;
const line = (d, tone = "lo") => `<path class="iso-line" data-tone="${tone}" d="${d}"/>`;

function roundedRect(u0, v0, u1, v1, r, round = [1, 1, 1, 1], steps = 6) {
  const out = [];
  const corner = (cu, cv, a0) => {
    for (let j = 0; j <= steps; j++) {
      const a = a0 + (j / steps) * (Math.PI / 2);
      out.push([cu + r * Math.cos(a), cv + r * Math.sin(a)]);
    }
  };
  if (round[0]) corner(u0 + r, v0 + r, Math.PI);
  else out.push([u0, v0]);
  if (round[1]) corner(u1 - r, v0 + r, 1.5 * Math.PI);
  else out.push([u1, v0]);
  if (round[2]) corner(u1 - r, v1 - r, 0);
  else out.push([u1, v1]);
  if (round[3]) corner(u0 + r, v1 - r, 0.5 * Math.PI);
  else out.push([u0, v1]);
  return out;
}
// 中心 c から角度 a 方向へ伸びる帯（r0〜r1、幅 w0→w1）
const ray = ([cx, cy], a, r0, r1, w0, w1 = w0) => {
  const d = [Math.cos(a), Math.sin(a)];
  const n = [-d[1], d[0]];
  const p = (r, w) => [cx + d[0] * r + n[0] * w, cy + d[1] * r + n[1] * w];
  return [p(r0, -w0 / 2), p(r1, -w1 / 2), p(r1, w1 / 2), p(r0, w0 / 2)];
};

export function buildObject(T, { layer }) {
  const parts = {};
  const groups = {};
  const explode = [];
  const anchors = {};
  const features = [];
  const L = layer;
  const root = T.group("root", { free: { origin: [0, 0, 30] } });
  groups.root = root;
  const assembly = (name, dir, travel, delay = 0, parent = root) => {
    const g = T.group(name, { parent, slide: { direction: unit(dir), travel } });
    groups[name] = g;
    explode.push({ name, travel, delay });
    return g;
  };
  const hinge = (name, parent, point, axis, range) => {
    const g = T.group(name, { parent, hinge: { point, axis, range } });
    groups[name] = g;
    return g;
  };
  const part = (p) => (parts[p.name] = p);
  const prismOn =
    (axis, u) =>
    (name, group, poly, s0, s1, o = {}) =>
      part(
        T.prism({
          name,
          group,
          layer: L,
          F: frame([0, 0, 0], axis, u),
          polygon: poly,
          s0,
          s1,
          steps: 5,
          tone: o.tone ?? "hi",
          crease: o.crease ?? "lo",
          bevel: o.bevel ?? 0,
          material: o.material,
          lit: o.lit,
          details: o.details,
        }),
      );
  const prismX = prismOn(AX.x, AX.y); // polygon は [y, z]
  const prismY = prismOn(AX.y, AX.z); // polygon は [z, x]
  const prismZ = prismOn(AX.z, AX.x); // polygon は [x, y]
  const round = (name, group, F, s0, s1, r, o = {}) =>
    part(
      T.round({
        name,
        group,
        layer: L,
        F,
        s0,
        s1,
        r,
        ends: o.ends,
        tone: o.tone ?? "hi",
        crease: o.crease ?? "lo",
        material: o.material,
        lit: o.lit,
        details: o.details,
      }),
    );
  const plane = (p, o, u, v, svg, normal, fade = [0.04, 0.3]) => T.plane({ part: p, o, u, v, svg, normal, fade });
  const box = (name, group, [x0, x1], [y0, y1], [z0, z1], o = {}) =>
    prismZ(name, group, o.r ? roundedRect(x0, y0, x1, y1, o.r, o.round) : [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z0, z1, o);
  const up = (x, y) => frame([x, y, 0], AX.z, AX.x);
  const TOP = { u: [1, 0, 0], v: [0, -1, 0] };
  const BACK = { u: [-1, 0, 0], v: [0, 0, -1] };
  const FRONT = { u: [1, 0, 0], v: [0, 0, -1] };
  const { W, wallIn, rear, front, nose, tray, top, cover } = BODY;

  // ---- 胴体の骨格（動かない） ----------------------------------------
  const core = assembly("core", AX.z, 0, 0);
  const trayP = box("frame.tray", core, [-W, W], [rear, nose], tray, { material: "rubber", r: 10 });
  plane(
    trayP,
    [0, (rear + nose) / 2, tray[0] - 0.02],
    [1, 0, 0],
    [0, 1, 0],
    line([-60, -45, -30].map((y) => `M-10 ${y}H10`).join(""), "faint"),
    NZ,
  );
  const wallPoly = [
    [rear, tray[1]],
    [front, tray[1]],
    [front, top],
    [rear, top],
  ];
  const wl = prismX("frame.wall.L", core, wallPoly, -W, -wallIn, { material: "rubber", tone: "hi", crease: "faint" });
  const wr = prismX("frame.wall.R", core, wallPoly, wallIn, W, { material: "rubber", tone: "hi", crease: "faint" });
  // 側面の放熱スリット
  const slits = line([0, 6, 12, 18, 24].map((x) => `M${x - 12} -6V6`).join(""), "lo");
  plane(wr, [W + 0.02, 20, 30], [0, 1, 0], [0, 0, -1], slits, AX.x);
  plane(wl, [-W - 0.02, 20, 30], [0, -1, 0], [0, 0, -1], slits, NX);

  // 腕とモーター台
  for (const sx of [-1, 1])
    for (const sy of [-1, 1]) {
      const c = [sx * PROP.X, sy * PROP.Y];
      box(`frame.arm.${sx > 0 ? "R" : "L"}${sy > 0 ? "f" : "b"}`, core, sx > 0 ? [W, PROP.X - 9.7] : [-PROP.X + 9.7, -W], [c[1] - 5, c[1] + 5], [tray[0], tray[1]], { material: "rubber" });
      round(`frame.mount.${sx > 0 ? "R" : "L"}${sy > 0 ? "f" : "b"}`, core, up(...c), tray[0], 16, 9, { material: "rubber" });
    }

  // ---- プロペラガード（4つ。外へ抜ける） ------------------------------
  const SEG = 14;
  for (const sx of [-1, 1])
    for (const sy of [-1, 1]) {
      const tag = `${sx > 0 ? "R" : "L"}${sy > 0 ? "f" : "b"}`;
      const c = [sx * PROP.X, sy * PROP.Y];
      const g = assembly(`guard.${tag}`, [sx, sy * 0.7, 0], 34, 0.14);
      for (let i = 0; i < SEG; i++) {
        const a0 = (TAU * i) / SEG;
        const a1 = (TAU * (i + 1)) / SEG;
        const pts = [
          [c[0] + PROP.ringIn * Math.cos(a0), c[1] + PROP.ringIn * Math.sin(a0)],
          [c[0] + PROP.ringOut * Math.cos(a0), c[1] + PROP.ringOut * Math.sin(a0)],
          [c[0] + PROP.ringOut * Math.cos(a1), c[1] + PROP.ringOut * Math.sin(a1)],
          [c[0] + PROP.ringIn * Math.cos(a1), c[1] + PROP.ringIn * Math.sin(a1)],
        ];
        // 胴体側は輪を切る（胴体と重ならないように）
        if (pts.some(([x]) => Math.abs(x) < W + 1.5)) continue;
        prismZ(`guard.${tag}.${i}`, g, pts, 10, 24, { material: "rubber", tone: "hi", crease: "faint" });
      }
      // 支柱: モーター台から外側へ2本
      for (const a of [sx > 0 ? 0 : Math.PI, sy > 0 ? Math.PI / 2 : -Math.PI / 2]) {
        prismZ(`guard.${tag}.spoke${a.toFixed(2)}`, g, ray(c, a, 10.0, 38.5, 5), 10, 14, { material: "rubber" });
      }
    }

  // ---- モーターとプロペラ ----------------------------------------------
  for (const sx of [-1, 1])
    for (const sy of [-1, 1]) {
      const tag = `${sx > 0 ? "R" : "L"}${sy > 0 ? "f" : "b"}`;
      const c = [sx * PROP.X, sy * PROP.Y];
      const stator = assembly(`stator.${tag}`, AX.z, 30, 0.12);
      round(`motor.${tag}.stator`, stator, up(...c), 16, 22, 7.5, { material: "copper", details: { ribs: { s0: 16.5, s1: 21.5, count: 18, tone: "lo" } } });
      const bell = assembly(`bell.${tag}`, AX.z, 55, 0.06);
      round(`motor.${tag}.bell`, bell, up(...c), 22, 30, 9.5, {
        material: "gunmetal",
        details: { seams: [24], bolts: [{ s: 30, r: 6, count: 4, size: 0.8, tone: "lit" }] },
      });
      const lift = assembly(`prop.${tag}`, AX.z, 80, 0);
      // 対角のモーターは逆回転
      const spin = hinge(`spin.${tag}`, lift, [c[0], c[1], 0], AX.z, [-1080, 1080]);
      round(`prop.${tag}.hub`, spin, up(...c), 30, 34, 5, { material: "rubber", details: { bolts: [{ s: 34, r: 0.01, count: 1, size: 1.2, tone: "lit" }] } });
      for (let k = 0; k < 3; k++) {
        const a = (TAU * k) / 3 + (sx * sy > 0 ? 0.3 : -0.3);
        prismZ(`prop.${tag}.blade${k}`, spin, ray(c, a, 5.8, PROP.blade, 8, 4.5), 31, 32.4, { material: "rubber", tone: "hi", crease: "faint" });
      }
      anchors[`prop.${tag}`] = [c[0], c[1], 32];
    }

  // ---- 上カバーとネジ ---------------------------------------------------
  const coverG = assembly("cover", AX.z, 70, 0.04);
  const coverP = box("cover.top", coverG, [-W, W], [-18, 62], [top, cover], { material: "rubber", r: 8, round: [0, 0, 1, 1], bevel: 0.8 });
  {
    let d = "";
    for (let i = 0; i < 7; i++) d += `M${-12 + i * 4} -6V14`;
    plane(coverP, [0, 22, cover + 0.02], TOP.u, TOP.v, line(d, "lo") + line(`M-16 -36H16`, "faint"), AX.z);
  }
  const screwG = assembly("screws", AX.z, 95, 0);
  for (const [i, [x, y]] of [
    [-16, -12],
    [16, -12],
    [-16, 54],
    [16, 54],
  ].entries())
    round(`cover.screw${i}`, screwG, up(x, y), cover, cover + 0.8, 1.8, { material: "steel", details: { bolts: [{ s: cover + 0.8, r: 0.01, count: 1, size: 0.9, tone: "lo" }] } });

  // ---- 中身（推定） -----------------------------------------------------
  const gpsG = assembly("gps", AX.z, 52, 0.1);
  {
    const p = box("gps.module", gpsG, [-10, 10], [-14, 6], [40, top], { material: "porcelain", r: 2 });
    plane(p, [0, -4, top + 0.02], TOP.u, TOP.v, text(0, 1.5, "GNSS", 3.6, { weight: 700 }), AX.z);
  }
  const fanG = assembly("fan", AX.z, 40, 0.14);
  round("fan.rotor", fanG, up(0, 24), 34, 39.5, 10, { material: "gunmetal", details: { ribs: { s0: 34.5, s1: 39, count: 14, tone: "lo" }, bolts: [{ s: 39.5, r: 0.01, count: 1, size: 3, tone: "lo" }] } });
  const sinkG = assembly("heatsink", AX.z, 30, 0.18);
  {
    const p = box("heatsink", sinkG, [-11, 11], [13, 35], [29.2, 34], { material: "steel" });
    let d = "";
    for (let i = 0; i < 8; i++) d += `M-10 ${-9 + i * 2.6}H10`;
    plane(p, [0, 24, 34.02], TOP.u, TOP.v, line(d, "lo"), AX.z);
  }
  const mainG = assembly("mainboard", AX.z, 20, 0.22);
  {
    const b = box("board.main", mainG, [-16, 16], [-16, 56], [26, 27.6], { material: "pcb", r: 2 });
    let d = "";
    for (let i = 0; i < 6; i++) d += `M${-14 + i * 2} 30V18L${-10 + i * 2} 12H${4 + i * 2}`;
    plane(b, [0, 20, 27.62], TOP.u, TOP.v, line(d, "lo"), AX.z);
    const chip = (n, x, y, w, h, label) => {
      const p = box(`board.${n}`, mainG, [x - w / 2, x + w / 2], [y - h / 2, y + h / 2], [27.6, 29.2], { material: "gunmetal", bevel: 0.2 });
      if (label) plane(p, [x, y, 29.22], TOP.u, TOP.v, text(0, 1.2, label, Math.min(w, h) / 4, { weight: 700 }), AX.z);
    };
    chip("soc", 0, 24, 16, 16, "SoC");
    chip("flash", -8, 2, 10, 12, "46GB");
    chip("ram", 8, 4, 9, 9, "RAM");
    box("board.sd", mainG, [8, 15], [40, 54], [27.6, 29.6], { material: "steel" });
  }
  const escG = assembly("esc", AX.z, 8, 0.3);
  {
    const b = box("board.esc", escG, [-16, 16], [-16, 40], [15, 16.6], { material: "pcb", r: 2 });
    plane(b, [0, 32, 16.62], TOP.u, TOP.v, text(0, 1.2, "ESC", 4, { weight: 700 }), AX.z);
    for (const [i, [x, y]] of [
      [-9, -6],
      [9, -6],
      [-9, 14],
      [9, 14],
    ].entries())
      box(`board.fet${i}`, escG, [x - 4, x + 4], [y - 3, y + 3], [16.6, 18], { material: "gunmetal" });
  }
  const antG = assembly("antennas", AX.z, 26, 0.2);
  for (const sx of [-1, 1]) round(`antenna.${sx > 0 ? "R" : "L"}`, antG, up(sx * 12, -18.4), 16, 40, 1.2, { material: "signal" });

  // ---- バッテリー（後ろへ抜ける） ----------------------------------------
  const battG = assembly("battery", NY, 70, 0.02);
  const battOut = T.group("battery.out", { parent: battG, slide: { direction: NY, travel: 60 } });
  groups["battery.out"] = battOut;
  {
    const p = box("battery.body", battOut, [-15, 15], [-86, -22], [16, 52], { material: "gunmetal", r: 4, bevel: 0.8 });
    plane(p, [0, -54, 52.02], TOP.u, TOP.v, text(0, -4, "2150 mAh", 3.6, { weight: 700 }) + text(0, 3, "14.76 V · Li-ion", 3) + line("M-11 12H11M-11 15H11", "faint"), AX.z);
    // 後ろの面: 残量 LED と電源ボタン
    const leds = [-7.5, -2.5, 2.5, 7.5].map((x) => `<circle cx="${x}" cy="4" r="1.2" style="fill:#3b3a3c"/>`).join("");
    plane(p, [0, -86.02, 34], BACK.u, BACK.v, leds + `<circle cx="0" cy="-6" r="3" class="iso-line" data-tone="lo" style="fill:none"/>`, NY);
    box("battery.contact", battOut, [-8, 8], [-22, -20], [26, 34], { material: "brass" });
  }
  anchors.battery = [0, -86, 34];

  // ---- ジンバルカメラ（前へ抜ける、上下に傾く） --------------------------
  const camG = assembly("camera", AX.y, 50, 0.06);
  for (const sx of [-1, 1]) box(`gimbal.yoke.${sx > 0 ? "R" : "L"}`, camG, sx > 0 ? [15, 18] : [-18, -15], [62, 80], [tray[1], 42], { material: "rubber", r: 1 });
  const tilt = hinge("gimbal", camG, [0, CAM.y, CAM.z], AX.x, [-20, 20]);
  groups.gimbal = tilt;
  {
    box("camera.body", tilt, [-13.5, 13.5], [63, 80], [21, 41], { material: "gunmetal", r: 4 });
    const F = frame([0, 0, CAM.z], AX.y, AX.z);
    round("camera.barrel", tilt, F, 80, 88, 8, { material: "rubber", details: { seams: [84] } });
    const g = round("camera.glass", tilt, F, 88, 89.4, 6.6, { material: "glass", details: { rings: [{ at: [89.4, 0, 0], r: 3.4, tone: "lo" }] } });
    void g;
  }
  anchors.camera = [0, 89, CAM.z];

  // ---- 底面: センサーと着陸パッド ------------------------------------------
  const sensG = assembly("sensors", NZ, 28, 0.05);
  for (const sx of [-1, 1]) round(`sensor.vision.${sx > 0 ? "R" : "L"}`, sensG, up(sx * 7, 52), 6, tray[0], 3.5, { material: "glass" });
  box("sensor.tof", sensG, [-5, 5], [-43, -37], [6.6, tray[0]], { material: "sensor" });
  const padG = assembly("pads", NZ, 40, 0);
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) round(`pad.${sx > 0 ? "R" : "L"}${sy > 0 ? "f" : "b"}`, padG, up(sx * 14, sy * 66), 2, tray[0], 5.5, { material: "rubber" });

  anchors.body = [0, 0, 30];
  anchors.top = [0, 22, cover];
  anchors.board = [0, 24, 30];
  anchors.bottom = [0, 0, 6];
  for (let i = 0; i <= 4; i++) features.push({ gimbal: -20 + i * 10 });
  for (let i = 0; i <= 4; i++) features.push({ "battery.out": i * 15 });
  for (let i = 0; i <= 5; i++) {
    const v = {};
    for (const tag of ["Rf", "Rb", "Lf", "Lb"]) v[`spin.${tag}`] = i * 24 * (tag === "Rf" || tag === "Lb" ? 1 : -1);
    features.push(v);
  }
  return { parts, groups, explode, root, anchors, features, counts: {} };
}
export function explodeValues(explode, apart, { stretch = 0.55 } = {}) {
  const out = {};
  for (const { name, travel, delay } of explode) {
    const t = Math.max(0, Math.min(1, (apart - delay * stretch) / (1 - stretch)));
    out[name] = travel * t * t * (3 - 2 * t);
  }
  return out;
}
