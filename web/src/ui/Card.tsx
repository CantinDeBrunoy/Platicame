import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/cn";

type CardProps = HTMLAttributes<HTMLElement> & { as?: "section" | "article" | "div" };

export function Card({ className, as: Tag = "section", ...props }: CardProps) {
  return <Tag className={cn("rounded-card border border-line bg-surface p-[22px] max-md:rounded-[18px] max-md:p-[18px]", className)} {...props} />;
}

export function CardHead({ title, icon, aside, className }: { title: ReactNode; icon?: ReactNode; aside?: ReactNode; className?: string }) {
  return (
    <div className={cn("mb-3.5 flex flex-wrap items-center justify-between gap-3", className)}>
      <h2 className="flex items-center gap-2">
        {icon}
        {title}
      </h2>
      {aside}
    </div>
  );
}
