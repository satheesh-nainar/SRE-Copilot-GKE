import React, { useEffect, useState } from "react";

type Plan = { actions: Array<{kind: string; target: string; preview?: string}>; meta: {risk: string; rationale: string} };
export default function OptimizerPage() {
  const [ns, setNs] = useState("boutique");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [workload, setWorkload] = useState<string>("");
  const [plan, setPlan] = useState<Plan | null>(null);
  const base = process.env.NEXT_PUBLIC_OPTIMIZER_URL || "http://localhost:8080";

  const load = async () => {
    setLoading(true);
    const r = await fetch(`${base}/analyze?namespace=${ns}`);
    const j = await r.json();
    setData(j);
    setLoading(false);
  };

  const rec = async (w: string) => {
    const r = await fetch(`${base}/recommend/${w}?namespace=${ns}`);
    const j = await r.json();
    setPlan(j.plan);
    setWorkload(w);
  };

  const apply = async (dryRun=true) => {
    if (!plan) return;
    const r = await fetch(`${base}/plan/apply?dryRun=${dryRun}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plan })
    });
    const j = await r.json();
    alert(JSON.stringify(j, null, 2));
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Perf & Capacity Optimizer</h1>
      <div className="flex gap-2 mb-4">
        <input className="border p-2" value={ns} onChange={e=>setNs(e.target.value)} />
        <button className="bg-blue-600 text-white px-3 py-2 rounded" onClick={load}>{loading ? "Loading..." : "Analyze"}</button>
      </div>
      {data && (
        <div className="grid gap-4">
          {data.workloads.map((w:any)=>(
            <div key={w.name} className="rounded-xl shadow p-4 border">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-xl font-semibold">{w.namespace}/{w.name}</h2>
                  <p className="text-sm text-gray-500">{w.kind} · replicas: {w.replicas}</p>
                </div>
                <button className="bg-emerald-600 text-white px-3 py-2 rounded" onClick={()=>rec(w.name)}>Get Recommendations</button>
              </div>
              <div className="mt-2">
                <h3 className="font-semibold">Containers</h3>
                <ul className="list-disc ml-6">
                  {w.container_sizing.map((c:any)=>(
                    <li key={c.container}>
                      <span className="font-mono">{c.container}</span> — <b>{c.status}</b> ({c.notes || "healthy"}) · CPU p95 {Math.round(c.cpu_p95_m)}m vs req {Math.round(c.cpu_request_m)}m
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-2">
                <h3 className="font-semibold">Hot Endpoints</h3>
                <ol className="list-decimal ml-6">
                  {(w.hot_endpoints || []).map((e:any)=>(
                    <li key={e.path}><span className="font-mono">{e.path}</span> — RPS {e.rps.toFixed(2)} · p95 {Math.round(e.p95_latency_ms)}ms · err {e.error_rate.toFixed(3)}</li>
                  ))}
                </ol>
              </div>
            </div>
          ))}
        </div>
      )}
      {plan && (
        <div className="mt-6 rounded-xl border shadow p-4">
          <h2 className="text-xl font-semibold mb-2">Plan for {workload}</h2>
          <p className="text-sm text-gray-600">Risk: {plan.meta.risk} — {plan.meta.rationale}</p>
          <ul className="list-disc ml-6 my-2">
            {plan.actions.map((a,i)=>(<li key={i}><b>{a.kind}</b> → {a.target} {a.preview && <i>({a.preview})</i>}</li>))}
          </ul>
          <div className="flex gap-2">
            <button className="bg-gray-700 text-white px-3 py-2 rounded" onClick={()=>apply(true)}>Dry-Run Apply</button>
            <button className="bg-red-700 text-white px-3 py-2 rounded" onClick={()=>apply(false)}>Apply (requires token)</button>
          </div>
        </div>
      )}
    </div>
  );
}
