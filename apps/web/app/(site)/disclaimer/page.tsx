import type { Metadata } from "next";
import { LegalPage } from "@/components/site/LegalPage";

export const metadata: Metadata = { title: "Disclaimer | Swa.Neeti", description: "What Swa.Neeti is, and what it is not." };

export default function Disclaimer() {
  return (
    <LegalPage
      title="Disclaimer"
      updated="15 December 2026"
      intro="Swa.Neeti produces preliminary legal research with the help of AI models. It is a way to understand a situation and prepare for a conversation with a lawyer."
      sections={[
        ["Not legal advice", "Nothing in Swa.Neeti is legal advice, a legal opinion or a prediction of what a court will decide. Using it does not create a lawyer and client relationship with anyone."],
        ["It can be wrong", "Models can misread facts, miss an issue or apply the right section to the wrong situation. Checks remove citations that were not in the retrieved material, but they cannot prove that a legal argument is correct. Read the source text, and ask a qualified lawyer before you act."],
        ["The library is limited", "The research covers selected Indian central statutes and a small set of Supreme Court judgments. State laws, rules, notifications, High Court decisions and recent amendments may be missing. A result that finds nothing does not mean that no law applies."],
        ["Deadlines matter", "Legal claims can be lost when a time limit passes. If you think a deadline may apply to you, speak to a lawyer or your local legal services authority now, whatever an analysis here says."],
        ["Your statements are not verified", "The analysis starts from what you write and upload. It records those as your statements and does not check whether they are true."],
      ]}
    />
  );
}
