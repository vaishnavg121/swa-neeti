import type { Metadata } from "next";
import { LegalPage } from "@/components/site/LegalPage";
import { REPOSITORY } from "@/components/site/nav";
import { signInEnabled } from "@/lib/supabase/config";

export const metadata: Metadata = { title: "Privacy | Swa.Neeti", description: "What Swa.Neeti stores, where it goes and how to delete it." };

/** Only the online version has accounts and these providers. */
const ONLINE: [string, string | string[]][] = signInEnabled ? [
  ["Your account", "Signing in with Google gives Swa.Neeti your name, email address and profile picture. It gets no access to your mail, contacts or files, and never sees your password."],
  ["Who processes your data", [
    "Supabase holds accounts, cases and uploaded documents, in Singapore. Documents are in private storage with no public links.",
    "Cloudflare runs the AI models, and turns search questions into numbers that can be compared with the law. Cloudflare says it does not train models on this text.",
    "Render runs the server that does the research, in Singapore. Vercel delivers these pages. Like any host, both see technical details such as your IP address.",
    "This processing can take place outside India. It is not confidential in the way a conversation with a lawyer is.",
  ]],
  ["Deleting your account", "You can delete your account in Settings. That removes your sign-in, every case, every document, any saved NVIDIA key and your usage counts. An internal account number is kept for about 30 days so that an old sign-in cannot reopen the account. Backups made by the operator can hold older copies until they are replaced."],
] : [];

const OWN_KEY: [string, string[]] = ["If you use your own NVIDIA key", [
  "Online, the shared model runs on Cloudflare. If you save your own NVIDIA key in Settings, your case text, the relevant passages of your documents and your follow-up questions are sent to NVIDIA instead, under your NVIDIA account and NVIDIA’s API trial terms. Those terms let NVIDIA use submitted content to improve its services, and do not allow confidential or personal information.",
  "Cloudflare is still used for legal search questions, and for any step where your key does not work. The case then says so.",
  "Your key is encrypted before it is stored, is never shown again and is used only for your own cases. It is deleted when you remove it in Settings or delete your account. Deleting it here does not cancel it at NVIDIA; you can do that at build.nvidia.com.",
]];

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy"
      updated="19 December 2026"
      intro="A legal problem is personal. This page says what is stored, who processes it and how you can remove it. Swa.Neeti is a student project in preview, for prototyping only and not legal advice. You share information at your own discretion."
      sections={[
        ["What is stored", ["Your cases: what you write, your answers and corrections, the documents you attach, and the research produced from them.", "Unsent drafts, your model choice and, so pages open faster, your name, email, photo link and the titles and dates of your cases are also kept in your browser on your own device. The text of your cases, your documents and any key are not. You can clear this in Settings, and signing out removes it."]],
        ["What is sent to an AI model", "To analyse a case, its text and relevant passages of your documents are sent to a model provider. Leave out names, phone numbers, account numbers and anything else the analysis does not need."],
        OWN_KEY,
        ...ONLINE.slice(0, 2),
        ["What is not done", "Your cases are not sold, are not used for advertising and are not shown to other users. There are no advertising or tracking scripts on this site."],
        ["Deleting your data", "You can delete a case at any time from its menu. That removes the conversation, the research and the attached documents together. It cannot be undone."],
        ...ONLINE.slice(2),
        ["Questions", `Swa.Neeti is an open project. The code that stores and deletes data is public at ${REPOSITORY}. You can raise a question there, but never post details of a case in public.`],
      ]}
    />
  );
}
