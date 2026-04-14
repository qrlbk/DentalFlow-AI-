import { cn } from "@/lib/utils";

export function FieldError({ id, className, children }: { id?: string; className?: string; children: React.ReactNode }) {
  if (!children) return null;
  return (
    <p id={id} role="alert" className={cn("text-sm text-destructive", className)}>
      {children}
    </p>
  );
}
