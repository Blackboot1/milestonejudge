import type { ReactNode } from "react";

export const metadata = {
  title: "MilestoneJudge — Freelance Milestone Adjudication on GenLayer",
  description:
    "Settle freelance milestone disputes trustlessly: the GenLayer contract fetches the deliverable, checks it criterion by criterion, and validators agree on the verdict.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
          background: "#10141f",
          color: "#e9ecf5",
        }}
      >
        {children}
      </body>
    </html>
  );
}
