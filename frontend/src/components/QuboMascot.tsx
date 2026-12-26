import React from 'react';

/**
 * ADEPTIA — Tim 5 Maskot Unik & Berbeda Siluet (terinspirasi energi D TEAM!)
 * Palet tetap mengikuti Miomo by Meimo & Nongnoi Pikkumi:
 *   Sky #6CC2EC · Cream #FFFBF4 · Indigo #3B4D9B · Butter #FCE68A
 *   Tangerine #E97E33 · Matcha #8FC46A · Berry #EB645A · Cocoa #4A3531
 *
 * 1. Tiko  — Makhluk telinga lebar bertopi berry (Fokus & Mencatat)
 * 2. Buka  — Si pemalu bertopi menara oranye & hati pink (Rasa Aman & Tekun)
 * 3. Moni  — Komputer CRT retro berbadan biru (Otak AI / NLP Utama)
 * 4. Fiko  — Rubah bermata matcha berkilau (Cerdik & Adaptif)
 * 5. Zapi  — Bintang percikan ide kuning (Aha Moment & Tantangan)
 */

const WalkingTiko: React.FC<{ x: number; y: number; scale?: number }> = ({ x, y, scale = 1 }) => (
  <g transform={`translate(${x}, ${y}) scale(${scale})`}>
    <ellipse cx="0" cy="64" rx="28" ry="6" fill="#3B4D9B" opacity="0.2" />
    <g className="animate-walk-1">
      {/* Legs & white sneakers */}
      <g className="animate-leg-a">
        <rect x="-13" y="42" width="10" height="14" rx="5" fill="#52BC8A" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="-10" cy="57" rx="11" ry="6" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.8" />
      </g>
      <g className="animate-leg-b">
        <rect x="4" y="42" width="10" height="14" rx="5" fill="#52BC8A" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="10" cy="57" rx="11" ry="6" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.8" />
      </g>
      {/* Wide round listening ears */}
      <ellipse cx="-26" cy="14" rx="11" ry="14" fill="#F4C443" stroke="#4A3531" strokeWidth="3" />
      <ellipse cx="-25" cy="14" rx="5.5" ry="7.5" fill="#FDE6C4" />
      <ellipse cx="26" cy="14" rx="11" ry="14" fill="#F4C443" stroke="#4A3531" strokeWidth="3" />
      <ellipse cx="25" cy="14" rx="5.5" ry="7.5" fill="#FDE6C4" />
      {/* Little arms */}
      <path d="M-20 26 C-30 32, -28 42, -18 42" fill="#52BC8A" stroke="#4A3531" strokeWidth="2.8" strokeLinecap="round" />
      <path d="M20 26 C30 32, 28 42, 18 42" fill="#52BC8A" stroke="#4A3531" strokeWidth="2.8" strokeLinecap="round" />
      {/* Teal/matcha rounded body */}
      <rect x="-22" y="-6" width="44" height="50" rx="20" fill="#52BC8A" stroke="#4A3531" strokeWidth="3" />
      {/* Cute berry beanie hat with knob */}
      <path d="M-22 -2 C-22 -22, 22 -22, 22 -2 Z" fill="#EB645A" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
      <rect x="-25" y="-5" width="50" height="8" rx="4" fill="#EB645A" stroke="#4A3531" strokeWidth="2.8" />
      <circle cx="0" cy="-21" r="5" fill="#EB645A" stroke="#4A3531" strokeWidth="2.6" />
      {/* Bright oval eyes */}
      <ellipse cx="-8" cy="15" rx="6.5" ry="8.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
      <ellipse cx="-7" cy="15" rx="3.2" ry="4.5" fill="#2C3454" />
      <ellipse cx="8" cy="15" rx="6.5" ry="8.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
      <ellipse cx="7" cy="15" rx="3.2" ry="4.5" fill="#2C3454" />
      <path d="M-4 27 Q0 30 4 27" fill="none" stroke="#4A3531" strokeWidth="2.4" strokeLinecap="round" />
    </g>
  </g>
);

const WalkingBuka: React.FC<{ x: number; y: number; scale?: number }> = ({ x, y, scale = 1 }) => (
  <g transform={`translate(${x}, ${y}) scale(${scale})`}>
    <ellipse cx="0" cy="70" rx="32" ry="6.5" fill="#3B4D9B" opacity="0.2" />
    <g className="animate-walk-2">
      {/* Feet */}
      <g className="animate-leg-a">
        <ellipse cx="-11" cy="64" rx="11" ry="6" fill="#3B4254" stroke="#4A3531" strokeWidth="2.6" />
      </g>
      <g className="animate-leg-b">
        <ellipse cx="11" cy="64" rx="11" ry="6" fill="#3B4254" stroke="#4A3531" strokeWidth="2.6" />
      </g>
      {/* Cute shy charcoal critter underneath */}
      <rect x="-20" y="34" width="40" height="28" rx="14" fill="#3B4254" stroke="#4A3531" strokeWidth="3" />
      {/* Tiny hands */}
      <circle cx="-23" cy="51" r="6" fill="#3B4254" stroke="#4A3531" strokeWidth="2.6" />
      <circle cx="23" cy="51" r="6" fill="#3B4254" stroke="#4A3531" strokeWidth="2.6" />
      {/* Cozy white eyes peeking under tower hat */}
      <ellipse cx="-7" cy="46" rx="4.5" ry="5.5" fill="#FFFFFF" />
      <ellipse cx="7" cy="46" rx="4.5" ry="5.5" fill="#FFFFFF" />
      <path d="M-4 54 Q0 57 4 54" fill="none" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" />

      {/* Warm terracotta tower/brick hat */}
      <path
        d="M-26 30 L-20 -18 C-18 -26, 18 -26, 20 -18 L26 30 Z"
        fill="#E97E33"
        stroke="#4A3531"
        strokeWidth="3.2"
        strokeLinejoin="round"
      />
      <rect x="-32" y="25" width="64" height="14" rx="7" fill="#E97E33" stroke="#4A3531" strokeWidth="3.2" />
      {/* Cozy little brick window & marks */}
      <rect x="2" y="-2" width="14" height="10" rx="3" fill="#4A3531" />
      <path d="M-16 8 H-8 M-12 8 V16 M-18 16 H-6" stroke="#4A3531" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M6 -14 H14" stroke="#4A3531" strokeWidth="2.2" strokeLinecap="round" />

      {/* Smiling pink heart perched on top! */}
      <g transform="translate(2, -33)">
        <g className="animate-flag">
          <path
            d="M0 10 C-14 0, -14 -12, -5 -12 C-1 -12, 0 -8, 0 -6 C0 -8, 1 -12, 5 -12 C14 -12, 14 0, 0 10 Z"
            fill="#F5A6BC"
            stroke="#4A3531"
            strokeWidth="2.6"
            strokeLinejoin="round"
          />
          <circle cx="-3.5" cy="-4" r="1.3" fill="#4A3531" />
          <circle cx="3.5" cy="-4" r="1.3" fill="#4A3531" />
          <path d="M-2.2 -1 Q0 1.2 2.2 -1" fill="none" stroke="#4A3531" strokeWidth="1.5" strokeLinecap="round" />
        </g>
      </g>
    </g>
  </g>
);

const WalkingMoni: React.FC<{ x: number; y: number; scale?: number }> = ({ x, y, scale = 1 }) => (
  <g transform={`translate(${x}, ${y}) scale(${scale})`}>
    <ellipse cx="0" cy="88" rx="40" ry="7.5" fill="#3B4D9B" opacity="0.22" />
    <g className="animate-walk-3">
      {/* Flying retro berry scarf behind (outer outline then fill) */}
      <path d="M12 24 C34 30, 32 58, 22 72" fill="none" stroke="#4A3531" strokeWidth="14" strokeLinecap="round" />
      <path d="M12 24 C34 30, 32 58, 22 72" fill="none" stroke="#EB645A" strokeWidth="8.5" strokeLinecap="round" />
      <path d="M10 26 C26 36, 42 54, 34 68" fill="none" stroke="#4A3531" strokeWidth="13" strokeLinecap="round" />
      <path d="M10 26 C26 36, 42 54, 34 68" fill="none" stroke="#EB645A" strokeWidth="7.5" strokeLinecap="round" />

      {/* Legs & chunky white sneakers */}
      <g className="animate-leg-a">
        <rect x="-15" y="54" width="12" height="22" rx="5" fill="#58A8EB" stroke="#4A3531" strokeWidth="3" />
        <path d="M-24 72 C-24 64, 0 64, 0 76 C0 83, -24 83, -24 76 Z" fill="#FFFFFF" stroke="#4A3531" strokeWidth="3" />
      </g>
      <g className="animate-leg-b">
        <rect x="4" y="54" width="12" height="22" rx="5" fill="#58A8EB" stroke="#4A3531" strokeWidth="3" />
        <path d="M0 72 C0 64, 24 64, 24 76 C24 83, 0 83, 0 76 Z" fill="#FFFFFF" stroke="#4A3531" strokeWidth="3" />
      </g>

      {/* Arms waving cheerfully (outer outline then fill) */}
      <path d="M-16 32 L-40 20" stroke="#4A3531" strokeWidth="16" strokeLinecap="round" />
      <path d="M-16 32 L-40 20" stroke="#58A8EB" strokeWidth="10" strokeLinecap="round" />
      <circle cx="-44" cy="18" r="8" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.8" />
      <path d="M16 32 L40 20" stroke="#4A3531" strokeWidth="16" strokeLinecap="round" />
      <path d="M16 32 L40 20" stroke="#58A8EB" strokeWidth="10" strokeLinecap="round" />
      <circle cx="44" cy="18" r="8" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.8" />

      {/* Sky-blue jumpsuit torso */}
      <rect x="-18" y="22" width="36" height="36" rx="14" fill="#58A8EB" stroke="#4A3531" strokeWidth="3.2" />
      {/* Tiny sunny A badge */}
      <circle cx="8" cy="36" r="5" fill="#FCE68A" stroke="#4A3531" strokeWidth="2" />

      {/* Retro CRT Computer Monitor Head! */}
      {/* Back cone bump */}
      <path d="M26 -30 L52 -20 L52 4 L26 14 Z" fill="#C9D6E3" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
      <circle cx="52" cy="-8" r="8" fill="#C9D6E3" stroke="#4A3531" strokeWidth="3" />
      {/* Main rounded monitor casing */}
      <rect x="-42" y="-42" width="84" height="68" rx="22" fill="#DCE5EE" stroke="#4A3531" strokeWidth="3.4" />
      {/* Dark CRT Screen */}
      <rect x="-32" y="-32" width="64" height="48" rx="14" fill="#2C3454" stroke="#4A3531" strokeWidth="2.6" />
      {/* Expressive glossy white oval eyes */}
      <ellipse cx="-11" cy="-9" rx="8.5" ry="13" fill="#FFFFFF" />
      <ellipse cx="-9" cy="-9" rx="4" ry="7" fill="#2C3454" />
      <ellipse cx="11" cy="-9" rx="8.5" ry="13" fill="#FFFFFF" />
      <ellipse cx="9" cy="-9" rx="4" ry="7" fill="#2C3454" />
      {/* Cute berry nose */}
      <circle cx="0" cy="-1" r="4.2" fill="#EB645A" stroke="#4A3531" strokeWidth="1.5" />
    </g>
  </g>
);

const WalkingFiko: React.FC<{ x: number; y: number; scale?: number }> = ({ x, y, scale = 1 }) => (
  <g transform={`translate(${x}, ${y}) scale(${scale})`}>
    <ellipse cx="0" cy="76" rx="30" ry="6.5" fill="#3B4D9B" opacity="0.2" />
    <g className="animate-walk-1">
      {/* Striped fox tail */}
      <path d="M12 46 C36 42, 46 28, 42 18 C36 12, 24 24, 12 36 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
      <path d="M41 19 C36 13, 30 18, 28 24 C34 24, 38 26, 41 28 C43 24, 43 21, 41 19 Z" fill="#FFFBF4" />

      {/* Orange boots & legs */}
      <g className="animate-leg-a">
        <path d="M-17 48 L-17 66 C-17 72, -3 72, -3 66 L-3 48 Z" fill="#F49B4E" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="-10" cy="69" rx="11" ry="6" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.6" />
      </g>
      <g className="animate-leg-b">
        <path d="M3 48 L3 66 C3 72, 17 72, 17 66 L17 48 Z" fill="#F49B4E" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="10" cy="69" rx="11" ry="6" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.6" />
      </g>

      {/* Cute tunic & swinging arms (outer outline then fill) */}
      <path d="M-16 32 L-28 46" stroke="#4A3531" strokeWidth="13" strokeLinecap="round" />
      <path d="M-16 32 L-28 46" stroke="#FDE0D2" strokeWidth="7.5" strokeLinecap="round" />
      <path d="M16 32 L28 46" stroke="#4A3531" strokeWidth="13" strokeLinecap="round" />
      <path d="M16 32 L28 46" stroke="#FDE0D2" strokeWidth="7.5" strokeLinecap="round" />
      <path d="M-15 26 L15 26 L20 50 L-20 50 Z" fill="#F49B4E" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />

      {/* Fox hair & side pigtails */}
      <ellipse cx="-26" cy="14" rx="10" ry="7" transform="rotate(-25 -26 14)" fill="#E97E33" stroke="#4A3531" strokeWidth="2.8" />
      <ellipse cx="26" cy="14" rx="10" ry="7" transform="rotate(25 26 14)" fill="#E97E33" stroke="#4A3531" strokeWidth="2.8" />

      {/* Pointed fox ears */}
      <path d="M-28 -14 C-32 -38, -22 -46, -6 -32 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
      <path d="M28 -14 C32 -38, 22 -46, 6 -32 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />

      {/* Peach-cream rounded fox head */}
      <ellipse cx="0" cy="-4" rx="30" ry="26" fill="#FDE0D2" stroke="#4A3531" strokeWidth="3.2" />
      {/* Tangerine forehead tuft */}
      <path d="M-24 -16 Q0 -36 24 -16 Q8 -20 0 -10 Q-8 -20 -24 -16 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="2.4" strokeLinejoin="round" />

      {/* Big sparkling Matcha Green eyes (D TEAM! signature quirk!) */}
      <ellipse cx="-11" cy="-2" rx="7.5" ry="9.5" fill="#63B277" stroke="#4A3531" strokeWidth="2.4" />
      <ellipse cx="-11" cy="-2" rx="3.4" ry="5" fill="#2C3454" />
      <circle cx="-13.5" cy="-6" r="2.2" fill="#FFFFFF" />
      <ellipse cx="11" cy="-2" rx="7.5" ry="9.5" fill="#63B277" stroke="#4A3531" strokeWidth="2.4" />
      <ellipse cx="11" cy="-2" rx="3.4" ry="5" fill="#2C3454" />
      <circle cx="8.5" cy="-6" r="2.2" fill="#FFFFFF" />

      {/* Little wink/smile & rosy cheeks */}
      <ellipse cx="-21" cy="6" rx="4.5" ry="2.6" fill="#F5B6BC" opacity="0.8" />
      <ellipse cx="21" cy="6" rx="4.5" ry="2.6" fill="#F5B6BC" opacity="0.8" />
      <path d="M-4 9 Q0 13 4 9" fill="none" stroke="#4A3531" strokeWidth="2.2" strokeLinecap="round" />
    </g>
  </g>
);

const WalkingZapi: React.FC<{ x: number; y: number; scale?: number }> = ({ x, y, scale = 1 }) => (
  <g transform={`translate(${x}, ${y}) scale(${scale})`}>
    <ellipse cx="0" cy="68" rx="26" ry="6" fill="#3B4D9B" opacity="0.2" />
    <g className="animate-walk-2">
      {/* Legs & crisp white shoes */}
      <g className="animate-leg-a">
        <rect x="-12" y="42" width="9" height="18" rx="4.5" fill="#FCE68A" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="-10" cy="61" rx="9" ry="5.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.6" />
      </g>
      <g className="animate-leg-b">
        <rect x="4" y="42" width="9" height="18" rx="4.5" fill="#FCE68A" stroke="#4A3531" strokeWidth="2.8" />
        <ellipse cx="10" cy="61" rx="9" ry="5.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.6" />
      </g>
      {/* Cute stick-like waving arms (outer outline then fill) */}
      <path d="M-18 28 L-32 42" stroke="#4A3531" strokeWidth="14" strokeLinecap="round" />
      <path d="M-18 28 L-32 42" stroke="#FCE68A" strokeWidth="8.5" strokeLinecap="round" />
      <path d="M18 28 L32 42" stroke="#4A3531" strokeWidth="14" strokeLinecap="round" />
      <path d="M18 28 L32 42" stroke="#FCE68A" strokeWidth="8.5" strokeLinecap="round" />

      {/* Spiky Sunny-Yellow Starburst Body! */}
      <polygon
        points="0,-28 9,-10 28,-18 18,0 36,8 18,16 26,34 8,26 0,46 -8,26 -26,34 -18,16 -36,8 -18,0 -28,-18 -9,-10"
        fill="#FCE68A"
        stroke="#4A3531"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      {/* Bright curious oval eyes + 'o' mouth */}
      <ellipse cx="-6.5" cy="9" rx="4.6" ry="7.2" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
      <ellipse cx="-5.5" cy="9" rx="2.2" ry="3.8" fill="#2C3454" />
      <ellipse cx="6.5" cy="9" rx="4.6" ry="7.2" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
      <ellipse cx="5.5" cy="9" rx="2.2" ry="3.8" fill="#2C3454" />
      <ellipse cx="0" cy="21" rx="2.6" ry="3.4" fill="#4A3531" />
    </g>
  </g>
);

export const QuboHeroMascot: React.FC<{ className?: string }> = ({ className }) => (
  <svg
    viewBox="0 0 960 285"
    preserveAspectRatio="xMidYMax slice"
    className={className}
    style={{ width: '100%', height: 'auto', minHeight: 230, maxHeight: 330, display: 'block', margin: '0 auto' }}
    aria-label="Tim Noet: Tiko, Buka, Moni komputer, Fiko rubah, dan Zapi bintang berjalan bersama"
  >
    {/* Drifting fluffy clouds */}
    <g className="animate-cloud" opacity="0.92">
      <ellipse cx="140" cy="54" rx="54" ry="20" fill="#FFFFFF" />
      <ellipse cx="115" cy="42" rx="28" ry="18" fill="#FFFFFF" />
      <ellipse cx="158" cy="40" rx="26" ry="16" fill="#FFFFFF" />
    </g>
    <g className="animate-cloud" style={{ animationDelay: '-4s' }} opacity="0.9">
      <ellipse cx="810" cy="46" rx="60" ry="22" fill="#FFFFFF" />
      <ellipse cx="786" cy="34" rx="30" ry="18" fill="#FFFFFF" />
      <ellipse cx="835" cy="36" rx="24" ry="14" fill="#FFFFFF" />
    </g>

    {/* Miomo-style sunlit town background */}
    <rect x="0" y="92" width="128" height="106" fill="#FCE68A" />
    <rect x="14" y="114" width="26" height="36" rx="5" fill="#FFFBF4" stroke="#63B277" strokeWidth="4" />
    <rect x="52" y="114" width="26" height="36" rx="5" fill="#FFFBF4" stroke="#63B277" strokeWidth="4" />
    <rect x="112" y="122" width="84" height="76" fill="#FFFBF4" />
    <rect x="128" y="138" width="22" height="24" rx="3" fill="#B8DFF5" />
    <rect x="158" y="138" width="22" height="24" rx="3" fill="#B8DFF5" />

    <rect x="255" y="126" width="66" height="72" fill="#FDECB0" opacity="0.78" />
    <rect x="645" y="122" width="76" height="76" fill="#DCEBFB" opacity="0.82" />

    <rect x="780" y="88" width="180" height="110" fill="#69BEE8" />
    <rect x="802" y="112" width="28" height="34" rx="5" fill="#DDF3FC" stroke="#3B4D9B" strokeWidth="3.5" />
    <rect x="844" y="112" width="28" height="34" rx="5" fill="#DDF3FC" stroke="#3B4D9B" strokeWidth="3.5" />
    <rect x="886" y="112" width="28" height="34" rx="5" fill="#DDF3FC" stroke="#3B4D9B" strokeWidth="3.5" />
    <path d="M770 156 L960 156 L960 176 Q865 186 770 176 Z" fill="#3B4D9B" />

    {/* Matcha trees */}
    <g>
      <rect x="218" y="156" width="12" height="42" rx="4" fill="#9A7152" />
      <circle cx="224" cy="142" r="28" fill="#8FC46A" />
      <circle cx="206" cy="148" r="18" fill="#77B356" />
    </g>
    <g>
      <rect x="738" y="154" width="12" height="44" rx="4" fill="#9A7152" />
      <circle cx="744" cy="138" r="30" fill="#63B277" />
      <circle cx="762" cy="146" r="18" fill="#8FC46A" />
    </g>

    {/* Crosswalk */}
    <rect x="0" y="196" width="960" height="90" fill="#69B7E3" />
    <rect x="0" y="192" width="960" height="10" fill="#F6D59A" />
    {[70, 190, 310, 430, 550, 670, 790].map((sx) => (
      <polygon key={sx} points={`${sx + 18},206 ${sx + 78},206 ${sx + 92},272 ${sx + 4},272`} fill="#FFFFFF" opacity="0.92" />
    ))}
    <rect x="0" y="270" width="960" height="16" fill="#F4C79B" />

    {/* 5 COMPLETELY UNIQUE MASCOTS walking together (D TEAM! mix on Miomo crosswalk!) */}
    <WalkingTiko x={198} y={182} scale={0.92} />
    <WalkingBuka x={332} y={176} scale={0.98} />
    <WalkingMoni x={480} y={156} scale={1.06} />
    <WalkingFiko x={628} y={170} scale={0.98} />
    <WalkingZapi x={758} y={180} scale={0.92} />
  </svg>
);

export type FikoMood = 'happy' | 'think' | 'work' | 'encourage' | 'trophy';

/** Unique avatar per role/level: NEVER all the same shape! */
export const QuboAvatar: React.FC<{
  variant?: 'qubo' | 'mudah' | 'sedang' | 'sulit' | 'master';
  mood?: FikoMood;
  size?: number;
}> = ({ variant = 'qubo', size = 40 }) => {
  if (variant === 'mudah') {
    // Tiko: Big-eared beanie buddy (Matcha + Berry!)
    return (
      <svg width={size} height={size} viewBox="0 0 80 80" style={{ flexShrink: 0 }} aria-label="Tiko (Mudah)">
        <ellipse cx="14" cy="46" rx="10" ry="12" fill="#F4C443" stroke="#4A3531" strokeWidth="3" />
        <ellipse cx="66" cy="46" rx="10" ry="12" fill="#F4C443" stroke="#4A3531" strokeWidth="3" />
        <rect x="18" y="22" width="44" height="48" rx="19" fill="#52BC8A" stroke="#4A3531" strokeWidth="3" />
        <path d="M18 28 C18 8, 62 8, 62 28 Z" fill="#EB645A" stroke="#4A3531" strokeWidth="3" />
        <circle cx="40" cy="10" r="4.5" fill="#EB645A" stroke="#4A3531" strokeWidth="2.5" />
        <ellipse cx="32" cy="45" rx="6" ry="7.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
        <circle cx="33" cy="45" r="3" fill="#2C3454" />
        <ellipse cx="48" cy="45" rx="6" ry="7.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
        <circle cx="47" cy="45" r="3" fill="#2C3454" />
        <path d="M36 57 Q40 60 44 57" fill="none" stroke="#4A3531" strokeWidth="2.4" strokeLinecap="round" />
      </svg>
    );
  }
  if (variant === 'sedang') {
    // Buka: Cozy terracotta tower-hat critter + pink smiling heart!
    return (
      <svg width={size} height={size} viewBox="0 0 80 80" style={{ flexShrink: 0 }} aria-label="Buka (Sedang)">
        <path d="M40 24 C29 16, 29 6, 36 6 C39 6, 40 9, 40 11 C40 9, 41 6, 44 6 C51 6, 51 16, 40 24 Z" fill="#F5A6BC" stroke="#4A3531" strokeWidth="2.4" />
        <rect x="20" y="50" width="40" height="22" rx="11" fill="#3B4254" stroke="#4A3531" strokeWidth="2.8" />
        <circle cx="33" cy="60" r="3.6" fill="#FFFFFF" />
        <circle cx="47" cy="60" r="3.6" fill="#FFFFFF" />
        <path d="M18 48 L24 22 C25 18, 55 18, 56 22 L62 48 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
        <rect x="12" y="44" width="56" height="11" rx="5.5" fill="#E97E33" stroke="#4A3531" strokeWidth="3" />
        <rect x="42" y="31" width="10" height="7" rx="2" fill="#4A3531" />
      </svg>
    );
  }
  if (variant === 'sulit') {
    // Zapi: Spiky sunny starburst spark!
    return (
      <svg width={size} height={size} viewBox="0 0 80 80" style={{ flexShrink: 0 }} aria-label="Zapi (Sulit)">
        <polygon
          points="40,6 49,24 68,14 58,34 75,40 58,48 66,68 48,59 40,75 32,59 14,68 22,48 5,40 22,34 12,14 31,24"
          fill="#FCE68A"
          stroke="#4A3531"
          strokeWidth="3"
          strokeLinejoin="round"
        />
        <ellipse cx="34" cy="40" rx="4.5" ry="6.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
        <circle cx="35" cy="40" r="2.2" fill="#2C3454" />
        <ellipse cx="46" cy="40" rx="4.5" ry="6.5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2" />
        <circle cx="45" cy="40" r="2.2" fill="#2C3454" />
        <ellipse cx="40" cy="51" rx="2.6" ry="3.2" fill="#4A3531" />
      </svg>
    );
  }
  if (variant === 'master') {
    // Fiko: Sharp-eared tangerine fox with sparkling Matcha green eyes!
    return (
      <svg width={size} height={size} viewBox="0 0 80 80" style={{ flexShrink: 0 }} aria-label="Fiko (Evaluasi)">
        <path d="M16 32 C12 10, 22 6, 36 20 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
        <path d="M64 32 C68 10, 58 6, 44 20 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
        <ellipse cx="40" cy="46" rx="28" ry="24" fill="#FDE0D2" stroke="#4A3531" strokeWidth="3" />
        <path d="M18 34 Q40 16 62 34 Q46 31 40 39 Q34 31 18 34 Z" fill="#E97E33" stroke="#4A3531" strokeWidth="2.4" strokeLinejoin="round" />
        <ellipse cx="30" cy="47" rx="7" ry="8.5" fill="#63B277" stroke="#4A3531" strokeWidth="2.2" />
        <ellipse cx="30" cy="47" rx="3" ry="4.5" fill="#2C3454" />
        <circle cx="27.5" cy="43.5" r="2" fill="#FFFFFF" />
        <ellipse cx="50" cy="47" rx="7" ry="8.5" fill="#63B277" stroke="#4A3531" strokeWidth="2.2" />
        <ellipse cx="50" cy="47" rx="3" ry="4.5" fill="#2C3454" />
        <circle cx="47.5" cy="43.5" r="2" fill="#FFFFFF" />
        <path d="M36 58 Q40 62 44 58" fill="none" stroke="#4A3531" strokeWidth="2.3" strokeLinecap="round" />
      </svg>
    );
  }
  // Main Noet host: Moni (Retro CRT Computer Monitor!)
  return (
    <svg width={size} height={size} viewBox="0 0 80 80" style={{ flexShrink: 0 }} aria-label="Moni, host Noet">
      <path d="M58 26 L73 34 L73 48 L58 56 Z" fill="#C9D6E3" stroke="#4A3531" strokeWidth="2.8" strokeLinejoin="round" />
      <rect x="8" y="14" width="58" height="52" rx="16" fill="#DCE5EE" stroke="#4A3531" strokeWidth="3.2" />
      <rect x="16" y="22" width="42" height="36" rx="10" fill="#2C3454" stroke="#4A3531" strokeWidth="2.4" />
      <ellipse cx="30" cy="39" rx="6" ry="9.5" fill="#FFFFFF" />
      <ellipse cx="31.5" cy="39" rx="2.8" ry="5" fill="#2C3454" />
      <ellipse cx="44" cy="39" rx="6" ry="9.5" fill="#FFFFFF" />
      <ellipse cx="42.5" cy="39" rx="2.8" ry="5" fill="#2C3454" />
      <circle cx="37" cy="47" r="3.4" fill="#EB645A" />
    </svg>
  );
};

/* Crisp storybook vector tile icons */
export const ClayIdeaIcon: React.FC<{ size?: number }> = ({ size = 78 }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
    <rect x="10" y="10" width="80" height="80" rx="24" fill="#FCE68A" stroke="#4A3531" strokeWidth="3" />
    <path d="M50 26 C38 26, 30 35, 30 45 C30 52, 35 57, 39 63 L61 63 C65 57, 70 52, 70 45 C70 35, 62 26, 50 26 Z" fill="#FFFFFF" stroke="#4A3531" strokeWidth="3" strokeLinejoin="round" />
    <rect x="40" y="64" width="20" height="7" rx="3.5" fill="#3B4D9B" />
    <rect x="43" y="73" width="14" height="5" rx="2.5" fill="#E97E33" stroke="#4A3531" strokeWidth="2" />
  </svg>
);

export const ClayMatrixIcon: React.FC<{ size?: number }> = ({ size = 78 }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
    <rect x="10" y="10" width="80" height="80" rx="24" fill="#8FC46A" stroke="#4A3531" strokeWidth="3" />
    {[32, 50, 68].map((y, idx) => (
      <g key={y}>
        <circle cx="30" cy={y} r="7" fill={idx === 0 ? '#FCE68A' : idx === 1 ? '#7ECBF0' : '#EB645A'} stroke="#4A3531" strokeWidth="2.5" />
        <rect x="44" y={y - 6} width="32" height="12" rx="6" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.5" />
      </g>
    ))}
  </svg>
);

export const ClayChartIcon: React.FC<{ size?: number }> = ({ size = 78 }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
    <rect x="10" y="10" width="80" height="80" rx="24" fill="#7ECBF0" stroke="#4A3531" strokeWidth="3" />
    <rect x="24" y="54" width="14" height="22" rx="5" fill="#FFFFFF" stroke="#4A3531" strokeWidth="2.6" />
    <rect x="43" y="42" width="14" height="34" rx="5" fill="#FCE68A" stroke="#4A3531" strokeWidth="2.6" />
    <rect x="62" y="26" width="14" height="50" rx="5" fill="#E97E33" stroke="#4A3531" strokeWidth="2.6" />
  </svg>
);
