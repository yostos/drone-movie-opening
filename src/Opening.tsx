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

// 1つ分のカウント（36フレーム = 1.2秒）。下から浮かび上がり、ピントが合い、ぼけて消える
const CountNumber: React.FC<{readonly value: string}> = ({value}) => {
  const frame = useCurrentFrame();

  return (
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
        opacity: interpolate(frame, [0, 10, 26, 36], [0, 1, 1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
        translate: interpolate(frame, [0, 16], ['0px 70px', '0px 0px'], {
          easing: Easing.bezier(0.15, 0.9, 0.2, 1),
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
        scale: interpolate(frame, [0, 16, 36], [1.14, 1, 0.92], {
          easing: Easing.bezier(0.15, 0.9, 0.2, 1),
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }),
        filter: `drop-shadow(0 0 26px rgba(40,190,255,0.9)) blur(${interpolate(frame, [0, 10, 26, 36], [26, 0, 0, 14], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })}px)`,
      }}
    >
      {value}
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
        <Sequence name="Count 5" from={45} durationInFrames={36}>
          <CountNumber value="5" />
        </Sequence>
        <Sequence name="Count 4" from={81} durationInFrames={36}>
          <CountNumber value="4" />
        </Sequence>
        <Sequence name="Count 3" from={117} durationInFrames={36}>
          <CountNumber value="3" />
        </Sequence>
        <Sequence name="Count 2" from={153} durationInFrames={36}>
          <CountNumber value="2" />
        </Sequence>
        <Sequence name="Count 1" from={189} durationInFrames={36}>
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
            opacity: interpolate(frame, [212, 217, 245], [0, 0.7, 0], {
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
              [0, 15, durationInFrames - 25, durationInFrames],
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
