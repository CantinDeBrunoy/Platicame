// Profe, personnage original dessiné en SVG, dans son salon (direction « Chaleur Humaine » :
// contours brun foncé, formes rondes, aplats chauds, bibliothèque, plantes, fenêtre lumineuse).
// La pose suit l'attribut data-state d'un ancêtre ; les couleurs viennent des jetons --profe-*.

/** Le salon : bibliothèque, plante suspendue, tableau, fenêtre sur la ville, plante au sol. */
function Room() {
  return (
    <g>
      <rect className="pf-wall" width="800" height="600" />
      <rect className="pf-wall-2" x="0" y="0" width="250" height="600" />
      <rect className="pf-floor" x="0" y="500" width="800" height="100" />

      {/* Fenêtre et ville */}
      <g>
        <rect className="pf-sky" x="566" y="-10" width="250" height="470" />
        <circle className="pf-sun" cx="716" cy="90" r="30" />
        <path className="pf-city" d="M600 330 V250 h40 v-30 h12 v-26 a20 20 0 0 1 40 0 v26 h12 v30 h30 v80 Z" />
        <path className="pf-city" d="M666 168 l6 -18 l6 18 Z" />
        <path className="pf-hill" d="M566 330 Q620 280 680 300 T816 290 V460 H566 Z" />
        <circle className="pf-plant-2" cx="590" cy="310" r="26" />
        <circle className="pf-plant-2" cx="780" cy="300" r="30" />
        <rect className="pf-frame" x="556" y="-10" width="16" height="480" />
        <rect className="pf-frame" x="556" y="452" width="260" height="18" rx="4" />
        <rect className="pf-frame" x="680" y="-10" width="10" height="470" />
      </g>

      {/* Tableau */}
      <g>
        <rect className="pf-frame" x="318" y="150" width="140" height="170" rx="6" />
        <rect className="pf-sky" x="330" y="162" width="116" height="146" />
        <circle className="pf-sun" cx="400" cy="214" r="16" />
        <path className="pf-hill" d="M330 270 Q370 236 400 258 T446 250 V308 H330 Z" />
        <path className="pf-pot" d="M330 290 Q380 262 446 286 V308 H330 Z" />
      </g>

      {/* Bibliothèque */}
      <g>
        <rect className="pf-shelf" x="0" y="96" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="0" y="232" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="0" y="368" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="214" y="40" width="18" height="470" rx="4" />
        <rect className="pf-b1" x="14" y="30" width="24" height="66" rx="4" />
        <rect className="pf-b3" x="42" y="40" width="20" height="56" rx="4" />
        <rect className="pf-b2" x="66" y="26" width="26" height="70" rx="4" />
        <rect className="pf-b4" x="96" y="44" width="18" height="52" rx="4" />
        <rect className="pf-b1" x="118" y="34" width="22" height="62" rx="4" />
        <rect className="pf-b2" x="10" y="168" width="22" height="64" rx="4" />
        <rect className="pf-b1" x="36" y="176" width="26" height="56" rx="4" />
        <rect className="pf-b3" x="66" y="162" width="20" height="70" rx="4" />
        <rect className="pf-b4" x="90" y="180" width="24" height="52" rx="4" />
        <path className="pf-pot" d="M140 232 h50 l-6 -34 h-38 Z" />
        <path
          className="pf-plant"
          d="M164 198 C150 170 130 160 124 144 C148 150 162 168 166 196 Z M166 196 C172 166 188 152 208 148 C196 166 180 180 170 200 Z"
        />
        <rect className="pf-b4" x="14" y="306" width="22" height="62" rx="4" />
        <rect className="pf-b3" x="40" y="316" width="26" height="52" rx="4" />
        <rect className="pf-b2" x="70" y="300" width="22" height="68" rx="4" />
        <rect className="pf-b1" x="96" y="312" width="18" height="56" rx="4" />
        <rect className="pf-b2" x="118" y="322" width="70" height="20" rx="4" />
        <rect className="pf-b1" x="122" y="344" width="64" height="24" rx="4" />
      </g>

      {/* Plante suspendue */}
      <g>
        <path className="pf-line" d="M290 0 V70" />
        <path className="pf-pot" d="M266 70 h48 l-8 34 h-32 Z" />
        <path
          className="pf-plant-2"
          d="M270 100 C262 140 270 180 262 220 C278 190 276 150 284 104 Z M306 100 C314 130 312 170 322 196 C326 164 318 128 312 100 Z M290 104 C288 150 296 200 288 260 C304 214 300 160 296 104 Z"
        />
        <ellipse className="pf-plant" cx="266" cy="170" rx="9" ry="14" />
        <ellipse className="pf-plant" cx="290" cy="232" rx="9" ry="14" />
        <ellipse className="pf-plant" cx="318" cy="180" rx="8" ry="13" />
      </g>

      {/* Grande plante */}
      <g>
        <path className="pf-pot" d="M650 600 L640 520 H740 L730 600 Z" />
        <path
          className="pf-plant"
          d="M690 520 C660 470 610 450 584 400 C640 410 680 450 694 516 Z M694 516 C700 450 740 410 790 396 C770 450 730 480 700 522 Z M692 518 C680 440 690 380 720 330 C726 400 712 460 698 520 Z M690 520 C640 500 600 500 566 470 C620 466 664 486 692 520 Z"
        />
      </g>
    </g>
  );
}

export function ProfeScene({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 800 600" preserveAspectRatio="xMidYMax slice" aria-hidden="true" className={`profe ${className ?? ""}`}>
      <Room />
      <g transform="translate(150 70) scale(1.25)">
        <g className="body">
          <path className="pf-sweater pf-out" d="M30 450 C30 356 104 312 200 312 C296 312 370 356 370 450 Z" />
          <path className="pf-sweater-2" d="M160 314 L200 384 L240 314 Z" />
          <path className="pf-collar pf-out" d="M168 312 L200 366 L232 312 L222 300 L200 330 L178 300 Z" />
          <path className="pf-shirt-line" d="M200 330 V366" />
        </g>
        <g className="head">
          <rect className="pf-neck" x="176" y="262" width="48" height="56" rx="20" />
          <circle className="pf-ear pf-out" cx="120" cy="212" r="17" />
          <circle className="pf-ear pf-out" cx="280" cy="212" r="17" />
          <ellipse className="pf-skin pf-out" cx="200" cy="200" rx="82" ry="92" />
          <g className="pf-hair">
            <circle cx="132" cy="146" r="34" />
            <circle cx="150" cy="114" r="32" />
            <circle cx="186" cy="98" r="36" />
            <circle cx="226" cy="100" r="36" />
            <circle cx="260" cy="122" r="32" />
            <circle cx="276" cy="156" r="28" />
            <circle cx="116" cy="180" r="20" />
            <circle cx="288" cy="186" r="18" />
            <circle cx="170" cy="138" r="26" />
            <circle cx="216" cy="134" r="26" />
          </g>
          <rect className="brow brow-l pf-hair" x="144" y="172" width="38" height="9" rx="4.5" />
          <rect className="brow brow-r pf-hair" x="218" y="172" width="38" height="9" rx="4.5" />
          <g className="look">
            <g className="eyes pf-hair">
              <ellipse cx="165" cy="212" rx="7" ry="9" />
              <ellipse cx="235" cy="212" rx="7" ry="9" />
            </g>
          </g>
          <g className="pf-glasses">
            <circle cx="165" cy="210" r="26" />
            <circle cx="235" cy="210" r="26" />
          </g>
          <path className="pf-bridge" d="M191 210 Q200 202 209 210" />
          <path className="pf-nose" d="M200 226 Q192 244 204 248" />
          <circle className="pf-cheek" cx="144" cy="250" r="12" />
          <circle className="pf-cheek" cx="256" cy="250" r="12" />
          <g className="mouth-talk">
            <ellipse className="pf-mouth" cx="200" cy="268" rx="20" ry="13" />
          </g>
          <path className="mouth-flat pf-smile" d="M186 268 Q200 272 214 268" />
          <path className="mouth-smile pf-smile" d="M178 262 Q200 282 222 262" />
        </g>
      </g>
    </svg>
  );
}
