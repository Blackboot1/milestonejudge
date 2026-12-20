"use client";

import { useCallback, useEffect, useState } from "react";
import { createClient } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const CONTRACT =
  process.env.NEXT_PUBLIC_CONTRACT_ADDRESS ||
  "0xa893f8099bef5F95Fd892236889bfE8205342A49";

type BreakdownRow = { criterion: string; pass: boolean; note: string };
type Milestone = {
  id: number;
  client: string;
  freelancer: string;
  title: string;
  criteria: string[];
  deliverable_url: string;
  status: string;
  breakdown: BreakdownRow[];
  rationale: string;
  criteria_total: number;
  criteria_passed: number;
};
type Reputation = {
  freelancer: string;
  adjudicated: number;
  accepted: number;
  acceptance_rate_bps: number;
  criteria_passed: number;
  criteria_total: number;
};

function readClient() {
  return createClient({ chain: studionet });
}

function writeClient(address: string) {
  return createClient({
    chain: studionet,
    account: address as `0x${string}`,
  } as any);
}

const card: React.CSSProperties = {
  background: "#171d2e",
  border: "1px solid #2a3350",
  borderRadius: 12,
  padding: 20,
  marginBottom: 20,
};
const input: React.CSSProperties = {
  background: "#0d111c",
  border: "1px solid #2a3350",
  borderRadius: 8,
  color: "#e9ecf5",
  padding: "8px 10px",
  marginRight: 8,
  marginBottom: 8,
  width: "100%",
  boxSizing: "border-box",
};
const button: React.CSSProperties = {
  background: "#2f9e6e",
  border: "none",
  borderRadius: 8,
  color: "white",
  padding: "9px 16px",
  cursor: "pointer",
  fontWeight: 600,
};

const statusColor: Record<string, string> = {
  open: "#d8b13c",
  submitted: "#5b8def",
  accepted: "#2f9e6e",
  rejected: "#d9534f",
};

export default function Home() {
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [board, setBoard] = useState<Reputation[]>([]);
  const [account, setAccount] = useState<string>("");
  const [status, setStatus] = useState<string>("");
  const [title, setTitle] = useState("");
  const [criteria, setCriteria] = useState("");
  const [submitId, setSubmitId] = useState("");
  const [deliverableUrl, setDeliverableUrl] = useState("");
  const [adjudicateId, setAdjudicateId] = useState("");

  const refresh = useCallback(async () => {
    try {
      const client = readClient();
      const rows: any = await client.readContract({
        address: CONTRACT as `0x${string}`,
        functionName: "list_milestones",
        args: [],
      });
      setMilestones(Array.isArray(rows) ? rows : []);
      const rep: any = await client.readContract({
        address: CONTRACT as `0x${string}`,
        functionName: "get_reputation_board",
        args: [],
      });
      setBoard(Array.isArray(rep) ? rep : []);
    } catch (e: any) {
      setStatus(`Could not load milestones: ${e?.message || e}`);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function connect() {
    const eth = (window as any).ethereum;
    if (!eth) {
      setStatus("No EVM wallet found. Install MetaMask to write.");
      return;
    }
    try {
      const accounts = await eth.request({ method: "eth_requestAccounts" });
      try {
        await eth.request({
          method: "wallet_switchEthereumChain",
          params: [{ chainId: "0xF22F" }], // 61999
        });
      } catch (err: any) {
        if (err?.code === 4902) {
          await eth.request({
            method: "wallet_addEthereumChain",
            params: [
              {
                chainId: "0xF22F",
                chainName: "GenLayer Studio",
                nativeCurrency: { name: "GEN", symbol: "GEN", decimals: 18 },
                rpcUrls: ["https://studio.genlayer.com/api"],
                blockExplorerUrls: ["https://explorer-studio.genlayer.com"],
              },
            ],
          });
        }
      }
      setAccount(accounts[0]);
      setStatus(`Connected: ${accounts[0]}`);
    } catch (e: any) {
      setStatus(`Connect failed: ${e?.message || e}`);
    }
  }

  async function send(functionName: string, args: any[], label: string) {
    if (!account) {
      setStatus("Connect your wallet first.");
      return;
    }
    try {
      setStatus(`${label} submitted, waiting for consensus…`);
      const client = writeClient(account);
      const hash = await client.writeContract({
        address: CONTRACT as `0x${string}`,
        functionName,
        args,
        value: BigInt(0),
      } as any);
      await client.waitForTransactionReceipt({ hash, retries: 200 } as any);
      setStatus(`${label} accepted. Tx: ${hash}`);
      await refresh();
    } catch (e: any) {
      setStatus(`${label} failed: ${e?.message || e}`);
    }
  }

  return (
    <main style={{ maxWidth: 860, margin: "0 auto", padding: "40px 20px" }}>
      <h1 style={{ fontSize: 40, marginBottom: 4 }}>⚖️ MilestoneJudge</h1>
      <p style={{ color: "#a9b4d8", lineHeight: 1.6 }}>
        A neutral adjudicator for freelance milestone disputes. The client
        opens a milestone with plain-language acceptance criteria, the
        freelancer submits a public deliverable URL, and anyone can trigger
        adjudication: the GenLayer contract fetches the deliverable, an LLM
        checks it <strong>criterion by criterion</strong>, and validators must
        agree on the pass/fail breakdown before the verdict is recorded. No
        platform moderator decides who was right.
      </p>
      <p style={{ color: "#7d89b3", fontSize: 14 }}>
        Contract (GenLayer Studio, chain 61999): {CONTRACT}
      </p>

      <div style={card}>
        <h2 style={{ marginTop: 0 }}>📋 Milestones &amp; verdicts</h2>
        {milestones.length === 0 ? (
          <p style={{ color: "#a9b4d8" }}>No milestones yet — open the first one.</p>
        ) : (
          milestones.map((m) => (
            <div
              key={String(m.id)}
              style={{ borderTop: "1px solid #2a3350", padding: "14px 0" }}
            >
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <strong>
                  #{String(m.id)} — {m.title}
                </strong>
                <span style={{ color: statusColor[m.status] || "#a9b4d8", fontWeight: 700 }}>
                  {m.status.toUpperCase()}
                </span>
              </div>
              <p style={{ color: "#7d89b3", fontSize: 13, margin: "6px 0" }}>
                Client {m.client}
                {m.deliverable_url && (
                  <>
                    {" · Deliverable "}
                    <a href={m.deliverable_url} style={{ color: "#5b8def" }}>
                      {m.deliverable_url}
                    </a>
                  </>
                )}
              </p>
              <ul style={{ margin: "6px 0", paddingLeft: 20, color: "#c6cee8" }}>
                {(m.breakdown.length > 0
                  ? m.breakdown
                  : m.criteria.map((c) => ({ criterion: c, pass: false, note: "" }))
                ).map((row, i) => (
                  <li key={i}>
                    {m.breakdown.length > 0 ? (row.pass ? "✅" : "❌") : "•"}{" "}
                    {row.criterion}
                    {row.note && (
                      <span style={{ color: "#7d89b3" }}> — {row.note}</span>
                    )}
                  </li>
                ))}
              </ul>
              {m.rationale && (
                <p style={{ color: "#a9b4d8", fontSize: 14, margin: "6px 0" }}>
                  <em>{m.rationale}</em> ({String(m.criteria_passed)}/
                  {String(m.criteria_total)} criteria passed)
                </p>
              )}
            </div>
          ))
        )}
        <button style={{ ...button, marginTop: 12 }} onClick={refresh}>
          Refresh
        </button>
      </div>

      <div style={card}>
        <h2 style={{ marginTop: 0 }}>🏅 Freelancer reputation</h2>
        {board.length === 0 ? (
          <p style={{ color: "#a9b4d8" }}>No adjudicated milestones yet.</p>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", color: "#7d89b3" }}>
                <th style={{ padding: 6 }}>Freelancer</th>
                <th>Accepted</th>
                <th>Adjudicated</th>
                <th>Acceptance rate</th>
                <th>Criteria passed</th>
              </tr>
            </thead>
            <tbody>
              {board.map((row) => (
                <tr key={row.freelancer} style={{ borderTop: "1px solid #2a3350" }}>
                  <td style={{ fontFamily: "monospace", fontSize: 13, padding: 6 }}>
                    {row.freelancer}
                  </td>
                  <td>{String(row.accepted)}</td>
                  <td>{String(row.adjudicated)}</td>
                  <td>{(Number(row.acceptance_rate_bps) / 100).toFixed(1)}%</td>
                  <td>
                    {String(row.criteria_passed)}/{String(row.criteria_total)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div style={card}>
        <h2 style={{ marginTop: 0 }}>✍️ Open a milestone (client)</h2>
        {!account && (
          <button style={{ ...button, marginBottom: 12 }} onClick={connect}>
            Connect wallet (GenLayer Studio)
          </button>
        )}
        <input
          style={input}
          placeholder="Milestone title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <textarea
          style={{ ...input, minHeight: 90 }}
          placeholder={"Acceptance criteria, one per line:\nRepository has a README\nLive demo page loads"}
          value={criteria}
          onChange={(e) => setCriteria(e.target.value)}
        />
        <button
          style={button}
          onClick={() => send("create_milestone", [title, criteria], "Milestone")}
        >
          Create milestone
        </button>
      </div>

      <div style={card}>
        <h2 style={{ marginTop: 0 }}>📦 Submit deliverable (freelancer)</h2>
        <input
          style={input}
          placeholder="Milestone id"
          value={submitId}
          onChange={(e) => setSubmitId(e.target.value)}
        />
        <input
          style={input}
          placeholder="https://github.com/you/your-deliverable"
          value={deliverableUrl}
          onChange={(e) => setDeliverableUrl(e.target.value)}
        />
        <button
          style={button}
          onClick={() =>
            send(
              "submit_deliverable",
              [Number(submitId), deliverableUrl],
              "Deliverable"
            )
          }
        >
          Submit deliverable
        </button>
        <p style={{ color: "#7d89b3", fontSize: 13 }}>
          The client cannot submit their own deliverable — use a different
          account than the one that opened the milestone.
        </p>
      </div>

      <div style={card}>
        <h2 style={{ marginTop: 0 }}>⚖️ Adjudicate</h2>
        <input
          style={input}
          placeholder="Milestone id"
          value={adjudicateId}
          onChange={(e) => setAdjudicateId(e.target.value)}
        />
        <button
          style={button}
          onClick={() =>
            send("adjudicate", [Number(adjudicateId)], "Adjudication")
          }
        >
          Adjudicate milestone
        </button>
        <p style={{ color: "#7d89b3", fontSize: 13 }}>
          Anyone can trigger this. The contract fetches the deliverable and
          validators reach consensus on the per-criterion verdict.
        </p>
      </div>

      {status && (
        <p
          style={{
            background: "#171d2e",
            border: "1px solid #2a3350",
            borderRadius: 8,
            padding: 12,
            wordBreak: "break-all",
          }}
        >
          {status}
        </p>
      )}
    </main>
  );
}
