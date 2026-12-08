import { Surface } from "./Surface";

interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = "h-4 w-full" }: SkeletonProps) {
  return <div className={`animate-pulse rounded-control bg-line ${className}`} />;
}

export function SkeletonCard() {
  return (
    <Surface padding="md" className="space-y-3">
      <Skeleton className="h-3 w-28" />
      <Skeleton className="h-7 w-20" />
      <Skeleton className="h-3 w-36" />
    </Surface>
  );
}

export function SkeletonTable({ rows = 5 }: { rows?: number }) {
  return (
    <Surface padding="md" className="space-y-3">
      <Skeleton className="h-4 w-48" />
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </Surface>
  );
}
