interface TellLogoProps {
  readonly size?: number;
}

export function TellLogo({ size = 38 }: TellLogoProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className="brand__logo"
      aria-hidden="true"
    >
      <polygon
        points="10,4 54,4 60,10 60,54 54,60 10,60 4,54 4,10"
        fill="#131920"
        stroke="#2e3740"
        strokeWidth="2.5"
      />
      <path
        d="M12 18 L12 12 L18 12 M46 12 L52 12 L52 18 M52 46 L52 52 L46 52 M18 52 L12 52 L12 46"
        fill="none"
        stroke="#434f5c"
        strokeWidth="2"
        strokeLinecap="square"
      />
      <rect x="16" y="18" width="32" height="7" fill="#ff4655" />
      <rect x="28" y="25" width="8" height="23" fill="#ece8e1" />
      <polygon points="48,37 54,43 48,49 42,43" fill="#34d399" />
    </svg>
  );
}
