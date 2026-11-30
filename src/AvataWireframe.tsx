import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import {useLayoutEffect, useEffect, useMemo, useState} from 'react';
import {
  cancelRender,
  continueRender,
  delayRender,
  Easing,
  interpolate,
  interpolateColors,
  random,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  DoubleSide,
  EdgesGeometry,
  Float32BufferAttribute,
  PerspectiveCamera,
  Plane,
  Vector3,
} from 'three';
import {STLLoader} from 'three/examples/jsm/loaders/STLLoader.js';

const clamp = {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
} as const;

// 飛び立ちの開始フレームと、機体が回転を止める向き（機首が奥を向く角度）
export const TAKEOFF = 215;
const NOSE_AWAY = 2.95;

const CYAN = '#38e8ff';

type AvataGeometry = {
  readonly solid: BufferGeometry;
  readonly edges: EdgesGeometry;
};

// STL（Z軸が上・実寸mm）を読み込み、Y軸が上・最大寸法2.4の大きさに正規化する
const useAvataGeometry = (): AvataGeometry | null => {
  const [handle] = useState(() => delayRender('Loading Avata 2 STL'));
  const [geometry, setGeometry] = useState<AvataGeometry | null>(null);

  useEffect(() => {
    new STLLoader()
      .loadAsync(staticFile('avata2.stl'))
      .then((solid) => {
        solid.center();
        solid.rotateX(-Math.PI / 2);
        solid.computeBoundingBox();
        const size = new Vector3();
        solid.boundingBox!.getSize(size);
        const scale = 2.4 / Math.max(size.x, size.y, size.z);
        solid.scale(scale, scale, scale);
        solid.center();
        setGeometry({solid, edges: new EdgesGeometry(solid, 28)});
        continueRender(handle);
      })
      .catch((err) => cancelRender(err));
  }, [handle]);

  return geometry;
};

const EnableLocalClipping: React.FC = () => {
  const gl = useThree((state) => state.gl);
  useLayoutEffect(() => {
    gl.localClippingEnabled = true;
  }, [gl]);
  return null;
};

const SPEED_LINES = 150;
const DUST = 180;

// 飛び立ちの間、カメラ脇を後方へ流れる光の筋
const SpeedLines: React.FC<{readonly frame: number}> = ({frame}) => {
  const data = useMemo(
    () =>
      Array.from({length: SPEED_LINES}, (_, i) => {
        const angle = random(`sl-a-${i}`) * Math.PI * 2;
        const radius = 1.1 + random(`sl-r-${i}`) * 2.6;
        return {
          x: Math.cos(angle) * radius,
          y: Math.sin(angle) * radius * 0.7,
          z: random(`sl-z-${i}`) * 26,
          len: 1.2 + random(`sl-l-${i}`) * 3,
        };
      }),
    [],
  );
  const geometry = useMemo(() => {
    const g = new BufferGeometry();
    g.setAttribute(
      'position',
      new BufferAttribute(new Float32Array(SPEED_LINES * 6), 3),
    );
    return g;
  }, []);

  useMemo(() => {
    const travel = interpolate(frame, [TAKEOFF, TAKEOFF + 90], [0, 110], {
      ...clamp,
      easing: Easing.in(Easing.quad),
    });
    const stretch = interpolate(frame, [TAKEOFF, TAKEOFF + 45], [0.2, 3.2], {
      ...clamp,
      easing: Easing.out(Easing.quad),
    });
    const array = geometry.attributes.position.array as Float32Array;
    data.forEach((d, i) => {
      const head = ((d.z + travel) % 26) - 20;
      const tail = head - d.len * stretch;
      array.set([d.x, d.y, head, d.x, d.y, tail], i * 6);
    });
    geometry.attributes.position.needsUpdate = true;
  }, [frame, data, geometry]);

  const opacity = interpolate(
    frame,
    [TAKEOFF + 8, TAKEOFF + 35, TAKEOFF + 80, TAKEOFF + 95],
    [0, 0.9, 0.9, 0],
    clamp,
  );

  if (opacity <= 0) {
    return null;
  }

  return (
    <lineSegments geometry={geometry} frustumCulled={false}>
      <lineBasicMaterial
        color="#a8f4ff"
        transparent
        opacity={opacity}
        blending={AdditiveBlending}
        depthWrite={false}
      />
    </lineSegments>
  );
};

// ゆっくり漂う光の粒
const Dust: React.FC<{readonly frame: number}> = ({frame}) => {
  const geometry = useMemo(() => {
    const g = new BufferGeometry();
    const array = new Float32Array(DUST * 3);
    for (let i = 0; i < DUST; i++) {
      array[i * 3] = (random(`d-x-${i}`) - 0.5) * 7;
      array[i * 3 + 1] = (random(`d-y-${i}`) - 0.5) * 4.4 - 1.2;
      array[i * 3 + 2] = (random(`d-z-${i}`) - 0.5) * 6;
    }
    g.setAttribute('position', new BufferAttribute(array, 3));
    return g;
  }, []);

  const opacity = interpolate(
    frame,
    [0, 50, TAKEOFF + 5, TAKEOFF + 30],
    [0, 0.8, 0.8, 0],
    clamp,
  );

  return (
    <points
      geometry={geometry}
      position={[0, frame * 0.006, 0]}
      frustumCulled={false}
    >
      <pointsMaterial
        color={CYAN}
        size={0.03}
        transparent
        opacity={opacity}
        blending={AdditiveBlending}
        depthWrite={false}
      />
    </points>
  );
};


const GRID_HALF = 24;

// 床と天井に広がるグリッド。手前へ流れ、飛び立ちでは加速する
const CyberGrid: React.FC<{readonly frame: number}> = ({frame}) => {
  const geometry = useMemo(() => {
    const points: number[] = [];
    for (let x = -GRID_HALF; x <= GRID_HALF; x++) {
      points.push(x, 0, 10, x, 0, -70);
    }
    for (let z = -70; z <= 10; z++) {
      points.push(-GRID_HALF, 0, z, GRID_HALF, 0, z);
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(points, 3));
    return g;
  }, []);

  const travel =
    frame * 0.015 +
    interpolate(frame, [TAKEOFF, TAKEOFF + 90], [0, 36], {
      ...clamp,
      easing: Easing.in(Easing.quad),
    });
  const offset = travel % 1;
  const opacity = interpolate(frame, [0, 45], [0, 1], clamp);

  return (
    <>
      <group position={[0, -1.5, offset]}>
        <lineSegments geometry={geometry} frustumCulled={false}>
          <lineBasicMaterial color={CYAN} transparent opacity={0.45 * opacity} />
        </lineSegments>
      </group>
      <group position={[0, 3.2, offset]}>
        <lineSegments geometry={geometry} frustumCulled={false}>
          <lineBasicMaterial color={CYAN} transparent opacity={0.2 * opacity} />
        </lineSegments>
      </group>
    </>
  );
};

const RAIN = 110;

// 奥で落下するデータの筋
const DataRain: React.FC<{readonly frame: number}> = ({frame}) => {
  const data = useMemo(
    () =>
      Array.from({length: RAIN}, (_, i) => ({
        x: (random(`r-x-${i}`) - 0.5) * 14,
        z: -2 - random(`r-z-${i}`) * 14,
        y0: random(`r-y-${i}`) * 9,
        len: 0.25 + random(`r-l-${i}`) * 0.9,
        v: 0.02 + random(`r-v-${i}`) * 0.05,
      })),
    [],
  );
  const geometry = useMemo(() => {
    const g = new BufferGeometry();
    g.setAttribute(
      'position',
      new BufferAttribute(new Float32Array(RAIN * 6), 3),
    );
    return g;
  }, []);

  useMemo(() => {
    const array = geometry.attributes.position.array as Float32Array;
    data.forEach((d, i) => {
      const y = 4 - ((d.y0 + frame * d.v) % 9);
      array.set([d.x, y, d.z, d.x, y + d.len, d.z], i * 6);
    });
    geometry.attributes.position.needsUpdate = true;
  }, [frame, data, geometry]);

  const opacity = interpolate(
    frame,
    [0, 50, TAKEOFF + 20, TAKEOFF + 60],
    [0, 0.6, 0.6, 0.15],
    clamp,
  );

  return (
    <lineSegments geometry={geometry} frustumCulled={false}>
      <lineBasicMaterial
        color={CYAN}
        transparent
        opacity={opacity}
        blending={AdditiveBlending}
        depthWrite={false}
      />
    </lineSegments>
  );
};

const Scene: React.FC<{readonly geometry: AvataGeometry}> = ({geometry}) => {
  const frame = useCurrentFrame();
  const camera = useThree((state) => state.camera);

  // --- 浮かび上がり：下から上へ走るスキャンライン（これより下だけが見える）
  const scanY = interpolate(frame, [10, 100], [-1.35, 1.35], {
    easing: Easing.bezier(0.5, 0, 0.25, 1),
    ...clamp,
  });
  // スキャンが終わったら、飛び立って高く上がっても切れないようにクリップ面を遠ざける
  const clipY = frame >= 102 ? 1000 : scanY;
  const plane = useMemo(
    () => new Plane(new Vector3(0, -1, 0), clipY),
    [clipY],
  );
  const scanning = frame > 10 && frame < 102;

  // --- 回転：ゆっくり始まり、途中で加速し、長い減速で奥向きにピタリと止まる
  const rotationY = interpolate(
    frame,
    [0, 170],
    [-0.9, NOSE_AWAY + Math.PI * 2],
    {
      easing: Easing.bezier(0.5, 0, 0.15, 1),
      ...clamp,
    },
  );
  const tiltX = interpolate(
    frame,
    [0, 170, 200, TAKEOFF + 5, TAKEOFF + 40, 300],
    [0.42, 0.3, 0.3, 0.55, -0.05, -0.12],
    {easing: Easing.inOut(Easing.quad), ...clamp},
  );
  const bob =
    Math.sin(frame / 14) *
    0.035 *
    interpolate(frame, [190, TAKEOFF - 2], [1, 0], clamp);
  const roll = Math.sin(frame / 25) * 0.04;

  // --- 飛び立ち：溜め（少し沈む）→ 加速して奥へ
  const liftY = interpolate(
    frame,
    [200, TAKEOFF - 2, TAKEOFF + 85],
    [0, -0.1, 9],
    {easing: Easing.in(Easing.quad), ...clamp},
  );
  const flyZ = interpolate(frame, [TAKEOFF, TAKEOFF + 85], [0, -80], {
    easing: Easing.in(Easing.cubic),
    ...clamp,
  });

  const lineColor = interpolateColors(
    frame,
    [TAKEOFF - 12, TAKEOFF + 6, TAKEOFF + 45],
    [CYAN, '#eaffff', CYAN],
  );

  // --- カメラ：ゆっくり寄り、飛び立ちでは追いかけて画角を広げ、軽く揺れる
  const camZ = interpolate(frame, [0, TAKEOFF, 300], [4.8, 4.0, 2.6], {
    easing: Easing.inOut(Easing.quad),
    ...clamp,
  });
  const camY = interpolate(frame, [0, TAKEOFF, 300], [1.0, 0.9, 0.5], {
    easing: Easing.inOut(Easing.quad),
    ...clamp,
  });
  const fov = interpolate(frame, [0, TAKEOFF, 300], [38, 38, 62], {
    easing: Easing.in(Easing.quad),
    ...clamp,
  });
  const shake =
    interpolate(
      frame,
      [TAKEOFF - 5, TAKEOFF + 20, 300],
      [0, 1, 0.25],
      clamp,
    ) * 0.014;

  useLayoutEffect(() => {
    const cam = camera as PerspectiveCamera;
    cam.fov = fov;
    cam.position.set(
      Math.sin(frame * 1.7) * shake,
      camY + Math.cos(frame * 2.3) * shake,
      camZ,
    );
    cam.lookAt(0, 0.05 + liftY * 0.6, flyZ * 0.3);
    cam.rotateZ(Math.sin(frame * 1.3) * shake * 1.5);
    cam.updateProjectionMatrix();
  }, [camera, frame, fov, camY, camZ, shake, liftY, flyZ]);

  // --- 足元のリング：回転が速まり、飛び立つ瞬間に衝撃波のように広がって消える
  const ringAngle = interpolate(frame, [0, TAKEOFF], [0, 14], {
    easing: Easing.in(Easing.quad),
    ...clamp,
  });
  const ringOpacity = interpolate(
    frame,
    [30, 70, TAKEOFF, TAKEOFF + 30],
    [0, 0.6, 0.8, 0],
    clamp,
  );
  const ringScale = interpolate(frame, [TAKEOFF, TAKEOFF + 30], [1, 2.4], {
    easing: Easing.out(Easing.cubic),
    ...clamp,
  });

  return (
    <>
      <EnableLocalClipping />
      <ambientLight intensity={1.1} />
      <directionalLight position={[3, 5, 4]} intensity={1.6} />
      <directionalLight position={[-4, 1, -3]} intensity={1.2} color="#38e8ff" />
      <fog attach="fog" args={['#05131f', 8, 45]} />
      <CyberGrid frame={frame} />
      <DataRain frame={frame} />
      <Dust frame={frame} />
      <SpeedLines frame={frame} />

      <group
        position={[0, 0.05 + bob + liftY, flyZ]}
        rotation={[tiltX, rotationY, roll]}
      >
        <mesh geometry={geometry.solid}>
          <meshStandardMaterial
            color="#59636a"
            roughness={0.55}
            metalness={0.15}
            clippingPlanes={[plane]}
            polygonOffset
            polygonOffsetFactor={1}
            polygonOffsetUnits={1}
          />
        </mesh>
        <lineSegments geometry={geometry.edges}>
          <lineBasicMaterial color={lineColor} clippingPlanes={[plane]} />
        </lineSegments>
      </group>

      {ringOpacity > 0 ? (
        <group
          position={[0, -1.0, 0]}
          rotation={[-Math.PI / 2, 0, 0]}
          scale={ringScale}
        >
          <mesh rotation={[0, 0, ringAngle]}>
            <ringGeometry args={[1.5, 1.52, 96, 1, 0, Math.PI * 1.2]} />
            <meshBasicMaterial
              color={CYAN}
              transparent
              opacity={ringOpacity}
              side={DoubleSide}
            />
          </mesh>
          <mesh rotation={[0, 0, -ringAngle * 0.7 + 2]}>
            <ringGeometry args={[1.72, 1.735, 96, 1, 0, Math.PI * 0.8]} />
            <meshBasicMaterial
              color={CYAN}
              transparent
              opacity={ringOpacity * 0.7}
              side={DoubleSide}
            />
          </mesh>
        </group>
      ) : null}

      {scanning ? (
        <mesh position={[0, scanY, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[1.45, 1.5, 128]} />
          <meshBasicMaterial
            color="#c6f8ff"
            transparent
            opacity={0.85}
            side={DoubleSide}
          />
        </mesh>
      ) : null}
    </>
  );
};

export const AvataWireframe: React.FC = () => {
  const {width, height} = useVideoConfig();
  const geometry = useAvataGeometry();

  if (!geometry) {
    return null;
  }

  return (
    <ThreeCanvas
      width={width}
      height={height}
      camera={{position: [0, 1.0, 4.8], fov: 38}}
    >
      <Scene geometry={geometry} />
    </ThreeCanvas>
  );
};
