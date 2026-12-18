// Profe, personnage original dessiné en SVG (design/_source/src/_profe.svg), dans son salon.
// La pose suit l'attribut data-state d'un ancêtre ; les couleurs viennent des jetons --profe-*.

export function ProfeScene({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 800 600" preserveAspectRatio="xMidYMax slice" aria-hidden="true" className={`profe ${className ?? ""}`}>
      <rect className="pf-wall" width="800" height="600" />
      <rect className="pf-floor" x="0" y="470" width="800" height="130" />
      <g>
        <rect className="pf-sky" x="500" y="64" width="220" height="230" rx="30" />
        <circle className="pf-sun" cx="660" cy="128" r="26" />
        <path className="pf-hill" d="M500 230 Q560 190 620 215 T720 205 V264 A30 30 0 0 1 690 294 H530 A30 30 0 0 1 500 264 Z" />
        <path
          className="pf-plant"
          d="M540 294 L548 240 L556 294 Z M552 294 L572 248 L566 294 Z M528 294 L530 252 L542 294 Z M640 294 L652 232 L660 294 Z M656 294 L680 250 L670 294 Z M628 294 L626 256 L642 294 Z"
        />
        <rect className="pf-frame-line" x="500" y="64" width="220" height="230" rx="30" />
        <rect className="pf-frame" x="604" y="64" width="12" height="230" />
      </g>
      <g>
        <rect className="pf-shelf" x="70" y="190" width="220" height="14" rx="7" />
        <rect className="pf-b1" x="92" y="130" width="22" height="60" rx="5" />
        <rect className="pf-b2" x="118" y="142" width="18" height="48" rx="5" />
        <rect className="pf-b3" x="140" y="124" width="24" height="66" rx="5" />
        <rect className="pf-b4" x="168" y="146" width="16" height="44" rx="5" />
        <path className="pf-pot" d="M230 190 h44 l-6 -38 h-32 Z" />
        <path
          className="pf-plant"
          d="M252 152 C240 120 220 112 214 96 C236 104 250 118 254 150 Z M254 150 C262 116 276 104 296 100 C284 116 268 128 258 152 Z M252 152 C250 128 254 108 262 90 C266 112 262 132 256 152 Z"
        />
      </g>
      <g transform="translate(180 116) scale(1.1)">
        <path className="body pf-sweater" d="M40 440 C40 352 110 312 200 312 C290 312 360 352 360 440 Z" />
        <path className="pf-collar" d="M168 314 L200 356 L232 314 Z" />
        <g className="head">
          <rect className="pf-neck" x="176" y="262" width="48" height="60" rx="20" />
          <circle className="pf-ear" cx="120" cy="212" r="17" />
          <circle className="pf-ear" cx="280" cy="212" r="17" />
          <ellipse className="pf-skin" cx="200" cy="200" rx="82" ry="92" />
          <g className="pf-hair">
            <circle cx="138" cy="140" r="38" />
            <circle cx="178" cy="116" r="42" />
            <circle cx="226" cy="116" r="42" />
            <circle cx="264" cy="142" r="36" />
            <circle cx="118" cy="178" r="22" />
            <circle cx="284" cy="180" r="22" />
            <circle cx="200" cy="104" r="40" />
          </g>
          <rect className="brow brow-l pf-hair" x="146" y="174" width="36" height="9" rx="4.5" />
          <rect className="brow brow-r pf-hair" x="218" y="174" width="36" height="9" rx="4.5" />
          <g className="look">
            <g className="eyes pf-hair">
              <ellipse cx="165" cy="212" rx="6.5" ry="8.5" />
              <ellipse cx="235" cy="212" rx="6.5" ry="8.5" />
            </g>
          </g>
          <g className="pf-glasses">
            <circle cx="165" cy="210" r="25" />
            <circle cx="235" cy="210" r="25" />
          </g>
          <path className="pf-bridge" d="M190 210 Q200 202 210 210" />
          <path className="pf-nose" d="M200 226 Q192 244 204 248" />
          <circle className="pf-cheek" cx="146" cy="250" r="12" />
          <circle className="pf-cheek" cx="254" cy="250" r="12" />
          <g className="mouth-talk">
            <ellipse className="pf-mouth" cx="200" cy="268" rx="19" ry="12" />
          </g>
          <ellipse className="mouth-o pf-mouth" cx="206" cy="266" rx="8" ry="9" />
          <path className="mouth-smile pf-smile" d="M178 262 Q200 282 222 262" />
        </g>
      </g>
      <g className="think">
        <circle className="pf-thought" cx="486" cy="262" r="9" />
        <circle className="pf-thought" cx="510" cy="230" r="14" />
        <rect className="pf-thought" x="520" y="150" width="128" height="64" rx="32" />
        <circle className="td pf-dot" cx="556" cy="182" r="8" />
        <circle className="td pf-dot" cx="584" cy="182" r="8" />
        <circle className="td pf-dot" cx="612" cy="182" r="8" />
      </g>
    </svg>
  );
}
