import React from 'react';
import {AbsoluteFill, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig, delayRender, continueRender} from 'remotion';

// Шрифттерді рендерден бұрын жүктеу (әйтпесе кейбір кадрда мәтін шықпай қалады)
const fontHandle = delayRender('fonts');
Promise.all([
  new FontFace('IT', `url(${staticFile('fonts/InterTight-Bold.ttf')})`, {weight: '700'}),
  new FontFace('IT', `url(${staticFile('fonts/InterTight-ExtraBold.ttf')})`, {weight: '800'}),
].map((ff) => ff.load().then((l) => document.fonts.add(l)))).then(() => continueRender(fontHandle));
import W from './words.json';
import {SENTENCES, Sentence, Card} from './scenes';

// Reels safe zone (1080×1920): x 96–984, y 232–1393
const SX0 = 96, SX1 = 984, SY0 = 232, SY1 = 1393, SW = SX1 - SX0;
const DELAY = 0.1;           // сөз айтылғаннан кейін 0,1 с
const STAGGER = 0.25;        // элементтер арасы
const FACE = {x: 417, y: 860};
const BLUE = 'linear-gradient(135deg, #60A5FA 0%, #2563EB 55%, #1E3A8A 100%)';
const BG = 'linear-gradient(165deg, #030B1F 0%, #0B2A7A 55%, #2563EB 100%)';
const ACCENT = 'linear-gradient(90deg, #7DB8FF 0%, #CFE4FF 100%)';
const GLASS: React.CSSProperties = {
  background: 'linear-gradient(135deg, rgba(20, 40, 90, 0.78) 0%, rgba(6, 14, 34, 0.82) 100%)', border: '1.5px solid rgba(255,255,255,0.28)',
  boxShadow: '0 18px 50px rgba(0, 18, 70, 0.35), inset 0 1px 0 rgba(255,255,255,0.18)',
};

const fontCss = `
@font-face{font-family:'IT';src:url('${staticFile('fonts/InterTight-Bold.ttf')}');font-weight:700}
@font-face{font-family:'IT';src:url('${staticFile('fonts/InterTight-ExtraBold.ttf')}');font-weight:800}`;

const words = W.words as {t: string; at: number}[];
const wAt = (i: number) => words[i].at + DELAY;
const sStart = (k: number) => (k === 0 ? 0 : words[SENTENCES[k].from].at);
const sEnd = (k: number) => (k + 1 < SENTENCES.length ? sStart(k + 1) : W.total + 1);

const useT = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  return {f, fps, t: f / fps};
};
// spring overshoot
const pop = (f: number, fps: number, startSec: number) =>
  spring({frame: f - Math.round(startSec * fps), fps, config: {damping: 11, stiffness: 170, mass: 0.7}});

// Элементтердің шығу уақыты: сөз уақыты, бірақ алдыңғысынан кемінде 0,25 с кейін
const staggered = (ats: number[]) => {
  const out: number[] = [];
  ats.forEach((a, i) => out.push(i === 0 ? a : Math.max(a, out[i - 1] + STAGGER)));
  return out;
};

const Icon: React.FC<{k?: Card['icon']; size?: number}> = ({k = 'spark', size = 40}) => {
  const p: Record<string, React.ReactNode> = {
    spark: <path d="M12 1.5c.5 5.6 4.9 10 10.5 10.5-5.6.5-10 4.9-10.5 10.5C11.5 16.9 7.1 12.5 1.5 12 7.1 11.5 11.5 7.1 12 1.5z" fill="url(#g)" />,
    check: <path d="M4 12.5l5 5L20 6.5" stroke="url(#g)" strokeWidth={3.2} fill="none" strokeLinecap="round" strokeLinejoin="round" />,
    x: <path d="M6 6l12 12M18 6L6 18" stroke="#93C5FD" strokeWidth={3.2} strokeLinecap="round" />,
    money: <><circle cx={12} cy={12} r={9.5} stroke="url(#g)" strokeWidth={2.4} fill="none" /><path d="M12 6.5v11M15 9c-.6-1-1.7-1.4-3-1.4-1.7 0-3 .9-3 2.2 0 3 6 1.6 6 4.4 0 1.3-1.3 2.2-3 2.2-1.4 0-2.6-.5-3.1-1.5" stroke="url(#g)" strokeWidth={2} fill="none" strokeLinecap="round" /></>,
    users: <><circle cx={9} cy={8.5} r={3.5} stroke="url(#g)" strokeWidth={2.4} fill="none" /><path d="M2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5" stroke="url(#g)" strokeWidth={2.4} fill="none" strokeLinecap="round" /><circle cx={17} cy={9.5} r={2.6} stroke="url(#g)" strokeWidth={2} fill="none" /><path d="M17.5 14.3c2.3.3 3.7 1.9 4 4.4" stroke="url(#g)" strokeWidth={2} fill="none" strokeLinecap="round" /></>,
    target: <><circle cx={12} cy={12} r={9.5} stroke="url(#g)" strokeWidth={2.2} fill="none" /><circle cx={12} cy={12} r={5.5} stroke="url(#g)" strokeWidth={2.2} fill="none" /><circle cx={12} cy={12} r={1.9} fill="url(#g)" /></>,
    calendar: <><rect x={3} y={5} width={18} height={16} rx={3} stroke="url(#g)" strokeWidth={2.2} fill="none" /><path d="M3 10h18M8 3v4M16 3v4" stroke="url(#g)" strokeWidth={2.2} strokeLinecap="round" /></>,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24">
      <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#BFDBFE" /><stop offset="1" stopColor="#3B82F6" /></linearGradient></defs>
      {p[k]}
    </svg>
  );
};

const SendBtn: React.FC<{done: number; size?: number}> = ({done, size = 76}) => {
  const {f, fps, t} = useT();
  const on = t >= done;
  const s = on ? pop(f, fps, done) : 0;
  return (
    <div style={{width: size, height: size, borderRadius: size, background: BLUE, flexShrink: 0,
      display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: on ? 1 : 0.55,
      transform: `scale(${1 + 0.18 * Math.sin(Math.min(s, 1.2) * Math.PI)})`,
      boxShadow: on ? '0 0 0 6px rgba(59,130,246,0.25), 0 10px 30px rgba(37,99,235,0.55)' : 'none'}}>
      <svg width={size * 0.46} height={size * 0.46} viewBox="0 0 24 24" style={{transform: `translateY(${-6 * Math.min(s, 1)}px)`}}>
        <path d="M12 20V5M5.5 11.5L12 5l6.5 6.5" stroke="#fff" strokeWidth={3.2} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  );
};

// ChatGPT-тәрізді input-пилюля, сөзбе-сөз толады
const Pill: React.FC<{k: number}> = ({k}) => {
  const {f, fps, t} = useT();
  const s = SENTENCES[k];
  const ids = Array.from({length: s.to - s.from + 1}, (_, i) => s.from + i);
  const shown = ids.filter((i) => words[i].t !== '' && t >= wAt(i));
  const appear = pop(f, fps, sStart(k));
  const done = wAt(s.to) + 0.35;
  return (
    <div style={{position: 'absolute', left: SX0, width: SW, bottom: 1920 - SY1, ...GLASS, borderRadius: 46,
      padding: '18px 18px 18px 30px', display: 'flex', alignItems: 'flex-end', gap: 18,
      transform: `translateY(${(1 - appear) * 40}px) scale(${0.94 + 0.06 * appear})`, transformOrigin: '50% 100%', opacity: Math.min(1, appear * 1.5)}}>
      <div style={{paddingBottom: 18}}><Icon k="spark" size={38} /></div>
      <div style={{flex: 1, maxHeight: 3 * 58, overflow: 'hidden', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end',
        minHeight: 56, paddingBottom: 10}}>
        <div style={{fontFamily: 'IT', fontWeight: 700, fontSize: 44, lineHeight: '58px', color: '#fff'}}>
          
          {shown.map((i) => {
            const p = pop(f, fps, wAt(i));
            return (
              <span key={i} style={{display: 'inline-block', marginRight: 12, opacity: Math.min(1, p * 1.6),
                transform: `translateY(${(1 - p) * 18}px) scale(${0.85 + 0.15 * p})`}}>{words[i].t}</span>
            );
          })}
          {t < done && shown.length > 0 && Math.floor(t * 2.2) % 2 === 0 && (
            <span style={{display: 'inline-block', width: 3, height: 40, background: '#93C5FD', verticalAlign: -6}} />
          )}
        </div>
      </div>
      <SendBtn done={done} />
    </div>
  );
};

const Speaker: React.FC<{zoom: number; split?: boolean}> = ({zoom, split}) => {
  const v = <OffthreadVideo src={staticFile('cut.mp4')} style={{width: 1080, height: 1920}} />;
  if (split) {
    return (
      <AbsoluteFill>
        <AbsoluteFill style={{background: BG}} />
        <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 960, overflow: 'hidden'}}>
          <div style={{position: 'absolute', top: -(FACE.y - 520), left: 0}}>{v}</div>
        </div>
        <div style={{position: 'absolute', left: 0, top: 958, width: 1080, height: 4, background: BLUE}} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <div style={{width: 1080, height: 1920, transform: `scale(${zoom})`, transformOrigin: `${FACE.x}px ${FACE.y}px`}}>{v}</div>
    </AbsoluteFill>
  );
};

const Cards: React.FC<{s: Sentence; top: number}> = ({s, top}) => {
  const {f, fps, t} = useT();
  const cards = s.cards || [];
  const at = staggered(cards.map((c) => wAt(c.w)));
  let stackY = top;
  return (
    <>
      {cards.map((c, i) => {
        if (t < at[i]) {
          if (c.side === 'top' || !c.side) stackY += 116;
          return null;
        }
        const p = pop(f, fps, at[i]);
        const side = c.side || 'top';
        const half = (SW - 24) / 2;
        let style: React.CSSProperties;
        let from = '';
        if (side === 'left') {
          style = {left: SX0, top: top + 20, width: half};
          from = `translateX(${(1 - p) * -260}px)`;
        } else if (side === 'right') {
          style = {left: SX0 + half + 24, top: top + 20, width: half};
          from = `translateX(${(1 - p) * 260}px)`;
        } else {
          style = {left: SX0, top: stackY, maxWidth: SW};
          stackY += 116;
          from = `translateY(${(1 - p) * -40}px)`;
        }
        return (
          <div key={i} style={{position: 'absolute', ...style, ...GLASS, borderRadius: 30, padding: '20px 28px',
            display: 'flex', alignItems: 'center', gap: 18, opacity: Math.min(1, p * 1.6), transform: `${from} scale(${0.9 + 0.1 * p})`,
            transformOrigin: side === 'right' ? '100% 50%' : '0% 50%'}}>
            <Icon k={c.icon} size={44} />
            <div style={{fontFamily: 'IT', fontWeight: 800, fontSize: 40, color: '#fff', whiteSpace: 'nowrap'}}>{c.t}</div>
          </div>
        );
      })}
    </>
  );
};

const fit = (txt: string, max: number) => Math.min(max, SW / (txt.length * 0.52));

const Kinetic: React.FC<{s: Sentence; cy?: number}> = ({s, cy = 780}) => {
  const {f, fps, t} = useT();
  const lines = s.kin!.lines;
  const at = staggered(lines.map((l) => wAt(l.w)));
  return (
    <AbsoluteFill style={{background: BG}}>
      <div style={{position: 'absolute', left: SX0, width: SW, top: SY0, height: SY1 - SY0 - 240,
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 6}}>
        {lines.map((l, i) => {
          if (t < at[i]) return <div key={i} style={{height: fit(l.t, 170) * 1.15}} />;
          const p = pop(f, fps, at[i]);
          const fs = fit(l.t, l.accent ? 190 : 120);
          return (
            <div key={i} style={{fontFamily: 'IT', fontWeight: 800, fontSize: fs, lineHeight: 1.12, textAlign: 'center',
              color: '#fff', letterSpacing: -fs * 0.02, opacity: Math.min(1, p * 1.6),
              transform: `translateY(${(1 - p) * 60}px) scale(${0.7 + 0.3 * p})`,
              ...(l.accent ? {background: ACCENT, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent'} : {})}}>
              {l.t}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const CTA: React.FC<{k: number}> = ({k}) => {
  const {f, fps, t} = useT();
  const s = SENTENCES[k];
  // жоғарғы жол: «дәл қазір сілтемеге өтіп» — сөзбе-сөз
  const head = [s.from, s.from + 1];
  const typed = words.slice(s.from + 2, s.to + 1).map((w) => w.t).filter(Boolean).join(' ');
  const t0 = wAt(s.from + 2), t1 = wAt(s.to) + 0.45;
  const n = Math.max(0, Math.min(typed.length, Math.floor(((t - t0) / (t1 - t0)) * typed.length)));
  const appear = pop(f, fps, sStart(k));
  const glow = 0.5 + 0.5 * Math.sin(t * 3);
  return (
    <AbsoluteFill style={{background: 'radial-gradient(circle at 50% 42%, #173B9C 0%, #071434 45%, #02060F 100%)'}}>
      <div style={{position: 'absolute', left: SX0, width: SW, top: 470, display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '0 18px'}}>
        {head.filter((i) => t >= wAt(i)).map((i) => {
          const p = pop(f, fps, wAt(i));
          return <span key={i} style={{fontFamily: 'IT', fontWeight: 800, fontSize: 76, color: '#fff', opacity: Math.min(1, p * 1.6),
            transform: `translateY(${(1 - p) * 30}px) scale(${0.8 + 0.2 * p})`, display: 'inline-block'}}>{words[i].t}</span>;
        })}
      </div>
      <div style={{position: 'absolute', left: SX0, width: SW, top: 760, ...GLASS, background: 'rgba(255,255,255,0.08)', borderRadius: 60,
        padding: '24px 24px 24px 36px', display: 'flex', alignItems: 'center', gap: 20,
        boxShadow: `0 0 ${40 + 40 * glow}px rgba(59,130,246,${0.35 + 0.25 * glow})`,
        transform: `scale(${0.9 + 0.1 * appear})`, opacity: Math.min(1, appear * 1.5)}}>
        <Icon k="spark" size={48} />
        <div style={{flex: 1, fontFamily: 'IT', fontWeight: 700, fontSize: 52, color: '#fff', minHeight: 64, lineHeight: '64px'}}>
          {typed.slice(0, n)}
          {Math.floor(t * 2.4) % 2 === 0 && <span style={{display: 'inline-block', width: 4, height: 50, background: '#93C5FD', marginLeft: 4, verticalAlign: -8}} />}
        </div>
        <SendBtn done={t1 + 0.1} size={92} />
      </div>
    </AbsoluteFill>
  );
};

export const Reel: React.FC = () => {
  const {t} = useT();
  let k = 0;
  while (k + 1 < SENTENCES.length && t >= sStart(k + 1)) k++;
  const s = SENTENCES[k];
  const kinOn = s.kin && t >= wAt(s.kin.w);
  return (
    <AbsoluteFill style={{background: '#000'}}>
      {s.layout === 'cta' ? (
        <>
          <Speaker zoom={1} />
          <CTA k={k} />
        </>
      ) : (
        <>
          <Speaker zoom={s.zoom || 1} split={s.layout === 'split'} />
          {(s.layout === 'full' || kinOn) && <Kinetic s={s} />}
          {!kinOn && s.layout !== 'full' && <Cards s={s} top={s.layout === 'split' ? 1010 : 260} />}
          <Pill k={k} />
        </>
      )}
    </AbsoluteFill>
  );
};
