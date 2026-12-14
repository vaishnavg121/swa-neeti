import type { Metadata } from "next";
import { LegalPage } from "@/components/site/LegalPage";

export const metadata: Metadata = { title: "Terms of use | Swa.Neeti", description: "The terms for using Swa.Neeti." };

export default function Terms() {
  return (
    <LegalPage
      title="Terms of use"
      updated="15 December 2026"
      intro="Swa.Neeti is an independent student project offered free of charge. By using it you agree to these terms."
      sections={[
        ["What you can use it for", "You may use Swa.Neeti for personal, educational and research purposes, to explore legal situations and the sources behind them. It is not a substitute for a lawyer. The disclaimer is part of these terms."],
        ["What you must not do", ["Do not upload material you have no right to share, or another person’s confidential information without their permission.", "Do not use the service to harass anyone, to prepare false evidence, or to break the law.", "Do not try to reach other people’s cases, get around usage limits, or overload the service."]],
        ["Your content", "You keep all rights in what you write and upload. You allow the service to store and process it only to provide your research. You can delete it at any time."],
        ["Availability", "The service runs on limited resources. It may be slow, paused, changed or withdrawn, and daily limits may apply. Keep your own copies of important documents."],
        ["No warranty", "The service is provided as it is, without any promise that results are complete, current or correct. To the extent the law allows, the developer is not liable for loss that results from relying on it."],
        ["Changes", "These terms may change as the project develops. The date at the top shows the latest version."],
      ]}
    />
  );
}
