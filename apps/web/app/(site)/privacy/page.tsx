import type { Metadata } from "next";
import { LegalPage } from "@/components/site/LegalPage";
import { REPOSITORY } from "@/components/site/nav";

export const metadata: Metadata = { title: "Privacy | Swa.Neeti", description: "What Swa.Neeti stores, where it goes and how to delete it." };

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy"
      updated="15 December 2026"
      intro="A legal problem is personal. This page says what is stored, who processes it and how you can remove it."
      sections={[
        ["What is stored", ["Your cases: what you write, your answers and corrections, the documents you attach, and the research produced from them.", "Unsent drafts stay in your browser on your own device. You can clear them in Settings."]],
        ["What is sent to an AI model", "To analyse a case, its text and relevant passages of your documents are sent to a model provider. Leave out names, phone numbers, account numbers and anything else the analysis does not need."],
        ["What is not done", "Your cases are not sold, are not used for advertising and are not shown to other users. There are no advertising or tracking scripts on this site."],
        ["Deleting your data", "You can delete a case at any time from its menu. That removes the conversation, the research and the attached documents together. It cannot be undone."],
        ["Questions", `Swa.Neeti is an open project. The code that stores and deletes data is public at ${REPOSITORY}. You can raise a question there, but never post details of a case in public.`],
      ]}
    />
  );
}
