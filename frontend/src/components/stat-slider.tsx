import { Slider } from "@/components/ui/slider";

interface StatSliderProps {
  label: string;
  statKey: string;
  value: number;
  inverse: boolean;
  onChange: (statKey: string, value: number) => void;
}

export function StatSlider({ label, statKey, value, inverse, onChange }: StatSliderProps) {
  return (
    <div className="space-y-2 rounded-lg border border-border/80 bg-white/70 px-3 py-2">
      <div className="flex items-center justify-between text-sm">
        <div className="font-semibold text-foreground">{label}</div>
        <div className="text-muted-foreground">{value.toFixed(1)}</div>
      </div>
      <Slider
        min={0}
        max={5}
        step={0.1}
        value={value}
        onChange={(event) => onChange(statKey, Number(event.target.value))}
      />
      {inverse && <p className="text-xs text-muted-foreground">Inverse stat: lower value ranks better.</p>}
    </div>
  );
}
