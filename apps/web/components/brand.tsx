import { ShieldCheck } from "lucide-react";
import Link from "next/link";

export function Brand() {
  return (
    <Link href="/" className="brand">
      <span className="brand-mark">
        <ShieldCheck size={21} strokeWidth={2.1} />
      </span>
      <span>
        VeriChain <strong>AI</strong>
      </span>
    </Link>
  );
}
