import { cva } from "class-variance-authority";

// Bouton en pilule (convention shadcn/ui : variantes via cva).
export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-full border font-semibold whitespace-nowrap no-underline transition-colors disabled:opacity-55 disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        primary: "bg-accent border-accent text-on-accent hover:bg-accent-strong hover:border-accent-strong",
        success: "bg-success border-success text-on-success hover:bg-success-strong hover:border-success-strong",
        outline: "bg-raised border-line text-ink hover:border-line-strong",
        ghost: "bg-transparent border-transparent text-ink-2 hover:text-ink hover:bg-surface",
        soft: "bg-accent-soft border-accent-soft text-accent-strong hover:border-accent",
      },
      size: {
        md: "min-h-11 px-[18px] text-[15px]",
        sm: "min-h-9 px-3.5 text-sm",
        lg: "min-h-14 px-7 text-lg",
      },
    },
    defaultVariants: { variant: "outline", size: "md" },
  },
);
