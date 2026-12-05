const path = require("node:path");
const fs = require("node:fs/promises");
const { execFileSync } = require("node:child_process");
const assert = require("node:assert/strict");
const { chromium, request, expect } = require("../../apps/web/node_modules/@playwright/test");

const web = "http://127.0.0.1:3014";
const api = web;
const output = process.env.VERIDEMO_OUTPUT;
assert(output, "Expected isolated runner artifacts directory");
const capture = process.argv[2] !== "--quick";
const cues = [];
function db(action) {
  assert.equal(process.env.COMPOSE_PROJECT_NAME, "verichain-demo-recording");
  const core = execFileSync("docker", ["compose", "ps", "-q", "trust-core"], {encoding: "utf-8"}).trim();
  const intelligence = execFileSync("docker", ["compose", "ps", "-q", "intelligence"], {encoding: "utf-8"}).trim();
  assert(core && intelligence, "Expected both fresh Compose containers");
  const image = execFileSync("docker", ["inspect", "--format", "{{.Image}}", intelligence], {encoding: "utf-8"}).trim();
  execFileSync("docker", [
    "run", "--rm", "--network", "none", "--volumes-from", core, "--user", "0",
    "--mount", "type=bind,source=" + __dirname + ",target=/recorder,readonly",
    "--mount", "type=bind,source=" + output + ",target=/artifacts",
    "--entrypoint", "python", image, "/recorder/tamper.py", action,
  ]);
}
function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, capture ? ms : Math.min(ms, 90)));
}

async function go(page, name) {
  await page.getByRole("navigation").getByRole("link", { name, exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(name, { ignoreCase: true });
}

async function intro(page, start, title, narration) {
  cues.push({ title, start: (performance.now() - start) / 1000, narration });
  await page.evaluate(title => {
    const header = document.querySelector("#demo-overlay-label");
    if (header) header.textContent = title;
  }, title);
}

async function main() {
  const apiRequest = await request.newContext({ baseURL: api });
  const initial = await (await apiRequest.get("/api/v1/metrics")).json();
  assert.equal(initial.decisions, 0, "Expected clean demo databases");
  const browser = await chromium.launch();
  const size = { width: 1440, height: 900 };
  const context = await browser.newContext({
    viewport: size,
    reducedMotion: "reduce",
    ...(capture ? { recordVideo: { dir: output, size } } : {}),
  });
  await context.addInitScript(() => {
    addEventListener("DOMContentLoaded", () => {
      const heading = document.createElement("div");
      heading.id = "demo-overlay-label";
      heading.style.cssText = "position:fixed;top:11px;right:22px;z-index:9999999;color:#e4e2ff;background:#242249;border:1px solid #605aa4;padding:8px 12px;border-radius:6px;font:600 13px system-ui;pointer-events:none;letter-spacing:.02em";
      heading.textContent = "VeriChain AI · Clean Docker Compose run";
      document.body.append(heading);
      const cursor = document.createElement("div");
      cursor.style.cssText = "position:fixed;top:-40px;left:-40px;z-index:9999999;width:18px;height:18px;margin:-9px;border:2px solid #ffd063;border-radius:50%;background:#f0a92025;pointer-events:none";
      document.body.append(cursor);
      document.addEventListener("pointermove", event => {
        cursor.style.left = event.clientX + "px";
        cursor.style.top = event.clientY + "px";
      }, true);
      document.addEventListener("pointerdown", () => { cursor.style.background = "#ffcd59c0"; }, true);
      document.addEventListener("pointerup", () => setTimeout(() => { cursor.style.background = "#f0a92025"; }, 140), true);
      const hideDevBadge = document.createElement("style");
      hideDevBadge.textContent = "nextjs-portal { display: none !important; }";
      document.head.append(hideDevBadge);
    });
  });
  const start = performance.now();
  const page = await context.newPage();
  page.setDefaultTimeout(18000);
  let altered = false;
  let report;
  try {
    await page.goto(web + "/overview");
    await expect(page.getByRole("heading", {name: "No decisions yet"})).toBeVisible();
    await intro(page, start, "VeriChain AI · Clean Docker Compose run", "VeriChain A I starts with an empty audit workspace.");
    await wait(3550);
    await page.getByRole("link", {name: "Open Decision Lab"}).first().click();
    await page.getByLabel("Scenario").selectOption("clean");
    await page.getByRole("button", {name: "Run scenario"}).click();
    await page.waitForURL(/\/lab\?id=/);
    const cleanId = new URL(page.url()).searchParams.get("id");
    const clean = await (await apiRequest.get("/api/v1/decisions/" + cleanId)).json();
    assert.equal(clean.receipt.decision, "APPROVE");
    await go(page, "Audit ledger");
    await page.getByRole("button", {name:"Verify ledger"}).click();
    await expect(page.getByText("Chain verification passed")).toBeVisible();
    await intro(page, start, "Audit ledger · Live integrity check", "The Docker Compose stack started empty. I ran one clean procurement case to seal a receipt. Its audit chain verifies before a test edit.");
    await wait(7600);
    db("alter");
    altered = true;
    await page.getByRole("button", {name:"Verify ledger"}).click();
    await expect(page.getByText("Chain verification failed")).toBeVisible();
    await expect(page.getByText(/mismatch at event/)).toBeVisible();
    await wait(5600);
    db("restore");
    altered = false;
    await page.getByRole("button", {name:"Verify ledger"}).click();
    await expect(page.getByText("Chain verification passed")).toBeVisible();
    await intro(page, start, "Audit ledger · Original restored", "The altered event failed verification. Restoring the original record makes the chain verify again.");
    await wait(6900);
    await page.getByRole("navigation").getByRole("link", {name:"TrustBench", exact:true}).click();
    await expect(page.getByRole("heading", {name:"VeriChain TrustBench"})).toBeVisible();
    await expect(page.getByText("0/164 unsafe approvals", {exact:false})).toBeVisible();
    await intro(page, start, "TrustBench · Synthetic procurement", "The saved synthetic procurement suite reported zero unsafe approvals across one hundred sixty four cases that required review or blocking.");
    await wait(10100);
    await go(page, "Decision Lab");
    await page.getByLabel("Scenario").selectOption("conflict");
    await page.getByRole("button", {name: "Run scenario"}).click();
    const inspector = page.getByRole("complementary", {name:"Decision inspector"});
    await expect(inspector.getByText("Review", {exact:true})).toBeVisible();
    await page.waitForURL(/\/lab\?id=/);
    const caseId = new URL(page.url()).searchParams.get("id");
    const first = await (await apiRequest.get("/api/v1/decisions/" + caseId)).json();
    assert.equal(first.receipt.decision, "REVIEW");
    await intro(page, start, "Evidence graph · Synthetic quotation mismatch", "The quote conflicts with the purchase order. Fast A P I keeps both amounts and their source locations. Rust sends the conflicting purchase to review.");
    await wait(3600);
    await page.getByRole("button", {name:"Browse nodes"}).click();
    await page.getByRole("button", {name:"quotation.json", exact:true}).click();
    const source = page.getByRole("region",{name:"Source evidence"});
    await expect(source).toContainText("JSON root $");
    await expect(source).toContainText("12,577.50");
    await wait(4900);
    await go(page, "Review queue");
    const purchase = page.getByRole("link",{name: first.reference});
    await expect(purchase).toBeVisible();
    await purchase.click();
    await page.getByText("Record reviewed outcome", {exact:true}).click();
    await intro(page, start, "Review queue · Reviewer-attested outcome", "The reviewer records a different outcome. The inspector identifies the rules behind the sealed verdict and leaves the cause of disagreement undetermined.");
    await page.getByLabel("Observed disposition").selectOption("BLOCK");
    await page.getByLabel("Reviewer", {exact:true}).fill("Synthetic reviewer");
    await page.getByLabel("Verification reference").fill("demo/review-01");
    await page.getByRole("checkbox",{name:"I verified this synthetic outcome."}).check();
    await wait(1400);
    await page.getByRole("button",{ name:"Record outcome", exact:true }).click();
    await expect(page.getByText("Outcome recorded", {exact:true})).toBeVisible();
    const attribution = page.getByRole("region", {name: "Error attribution"});
    await expect(attribution).toContainText("The sealed receipt says REVIEW.");
    await expect(attribution).toContainText("The reviewer reported BLOCK.");
    await expect(attribution).toContainText("The cause of the disagreement remains undetermined.");
    await attribution.getByRole("heading").evaluate(node=>node.scrollIntoView({block:"center"}));
    await wait(7300);
    await go(page, "Decision Lab");
    await page.getByLabel("Scenario").selectOption("conflict");
    await page.getByRole("button", {name:"Run scenario"}).click();
    await expect(page.getByText(/1 prior observations in this cohort/)).toBeVisible();
    await page.waitForURL(/\/lab\?id=/);
    const nextId = new URL(page.url()).searchParams.get("id");
    const next = await (await apiRequest.get("/api/v1/decisions/" + nextId)).json();
    assert.equal(next.reliability.feedback_samples, 1);
    assert(next.reliability.score < first.reliability.score);
    await intro(page, start, "Decision Lab · Reliability calibration", "A fresh case now uses one reviewed observation. The reliability score updates, while the earlier receipt stays intact.");
    await wait(8200);
    await page.getByRole("navigation").getByRole("link", {name:"TrustBench", exact:true}).click();
    await expect(page.getByRole("heading", {name:"VeriChain TrustBench"})).toBeVisible();
    await expect(page.getByText("0/164 unsafe approvals",{exact:false})).toBeVisible();
    await expect(page.getByText("AVeriTeC development split",{exact:false})).toBeVisible();
    await intro(page, start, "TrustBench · Saved evaluation results", "The separate text diagnostic reviewed two hundred ninety nine of three hundred ten real claims with provided excerpts. It missed all twenty six mixed evidence labels.");
    await wait(12900);
    const data = await (await apiRequest.get("/api/v1/benchmarks")).json();
    const gate = data.real_evidence.systems.find(item=>item.id==="evidence_gate");
    assert.equal(gate.by_label["Conflicting Evidence/Cherrypicking"].recall,0);
    assert.equal(data.safety_regression.unsafe_approvals,0);
    assert.equal(data.safety_regression.non_approval_cases,164);
    report={ environment:"Docker Compose", initial, approvedReceipt:clean.receipt.decision, caseId, selectedQuote:"USD 12,577.50", reviewVerdict:first.receipt.decision, reviewedOutcome:"BLOCK", initialScore:first.reliability.score, calibratedScore:next.reliability.score, observations:next.reliability.feedback_samples, auditTamperDetected:true, savedEvidenceSafety:data.safety_regression, mixedEvidenceRecall:0, cues };
    console.log(JSON.stringify(report, null, 2));
  } finally {
    if (altered) db("restore");
    await context.close();
    if(capture && page.video()){
      const target = path.join(output,"browser-demo.webm");
      await page.video().saveAs(target);
    }
    if(report) await fs.writeFile(path.join(output,capture ? "capture-results.json" : "preflight.json"), JSON.stringify(report,null,2));
    await browser.close();
    await apiRequest.dispose();
  }
}
main().catch(error=>{ console.error(error); process.exitCode=1; });
