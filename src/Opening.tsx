import {loadFont as loadOrbitron} from '@remotion/google-fonts/Orbitron';
import {Audio} from '@remotion/media';
import {
  AbsoluteFill,
  Easing,
  Interactive,
  interpolate,
  Sequence,
  staticFile,
  Track,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {AvataWireframe} from './AvataWireframe';

const {fontFamily: orbitronFamily} = loadOrbitron('normal', {
  weights: ['700'],
  subsets: ['latin'],
});

// 1つ分のカウント（24フレーム = 0.8秒）。
// 出：声に合わせて素早く現れ（5フレーム）、下から浮かび上がってピントが合う（14フレーム、減速）
// 消：加速しながら縮み、ぼけて消える（10フレーム）。出のほうが長い
const CountNumber: React.FC<{readonly value: string}> = ({value}) => {
  const frame = useCurrentFrame();

  return (
    <Interactive.Div
      name="Count exit"
      style={{
        position: 'absolute',
        inset: 0,
        opacity: interpolate(frame, [14, 24], [1, 0], {
          easing: Easing.bezier(0.3, 0, 1, 1),
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
        scale: interpolate(frame, [14, 24], [1, 0.94], {
          easing: Easing.bezier(0.3, 0, 1, 1),
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
        filter: `drop-shadow(0 0 26px rgba(40,190,255,0.9)) blur(${interpolate(frame, [14, 24], [0, 14], {
          easing: Easing.bezier(0.3, 0, 1, 1),
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })}px)`,
      }}
    >
      <Interactive.Div
        name="Count number"
        style={{
          position: 'absolute',
          left: 0,
          width: 1920,
          top: 130,
          textAlign: 'center',
          fontFamily: orbitronFamily,
          fontWeight: 700,
          fontSize: 760,
          lineHeight: '760px',
          color: 'rgba(56,232,255,0.07)',
          WebkitTextStroke: '3px #38e8ff',
          opacity: interpolate(frame, [0, 5], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          translate: interpolate(frame, [0, 14], ['0px 70px', '0px 0px'], {
            easing: Easing.bezier(0.05, 0.7, 0.1, 1),
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          scale: interpolate(frame, [0, 14], [1.14, 1], {
            easing: Easing.bezier(0.05, 0.7, 0.1, 1),
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
          filter: `blur(${interpolate(frame, [0, 8], [26, 0], {
            easing: Easing.bezier(0.05, 0.7, 0.1, 1),
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          })}px)`,
        }}
      >
        {value}
      </Interactive.Div>
    </Interactive.Div>
  );
};

export const Opening: React.FC = () => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();

  return (
    <AbsoluteFill style={{backgroundColor: '#020912'}}>
      <Track name="Background">
        <Interactive.Div
          name="Background glow"
          style={{
            position: 'absolute',
            inset: 0,
            background:
              'radial-gradient(ellipse at 50% 46%, #0c3c50 0%, #06192a 50%, #020912 100%)',
          }}
        />
      </Track>

      {/* 3Dモデルは毎フレーム計算で動くため、Studioでは個別編集できません */}
      <Track name="Avata 2 wireframe">
        <Interactive.Div
          name="Avata 2 wireframe"
          style={{
            position: 'absolute',
            inset: 0,
            filter:
              'drop-shadow(0 0 5px rgba(56,232,255,0.8)) drop-shadow(0 0 24px rgba(30,150,255,0.5))',
          }}
        >
          <AvataWireframe />
        </Interactive.Div>
      </Track>

      {/* カウントダウンは機体の前面に重ねる */}
      <Track name="Countdown">
        <Sequence name="Count 5" from={20} durationInFrames={24}>
          <CountNumber value="5" />
        </Sequence>
        <Sequence name="Count 4" from={44} durationInFrames={24}>
          <CountNumber value="4" />
        </Sequence>
        <Sequence name="Count 3" from={68} durationInFrames={24}>
          <CountNumber value="3" />
        </Sequence>
        <Sequence name="Count 2" from={92} durationInFrames={24}>
          <CountNumber value="2" />
        </Sequence>
        <Sequence name="Count 1" from={116} durationInFrames={24}>
          <CountNumber value="1" />
        </Sequence>
      </Track>

      {/* 効果音（スキャン、回転、ロボット声のカウント、飛び立ち）は1本にミックス済み */}
      <Track name="Sound effects">
        <Audio name="Opening sound effects" src={staticFile('opening-sfx.wav')} />
      </Track>

      <Track name="Scanlines">
        <Interactive.Div
          name="Scanlines"
          style={{
            position: 'absolute',
            inset: 0,
            opacity: 0.35,
            backgroundImage:
              'repeating-linear-gradient(0deg, rgba(0,0,0,0.35) 0px, rgba(0,0,0,0.35) 1px, rgba(0,0,0,0) 3px, rgba(0,0,0,0) 4px)',
          }}
        />
      </Track>

      <Track name="Takeoff flash">
        <Interactive.Div
          name="Takeoff flash"
          style={{
            position: 'absolute',
            inset: 0,
            background:
              'radial-gradient(ellipse at 50% 50%, #eaffff 0%, rgba(90,220,255,0.6) 40%, rgba(90,220,255,0) 75%)',
            opacity: interpolate(frame, [147, 152, 178], [0, 0.5, 0], {
              extrapolateLeft: 'clamp',
              extrapolateRight: 'clamp',
            }),
          }}
        />
      </Track>

      <Track name="Fade">
        <Interactive.Div
          name="Fade in and out"
          style={{
            position: 'absolute',
            inset: 0,
            backgroundColor: '#000000',
            opacity: interpolate(
              frame,
              [0, 12, durationInFrames - 25, durationInFrames],
              [1, 0, 0, 1],
              {
                extrapolateLeft: 'clamp',
                extrapolateRight: 'clamp',
              },
            ),
          }}
        />
      </Track>
    </AbsoluteFill>
  );
};
