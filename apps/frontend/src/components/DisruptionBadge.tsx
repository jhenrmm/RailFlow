import type { WeatherDisruption } from "../types";
import { Badge } from "./ui";

const styles: Record<WeatherDisruption, { tone: "emerald" | "sky" | "amber" | "rose"; label: string }> = {
  none: { tone: "emerald", label: "None" },
  minor: { tone: "sky", label: "Minor" },
  moderate: { tone: "amber", label: "Moderate" },
  high: { tone: "rose", label: "High" },
};

export function DisruptionBadge({ level }: { level: WeatherDisruption }) {
  const style = styles[level];
  return <Badge tone={style.tone}>Weather disruption · {style.label}</Badge>;
}
