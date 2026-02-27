import { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-xl border border-border bg-card/90 p-5 shadow-soft backdrop-blur-sm",
        className,
      )}
      {...props}
    />
  );
}
