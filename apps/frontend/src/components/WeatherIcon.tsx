import {
  Cloud,
  CloudDrizzle,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSnow,
  Sun,
} from "lucide-react";

export function WeatherIcon({ code, className = "h-5 w-5" }: { code: number | null; className?: string }) {
  if (code === null) {
    return <Cloud className={className} />;
  }
  if (code === 0 || code === 1) {
    return <Sun className={className} />;
  }
  if (code === 2 || code === 3) {
    return <Cloud className={className} />;
  }
  if (code === 45 || code === 48) {
    return <CloudFog className={className} />;
  }
  if (code === 51 || code === 53 || code === 55 || code === 56 || code === 57) {
    return <CloudDrizzle className={className} />;
  }
  if (code === 71 || code === 73 || code === 75 || code === 77 || code === 85 || code === 86) {
    return <CloudSnow className={className} />;
  }
  if (code === 95 || code === 96 || code === 99) {
    return <CloudLightning className={className} />;
  }
  return <CloudRain className={className} />;
}
