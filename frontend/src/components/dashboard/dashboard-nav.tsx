import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { ROUTES } from "@/constants";
import { LogOut, Sparkles } from "lucide-react";

export function DashboardNav({ onLogout }: { onLogout: () => void }) {
  return (
    <nav className="border-b border-line/60">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
        <Link href={ROUTES.dashboard} className="flex items-center gap-2 font-bold">
          <Sparkles className="h-5 w-5 text-primary-text" />
          AI Code Reviewer
        </Link>
        <div className="flex items-center gap-3">
          <Link href={ROUTES.dashboard} aria-current="page" className={buttonVariants({ variant: "ghost", size: "sm" })}>
            Home
          </Link>
          <Button variant="ghost" size="sm" onClick={onLogout} className="text-fg-secondary">
            <LogOut className="mr-2 h-4 w-4" /> Log out
          </Button>
        </div>
      </div>
    </nav>
  );
}
