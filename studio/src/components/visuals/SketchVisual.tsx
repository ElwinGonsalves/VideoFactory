import React from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import type {LucideIcon} from 'lucide-react';
import type {Theme} from '../../theme';
import {resolveIcon} from './icons';
import {RoughDraw, shapes} from './Rough';
import {IconAt, Lines, Stage, designSize, wrapLines} from './common';
import type {VisualProps} from './common';

/** A big hand-drawn icon in a double rough circle that pops in. */
const IconRing: React.FC<{Icon: LucideIcon; cx: number; cy: number; d: number; theme: Theme; seed: number; pop: number}> = ({
  Icon, cx, cy, d, theme, seed, pop,
}) => (
  <>
    <RoughDraw drawable={shapes.circle(cx, cy, d, {strokeWidth: 6, seed: seed + 11})} color={theme.text} width={7} delay={2} duration={26} />
    <RoughDraw drawable={shapes.circle(cx, cy, d - 34, {seed: seed + 21, roughness: 2})} color={theme.accent} width={5} delay={10} duration={26} />
    <g transform={`translate(${cx} ${cy}) scale(${0.6 + 0.4 * pop}) translate(${-cx} ${-cy})`} opacity={pop}>
      <IconAt Icon={Icon} cx={cx} cy={cy} size={d * 0.5} color={theme.text} strokeWidth={1.5} />
    </g>
  </>
);

/** A label in a rough box with an arrow pointing at it, drawn on after `delay`. */
const LabelBox: React.FC<{label: string; i: number; x: number; y: number; w: number; h: number; chars: number; size: number;
  theme: Theme; seed: number; frame: number}> = ({label, i, x, y, w, h, chars, size, theme, seed, frame}) => {
  const delay = 30 + i * 16;
  return (
    <g>
      <RoughDraw drawable={shapes.rect(x, y, w, h, {seed: seed + 13 + i})} color={theme.text} width={5} delay={delay} duration={18} />
      <RoughDraw drawable={shapes.arrow(x - 56, y + h / 2, x - 8, y + h / 2, {seed: seed + 30 + i})}
        color={theme.accent} width={6} delay={delay + 6} duration={10} />
      {frame >= delay + 8 ? (
        <Lines x={x + w / 2} y={y + h / 2 + size * 0.34} lines={[wrapLines(label, chars, 1)[0]]} size={size}
          fill={theme.text} font={theme.font} weight={600} />
      ) : null}
    </g>
  );
};

/**
 * Whiteboard / headline art in one of 3 layouts picked by `seed % 3`, so consecutive sketch scenes and
 * different videos don't share a frame: 0 = icon in a circle with labels below/right, 1 = icon left with
 * labels (or the title) right, 2 = big title with a small icon badge and a bulleted list.
 * Labels come from visual.draw_cues or visual.items and draw on one after another.
 */
export const SketchVisual: React.FC<VisualProps> = ({visual, theme, ratio, seed = 0}) => {
  const {W, H, portrait} = designSize(ratio);
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const Icon = resolveIcon(visual.icon);
  const labels = (visual.draw_cues ?? visual.items ?? []).slice(0, 4);
  const title = visual.heading ?? visual.text ?? '';
  const pop = spring({frame: frame - 6, fps, config: {damping: 14}});
  const layout = seed % 3;
  const n = labels.length;

  if (layout === 1) {
    const d = portrait ? (n ? 380 : 420) : n ? 500 : 560;
    const cx = portrait ? 250 : 420;
    const cy = portrait ? 600 : 500;
    const boxW = portrait ? 470 : 640;
    const boxH = portrait ? 92 : 100;
    const step = portrait ? 112 : 140;
    const x = portrait ? W - boxW - 30 : 820;
    const sideSize = portrait ? 64 : 84;
    const sideLines = wrapLines(title, portrait ? 13 : 16, 4);
    return (
      <Stage ratio={ratio}>
        {n && title ? (
          <Lines x={W / 2} y={portrait ? 100 : 110} lines={wrapLines(title, portrait ? 20 : 40, 2)} size={portrait ? 68 : 64}
            fill={theme.text} font={theme.headingFont} />
        ) : null}
        <IconRing Icon={Icon} cx={cx} cy={cy} d={d} theme={theme} seed={seed} pop={pop} />
        {n ? (
          labels.map((label, i) => (
            <LabelBox key={`${label}-${i}`} label={label} i={i} x={x} y={cy - (n * step - (step - boxH)) / 2 + i * step}
              w={boxW} h={boxH} chars={portrait ? 16 : 26} size={portrait ? 40 : 44} theme={theme} seed={seed} frame={frame} />
          ))
        ) : (
          <g opacity={pop}>
            <Lines x={cx + d / 2 + 40} y={cy - ((sideLines.length - 1) * sideSize * 1.15) / 2 + sideSize * 0.34} lines={sideLines}
              size={sideSize} fill={theme.text} font={theme.headingFont} anchor="start" />
          </g>
        )}
      </Stage>
    );
  }

  if (layout === 2) {
    const badge = {cx: W / 2, cy: portrait ? 210 : 170, d: portrait ? 220 : 200};
    const size = 100;
    const lines = wrapLines(title, portrait ? 14 : 24, portrait ? 3 : 2);
    const y0 = portrait ? 440 : 380;
    const under = y0 + Math.max(0, lines.length - 1) * size * 1.15 + 50;
    const colW = (W - 160) / Math.max(1, n);
    return (
      <Stage ratio={ratio}>
        <RoughDraw drawable={shapes.circle(badge.cx, badge.cy, badge.d, {seed: seed + 11, fill: theme.accent, fillStyle: 'hachure', hachureGap: 18})}
          color={theme.accent} width={5} delay={0} duration={18} />
        <g transform={`translate(${badge.cx} ${badge.cy}) scale(${0.6 + 0.4 * pop}) translate(${-badge.cx} ${-badge.cy})`} opacity={pop}>
          <IconAt Icon={Icon} cx={badge.cx} cy={badge.cy} size={badge.d * 0.55} color={theme.text} strokeWidth={1.8} />
        </g>
        <g opacity={pop}>
          <Lines x={W / 2} y={y0} lines={lines} size={size} fill={theme.text} font={theme.headingFont} weight={800} />
        </g>
        <RoughDraw drawable={shapes.line(W / 2 - 300, under, W / 2 + 300, under, {seed: seed + 9})} color={theme.accent} width={10} delay={14} duration={16} />
        {labels.map((label, i) => {
          const delay = 30 + i * 14;
          const lx = portrait ? 170 : 80 + colW * (i + 0.5);
          const ly = portrait ? under + 100 + i * 90 : under + 140;
          return (
            <g key={`${label}-${i}`}>
              <RoughDraw drawable={shapes.circle(lx, portrait ? ly - 15 : ly - 70, 26, {seed: seed + 50 + i})} color={theme.accent} width={6} delay={delay} duration={8} />
              {frame >= delay + 4 ? (
                portrait ? (
                  <Lines x={lx + 40} y={ly} lines={[wrapLines(label, 28, 1)[0]]} size={46} fill={theme.text} font={theme.font} weight={600} anchor="start" />
                ) : (
                  <Lines x={lx} y={ly} lines={wrapLines(label, Math.max(8, Math.floor(colW / 26)), 2)} size={42} fill={theme.text} font={theme.font} weight={600} />
                )
              ) : null}
            </g>
          );
        })}
      </Stage>
    );
  }

  const circleD = n ? (portrait ? 400 : 440) : portrait ? 560 : 600;
  const cx = portrait ? W / 2 : n ? 460 : W / 2;
  const cy = portrait ? (n ? 500 : 640) : H / 2 + 20;
  const titleLines = wrapLines(title, portrait ? 20 : 30, 2);
  return (
    <Stage ratio={ratio}>
      {titleLines.length ? (
        <Lines x={portrait ? W / 2 : cx} y={portrait ? 100 : 110} lines={titleLines} size={portrait ? 68 : 64}
          fill={theme.text} font={theme.headingFont} anchor="middle" />
      ) : null}
      <IconRing Icon={Icon} cx={cx} cy={cy} d={circleD} theme={theme} seed={seed} pop={pop} />
      <RoughDraw drawable={shapes.line(cx - circleD * 0.45, cy + circleD / 2 + 30, cx + circleD * 0.45, cy + circleD / 2 + 30, {seed: seed + 9})}
        color={theme.accent} width={8} delay={24} duration={16} />
      {labels.map((label, i) => {
        const boxW = portrait ? 780 : 640;
        return (
          <LabelBox key={`${label}-${i}`} label={label} i={i} x={portrait ? (W - boxW) / 2 : 900} y={portrait ? 790 + i * 110 : 190 + i * 150}
            w={boxW} h={92} chars={30} size={44} theme={theme} seed={seed} frame={frame} />
        );
      })}
    </Stage>
  );
};
