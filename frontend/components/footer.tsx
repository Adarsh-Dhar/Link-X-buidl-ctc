// frontend/components/footer.tsx
import Link from "next/link";
import { Github, Twitter, Cpu } from "lucide-react";

export function Footer() {
  return (
    <footer className="w-full border-t border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60 py-6">
      <div className="container flex flex-col items-center justify-between gap-4 md:h-14 md:flex-row md:py-0">
        <div className="flex flex-col items-center gap-4 px-8 md:flex-row md:gap-2 md:px-0">
          <Cpu className="h-6 w-6 text-primary" />
          <p className="text-center text-sm leading-loose text-muted-foreground md:text-left">
            Built by{" "}
            <span className="font-medium underline underline-offset-4">LinkX Team</span>. 
            Powered by Creditcoin Testnet.
          </p>
        </div>
        
        <div className="flex items-center gap-4 px-8 md:px-0">
          <Link href="/market" className="text-sm font-medium hover:text-primary transition-colors">
            Marketplace
          </Link>
          <Link href="/dashboard" className="text-sm font-medium hover:text-primary transition-colors">
            Agent Stats
          </Link>
          <div className="flex items-center gap-3 ml-4">
            <Link href="https://github.com/adarsh-dhar/link-x-buidl-ctc" target="_blank" rel="noreferrer">
              <Github className="h-5 w-5 text-muted-foreground hover:text-foreground" />
            </Link>
            <Twitter className="h-5 w-5 text-muted-foreground hover:text-foreground cursor-pointer" />
          </div>
        </div>
      </div>
      <div className="mt-4 text-center text-[10px] text-muted-foreground uppercase tracking-widest">
        &copy; {new Date().getFullYear()} LINKX ALPHA CONSUMER (EXPERT MODE)
      </div>
    </footer>
  );
}
