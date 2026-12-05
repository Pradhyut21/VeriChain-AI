import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  FileSearch,
  GitFork,
  ScanLine,
  ShieldCheck,
} from "lucide-react";
import { Brand } from "@/components/brand";
import { Button } from "@/components/ui/button";

export default function Home() {
  return (
    <main className="landing">
      <header className="landing-nav">
        <Brand />
        <nav aria-label="Main navigation">
          <Link href="/benchmarks">TrustBench</Link>
          <Button asChild variant="outline" size="sm">
            <Link href="/overview">
              Open workspace <ArrowRight size={15} />
            </Link>
          </Button>
        </nav>
      </header>
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow">
            <span className="pip" /> PROCUREMENT DECISION ASSURANCE
          </div>
          <h1>
            Every decision
            <br />
            has a <em>paper trail.</em>
          </h1>
          <p>
            Trace every procurement verdict to its sources, see where evidence
            disagrees, and verify that the decision record is intact.
          </p>
          <div className="hero-actions">
            <Button asChild>
              <Link href="/lab">
                Open Decision Lab <ArrowRight size={17} />
              </Link>
            </Button>
            <Button asChild variant="ghost">
              <Link href="#workflow">
                See how it works <ArrowDown size={16} />
              </Link>
            </Button>
          </div>
        </div>
        <div
          className="hero-visual"
          aria-label="Illustration of a purchase order, quotation and finance approval flowing through an evidence check and policy enforcement into a sealed receipt"
        >
          <div className="visual-caption">
            <span>
              <ScanLine size={15} /> EVIDENCE FLOW
            </span>
            <strong>PROCUREMENT</strong>
          </div>
          <div className="flow-diagram">
            <div className="flow-input">
              <span>
                <FileSearch />
                Purchase order
              </span>
              <span>
                <FileSearch />
                Supplier quote
              </span>
              <span>
                <FileSearch />
                Finance approval
              </span>
            </div>
            <div className="flow-lines">
              <span />
              <span />
              <span />
            </div>
            <div className="flow-output">
              <span>
                <GitFork size={18} />
                Evidence checks
              </span>
              <i />
              <span>
                <ShieldCheck size={18} />
                Policy enforcement
              </span>
              <i />
              <strong>
                <ShieldCheck size={17} /> Sealed receipt
              </strong>
            </div>
          </div>
          <div className="visual-footer">
            <span>Source provenance</span>
            <span>Policy version</span>
            <span>SHA-256 audit hash</span>
          </div>
        </div>
      </section>
      <section id="workflow" className="feature-grid" aria-label="How it works">
        <article>
          <FileSearch />
          <div>
            <h2>Inspect the evidence</h2>
            <p>
              Find exact document excerpts and pinpoint conflicting, missing or
              outdated information.
            </p>
          </div>
        </article>
        <article>
          <ShieldCheck />
          <div>
            <h2>Enforce procurement policy</h2>
            <p>
              Require a deterministic check of spending caps, approved suppliers
              and finance sign-off.
            </p>
          </div>
        </article>
        <article>
          <GitFork />
          <div>
            <h2>Verify the audit trail</h2>
            <p>
              Check the ledger, then record a reviewed outcome to inform future
              reliability estimates.
            </p>
          </div>
        </article>
      </section>
    </main>
  );
}
