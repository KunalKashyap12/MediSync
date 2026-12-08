interface SliderProps {
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (value: number) => void;
  ariaLabel: string;
  unit?: string;
  disabled?: boolean;
}

export function Slider({
  value,
  min,
  max,
  step = 5,
  onChange,
  ariaLabel,
  unit = "%",
  disabled = false,
}: SliderProps) {
  return (
    <div className="flex items-center gap-3">
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        aria-label={ariaLabel}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-2 w-full cursor-pointer accent-forest disabled:cursor-not-allowed disabled:opacity-45"
      />
      <span className="min-w-[3.5rem] text-right font-medium tabular-nums text-secondary text-ink">
        {value}
        {unit}
      </span>
    </div>
  );
}
